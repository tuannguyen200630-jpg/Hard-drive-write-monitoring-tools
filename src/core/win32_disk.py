"""Only DISK_PERFORMANCE is polled. Discovery/health are explicit slow paths."""
import ctypes as c
from ctypes import wintypes as w
from dataclasses import dataclass
import re
import json
import struct
import subprocess
import time
from collections import Counter
from .interfaces import Disk, Sample, DiskProvider, Notice

IOCTL_DISK_PERFORMANCE = 0x00070020
IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400
DWORD = c.c_uint32


class Performance(c.Structure):
    # Fixed Win32 widths also make ABI tests meaningful on Linux.
    _fields_ = [(n, c.c_int64) for n in ('read', 'write', 'read_time', 'write_time', 'idle_time')] + [(n, DWORD) for n in ('reads', 'writes', 'queue', 'splits')] + [('query_time', c.c_int64), ('number', DWORD), ('manager', c.c_uint16 * 8)]


SMART_RCV_DRIVE_DATA = 0x0007C088
IOCTL_ATA_PASS_THROUGH = 0x0004D02C
ATA_GIB = 1024**3
ATA_32_MIB = 32 * 1024**2
ATA_SECTOR_BYTES = 512
ATA_MODEL_UNITS = {
    ATA_GIB: (
        'sandisk', 'western digital', 'wdc', 'wd blue', 'wd green', 'wd red',
        'adata', 'transcend', 'corsair', 'sk hynix', 'hynix',
    ),
    ATA_32_MIB: (
        'dahua', 'kingston', 'lexar', 'hikvision', 'hiksemi', 'colorful',
        'gigabyte', 'team', 't-force', 'pny', 'apacer', 'patriot', 'netac',
        'kingspec', 'biwin', 'hp ssd', 'plextor', 'toshiba', 'kioxia',
    ),
    ATA_SECTOR_BYTES: ('samsung', 'crucial', 'micron', 'intel'),
}


@dataclass(frozen=True)
class AtaHealth:
    read: int | None = None
    write: int | None = None
    hours: int | None = None
    temperature: int | None = None


def decode_ata_smart(page, model='', kind='SSD', capacity_bytes=None):
    if len(page) != 512 or not any(page[:2]) or sum(page) % 256:
        return None
    attrs = {page[i]: int.from_bytes(page[i+5:i+11], 'little')
             for i in range(2, 362, 12) if page[i] not in (0, 255)}
    if kind.upper() == 'HDD':
        temp = attrs.get(194)
        if 9 in attrs or temp is not None:
            return AtaHealth(hours=attrs.get(9), temperature=None if temp is None else temp & 255)
        return None
    model_name = (model or '').casefold()
    model_unit = next(
        (unit for unit, names in ATA_MODEL_UNITS.items() if any(name in model_name for name in names)),
        None,
    )
    if model_unit is None and re.search(r'z400s|sd8s[bfn]at128g1(?:00|12)2', model_name):
        model_unit = ATA_GIB
    hours = attrs.get(0x09)

    def count(primary, alternate):
        raw = attrs.get(primary)
        if raw is None:
            raw = attrs.get(alternate)
            return None if raw is None else raw * ATA_SECTOR_BYTES
        total = raw * (model_unit or ATA_SECTOR_BYTES)
        if model_unit is None and hours is not None and hours > 50 and total < 5 * 10**9:
            return raw * ATA_32_MIB
        if (model_unit == ATA_GIB and capacity_bytes and capacity_bytes > 0
                and hours is not None and hours < 5000 and total > 500 * capacity_bytes):
            return raw * ATA_32_MIB
        return total

    read, write = count(0xF2, 245), count(0xF1, 246)
    return AtaHealth(read, write) if read is not None or write is not None else None


class AtaPassThrough(c.Structure):
    _fields_ = [('length', c.c_uint16), ('flags', c.c_uint16),
                ('address', c.c_uint8 * 4), ('transfer', DWORD), ('timeout', DWORD),
                ('reserved', DWORD), ('offset', c.c_size_t),
                ('previous', c.c_uint8 * 8), ('current', c.c_uint8 * 8)]


def ata_page(api, disk):
    handle = api.CreateFileW(r'\\.\PhysicalDrive' + str(disk.index), 0xC0000000, 3, None, 3, 0, None)
    if handle in (None, c.c_void_p(-1).value):
        return None
    try:
        registers = bytes((0xD0, 1, 1, 0x4F, 0xC2, 0xA0 | ((disk.index & 1) << 4), 0xB0, 0))
        request = struct.pack('<I8sB19x', 512, registers, disk.index & 255)
        output = c.create_string_buffer(528)
        size = DWORD()
        if api.DeviceIoControl(handle, SMART_RCV_DRIVE_DATA, request, len(request), output, 528, c.byref(size), None):
            if size.value == 528 and output.raw[4] == 0 and int.from_bytes(output.raw[:4], 'little') == 512:
                page = output.raw[16:]
                if any(page[:2]) and not sum(page) % 256:
                    return page
        header = c.sizeof(AtaPassThrough)
        packet = c.create_string_buffer(header + 512)
        task = AtaPassThrough.from_buffer(packet)
        task.length, task.flags, task.transfer, task.timeout, task.offset = header, 2, 512, 3, header
        task.current[:] = registers
        if api.DeviceIoControl(handle, IOCTL_ATA_PASS_THROUGH, packet, len(packet), packet, len(packet), c.byref(size), None):
            if size.value == len(packet) and task.transfer == 512 and not task.current[6] & 0x21:
                page = packet.raw[header:]
                if any(page[:2]) and not sum(page) % 256:
                    return page
    finally:
        api.CloseHandle(handle)
    return None


def reliability_totals():
    # Some provider extensions expose byte totals. Standard error counters are
    # not traffic totals. Match the physical disk by serial, never by model.
    script = """[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
    Get-PhysicalDisk | ForEach-Object {
      $s=$_.SerialNumber; $r=$_ | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue
      if ($null -ne $r.ReadBytesTotal -or $null -ne $r.WriteBytesTotal) {
        [pscustomobject]@{serial=$s;read=$r.ReadBytesTotal;write=$r.WriteBytesTotal}
      }
    } | ConvertTo-Json -Compress"""
    output = subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],
                                     timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    rows = json.loads(output.decode('utf-8-sig').strip() or '[]')
    result = {}
    for row in rows if isinstance(rows, list) else [rows]:
        serial = str(row.get('serial') or '').strip()
        result[serial] = AtaHealth(*(int(row[k]) if row.get(k) is not None else None for k in ('read','write')))
    return result


class WindowsDiskProvider(DiskProvider):
    def __init__(self, api=None, inventory=None, clock=time.monotonic, is_admin=False):
        if api is None:
            api = c.WinDLL('kernel32', use_last_error=True)
            api.CreateFileW.argtypes = [w.LPCWSTR, DWORD, DWORD, c.c_void_p, DWORD, DWORD, w.HANDLE]
            api.CreateFileW.restype = w.HANDLE
            api.DeviceIoControl.argtypes = [w.HANDLE, DWORD, c.c_void_p, DWORD, c.c_void_p, DWORD, c.POINTER(DWORD), c.c_void_p]
            api.DeviceIoControl.restype = w.BOOL
            api.CloseHandle.argtypes = [w.HANDLE]
            api.CloseHandle.restype = w.BOOL
        self.is_admin = is_admin
        self._ata_health = {}
        self._reliability = {}
        self.api = api
        self._inventory = inventory or self.discover
        self._clock = clock
        self._handles = []
        self._disks = []
        self._epoch = 0
        self._last_health = None
        self.health = {}
        self.errors = []
        self._discovery_errors = []
        self._failed = set()

    @staticmethod
    def api_error():
        return OSError(f'Win32 error {getattr(c, "get_last_error", lambda: 0)()}')

    def inventory(self):
        script = '''$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new(); @(Get-Disk | ForEach-Object { $d=$_; $p=Get-PhysicalDisk | Where-Object { $_.DeviceId -eq [string]$d.Number }; [pscustomobject]@{index=$d.Number;serial=$d.SerialNumber;model=$d.FriendlyName;size=$d.Size;kind=if($d.BusType -eq 'NVMe'){'NVMe'}elseif($p.MediaType){[string]$p.MediaType}else{'Unknown'};volumes=((Get-Partition -DiskNumber $d.Number | Where-Object DriveLetter | ForEach-Object { "$($_.DriveLetter):" }) -join ', ')} }) | ConvertTo-Json -Compress'''
        output = subprocess.check_output(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script], creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
        data = json.loads(output.decode('utf-8-sig'))
        return data if isinstance(data, list) else ([data] if data else [])

    def discover(self):
        try:
            return self.inventory()
        except Exception:
            # This fallback is reachable only at startup / explicit refresh.
            import pythoncom
            import wmi
            pythoncom.CoInitialize()
            try:
                rows = []
                for disk in wmi.WMI().Win32_DiskDrive():
                    volumes = [v.DeviceID for p in disk.associators('Win32_DiskDriveToDiskPartition') for v in p.associators('Win32_LogicalDiskToPartition')]
                    rows.append(dict(index=disk.Index, serial=disk.SerialNumber, model=disk.Model,
                                     kind='Unknown', volumes=', '.join(volumes),
                                     size=disk.Size))
                return rows
            finally:
                pythoncom.CoUninitialize()

    def refresh(self):
        """Explicit inventory refresh; retired handles stay owned until close()."""
        rows = self._inventory()
        candidates, errors = [], []
        for row in rows:
            handle = self.api.CreateFileW(r'\\.\PhysicalDrive' + str(row['index']), 0, 3, None, 3, 0, None)
            if handle in (None, c.c_void_p(-1).value):
                errors.append(Notice('disk_error', index=row['index'], error=self.api_error()))
                continue
            self._handles.append(handle)
            try:
                query = c.create_string_buffer(12)
                descriptor = c.create_string_buffer(4096)
                count = DWORD()
                serial = str(row.get('serial') or '').strip()
                if self.api.DeviceIoControl(handle, IOCTL_STORAGE_QUERY_PROPERTY, query, 12, descriptor, 4096, c.byref(count), None) and 36 <= count.value <= 4096:
                    offset = int.from_bytes(descriptor.raw[24:28], 'little')
                    if not serial and 0 < offset < count.value:
                        serial = descriptor.raw[offset:count.value].split(b'\0')[0].decode('ascii', 'replace').strip()
                disk = Disk(int(row['index']), serial, row['model'], row['kind'],
                            row['volumes'], int(row.get('size') or 0))
                candidates.append((disk, handle))
            except Exception as exc:
                errors.append(Notice('disk_error', index=row['index'], error=exc))
        counts = Counter(d.serial for d, _ in candidates)
        self._disks = []
        for disk, handle in candidates:
            if not disk.serial or counts[disk.serial] != 1:
                errors.append(Notice('disk_serial_error', index=disk.index))
            else:
                self._disks.append((disk, handle))
        self._epoch += 1
        self._failed.clear()
        self._discovery_errors = errors
        self.errors = list(errors)

        if self.is_admin:
            self.refresh_health_if_due()
            self._ata_health.clear()
            missing = []
            for disk, _ in self._disks:
                if disk.kind == 'NVMe' and isinstance(self.health.get(disk.serial), tuple):
                    continue
                page = ata_page(self.api, disk)
                if page is None:
                    missing.append(disk)
                else:
                    health = decode_ata_smart(page, disk.model, disk.kind, disk.capacity_bytes)
                    if health:
                        self._ata_health[disk.serial] = health
            if missing and self._epoch == 1:
                try:
                    self._reliability = reliability_totals()
                except (OSError, ValueError, subprocess.SubprocessError):
                    pass
            for disk in missing:
                if disk.serial in self._reliability and disk.kind != 'HDD':
                    self._ata_health[disk.serial] = self._reliability[disk.serial]
            self.health = {key: value for key, value in self.health.items() if isinstance(value, tuple)}
            self.health.update(self._ata_health)

    def sample(self):
        """Hot path: cached handles + one performance IOCTL per healthy disk."""
        self.errors = list(self._discovery_errors)
        result = []
        for disk, handle in self._disks:
            if handle in self._failed:
                self.errors.append(Notice('disk_unavailable', index=disk.index))
                continue
            try:
                perf, count = Performance(), DWORD()
                if not self.api.DeviceIoControl(handle, IOCTL_DISK_PERFORMANCE, None, 0, c.byref(perf), c.sizeof(perf), c.byref(count), None):
                    raise self.api_error()
                if count.value < c.sizeof(perf) or perf.read < 0 or perf.write < 0:
                    raise ValueError(Notice('invalid_counter'))
                result.append(Sample(disk, perf.read, perf.write, self._epoch))
            except Exception as exc:
                # Do not hammer a removed/inaccessible disk; explicit refresh recovers it.
                self._failed.add(handle)
                self.errors.append(Notice('disk_retry', index=disk.index, error=exc))
        return result

    def refresh_health_if_due(self):
        """Separate 15-minute NVMe health task; never WMI/PowerShell or sample()."""
        now = self._clock()
        if self._last_health is not None and now - self._last_health < 900:
            return
        self._last_health = now
        self.health = dict(self._ata_health)
        for disk, handle in self._disks:
            if disk.kind != 'NVMe' or handle in self._failed:
                continue
            # STORAGE_PROPERTY_QUERY + STORAGE_PROTOCOL_SPECIFIC_DATA + NVMe log 02h.
            # Adapter protocol property=49, ProtocolTypeNvme=3, LogPage=2.
            request = struct.pack('<12I', 49, 0, 3, 2, 2, 0, 40, 512, 0, 0, 0, 0)
            buf = c.create_string_buffer(request + bytes(512), 560)
            count = DWORD()
            if self.api.DeviceIoControl(handle, IOCTL_STORAGE_QUERY_PROPERTY, buf, 560, buf, 560, c.byref(count), None):
                raw = buf.raw
                version, size, protocol, kind = struct.unpack_from('<4I', raw)
                offset, length = struct.unpack_from('<2I', raw, 24)
                start = 8 + offset
                if (version == size == 48 and protocol == 3 and kind == 2
                        and offset >= 40 and length >= 512 and start + length <= count.value <= len(raw)):
                    # NVMe Data Units are 128-bit counts of 1000 * 512 bytes.
                    self.health[disk.serial] = (int.from_bytes(raw[start+32:start+48], 'little') * 512000,
                                                int.from_bytes(raw[start+48:start+64], 'little') * 512000)

    def close(self):
        for handle in self._handles:
            self.api.CloseHandle(handle)
        self._handles.clear()
        self._disks.clear()

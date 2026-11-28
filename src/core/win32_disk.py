"""Only DISK_PERFORMANCE is polled. Discovery/health are explicit slow paths."""
import ctypes as c
from ctypes import wintypes as w
import json
import struct
import subprocess
import time
from collections import Counter
from .interfaces import Disk, Sample, DiskProvider

IOCTL_DISK_PERFORMANCE = 0x00070020
IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400
DWORD = c.c_uint32


class Performance(c.Structure):
    # Fixed Win32 widths also make ABI tests meaningful on Linux.
    _fields_ = [(n, c.c_int64) for n in ('read', 'write', 'read_time', 'write_time', 'idle_time')] + [(n, DWORD) for n in ('reads', 'writes', 'queue', 'splits')] + [('query_time', c.c_int64), ('number', DWORD), ('manager', c.c_uint16 * 8)]


class WindowsDiskProvider(DiskProvider):
    def __init__(self, api=None, inventory=None, clock=time.monotonic):
        if api is None:
            api = c.WinDLL('kernel32', use_last_error=True)
            api.CreateFileW.argtypes = [w.LPCWSTR, DWORD, DWORD, c.c_void_p, DWORD, DWORD, w.HANDLE]
            api.CreateFileW.restype = w.HANDLE
            api.DeviceIoControl.argtypes = [w.HANDLE, DWORD, c.c_void_p, DWORD, c.c_void_p, DWORD, c.POINTER(DWORD), c.c_void_p]
            api.DeviceIoControl.restype = w.BOOL
            api.CloseHandle.argtypes = [w.HANDLE]
            api.CloseHandle.restype = w.BOOL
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
        script = '''$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new(); @(Get-Disk | ForEach-Object { $d=$_; $p=Get-PhysicalDisk | Where-Object { $_.DeviceId -eq [string]$d.Number }; [pscustomobject]@{index=$d.Number;serial=$d.SerialNumber;model=$d.FriendlyName;kind=if($d.BusType -eq 'NVMe'){'NVMe'}elseif($p.MediaType){[string]$p.MediaType}else{'Unknown'};volumes=((Get-Partition -DiskNumber $d.Number | Where-Object DriveLetter | ForEach-Object { "$($_.DriveLetter):" }) -join ', ')} }) | ConvertTo-Json -Compress'''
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
                                     kind='Unknown', volumes=', '.join(volumes)))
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
                errors.append(f"Disk {row['index']}: {self.api_error()}")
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
                candidates.append((Disk(int(row['index']), serial, row['model'], row['kind'], row['volumes']), handle))
            except Exception as exc:
                errors.append(f"Disk {row['index']}: {exc}")
        counts = Counter(d.serial for d, _ in candidates)
        self._disks = []
        for disk, handle in candidates:
            if not disk.serial or counts[disk.serial] != 1:
                errors.append(f'Disk {disk.index}: missing/duplicate serial; skipped')
            else:
                self._disks.append((disk, handle))
        self._epoch += 1
        self._failed.clear()
        self._discovery_errors = errors
        self.errors = list(errors)

    def sample(self):
        """Hot path: cached handles + one performance IOCTL per healthy disk."""
        self.errors = list(self._discovery_errors)
        result = []
        for disk, handle in self._disks:
            if handle in self._failed:
                self.errors.append(f'Disk {disk.index}: unavailable; click Làm mới')
                continue
            try:
                perf, count = Performance(), DWORD()
                if not self.api.DeviceIoControl(handle, IOCTL_DISK_PERFORMANCE, None, 0, c.byref(perf), c.sizeof(perf), c.byref(count), None):
                    raise self.api_error()
                if count.value < c.sizeof(perf) or perf.read < 0 or perf.write < 0:
                    raise ValueError('Invalid performance counter response')
                result.append(Sample(disk, perf.read, perf.write, self._epoch))
            except Exception as exc:
                # Do not hammer a removed/inaccessible disk; explicit refresh recovers it.
                self._failed.add(handle)
                self.errors.append(f'Disk {disk.index}: {exc}; click Làm mới')
        return result

    def refresh_health_if_due(self):
        """Separate 15-minute NVMe health task; never WMI/PowerShell or sample()."""
        now = self._clock()
        if self._last_health is not None and now - self._last_health < 900:
            return
        self._last_health = now
        self.health = {}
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

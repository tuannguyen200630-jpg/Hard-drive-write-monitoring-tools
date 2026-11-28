"""Windows physical-device counters. No logical-volume or simulated fallback."""
import ctypes as c
from ctypes import wintypes as w
import json
import subprocess
from .interfaces import Disk, Sample, DiskProvider

IOCTL_DISK_PERFORMANCE = 0x00070020
IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400

class Performance(c.Structure):
    _fields_ = [(n, c.c_int64) for n in ('read', 'write', 'read_time', 'write_time', 'idle_time')] + [(n, w.DWORD) for n in ('reads', 'writes', 'queue', 'splits')] + [('query_time', c.c_int64), ('number', w.DWORD), ('manager', w.WCHAR * 8)]

class WindowsDiskProvider(DiskProvider):
    def __init__(self):
        self.api = c.WinDLL('kernel32', use_last_error=True)
        self.api.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
        self.api.CreateFileW.restype = w.HANDLE
        self.api.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, c.c_void_p, w.DWORD, c.c_void_p, w.DWORD, c.POINTER(w.DWORD), c.c_void_p]
        self.api.DeviceIoControl.restype = w.BOOL
        self.api.CloseHandle.argtypes = [w.HANDLE]
        self.errors = []

    def inventory(self):
        script = '''$ErrorActionPreference='Stop'; @(Get-Disk | ForEach-Object { $d=$_; $p=Get-PhysicalDisk | Where-Object { $_.DeviceId -eq [string]$d.Number }; [pscustomobject]@{index=$d.Number;serial=$d.SerialNumber;model=$d.FriendlyName;kind=if($d.BusType -eq 'NVMe'){'NVMe'}elseif($p.MediaType){[string]$p.MediaType}else{'Unknown'};volumes=((Get-Partition -DiskNumber $d.Number | Where-Object DriveLetter | ForEach-Object { "$($_.DriveLetter):" }) -join ', ')} }) | ConvertTo-Json -Compress'''
        output = subprocess.check_output(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script], creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
        data = json.loads(output.decode('utf-8-sig'))
        return data if isinstance(data, list) else [data]

    def sample(self):
        self.errors = []
        try:
            rows = self.inventory()
        except Exception:
            import wmi
            rows = []
            for disk in wmi.WMI().Win32_DiskDrive():
                volumes = [v.DeviceID for p in disk.associators('Win32_DiskDriveToDiskPartition') for v in p.associators('Win32_LogicalDiskToPartition')]
                rows.append(dict(index=disk.Index, serial=disk.SerialNumber, model=disk.Model, kind='Unknown', volumes=', '.join(volumes)))
        result = []
        seen = set()
        duplicates = {str(x.get('serial') or '').strip() for x in rows if sum(str(y.get('serial') or '').strip() == str(x.get('serial') or '').strip() for y in rows) > 1}
        for row in rows:
            handle = self.api.CreateFileW(r'\\.\PhysicalDrive' + str(row['index']), 0, 3, None, 3, 0, None)
            if handle == c.c_void_p(-1).value:
                self.errors.append(f"Disk {row['index']}: {c.WinError(c.get_last_error())}")
                continue
            try:
                query = c.create_string_buffer(12)
                descriptor = c.create_string_buffer(4096)
                count = w.DWORD()
                serial = str(row.get('serial') or '').strip()
                if self.api.DeviceIoControl(handle, IOCTL_STORAGE_QUERY_PROPERTY, query, 12, descriptor, 4096, c.byref(count), None) and count.value >= 36:
                    offset = int.from_bytes(descriptor.raw[24:28], 'little')
                    if not serial and 0 < offset < count.value:
                        serial = descriptor.raw[offset:count.value].split(b'\0')[0].decode('ascii', 'replace').strip()
                if not serial or serial in seen or serial in duplicates:
                    raise ValueError('Missing/duplicate serial: cannot persist safely')
                seen.add(serial)
                perf = Performance()
                if not self.api.DeviceIoControl(handle, IOCTL_DISK_PERFORMANCE, None, 0, c.byref(perf), c.sizeof(perf), c.byref(count), None):
                    raise c.WinError(c.get_last_error())
                if count.value < c.sizeof(perf) or perf.read < 0 or perf.write < 0:
                    raise ValueError('Invalid performance counter response')
                result.append(Sample(Disk(row['index'], serial, row['model'], row['kind'], row['volumes']), perf.read, perf.write))
            except Exception as exc:
                self.errors.append(f"Disk {row['index']}: {exc}")
            finally:
                self.api.CloseHandle(handle)
        return result

"""Session-local Windows process counters and real-time kernel DiskIo completions."""
import atexit
import ctypes as c
from collections import defaultdict
import threading
import time

U32, U64 = c.c_uint32, c.c_uint64
INVALID = c.c_void_p(-1).value
CACHED, PHYSICAL, BOTH = 'I/O Hệ thống (File System / Cached)', 'Ổ đĩa thật (Physical - ETW)', 'Hiển thị song song cả 2'
ALL = 'Tất cả ổ'
ACTIVITY = ('Có phát sinh Đọc/Ghi (> 0 B)', 'Đang hoạt động tức thời (> 0 B/s)', 'Chỉ tiến trình có Ghi (> 0 B)', 'Tất cả tiến trình')


class ProcessEntry(c.Structure):
    _fields_ = [('size', U32), ('usage', U32), ('pid', U32), ('heap', c.c_size_t),
                ('module', U32), ('threads', U32), ('parent', U32), ('priority', c.c_int32),
                ('flags', U32), ('name', c.c_wchar * 260)]


class ThreadEntry(c.Structure):
    _fields_ = [(k, U32) for k in ('size', 'usage', 'tid', 'pid', 'priority', 'delta', 'flags')]


class WindowsProcesses:
    def __init__(self):
        api = self.api = c.WinDLL('kernel32', use_last_error=True)
        handle = c.c_void_p
        def bind(name, result, *args):
            fn = getattr(api, name)
            fn.restype, fn.argtypes = result, args
        bind('CreateToolhelp32Snapshot', handle, U32, U32)
        bind('OpenProcess', handle, U32, U32, U32)
        bind('CloseHandle', U32, handle)
        for name in ('Process32FirstW', 'Process32NextW', 'Thread32First', 'Thread32Next'):
            bind(name, U32, handle, handle)
        bind('GetProcessTimes', U32, handle, handle, handle, handle, handle)
        bind('GetProcessIoCounters', U32, handle, handle)
        bind('QueryFullProcessImageNameW', U32, handle, U32, handle, handle)

    def snapshot(self, threads):
        api = self.api
        snap = api.CreateToolhelp32Snapshot(2 | (4 if threads else 0), 0)
        if snap == INVALID:
            raise c.WinError(c.get_last_error())
        records, owners = {}, {}
        try:
            entry = ProcessEntry(size=c.sizeof(ProcessEntry))
            ok = api.Process32FirstW(snap, c.byref(entry))
            while ok:
                h = api.OpenProcess(0x1000, 0, entry.pid)
                if h:
                    try:
                        dates = [U64() for _ in range(4)]
                        counters = (U64 * 6)()
                        if api.GetProcessTimes(h, *(c.byref(x) for x in dates)) and api.GetProcessIoCounters(h, counters):
                            path, length = c.create_unicode_buffer(32768), U32(32768)
                            api.QueryFullProcessImageNameW(h, 0, path, c.byref(length))
                            records[entry.pid, dates[0].value] = (entry.name, path.value, counters[3], counters[4])
                    finally:
                        api.CloseHandle(h)
                ok = api.Process32NextW(snap, c.byref(entry))
            if threads:
                t = ThreadEntry(size=c.sizeof(ThreadEntry))
                ok = api.Thread32First(snap, c.byref(t))
                while ok:
                    owners[t.tid] = t.pid
                    ok = api.Thread32Next(snap, c.byref(t))
        finally:
            api.CloseHandle(snap)
        return records, owners


def volume_extents():
    """Read the physical byte ranges behind mounted drive letters at discovery time."""
    api = c.WinDLL('kernel32', use_last_error=True)
    api.GetLogicalDrives.restype = U32
    api.CreateFileW.argtypes = [c.c_wchar_p,U32,U32,c.c_void_p,U32,U32,c.c_void_p]
    api.CreateFileW.restype = c.c_void_p
    api.DeviceIoControl.argtypes = [c.c_void_p,U32,c.c_void_p,U32,c.c_void_p,U32,c.POINTER(U32),c.c_void_p]
    api.CloseHandle.argtypes = [c.c_void_p]
    class Extent(c.Structure):
        _fields_ = [('disk', U32), ('start', c.c_int64), ('size', c.c_int64)]
    class Extents(c.Structure):
        _fields_ = [('count', U32), ('data', Extent * 128)]
    result = defaultdict(list)
    mask = api.GetLogicalDrives()
    for i in range(26):
        if not mask & (1 << i):
            continue
        drive = chr(65+i) + ':'
        handle = api.CreateFileW('\\\\.\\' + drive, 0, 3, None, 3, 0, None)
        if handle == INVALID:
            continue
        try:
            out, used = Extents(), U32()
            if api.DeviceIoControl(handle,0x00560000,None,0,c.byref(out),c.sizeof(out),c.byref(used),None):
                if out.count <= 128 and Extents.data.offset + out.count*c.sizeof(Extent) <= used.value:
                    for extent in out.data[:out.count]:
                        result[extent.disk].append((extent.start,extent.start+extent.size,drive))
        finally:
            api.CloseHandle(handle)
    return result


def physical_location(extents, disk, offset, size):
    matches = {letter for start,end,letter in extents.get(disk, ())
               if start <= offset and offset+size <= end}
    return next(iter(matches)) if len(matches)==1 else f'Disk {disk}'


class Ledger:
    def __init__(self):
        self.prev = {}
        self.names = {}
        self.total = defaultdict(lambda: [0, 0])
        self.pending = defaultdict(lambda: [0, 0])
        self.rates = {}

    def record(self, key, disk, direction, count):
        self.pending[key, disk][direction] += count

    def tick(self, records, seconds):
        for key, (name, path, read, write) in records.items():
            self.names[key] = name, path
            before = self.prev.get(key)
            delta = self.pending[key, None]
            if before and read >= before[2] and write >= before[3]:
                delta[0] += read - before[2]
                delta[1] += write - before[3]
        self.rates = {}
        for key, delta in self.pending.items():
            for i in (0, 1):
                self.total[key][i] += delta[i]
            self.rates[key] = tuple(n / max(seconds, .001) for n in delta)
        self.prev = records
        self.pending.clear()

    def rows(self, source, drive, activity, search, volumes):
        grouped = {}
        for (key, number), totals in self.total.items():
            cached = number is None
            if cached and (drive != ALL or source == PHYSICAL) or not cached and source == CACHED:
                continue
            location = number if isinstance(number,str) else volumes.get(number, f'Disk {number}')
            if drive != ALL and drive != location:
                continue
            name, path = self.names.get(key, ('Chưa xác định', ''))
            if search.casefold() not in name.casefold() and search not in str(key[0]):
                continue
            name, path, disks, values = grouped.setdefault(key, (name, path, set(), [0]*8))
            if not cached:
                disks.add(location)
            offset = 4 if cached else 0
            for i,n in enumerate((*self.rates.get((key,number),(0,0)), *totals)):
                values[offset+i] += n
        for key,(name,path,disks,v) in grouped.items():
            thresholds = (v[2]+v[3]+v[6]+v[7], v[0]+v[1]+v[4]+v[5], v[3]+v[7], 1)
            if thresholds[ACTIVITY.index(activity)]:
                yield key,name,path,', '.join(sorted(disks)) or '—',v


class KernelDiskTrace:
    SESSION_NAME = 'PhysicalDiskMonitor_KernelIO'
    SESSION_NOT_RUNNING = 4201
    MORE_DATA = 234
    LEGACY_FALLBACK_ERRORS = (50, 87, 183, 1450)

    def __init__(self, callback):
        from etw import GUID, evntrace
        from etw.etw import EventConsumer, TraceProperties

        self.api = evntrace
        self.properties = TraceProperties
        self.handle = evntrace.TRACEHANDLE()
        for self.name in (self.SESSION_NAME, evntrace.KERNEL_LOGGER_NAME):
            self.stop_session(evntrace.TRACEHANDLE(0))
            properties = TraceProperties()
            config = properties.get().contents
            config.EnableFlags = evntrace.EVENT_TRACE_FLAG_DISK_IO
            if self.name == self.SESSION_NAME:
                config.LogFileMode |= evntrace.EVENT_TRACE_SYSTEM_LOGGER_MODE
            else:
                config.Wnode.Guid = GUID('{9E814AAD-3204-11D2-9A82-006008A86939}')
            status = evntrace.StartTraceW(c.byref(self.handle), self.name, properties.get())
            if status == 0:
                break
            if self.name != self.SESSION_NAME or status not in self.LEGACY_FALLBACK_ERRORS:
                raise c.WinError(status)

        try:
            self.consumer = EventConsumer(self.name, event_callback=callback)
            self.consumer.start()
        except Exception:
            self.stop_session(self.handle)
            raise

    def stop_session(self, handle):
        properties = self.properties()
        status = self.api.ControlTraceW(handle, self.name, properties.get(),
                                       self.api.EVENT_TRACE_CONTROL_STOP)
        if status not in (0, self.SESSION_NOT_RUNNING, self.MORE_DATA):
            raise c.WinError(status)

    def stop(self):
        try:
            self.stop_session(self.handle)
        finally:
            self.consumer.stop()


class ProcessMonitor:
    def __init__(self, admin):
        self.admin = admin
        self.status = 'Đang mở ETW…' if admin else 'Cần quyền Admin để tách riêng Đọc/Ghi Ổ thật (ETW); hiện đang hiển thị I/O Hệ thống (Cached)'
        self.lock = threading.Lock()
        self.ledger = Ledger()
        self.pids, self.threads = {}, {}
        self.trace = None
        self.extents = {}
        self.refresh_requested = threading.Event()
        self.revision = 0
        self.stop_event = threading.Event()
        self.worker = threading.Thread(target=self.run, daemon=True)
        self.worker.start()
        atexit.register(self.close)

    def event(self, item):
        _, data = item
        header = data['EventHeader']
        if str(header['ProviderId']).strip('{}').lower() != '3d6fa8d4-fe05-11d0-9dda-00c04fd7ba7c':
            return
        op = header['EventDescriptor']['Opcode']
        if op not in (10,11):
            return
        try:
            def numeric(value):
                return int(value, 0) if isinstance(value, str) else int(value)
            disk, count = numeric(data['DiskNumber']), numeric(data['TransferSize'])
            offset = numeric(data.get('ByteOffset', -1))
            tid = numeric(data.get('IssuingThreadId', 0))
            location = physical_location(self.extents, disk, offset, count)
        except (ValueError, KeyError, TypeError):
            return
        with self.lock:
            pid = self.threads.get(tid) if tid else header['ProcessId']
            key = self.pids.get(pid, (-1,0))
            self.ledger.record(key,location,op-10,count)

    def run(self):
        try:
            api = WindowsProcesses()
            if self.admin:
                try:
                    self.extents = volume_extents()
                    self.trace = KernelDiskTrace(self.event)
                    self.status = 'ETW trực tiếp • DiskIo'
                except Exception as exc:
                    self.status = f'ETW không khả dụng: {exc}. Đang dùng Cached.'
            last = time.monotonic()
            while not self.stop_event.is_set():
                if self.refresh_requested.is_set():
                    self.refresh_requested.clear()
                    if self.trace:
                        self.extents = volume_extents()
                records, threads = api.snapshot(self.trace is not None)
                now = time.monotonic()
                with self.lock:
                    self.ledger.tick(records, now-last)
                    self.pids = {key[0]:key for key in records}
                    self.threads = threads
                    self.revision += 1
                last = now
                self.stop_event.wait(1)
        except Exception as exc:
            self.status = str(exc)
        finally:
            if self.trace:
                self.trace.stop()

    def close(self):
        self.stop_event.set()
        self.worker.join()
        atexit.unregister(self.close)

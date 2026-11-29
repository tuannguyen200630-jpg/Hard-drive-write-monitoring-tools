import ctypes
import sys
from types import ModuleType, SimpleNamespace

import pytest

from src.core.process_io import KernelDiskTrace, Ledger, ACTIVITY, ALL, PHYSICAL, CACHED, BOTH


def test_reuse_exit_and_rates():
    l = Ledger()
    l.tick({(9,1):('a','',100,200)},1)
    l.tick({(9,1):('a','',110,240)},2)
    assert l.rates[(9,1),None] == (5,20)
    l.tick({},1)
    l.tick({(9,2):('b','',1,2)},1)
    assert l.total[(9,1),None] == [10,40]
    assert l.total[(9,2),None] == [0,0]
    assert not list(l.rows(CACHED,ALL,ACTIVITY[1],'',{}))


def test_sources_disk_search_and_write_threshold():
    l = Ledger()
    key = 9,1
    l.record(key,0,1,400)
    l.tick({key:('brave.exe','',5,5)},1)
    l.tick({key:('brave.exe','',15,25)},2)
    volumes = {0:'C:'}
    def rows(source,drive,query):
        return list(l.rows(source,drive,ACTIVITY[2],query,volumes))
    assert rows(BOTH,ALL,'BRAVE')[0][-1][3::4] == [400,20]
    assert rows(PHYSICAL,'C:','9')
    assert not rows(CACHED,'C:','')
    assert not rows(PHYSICAL,'F:','')
    assert not rows(BOTH,ALL,'other')


def test_extent_filter_distinguishes_partitions_and_unmapped_io():
    from src.core.process_io import physical_location
    ranges = {0:[(0,100,'C:'),(100,200,'F:')]}
    assert physical_location(ranges,0,110,10)=='F:'
    assert physical_location(ranges,0,95,10)=='Disk 0'


@pytest.mark.parametrize('legacy', [False, True])
def test_kernel_trace_stops_stale_session_before_each_start(monkeypatch, legacy):
    calls = []
    name = 'PhysicalDiskMonitor_KernelIO'
    fallback = 'NT Kernel Logger'
    realtime, system_logger = 0x100, 0x02000000

    class TraceProperties:
        def __init__(self):
            self.config = SimpleNamespace(LogFileMode=realtime, Wnode=SimpleNamespace(Guid=None))

        def get(self):
            return SimpleNamespace(contents=self.config)

    def control(handle, session, props, code):
        assert code == 1
        calls.append(('stop', session, handle.value))
        return 4201 if session == name and not handle.value else 0

    def start(handle, session, props):
        config = props.contents
        calls.append(('start', session, config.LogFileMode))
        assert config.EnableFlags == 0x100
        assert (config.Wnode.Guid is None) == (session == name)
        assert calls[-2] == ('stop', session, 0)
        if legacy and session == name:
            return 183
        handle._obj.value = 42
        return 0

    class EventConsumer:
        def __init__(self, session, event_callback):
            self.session = session
            assert event_callback is callback

        def start(self):
            calls.append(('consume', self.session))

        def stop(self):
            calls.append(('close', self.session))

    callback = object()
    package = ModuleType('etw')
    package.GUID = str
    package.evntrace = SimpleNamespace(
        TRACEHANDLE=ctypes.c_uint64, KERNEL_LOGGER_NAME=fallback, EVENT_TRACE_CONTROL_STOP=1,
        EVENT_TRACE_FLAG_DISK_IO=0x100, EVENT_TRACE_SYSTEM_LOGGER_MODE=system_logger,
        ControlTraceW=control, StartTraceW=start,
    )
    module = ModuleType('etw.etw')
    module.EventConsumer = EventConsumer
    module.TraceProperties = TraceProperties
    monkeypatch.setitem(sys.modules, 'etw', package)
    monkeypatch.setitem(sys.modules, 'etw.etw', module)

    trace = KernelDiskTrace(callback)
    trace.stop()

    expected = [('stop', name, 0), ('start', name, realtime | system_logger)]
    if legacy:
        expected += [('stop', fallback, 0), ('start', fallback, realtime)]
    active = fallback if legacy else name
    assert calls == expected + [('consume', active), ('stop', active, 42), ('close', active)]

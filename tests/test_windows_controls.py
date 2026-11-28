from contextlib import nullcontext
from types import SimpleNamespace
import sys
import pytest
from src.ui import startup
from src.ui.windows_session import SessionHook, WM_QUERYENDSESSION, WM_ENDSESSION


def test_registry_only_own_hkcu_entry_and_minimized(monkeypatch):
    values = {}
    def query(key, name):
        if name not in values:
            raise FileNotFoundError
        return values[name], 1
    calls = []
    def open_key(root, path, *args):
        calls.append((root, path))
        return nullcontext('key')
    registry = SimpleNamespace(HKEY_CURRENT_USER='HKCU', KEY_SET_VALUE=2, REG_SZ=1,
                               OpenKey=open_key, CreateKeyEx=open_key, QueryValueEx=query,
                               SetValueEx=lambda key, name, _, kind, value: values.__setitem__(name, value),
                               DeleteValue=lambda key, name: values.pop(name))
    monkeypatch.setitem(sys.modules, 'winreg', registry)
    monkeypatch.setattr(startup, 'startup_command', lambda: '"C:\\Program Files\\DiskMonitor.exe" --minimized')
    values['OtherApplication'] = 'preserve'
    assert not startup.enabled()
    startup.set_enabled(True)
    assert startup.enabled()
    assert values[startup.VALUE_NAME].endswith(' --minimized')
    startup.set_enabled(False)
    assert values == {'OtherApplication': 'preserve'}
    assert all(c == ('HKCU', startup.RUN_KEY) for c in calls)


def test_startup_command_frozen_and_source(monkeypatch, tmp_path):
    executable = tmp_path / 'has spaces' / 'monitor.exe'
    monkeypatch.setattr(sys, 'executable', str(executable))
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    assert startup.startup_command() == f'"{executable}" --minimized'
    monkeypatch.setattr(sys, 'frozen', False)
    command = startup.startup_command()
    assert 'main.py' in command and command.endswith(' --minimized')


def test_session_query_flush_before_ack_and_cancel_does_not_stop():
    events = []
    hook = SessionHook.__new__(SessionHook)
    hook.flush = lambda: events.append('flush')
    hook.stop = lambda: events.append('stop')
    hook.original = 1
    hook.api = SimpleNamespace(CallWindowProcW=lambda *args: 99)
    assert hook.dispatch(1, WM_QUERYENDSESSION, 0, 0) == 1
    assert events == ['flush']
    assert hook.dispatch(1, WM_ENDSESSION, 0, 0) == 99
    assert events == ['flush']
    hook.dispatch(1, WM_ENDSESSION, 1, 0)
    assert events == ['flush', 'stop']
    def fail():
        raise OSError('disk full')
    hook.flush = fail
    assert hook.dispatch(1, WM_QUERYENDSESSION, 0, 0) == 0

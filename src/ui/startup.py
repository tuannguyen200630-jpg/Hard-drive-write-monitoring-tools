"""Per-user Windows startup entry; never elevates or changes other entries."""
import subprocess
import sys
from pathlib import Path

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
VALUE_NAME = 'PhysicalDiskIOMonitor'


def startup_command():
    executable = Path(sys.executable).resolve()
    if getattr(sys, 'frozen', False):
        args = [str(executable), '--minimized']
    else:
        pythonw = executable.with_name('pythonw.exe')
        args = [str(pythonw if pythonw.exists() else executable), '-B',
                str(Path(__file__).resolve().parents[1] / 'main.py'), '--minimized']
    return subprocess.list2cmdline(args)


def enabled():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, VALUE_NAME)
            return value == startup_command()
    except FileNotFoundError:
        return False


def set_enabled(value):
    import winreg
    if value:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, startup_command())
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, VALUE_NAME)
        except FileNotFoundError:
            pass

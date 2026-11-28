import sys
sys.dont_write_bytecode = True  # Source launches must not emit project .pyc files.
import argparse
import os
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description='Physical Disk I/O Monitor')
    parser.add_argument('--minimized', action='store_true', help='Start hidden in the system tray')
    args = parser.parse_args()
    if sys.platform != 'win32': raise SystemExit('Windows 10/11 64-bit required; Linux supports tests only.')
    import ctypes
    from ctypes import wintypes
    if ctypes.sizeof(ctypes.c_void_p)!=8: raise SystemExit('64-bit Python required')
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    api.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
    api.CreateMutexW.restype=wintypes.HANDLE
    api.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=api.CreateMutexW(None,False,'Local\\PhysicalDiskMonitor')
    if not handle: raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error()==183:
        api.CloseHandle(handle)
        raise SystemExit('Already running in system tray')
    from src.core.win32_disk import WindowsDiskProvider
    from src.ui.app_window import App
    directory=Path(os.environ['LOCALAPPDATA'])/'PhysicalDiskMonitor'
    shell = ctypes.WinDLL('shell32', use_last_error=True)
    shell.IsUserAnAdmin.argtypes = []
    shell.IsUserAnAdmin.restype = wintypes.BOOL
    is_admin = bool(shell.IsUserAnAdmin())
    try: App(WindowsDiskProvider(is_admin=is_admin), directory/'history.sqlite3', is_admin=is_admin, minimized=args.minimized).mainloop()
    finally: api.CloseHandle(handle)
if __name__=='__main__':
    if not __package__: sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
    main()

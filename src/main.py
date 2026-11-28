import sys
import os
from pathlib import Path

def main():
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
    directory.mkdir(parents=True,exist_ok=True)
    try: App(WindowsDiskProvider(),directory/'history.sqlite3').mainloop()
    finally: api.CloseHandle(handle)
if __name__=='__main__':
    if not __package__: sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
    main()

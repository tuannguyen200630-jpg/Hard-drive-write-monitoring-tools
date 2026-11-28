"""Subclass the real top-level HWND; flush synchronously before acknowledging logoff."""
import ctypes as c
from ctypes import wintypes as w

WM_QUERYENDSESSION = 0x0011
WM_ENDSESSION = 0x0016
WM_POWERBROADCAST = 0x0218
PBT_APMSUSPEND = 0x0004
PBT_APMRESUMEAUTOMATIC = 0x0012
PBT_APMRESUMESUSPEND = 0x0007


class SessionHook:
    def __init__(self, window, flush, stop, suspend, resume):
        self.flush = flush
        self.stop = stop
        self.suspend = suspend
        self.resume = resume
        self.api = c.WinDLL('user32', use_last_error=True)
        self.api.GetAncestor.argtypes = [w.HWND, w.UINT]
        self.api.GetAncestor.restype = w.HWND
        self.api.SetWindowLongPtrW.argtypes = [w.HWND, c.c_int, c.c_void_p]
        self.api.SetWindowLongPtrW.restype = c.c_void_p
        self.api.CallWindowProcW.argtypes = [c.c_void_p, w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        self.api.CallWindowProcW.restype = c.c_ssize_t
        self.hwnd = self.api.GetAncestor(window.winfo_id(), 2)
        self.callback = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)(self.dispatch)
        c.set_last_error(0)
        self.original = self.api.SetWindowLongPtrW(self.hwnd, -4, c.cast(self.callback, c.c_void_p))
        if not self.original:
            raise c.WinError(c.get_last_error())

    def dispatch(self, hwnd, message, wparam, lparam):
        if message == WM_POWERBROADCAST:
            if wparam == PBT_APMSUSPEND:
                try:
                    self.suspend()
                except Exception:
                    pass  # Runtime retains RAM and reports failure; sleep cannot be vetoed.
                return 1
            if wparam in (PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND):
                self.resume()
                return 1
        if message == WM_QUERYENDSESSION:
            try:
                self.flush()
                return 1
            except Exception:
                # Do not acknowledge successful saving when persistence failed.
                return 0
        if message == WM_ENDSESSION and wparam:
            try:
                self.stop()
            except Exception:
                pass  # OS may already be terminating; atexit is a second best effort.
        return self.api.CallWindowProcW(self.original, hwnd, message, wparam, lparam)

    def close(self):
        if self.original:
            self.api.SetWindowLongPtrW(self.hwnd, -4, self.original)
            self.original = None

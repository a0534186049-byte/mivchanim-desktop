"""Local Windows UI hang diagnostics; no document data or network traffic."""
from __future__ import annotations

import faulthandler
import logging
import os
from pathlib import Path
import sys
import threading
from logging.handlers import RotatingFileHandler

logger = logging.getLogger("mivchanim")
_fault_log = None
_STOP = threading.Event()


def configure_diagnostics(directory: Path) -> None:
    global _fault_log
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(directory / "מבחנון-errors.log", maxBytes=512000, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.setLevel(logging.INFO)
        logger.addHandler(handler)
        # Record only static messages from our bounded WebView bridge patch.
        bridge_logger = logging.getLogger("pywebview.mivchanim")
        bridge_logger.setLevel(logging.INFO)
        bridge_logger.addHandler(handler)
        bridge_logger.propagate = False
        fault_path = directory / "מבחנון-crash.log"
        if fault_path.exists() and fault_path.stat().st_size:
            fault_path.replace(directory / "מבחנון-crash-previous.log")
        _fault_log = fault_path.open("w", encoding="utf-8")
        faulthandler.enable(_fault_log, all_threads=True)
        sys.excepthook = lambda exc_type, exc, tb: logger.error("Unhandled exception: %s", exc_type.__name__)
        threading.excepthook = lambda args: logger.error("Unhandled thread exception: %s", args.exc_type.__name__)
        logger.info("Application started pid=%s", os.getpid())
    except Exception:
        # Logging is optional; never prevent the app from starting.
        pass


def start_window_watchdog() -> None:
    if sys.platform != "win32":
        return
    _STOP.clear()
    threading.Thread(target=_watch_windows, name="native-window-watchdog", daemon=True).start()


def stop_window_watchdog() -> None:
    _STOP.set()


def _watch_windows() -> None:
    """Check Win32's own hang detection without sending blocking window messages."""
    try:
        import ctypes
        from ctypes import wintypes
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        u32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
        u32.EnumWindows.restype = wintypes.BOOL
        u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u32.GetWindowThreadProcessId.restype = wintypes.DWORD
        u32.IsWindowVisible.argtypes = [wintypes.HWND]
        u32.IsWindowVisible.restype = wintypes.BOOL
        u32.IsHungAppWindow.argtypes = [wintypes.HWND]
        u32.IsHungAppWindow.restype = wintypes.BOOL
        reported = False
        consecutive = 0
        while not _STOP.wait(2.0):
            handles = []
            @callback_type
            def collect(hwnd, _):
                pid = wintypes.DWORD()
                u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value == os.getpid() and u32.IsWindowVisible(hwnd):
                    handles.append(hwnd)
                return True
            u32.EnumWindows(collect, 0)
            if any(u32.IsHungAppWindow(hwnd) for hwnd in handles):
                consecutive += 1
                if consecutive >= 3 and not reported:
                    logger.warning("Windows detected unresponsive UI; Python stacks follow in crash log")
                    if _fault_log is not None:
                        faulthandler.dump_traceback(file=_fault_log, all_threads=True)
                    reported = True
            else:
                if reported:
                    logger.info("Windows UI responded again")
                consecutive = 0
                reported = False
    except Exception as exc:
        logger.warning("Window watchdog unavailable: %s", type(exc).__name__)

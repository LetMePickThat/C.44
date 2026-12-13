#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
APP -- the start and the end of Radar Suite, its own (the suite never imports ui/gui/ nor the former tools' entry points,
user 10 December 2026: "la suite doit etre independante de l'existant"):
  install_error_dialog   an uncaught error shown in a dialog and appended to ERROR_LOG (started without a console)
  prefer_high_performance_gpu   the discrete GPU for the VTK views of a hybrid laptop (Windows)
  set_app_id             the suite's own taskbar entry
  WheelScrollsPage       the wheel never changes a value: it scrolls the page (user, 10 November 2026)
  exit_now               leave at once when the window is closed (no wait for running calculation workers)
"""
from __future__ import annotations

import datetime
import os
import sys
import tempfile
import traceback

from PyQt5.QtCore import QEvent, QObject
from PyQt5.QtWidgets import (QAbstractScrollArea, QAbstractSpinBox, QApplication, QComboBox, QMessageBox,
                             QSlider)

TITLE = "Radar Suite"
APP_ID = "TLW.RadarSuite"
APP_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ICON = os.path.join(APP_DIR, "assets", "icons", "radar_mission_preparation.ico")
ERROR_LOG = os.path.join(tempfile.gettempdir(), "radar_suite_error.log")


def prefer_high_performance_gpu() -> None:
    """Ask Windows to run this Python on the discrete GPU (Settings > Graphics > "High performance"), so the
    VTK OpenGL view does not land on the integrated GPU of a hybrid laptop. Must run before the first OpenGL
    context is created; takes effect for the current process. The preference is keyed by the application id
    for a Microsoft Store Python (the exe path is ignored for packaged apps) and by the exe path otherwise.
    An existing GpuPreference (user's explicit choice) is left alone. Best effort: never blocks the start."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        import winreg
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32")
        n = wintypes.UINT(1024)
        buf = ctypes.create_unicode_buffer(n.value)
        kernel32.GetCurrentApplicationUserModelId.argtypes = [ctypes.POINTER(wintypes.UINT), wintypes.LPWSTR]
        if kernel32.GetCurrentApplicationUserModelId(ctypes.byref(n), buf) == 0:
            app_key = buf.value                       # packaged (Store) Python
        else:
            n = wintypes.DWORD(32768)
            buf = ctypes.create_unicode_buffer(n.value)
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                            ctypes.POINTER(wintypes.DWORD)]
            if not kernel32.QueryFullProcessImageNameW(kernel32.GetCurrentProcess(), 0, buf, ctypes.byref(n)):
                return
            app_key = buf.value                       # real image (python3.x.exe), not a launcher alias
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\DirectX\UserGpuPreferences") as key:
            try:
                current = winreg.QueryValueEx(key, app_key)[0]
            except FileNotFoundError:
                current = ""
            if "GpuPreference=" not in current:
                winreg.SetValueEx(key, app_key, 0, winreg.REG_SZ, current + "GpuPreference=2;")
    except Exception:  # noqa: BLE001 -- a missing preference only costs speed
        pass


def install_error_dialog() -> None:
    """Started without a console (pythonw, double-click) an uncaught error would be silent: it is shown in a dialog
    and its traceback appended to ERROR_LOG; an error raised in a Qt slot fails that action, the window stays."""
    def hook(exc_type, exc, tb) -> None:
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            with open(ERROR_LOG, "a", encoding="utf-8") as fh:
                fh.write(f"--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n{text}\n")
        except OSError:
            pass
        if sys.stderr is not None:
            sys.__excepthook__(exc_type, exc, tb)
        if QApplication.instance() is not None:
            QMessageBox.critical(None, f"{TITLE} -- unexpected error",
                                 f"{exc_type.__name__}: {exc}\n\nThe details were written to:\n{ERROR_LOG}")
    sys.excepthook = hook


def set_app_id() -> None:
    """The suite's own entry in the taskbar (else Windows groups it under Python's). Best effort."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:  # noqa: BLE001 -- only the taskbar's icon is lost
        pass


class WheelScrollsPage(QObject):
    """The wheel never changes a value (user, 10 November 2026): over a spin box, a list or a slider it scrolls the
    page that holds it; the values change by the keyboard, the arrows or the mouse."""

    def eventFilter(self, obj, event) -> bool:
        if event.type() != QEvent.Wheel or not isinstance(obj, (QAbstractSpinBox, QComboBox, QSlider)):
            return False
        w = obj.parentWidget()
        while w is not None and not isinstance(w, QAbstractScrollArea):
            w = w.parentWidget()
        if w is not None:
            QApplication.sendEvent(w.viewport(), event)
        return True


def exit_now(rc: int) -> None:
    """Leave once the window is closed (user, 29 November 2026: a closed tool must not go on computing): the worker
    processes asked to stop, the streams flushed, the process ended without joining its threads."""
    import multiprocessing
    try:                                          # the calculation process and its workers (ui/suite/calc_process.py)
        from ui.suite import calc_process
        calc_process.shutdown()
    except Exception:  # noqa: BLE001 -- none running
        pass
    for child in multiprocessing.active_children():
        try:
            child.terminate()
        except Exception:  # noqa: BLE001 -- already gone
            pass
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None:
                stream.flush()
        except Exception:  # noqa: BLE001
            pass
    os._exit(rc)

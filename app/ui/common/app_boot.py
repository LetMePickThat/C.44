#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
APP_BOOT -- what the three tools' entry points do before their QApplication (main.py, scenario_tool.py,
radar_player.py): the uncaught errors shown in a dialog and logged, the discrete GPU asked for, the tool's own
taskbar entry. Moved out of main.py (17 December 2026) so the Player no longer imports the Mission Preparation's entry
point (and through it its whole window) for them.
"""
from __future__ import annotations

import datetime
import os
import sys
import tempfile
import traceback

from PyQt5.QtWidgets import QApplication, QMessageBox

ERROR_LOG = os.path.join(tempfile.gettempdir(), "radar_mission_prep_error.log")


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


def install_error_dialog(tool: str = "Radar Mission Preparation") -> None:
    """Started without a console (pythonw, double-click), an uncaught error would be silent: show it in a dialog
    and append the traceback to ERROR_LOG. With a hook installed, PyQt also no longer aborts the whole application
    on an error raised inside a Qt slot: the action fails, the window stays open."""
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
            QMessageBox.critical(None, f"{tool} -- unexpected error",
                                 f"{exc_type.__name__}: {exc}\n\nThe details were written to:\n{ERROR_LOG}")
    sys.excepthook = hook


def set_app_id(app_id: str) -> None:
    """The tool's own entry in the taskbar, with its icon (else Windows groups it under Python's). Best effort."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:  # noqa: BLE001 -- only the taskbar's icon is lost
        pass

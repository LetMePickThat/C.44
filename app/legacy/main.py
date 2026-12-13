#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MAIN -- entry point of the mission-preparation tool: opens the main window (ui/common/main_window.py) on an empty mission,
or on the mission file given on the command line; the window imports / exports missions itself; the results open
once a calculation finishes. The scenario is a separate tool: scenario_tool.py.
Usage: python main.py [mission.json | mission.csv]   (--new, kept for old shortcuts, is the same as no argument)
Without a terminal: double-click "Radar Mission Preparation.bat" (installs the packages on first start, then runs this file
with pythonw, i.e. without a console window).
"""
from __future__ import annotations

# LEGACY copy (user, 13 December 2026): the three tools' UI as it was before the mission-software look, kept as a
# backup; its own ui/ first, the app's segments (truth, radar, cms, sim, infra) from the folder above
import os as _os, sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_HERE, _os.path.dirname(_HERE)]

import datetime
import os
import sys
import tempfile
import traceback

from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication, QMessageBox

from infra import mission as md
from ui.common.main_window import MainWindow

ICON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "icons", "radar_mission_preparation.ico")
APP_ID = "TLW.RadarMissionPreparation"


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


ERROR_LOG = os.path.join(tempfile.gettempdir(), "radar_mission_prep_error.log")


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


def main() -> int:
    install_error_dialog()
    prefer_high_performance_gpu()
    if sys.platform == "win32":            # its own taskbar entry, with its icon (else grouped under Python's)
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:  # noqa: BLE001 -- only the taskbar's icon is lost
            pass
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(ICON))         # the window's title bar and the taskbar (user, 10 November 2026)
    from ui.common import controls as uc
    app._wheel = uc.wheel_scrolls_page(app)   # the wheel scrolls the page, never changes a value (user)
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    path = arg if arg and arg != "--new" else None     # a single mission file, or a former mission / scenario file
    win = MainWindow(md.empty_mission(), path)
    win.showMaximized()                    # maximised on its screen, as the Scenario Editor and the Player (user, 13 Dec 2026)
    rc = app.exec_()
    from ui.common import controls as _uc
    _uc.exit_now(rc)          # (no waiting for a calculation still running: user, 29 November 2026)
    return rc


if __name__ == "__main__":
    sys.exit(main())

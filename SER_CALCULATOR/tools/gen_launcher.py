#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEN_LAUNCHER -- builds "RCS Calculator.exe" at the root of the repository from tools/launcher.cs, with the C# compiler
that comes with Windows (.NET Framework 4), as app/tools/gen_launchers.py does for the Scenario Editor and the Radar
Mission Preparation. The icon (assets/icons/rcs_calculator.ico) is embedded in the .exe, so it needs no path. The .exe
starts SER_CALCULATOR/RCS Calculator.bat.
Run again whenever the icon or launcher.cs changes:
    python tools/gen_launcher.py
"""
from __future__ import annotations

import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)
ROOT = os.path.dirname(TOOL)
SOURCE = os.path.join(HERE, "launcher.cs")
ICON = os.path.join(TOOL, "assets", "icons", "rcs_calculator.ico")
CSC = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
NAME = "RCS Calculator"


def main() -> None:
    out = os.path.join(ROOT, NAME + ".exe")
    subprocess.run([CSC, "/nologo", "/target:winexe", "/optimize+", "/reference:System.Windows.Forms.dll",
                    "/reference:System.Core.dll", f"/out:{out}", f"/win32icon:{ICON}", SOURCE], check=True)
    print(out)


if __name__ == "__main__":
    main()

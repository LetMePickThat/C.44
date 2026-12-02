"""PARAMS -- loader of ser_params.toml, the single source of every value of the RCS tool, and of the radar bands
(read from the radar file named by radar.params_path, never copied).

  P = load()                  ser_params.toml next to this package, or the file named by SER_PARAMS
  P.get("mesh.weld_tol_m")    a value (KeyError naming the file if missing)
  P.meta("mesh.weld_tol_m")   the whole entry (value, unit, status, source, date)
  P.path_of("models.dir")     a path entry resolved against the folder of the parameter file
  P.bands()                   {"S": (lo_ghz, hi_ghz), "C": ..., "X": ..., "Ku": ...} = the computed bands
                              (frequencies.bands: 2-18 GHz in sub-bands, user 2 Dec 2026)
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from typing import Any, Dict, Tuple

PARAMS_ENV = "SER_PARAMS"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PATH = os.path.join(ROOT, "ser_params.toml")
_KEYS = ("value", "unit", "status", "source", "date")
STATUSES = ("V", "D", "?")


@dataclass(frozen=True)
class Param:
    value: Any
    unit: str
    status: str
    source: str
    date: str


def _flatten(d: Dict[str, Any], pre: str, out: Dict[str, Any]) -> None:
    for k, v in d.items():
        name = f"{pre}.{k}" if pre else k
        if isinstance(v, dict) and "value" in v:
            out[name] = v
        elif isinstance(v, dict):
            _flatten(v, name, out)
        else:
            out[name] = v


class Params:
    def __init__(self, path: str):
        self.path = os.path.abspath(path)
        self.dir = os.path.dirname(self.path)
        with open(self.path, "rb") as fh:
            raw = tomllib.load(fh)
        self._e: Dict[str, Any] = {}
        _flatten(raw, "", self._e)
        for name, e in self._e.items():
            if not isinstance(e, dict) or set(e) != set(_KEYS):
                raise ValueError(f"{self.path}: entry '{name}' must have exactly the keys {', '.join(_KEYS)}")
            if e["status"] not in STATUSES:
                raise ValueError(f"{self.path}: entry '{name}': status '{e['status']}' not in {STATUSES}")
        self._radar = None

    def meta(self, name: str) -> Param:
        if name not in self._e:
            raise KeyError(f"{self.path}: no entry '{name}'")
        return Param(**self._e[name])

    def get(self, name: str) -> Any:
        return self.meta(name).value

    def path_of(self, name: str) -> str:
        return os.path.normpath(os.path.join(self.dir, self.get(name)))

    def radar(self) -> Dict[str, Any]:
        if self._radar is None:
            with open(self.path_of("radar.params_path"), "rb") as fh:
                self._radar = tomllib.load(fh)
        return self._radar

    def bands(self) -> Dict[str, Tuple[float, float]]:
        """The computed bands, in order: frequencies.bands (user, 2 Dec 2026: the calculator covers 2-18 GHz on its
        own; formerly the usable bands of the radar file, which the radar keeps: radar_bands)."""
        out = {}
        for b, lh in self.get("frequencies.bands").items():
            lo, hi = float(lh[0]), float(lh[1])
            if not 0 < lo < hi:
                raise ValueError(f"{self.path}: frequencies.bands {b} = {lh}: need 0 < lo < hi (GHz)")
            out[b] = (lo, hi)
        return out

    def radar_bands(self) -> Dict[str, Tuple[float, float]]:
        """The usable bands of the radar (radar file): what the radar will read in the tables."""
        out = {}
        for b, sec in self.radar()["band"].items():
            out[b] = (float(sec["usable_lo_ghz"]["value"]), float(sec["usable_hi_ghz"]["value"]))
        return out


def load(path: str | None = None) -> Params:
    return Params(path or os.environ.get(PARAMS_ENV) or DEFAULT_PATH)

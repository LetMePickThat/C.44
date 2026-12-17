"""The Scenario Editor's background workers: the node-drag preview thread, the physical / renaming edit tests.

Part of the SimView split (ui/common/sim_view.py, fix B2 17 December 2026): moved as is."""
from __future__ import annotations

import atexit
import copy
import time
from typing import Dict, Optional
from PyQt5.QtCore import QThread, pyqtSignal
from truth import geometry as sgeo
from sim import preview


_WORKERS = set()                                  # the workers alive, whatever became of their views


@atexit.register
def _stop_workers() -> None:
    """A thread still running at the exit would abort the tool. The preview worker waits for its next job on a
    condition: its own stop() (10 November 2026: waiting for it without it kept the process alive after the tool's
    window was closed, and a sequential pytest session from ending)."""
    for w in list(_WORKERS):
        w.stop()


class _PreviewWorker(QThread):
    """The scenario editor's previews during a node drag (SimView._preview_async): one thread, the last scenario
    submitted computed next (the ones in between dropped), each result emitted with its request number. No parent (a
    view closed or deleted meanwhile must not destroy a running thread: it aborts the tool), kept in _WORKERS while it
    runs."""
    ready = pyqtSignal(int, object, object, object, float, int, str)

    def __init__(self):
        super().__init__()
        import threading
        self._cv = threading.Condition()
        self._job: Optional[tuple] = None
        self._stop = False
        _WORKERS.add(self)
        self.finished.connect(lambda: _WORKERS.discard(self))

    def submit(self, seq: int, sc: dict, edits: int) -> None:
        with self._cv:
            self._job = (seq, sc, edits)
            self._cv.notify()

    def stop(self) -> None:
        with self._cv:
            self._stop, self._job = True, None
            self._cv.notify()
        self.wait()

    def run(self) -> None:
        while True:
            with self._cv:
                while self._job is None and not self._stop:
                    self._cv.wait()
                if self._stop:
                    return
                (seq, sc, edits), self._job = self._job, None
            t0 = time.perf_counter()
            try:
                truth = preview.preview(sc)
                g = sgeo.lazy_geometry(sc, truth)
                self.ready.emit(seq, sc, truth, g, 1e3 * (time.perf_counter() - t0), edits, "")
            except Exception as exc:                  # (a scenario the model refuses: the former view kept)
                self.ready.emit(seq, sc, None, None, 0.0, edits, f"{type(exc).__name__}: {exc}")


# attributes with no effect on the scenario's physics (user, 29 October 2026): changing them shows the run again
# without propagating: an object's or a group's classification (its identity, "identity") and the scenario's name.
# (Its characterisation, the class, changes the RCS and the dynamics: it propagates.)
NON_PHYSICAL_ITEM_KEYS = ("identity",)
NON_PHYSICAL_META_KEYS = ("name",)
NON_PHYSICAL_SHIP_KEYS = ("name",)                # the ship's name (user, 29 October 2026)


def _physics(sc: dict) -> dict:
    """A copy without the attributes that do not change the propagation."""
    c = copy.deepcopy(sc)
    for k in NON_PHYSICAL_META_KEYS:
        c.get("meta", {}).pop(k, None)
    for k in NON_PHYSICAL_SHIP_KEYS:
        c.get("ship", {}).pop(k, None)
    for kind in ("objects", "groups"):
        for o in c.get(kind, []):
            for k in NON_PHYSICAL_ITEM_KEYS:
                o.pop(k, None)
    return c


def _renaming(old: Optional[dict], new: dict) -> Optional[Dict[str, str]]:
    """{old id: new id} ({} for no renaming) when the scenarios differ only by the names of objects and groups (and
    the references to them: a group's "around", an attitude's target) and by attributes with no effect on the
    physics (NON_PHYSICAL_*), else None: no propagation needed."""
    if old is None:
        return None
    kinds = ("objects", "groups")
    if any(len(old.get(k, [])) != len(new.get(k, [])) for k in kinds):
        return None
    names = {a["id"]: b["id"] for k in kinds for a, b in zip(old.get(k, []), new.get(k, [])) if a["id"] != b["id"]}
    if len(set(names.values())) != len(names):
        return None
    c = _physics(old)

    def retarget(wps):
        for w in wps or []:
            a = w.get("attitude", {})
            if a.get("type") == "target" and a.get("id") in names:
                a["id"] = names[a["id"]]

    retarget(c.get("ship", {}).get("attitude"))
    for k in kinds:
        for o in c.get(k, []):
            o["id"] = names.get(o["id"], o["id"])
            if k == "groups" and o.get("around") in names:
                o["around"] = names[o["around"]]
            retarget(o.get("attitude"))
    return names if c == _physics(new) else None

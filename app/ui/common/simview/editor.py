"""The Scenario Editor's side of the view: the scenario set, renamed and propagated, the node-drag previews, the real computation's journal run / opened, the manoeuvre edits.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
import os
import sys
import time
from typing import Callable, Dict, Optional
from PyQt5.QtCore import QProcess
from PyQt5.QtWidgets import QFileDialog, QMessageBox
from truth import engine, geometry as sgeo
from sim import preview
from ui.common.simview.constants import APP_DIR, BODY_NAMES, CENTRAL, DRAG_FLEET_HZ, OWNSHIP
from ui.common.simview.util import _span_text
from ui.common.simview.workers import _PreviewWorker, _renaming


class EditorMixin:
    """SimView's editor methods (see the module's docstring)."""

    # ------------------------------------------------------------------ V2 computations
    def set_scenario(self, sc: dict) -> None:
        """The editor's scenario after a valid change (normalised); a change of object or group names, or of
        attributes with no effect on the physics (classification, scenario name), only updates the run shown,
        without propagating again (user, 29 October 2026)."""
        self.pending = sc
        self._show_sky()                               # (the skybox once a scenario is there)
        if self.truth is not None and self.sc is not None:
            names = _renaming(self.sc, sc)             # no effect on the paths (classification, names): the view
            if names is not None:                      # at once (user, 29 October 2026), nothing computed again
                self._rename(sc, names)
                return
        self._stop_calc()                              # (a real computation of the former scenario: stale)
        if self._live:
            self._preview_soon(sc)

    def _rename(self, sc: dict, names: Dict[str, str]) -> None:
        """The run shown under the new names (rows, group members, attitudes, events), the scenario kept."""
        tr, g = self.truth, self.g
        group = [names.get(x, x) if x else x for x in tr.group_of]
        ids = []
        for i, oid in enumerate(tr.ids):
            if i and group[i] and "#" in oid:
                ids.append(f"{group[i]}#{oid.rsplit('#', 1)[1]}")
            else:
                ids.append(names.get(oid, oid))
        row = dict(zip(tr.ids, ids))
        tr.ids, tr.group_of = ids, group
        tr.att_ids = [row.get(x, x) for x in tr.att_ids]
        tr.att_events = [dict(e, id=row.get(e.get("id"), e.get("id"))) for e in tr.att_events]
        g.ids = [row.get(x, x) for x in g.ids]
        if self.selected:
            self.selected = row.get(self.selected, self.selected)
        self.sc = sc
        self._navigation = engine.Navigation(sc, tr)
        self._fill_lists(row)
        self._fill_events()
        self._colour_rows()
        self._draw_frame()

    def _fill_lists(self, row: Optional[Dict[str, str]] = None) -> None:
        """The body the view is centred on kept (renamed by row), the default centre if it is no longer in the run."""
        cur = (row or {}).get(self.centre, self.centre)
        self.centre = cur if cur in [OWNSHIP] + self.g.ids + list(BODY_NAMES) else CENTRAL

    def set_centre(self, name: str) -> None:
        """Centre the view on this body (CENTRAL: the default centre) and frame what is around it."""
        self.centre = name or CENTRAL
        self._apply_centre(reframe=True)

    def propagate(self) -> None:
        """The preview of the scenario now."""
        if self.pending is not None:
            self._live = True
            self._preview_soon(self.pending)

    def _preview_soon(self, sc: dict) -> None:
        """The preview of sc at the next turn of the event loop (several changes meanwhile: the last one)."""
        self._preview_sc = sc
        if not self.preview_timer.isActive():
            self.preview_timer.start()

    def _do_preview(self) -> None:
        """The scenario's preview computed and shown (sim/preview: approximate, user 8 November 2026)."""
        sc, self._preview_sc = self._preview_sc, None
        if sc is None or getattr(self.plotter, "_closed", False):
            return
        self._preview_seq += 1                         # (a node drag's preview still under way: stale)
        self._preview_shown = self._preview_seq
        t0 = time.perf_counter()
        try:
            truth = preview.preview(sc)
        except Exception as exc:                       # (a scenario the model refuses: the former view kept)
            self.status.setText(f"preview failed: {type(exc).__name__}: {exc}")
            return
        g = sgeo.lazy_geometry(sc, truth)
        self._show_preview(sc, truth, g, 1e3 * (time.perf_counter() - t0), self.node.edits)

    def _preview_async(self, sc: dict) -> None:
        """During a node drag (user, 8 November 2026: the node lagged behind the mouse, the whole preview computed
        and drawn at each mouse event, 0.4 s): the preview computed in a background thread, the last scenario sent
        winning, shown when ready; the node follows the mouse meanwhile."""
        self._preview_seq += 1
        if self._pworker is None:
            self._pworker = _PreviewWorker()
            self._pworker.ready.connect(self._preview_ready)
            self._pworker.start()
        self._pworker.submit(self._preview_seq, sc, self.node.edits)

    def _preview_ready(self, seq: int, sc: dict, truth, g, ms: float, edits: int, err: str) -> None:
        if seq <= self._preview_shown or getattr(self.plotter, "_closed", False):
            return                                     # (older than the one shown, or than the release's own preview)
        if err:
            self._preview_shown = seq
            self.status.setText(f"preview failed: {err}")
            return
        wait = 1.0 / DRAG_FLEET_HZ - (time.perf_counter() - self._fleet_wall)
        if self.node.dragging() and wait > 0.0:        # the fleet drawn DRAG_FLEET_HZ times a second at most: the
            self._fleet_held = (seq, sc, truth, g, ms, edits)   # mouse's other events move the node alone
            if not self.fleet_timer.isActive():
                self.fleet_timer.start(int(math.ceil(1e3 * wait)))
            return
        self._fleet_held = None
        self._preview_shown = seq                      # (newer edits may be under way: shown meanwhile, behind them)
        self._fleet_wall = time.perf_counter()
        self._show_preview(sc, truth, g, ms, edits)

    def _fleet_due(self) -> None:
        held, self._fleet_held = self._fleet_held, None
        if held is not None and held[0] > self._preview_shown and not getattr(self.plotter, "_closed", False):
            self._preview_shown = held[0]
            self._fleet_wall = time.perf_counter()
            self._show_preview(*held[1:])

    def _show_preview(self, sc: dict, truth, g, ms: float, edits: int) -> None:
        self._preview_ms = ms
        same = (self.truth is not None and list(self.truth.ids) == list(truth.ids)
                and self.truth.body.name == truth.body.name and self._mode == "preview")
        self._mode = "preview"
        self.show_run(sc, truth, g, "preview", edits=edits, rebuild=not same)
        self.status.setText(f"preview (approximate): {len(g.ids)} objects, {_span_text(sc, truth)}, "
                            f"{self._preview_ms:.0f} ms")

    def _run_complete(self) -> bool:
        """The run shown is whole (a preview is computed in one go, a journal read whole); RTT-4: the record of the
        truth propagated live is not, until its run is over (Truth.complete)."""
        return self.truth is None or bool(getattr(self.truth, "complete", True))

    def node_edited(self, final: bool) -> None:
        """The manoeuvre node changed a value (user, 8 November 2026): the whole preview follows during a drag, in the
        background (every body reading the edited one too: an RV's interception); at the release the editor's
        validation sends the scenario (set_scenario)."""
        if final or not self._live or self.scenario_source is None:
            return
        try:
            sc = self.scenario_source()
        except Exception:                              # (an editor state that does not normalise: wait)
            return
        self._preview_async(sc)

    def propagate_loaded(self) -> None:
        """A scenario just created or opened: its preview at once (user, 30 October 2026); not for a scenario with
        problems (pending would still be the former one)."""
        self._view_cams = {}                          # (another scenario: every view at its default place again,
        #                                               user 13 December 2026)
        self._reframe_next = True                     # (its run framed by the camera, the next edits keep it)
        self._stop_calc()
        if self._valid and self.pending is not None:
            self._live = True
            self._preview_soon(self.pending)

    # ------------------------------------------------------------------ the real computation (validated scenario)
    def run_journal(self) -> None:
        """The validated scenario's real computation (sim/run: the full model, its journal written next to the
        scenario, the radar's entry point), in a separate process (the view stays fluid), then its run shown."""
        path = self.get_path()
        if path is None:
            QMessageBox.information(self, "Simulator", "Save the scenario first: the journal is written next to it.")
            return
        if not self._valid:
            QMessageBox.information(self, "Simulator", "The scenario has problems: correct them before computing it.")
            return
        self._stop_calc()
        proc = QProcess(self)
        proc.setProgram(sys.executable)
        proc.setArguments(["-u", "-m", "sim.run", path])
        proc.setWorkingDirectory(APP_DIR)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.readyReadStandardOutput.connect(self._calc_output)
        proc.finished.connect(self._calc_finished)
        self.calc, self._calc_path = proc, path
        self.status.setText("real computation: starting...")
        self.progress.setValue(0)
        proc.start()

    def _calc_output(self) -> None:
        """The computation's progress (lines "<stage> <percent> %" ended by a carriage return, sim/run.main)."""
        if self.calc is None:
            return
        text = bytes(self.calc.readAllStandardOutput()).decode("utf-8", "replace")
        self._calc_log = (getattr(self, "_calc_log", "") + text)[-2000:]
        parts = [x.strip() for x in text.replace("\n", "\r").split("\r") if x.strip()]
        if not parts:
            return
        last = parts[-1].split()
        if len(last) >= 3 and last[-1] == "%":
            try:
                f = float(last[-2]) / 100.0
            except ValueError:
                return
            self.progress.setValue(int(round(1000 * f)))
            self.status.setText(f"real computation: {last[0]} {100 * f:.0f} %")

    def _calc_finished(self, code: int, _status=None) -> None:
        proc, path = self.calc, self._calc_path
        self.calc = None
        if proc is not None:
            proc.deleteLater()                        # (finished: let go at the next event-loop turn)
        if proc is None or path is None:
            return
        if code != 0:
            tail = getattr(self, "_calc_log", "").strip().splitlines()
            self.status.setText(f"real computation failed ({code}): {tail[-1] if tail else ''}")
            return
        try:
            sc, truth, g, _nav, _meta = engine.load_journal(engine.journal_paths(path)[0])
        except (OSError, ValueError, KeyError) as exc:
            self.status.setText(f"real computation: its journal could not be read: {exc}")
            return
        same = (self.truth is not None and list(self.truth.ids) == list(truth.ids)
                and self.truth.body.name == truth.body.name)
        self._mode = "run"
        self.show_run(sc, truth, g, "computed run", rebuild=not same)

    def _stop_calc(self) -> None:
        """The real computation under way stopped (the scenario changed, the window closes)."""
        proc, self.calc = self.calc, None
        self._calc_log = ""
        if proc is not None:
            try:
                proc.finished.disconnect()
                proc.readyReadStandardOutput.disconnect()
            except TypeError:
                pass
            proc.kill()
            proc.waitForFinished(2000)
            proc.deleteLater()                        # (one QProcess per real computation, parented to the view)

    def open_journal(self) -> None:
        from ui.common.scenario_tab import SCENARIO_DIR            # the journals are written next to their scenarios
        start = os.path.dirname(self.get_path()) if self.get_path() else SCENARIO_DIR
        path, _ = QFileDialog.getOpenFileName(self, "Open a run", start, "Simulator journal (*.npz)")
        if not path:
            return
        try:
            sc, truth, g, _nav, _meta = engine.load_journal(path)
        except (OSError, ValueError, KeyError) as exc:
            QMessageBox.critical(self, "Simulator", f"{path}: {exc}")
            return
        self._view_cams = {}                          # (another scenario: every view at its default place again,
        #                                               user 13 December 2026)
        self._reframe_next = True
        self._stop_calc()
        self._mode = "run"
        self.show_run(sc, truth, g, f"journal {path}")

    def edit_manoeuvre(self, row_id: Optional[str], owner: Optional[dict] = None, m: Optional[dict] = None,
                       on_edit: Optional[Callable[[bool], None]] = None,
                       on_release: Optional[Callable[[], None]] = None,
                       t_min: Optional[Callable[[], float]] = None) -> None:
        """The manoeuvre chosen in the editor (ui/common/maneuver_node.py): its node on the path of the body row_id;
        on_release() when a click in the view lets it go; None: no node. t_min: the live mode (the Player's draft,
        RTT-5a2), the earliest instant the node may take."""
        self.node.set_target(row_id, owner, m, on_edit, on_release, t_min)
        if self.truth is not None:
            self._draw_frame()

    def manoeuvre_values_changed(self) -> None:
        """The editor's box changed the manoeuvre's values: the node and the planned trajectory follow at once."""
        self.node.edits += 1
        self.node.invalidate()
        if self.truth is not None and self.node.row() is not None:
            self._draw_frame()

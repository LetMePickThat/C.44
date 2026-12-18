#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RESULTS_TAB -- optimisation result tab (closable). Same 3D view as the mission-preparation tab, but sectors are
coloured by result (achieved RR / target RR, or % energy), with WF / range / RR / energy / flag labels; per-sector
verdict (step 5.3: state, limiting resource, constraints in alert or failed), per-sector
summary table, waveforms by scan-angle bin, per-face totals, confirmation + active tracking (AT) budget (search +
confirmation + AT per face, confirmation mode per sector, AT cost per range bracket, what to relax); JSON/CSV export. It shows the frozen copy of the mission
that was optimised. Step 5.4 M4 (H3): a "Monte-Carlo" button runs radar.plan.montecarlo on demand in the background (the
plan is computed again with its plans kept), adds its rows to the verdict (source MC), shows its report and the load
ceiling it proposes (never applied).
"""
from __future__ import annotations

import csv
import json
import os
from typing import List, Optional, Tuple

from PyQt5.QtCore import QThread, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
    QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ui import theme
from radar.rf import frames
from radar.rf import geometry as geo
from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from radar.plan import validation
from ui.common import controls as uc
from ui.common.scene_view import SceneView, SectorDraw

VERDICT_COLS = ["constraint", "state", "source", "priority", "load %", "load % (reuse)", "value", "value (reuse)",
                "limit", "analytic", "MC interval", "note"]   # (reuse: the state played with the margin reuse)
ROLE_SECTOR, ROLE_ADVICE = Qt.UserRole, Qt.UserRole + 1


_KIND_NAMES = {"rules": "RULES STANDARD plan", "light": "RULES LIGHT plan", "exact": "REFERENCE plan"}

class MonteCarloWorker(QThread):
    """radar.plan.montecarlo.run() of the mission on a background thread (step 5.4 M4, H3); cancel() stops it at its next
    progress report."""
    progress = pyqtSignal(str)
    done = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, mission: dict, parent=None):
        super().__init__(parent)
        self.mission, self.cancelled = mission, False

    def cancel(self) -> None:
        self.cancelled = True

    def _cb(self, d, n, label) -> None:
        if self.cancelled:
            raise RuntimeError("Monte-Carlo cancelled")
        self.progress.emit(f"{label} ({d}/{n})")

    def run(self) -> None:
        from radar.plan import montecarlo
        try:
            mc = montecarlo.run(self.mission, progress_cb=self._cb)
        except Exception as exc:  # noqa: BLE001 -- surface any model error (or the cancellation) to the UI
            self.failed.emit(str(exc))
            return
        self.done.emit(mc)


class VerifyWorker(QThread):
    """radar.plan.validation.verify() of one advice on a background thread (step 5.3, P2): several whole recomputations."""
    progress = pyqtSignal(str)
    done = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, mission: dict, advice: dict, parent=None):
        super().__init__(parent)
        self.mission, self.advice = mission, advice

    def run(self) -> None:
        try:
            res = validation.verify(self.mission, self.advice, progress=self.progress.emit)
        except Exception as exc:  # noqa: BLE001 -- surface any model error to the UI instead of crashing
            self.failed.emit(f"verification failed: {exc}")
            return
        self.done.emit(res)


def _metric_color(ratio: float) -> str:
    """Green (<=1) -> amber (~1.5) -> red (>=2.5), for a 'how far over target' ratio."""
    ratio = max(0.0, min(ratio, 2.5))
    if ratio <= 1.0:
        return "#2fa35a"
    if ratio <= 1.5:
        t = (ratio - 1.0) / 0.5
        return _lerp_color("#2fa35a", "#e08a1e", t)
    t = (ratio - 1.5) / 1.0
    return _lerp_color("#e08a1e", "#d6453d", t)


def _energy_color(frac: float) -> str:
    """Energy fraction of a face's average power: green (<=70 %, i.e. >= 30 % left for tracking) -> amber (100 %)
    -> red (>=150 %). A fraction only exceeds 1 when the face is over-subscribed, so the RR scale above would stay
    green."""
    frac = max(0.0, min(frac, 1.5))
    if frac <= 0.7:
        return "#2fa35a"
    if frac <= 1.0:
        return _lerp_color("#2fa35a", "#e08a1e", (frac - 0.7) / 0.3)
    return _lerp_color("#e08a1e", "#d6453d", (frac - 1.0) / 0.5)


def _lerp_color(c0: str, c1: str, t: float) -> str:
    a = tuple(int(c0[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    m = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return f"#{m[0]:02x}{m[1]:02x}{m[2]:02x}"


def achieved_of(result: dict) -> dict:
    """Per volume, the worst range and the revisit the exact calculation achieves, and whether the volume holds
    (no row of it NOK or DEGRADED in the verdict); a plan's result (the Results tab's, the Player's current plan,
    user 12 December 2026)."""
    bad, no_conf = set(), set()
    for row in (result.get("verdict") or {}).get("constraints", []):
        if row.get("state") in ("NOK", "DEGRADED"):
            obj = str(row.get("object", ""))
            obj = obj.split(" ", 1)[1] if obj.startswith("search ") else obj
            (no_conf if "confirmation" in str(row.get("quantity", "")) else bad).add(obj)
    out = {}
    relief = result.get("relief") or {}
    for r in result.get("sectors", []):
        rl = relief.get(r.get("id"))
        if r.get("status") == "RELIEVED":           # (need met in full by other volumes: user, 12 Nov 2026)
            by = list(r.get("relieved_by") or (rl or {}).get("by") or [])
            out[r["id"]] = {"worst_km": None, "ground_km": None,
                            "rr_s": float(r.get("rr_target_s", 0) or 0), "ok": r["id"] not in bad,
                            "confirm": r["id"] not in no_conf, "relief": {"share": 1.0, "by": by}}
            continue
        if r.get("status") != "OK":
            continue
        rg = r.get("range_km") or {}
        worst = rg.get("at_worst_scan") if isinstance(rg, dict) else None
        if worst is None:
            continue
        rr_s = float(r.get("rr_est_mission_s", r.get("rr_target_s", 0)))
        mr = ((result.get("margin_reuse") or {}).get("sectors") or {}).get(r["id"])
        if mr and float(mr.get("g", 1.0)) > 1.0 + 1e-9:   # (user, 13 November 2026: the revisit served with the
            rr_s = float(mr["rr_real_s"])           # spare, as the live estimate shows it; the verdict stays on the
            #                                         revisit asked, rule R5)
        out[r["id"]] = {"worst_km": float(worst), "rr_s": rr_s,
                        "ok": r["id"] not in bad, "confirm": r["id"] not in no_conf}
        if rl:
            out[r["id"]]["relief"] = {"share": float(rl.get("share", 0.0)), "by": list(rl.get("by", []))}
    return out


class ResultsTab(QWidget):
    kept_picked = pyqtSignal(int)              # 5.7 F1: another kept exact calculation chosen in the selector
    kept_delete = pyqtSignal(int)              # the calculation shown deleted (user, 11 December 2026)

    def __init__(self, mission: dict, result: dict, grid: geo.SphereGrid, parent=None):
        super().__init__(parent)
        self.mission = mission
        self.result = result
        self.partial = bool(result.get("cancelled"))
        self.exported = False                 # set once the result has been exported (closing asks otherwise)
        self.sectors_by_id = {s["id"]: s for s in frames.resolve(mission)[0]["sectors"]}   # ship frame (step 3.0)
        # just need (user, 12 November 2026): the confirmation / AT tables show the peak of targets (the nominal plan
        # has no target present: its tracks cost nothing)
        self.tracking_shown = (((result.get("peak") or {}).get("budgets") or {}).get("tracking")
                               or result.get("tracking") or {})
        self.tracking_by_id = {s["id"]: s for s in self.tracking_shown.get("sectors", [])}
        self.reuse_by_id = (result.get("margin_reuse") or {}).get("sectors", {})       # step 5.2 (P4)
        self.grid = grid
        self.eps_min = result["global"]["eps_min_deg"]
        self.eps_max = result["global"]["eps_max_deg"]
        self._hidden_sectors: set = set()     # ids of the sectors whose volume is hidden in 3D

        self._build_ui()
        self.view.set_achieved(self._achieved_exact())   # the labels' 2nd line: the exact figures (11 Nov 2026)
        self.view.set_exact_load(result)                # the load bar: the exact loads, not the live estimate (13 Nov)
        self._update_scene()
        self._fill_tables()
        self.table_sectors.itemChanged.connect(self._on_sector_check_changed)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Horizontal)
        outer.addWidget(splitter)

        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        if self.partial:
            n_done, n_total = len(self.result["sectors"]), len(self.mission["sectors"])
            banner = QLabel(f"PARTIAL RESULT: calculation cancelled after {n_done} of {n_total} sectors. "
                            "Sectors not computed are not shown, and the per-face totals only include the "
                            "computed sectors.")
            banner.setWordWrap(True)
            banner.setStyleSheet(theme.pick("background: #d6453d; color: white; font-weight: bold; padding: 6px;",
                                            "warning_banner"))
            lv.addWidget(banner)
        self.cb_metric = QComboBox()                   # in the view's "3D view" panel (pass V2)
        self.cb_metric.addItems(["Achieved RR / target RR", "Energy % of this sector (worst face)",
                                 "Energy % of the face total (most loaded face)"])
        # (the options' column at the view options' width, not at the longest choice's: cut in the box, whole in its
        # list and in the tooltip; user 13 December 2026, the three columns)
        self.cb_metric.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.cb_metric.setMinimumContentsLength(14)
        self.cb_metric.currentTextChanged.connect(self.cb_metric.setToolTip)
        self.cb_metric.setToolTip(self.cb_metric.currentText())
        theme.on_hmi(self.cb_metric, lambda cb: cb.view().setMinimumWidth(cb.view().sizeHintForColumn(0) + 24))
        self.cb_metric.currentIndexChanged.connect(lambda _i: self._update_scene())
        self.view = SceneView(self.grid, face_opacity=0.18, sector_opacity=0.55)
        n = frames.parse_nav(self.mission.get("global", {}).get("nav"))
        self.view.set_navigation(n.r_si, n.body)
        self.view.show_all_sectors.connect(lambda: self._set_all_sectors_visible(True))
        self.view.hide_all_sectors.connect(lambda: self._set_all_sectors_visible(False))
        self.view.add_panel_row(uc.labelled("Colour by", self.cb_metric))
        lv.addWidget(self.view)
        # (no "Use this instant" here: it did nothing, the results are of a mission already computed; its width
        # went to the results column, user 13 December 2026)
        self.view.bt_use.setVisible(False)
        # three columns (user, 13 December 2026, as the Player): the view's options on the left (the window puts its
        # function keys on top of them), the 3D view in the centre, the results on the right
        opts = QScrollArea()
        opts.setWidgetResizable(True)
        opts.setFrameShape(QFrame.NoFrame)
        opts.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        opts_inner = QWidget()
        opts.setWidget(opts_inner)
        ov = QVBoxLayout(opts_inner)
        ov.addWidget(self.view.view_panel())         # the view's options (pass V2), in their own column
        ov.addStretch(1)
        self._opts, self._opts_inner = opts, opts_inner
        splitter.addWidget(opts)
        splitter.addWidget(left)

        panel = QScrollArea()
        panel.setWidgetResizable(True)
        inner = QWidget()
        panel.setWidget(inner)
        v = QVBoxLayout(inner)

        link = self.mission.get("scenario_link") or {}
        when = self.result.get("_computed_local", "")
        inst = (f"t = {float(link['t_s']):g} s" if isinstance(link, dict) and "t_s" in link else
                str((frames.parse_nav(self.mission.get("global", {}).get("nav")).label or "mission instant")))
        ver = self.result.get("_model_version")                      # (user, 13 November 2026)
        self._badge_detail = (inst + (f", computed {when}" if when else "")
                              + (f", model V{ver}" if ver else ", model version not recorded")
                              + (f" (the tool is at V{rm.MODEL_VERSION})" if ver and ver != rm.MODEL_VERSION else ""))
        from radar.estimate import rules
        self._kind = rules.gui_kind(self.result)                     # rule-based planner P4, LIGHT (spec 8)
        self._rules = self._kind != "exact"
        self.badge = uc.source_badge(self._kind, self._badge_detail,
                                     tip=_KIND_NAMES[self._kind]
                                     + " of the mission at this instant (the live load under the view stays an "
                                       "estimate)")   # U3 (user, 11 November 2026)
        v.addWidget(self.badge)
        self.cb_kept = QComboBox()                 # 5.7 F1: every exact calculation kept with the mission
        self.cb_kept.setToolTip("The calculations kept with the mission (instant, time of the calculation, "
                                "current or stale: the mission edited since)")
        self.cb_kept.activated.connect(lambda i: self.kept_picked.emit(int(i)) if i != self._kept_current else None)
        self._kept_current = -1
        kept_box = QWidget()
        kh = QHBoxLayout(kept_box)
        kh.setContentsMargins(0, 0, 0, 0)
        kh.setSpacing(4)
        kh.addWidget(self.cb_kept, 1)
        self.btn_kept_delete = QPushButton("Delete")
        self.btn_kept_delete.setProperty("role", "danger")       # (the rationalised look: destructive, red outline)
        self.btn_kept_delete.setToolTip("Delete the calculation shown from the mission (asks first; written to the "
                                        "file at the next save)")
        self.btn_kept_delete.clicked.connect(lambda: self.kept_delete.emit(int(self._kept_current))
                                             if self._kept_current >= 0 else None)
        kh.addWidget(self.btn_kept_delete)
        self._kept_row = uc.labelled("Kept calculation", kept_box)
        self._kept_row.setVisible(False)
        v.addWidget(self._kept_row)
        v.addWidget(self._build_verdict_group())
        v.addWidget(self._build_sector_table_group())
        v.addWidget(self._build_bin_table_group())
        v.addWidget(self._build_face_table_group())
        v.addWidget(self._build_tracking_group())
        v.addWidget(self._build_warnings_group())
        v.addStretch(1)
        splitter.addWidget(panel)
        splitter.setChildrenCollapsible(False)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)               # (a wider window grows the view, not the columns)
        splitter.setStretchFactor(2, 0)
        self.splitter, self._panel, self._panel_inner = splitter, panel, inner
        from ui import theme as _th
        if _th.rationalised():                         # (the rules meet the dividing lines: user 13 Dec 2026)
            from ui.theme import chrome as _ch
            _ch.rule_handles(splitter, left)
        QTimer.singleShot(0, self.fit_columns)
        theme.on_hmi(splitter, lambda _s: QTimer.singleShot(0, self.fit_columns))   # (again at each HMI SIZE)

    def showEvent(self, ev) -> None:  # noqa: N802 -- the columns fitted when first shown (reopened, the tab hidden)
        super().showEvent(ev)
        if not getattr(self, "_fitted_shown", False):
            self._fitted_shown = True
            QTimer.singleShot(0, self.fit_columns)

    def options_width(self) -> int:
        """px: the options column just wide enough for the view's options (no sideways scrolling)."""
        return self._opts_inner.minimumSizeHint().width() + self._opts.verticalScrollBar().sizeHint().width()

    def panel_width(self) -> int:
        """px: the results column at the width its content needs, its vertical scroll bar counted."""
        return self._panel_inner.minimumSizeHint().width() + self._panel.verticalScrollBar().sizeHint().width() + 2

    def fit_columns(self) -> None:
        """As the Player's fit: the options and the results at the width they need, the 3D view the rest; on a
        narrow screen the results column gives way first (it scrolls sideways), the view keeps its least width."""
        split = getattr(self, "splitter", None)
        if split is None or split.width() <= 0:
            return
        holder = split.widget(0)                      # (the window's column round the options, with its keys)
        side = max(self.options_width(), holder.minimumSizeHint().width())
        holder.setMinimumWidth(side)
        info = self.panel_width()
        view_min = self.view.minimumSizeHint().width()
        total = split.width() - 2 * split.handleWidth()
        info = max(200, min(info, total - side - view_min))
        split.setSizes([side, max(view_min, total - side - info), info])

    def _build_verdict_group(self) -> QGroupBox:
        """Step 5.3 (P1): the mission verdict, the limiting resource and every constraint in alert or failed."""
        box = QGroupBox("Verdict")
        v = QVBoxLayout(box)
        self.lbl_verdict = QLabel("")
        self.lbl_verdict.setWordWrap(True)
        v.addWidget(self.lbl_verdict)
        # step 5.5 Q6 (user, 13 November 2026): grouped by constraint as the preparation's Diagnosis (Volumes, F1-F4,
        # Ship), every constraint, the worst first; each advice under its constraint (Verify acts on the one selected)
        self.tree_verdict = QTreeWidget()
        self.tree_verdict.setColumnCount(len(VERDICT_COLS))
        self.tree_verdict.setHeaderLabels(VERDICT_COLS)
        self.tree_verdict.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tree_verdict.header().setStretchLastSection(True)
        self.tree_verdict.setMinimumHeight(260)
        self.tree_verdict.itemClicked.connect(self._on_verdict_clicked)
        self.tree_verdict.itemDoubleClicked.connect(self._on_verdict_double_clicked)
        self.tree_verdict.setToolTip("Resource: OK up to the load ceiling, ALERT up to 100 % (safety reserve in use), "
                                      "NOK above. Requirement: OK up to 100 %, NOK above. Transient: ALERT above 100 %. "
                                      "Source MC (Monte-Carlo, on demand): NOK when the requirement is missed beyond the "
                                      "interval, ALERT when the analytic value is optimistic.")
        v.addWidget(self.tree_verdict)
        # step 5.4 M4 (H3): the Monte-Carlo of the plan, on demand
        h = QHBoxLayout()
        self.btn_mc = uc.tool_button("Monte-Carlo", self._run_montecarlo, "SP_MediaPlay",
                                     tip="Draw the plan (test targets, confirmations, timelines, tracks) and add the "
                                         "rows to the verdict; proposes a load ceiling for the transmit time. Several "
                                         "minutes.")
        self.btn_mc_cancel = uc.tool_button("Cancel", lambda: self._mc_worker.cancel() if self._mc_worker else None,
                                            "SP_DialogCancelButton")
        self.btn_mc_cancel.setEnabled(False)
        self.btn_mc_report = uc.tool_button("Report", self._show_mc_report, "SP_FileDialogDetailedView")
        self.btn_mc_report.setEnabled(bool(self.result.get("montecarlo")))
        self.lbl_mc = QLabel("")
        self.lbl_mc.setWordWrap(True)
        # step 5.5 B (user, 13 November 2026): the scheduler's synthetic timeline per face and band, replayed on demand
        self.btn_timeline = uc.tool_button("Timeline", lambda: self._open_timeline(None), "SP_FileDialogContentsView",
                                           tip="The transmissions of each face and band in the scheduler's synthetic "
                                               "timeline (replayed from this result; double-click a face in the "
                                               "verdict to open it on that face)")
        for w in (self.btn_mc, self.btn_mc_cancel, self.btn_mc_report, self.btn_timeline):
            h.addWidget(w)
        h.addWidget(self.lbl_mc, 1)
        v.addLayout(h)
        self._mc_worker = None
        # step 5.3 (P2): the quantified relaxation advice, estimated (under their constraint in the tree since 5.5 Q6);
        # one of them verified on request
        h = QHBoxLayout()
        self.btn_verify = uc.tool_button("Verify the selected advice", self._verify_advice, "SP_DialogApplyButton",
                                         tip="Recompute the mission with the advice selected in the verdict and bisect "
                                             "for the smallest relaxation that holds (several minutes)")
        self.lbl_verify = QLabel("")
        self.lbl_verify.setWordWrap(True)
        h.addWidget(self.btn_verify)
        h.addWidget(self.lbl_verify, 1)
        v.addLayout(h)
        self._verify_worker = None
        # step 5.3 (P3): redundancies and overlaps between faces, information (the plan is not changed)
        self.table_overlap = QTableWidget()
        self.table_overlap.setEditTriggers(QAbstractItemView.NoEditTriggers)   # a result: read only (user, 29 Nov 2026)
        cols = ["kind", "on", "by / neighbour", "share", "relief", "detail"]
        self.table_overlap.setColumnCount(len(cols))
        self.table_overlap.setHorizontalHeaderLabels(cols)
        self.table_overlap.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table_overlap.horizontalHeader().setStretchLastSection(True)
        self.table_overlap.setToolTip("Redundancy: the plan of another volume holds this volume's need (share of its "
                                      "need held). Overlap: S search a neighbouring face also sees under its scan limit "
                                      "and could take over within its margin to the load ceiling (plan unchanged).")
        v.addWidget(self.table_overlap)
        return box

    def _fill_overlap(self) -> None:
        vd = self.result.get("verdict") or {}
        rows = []
        for d in vd.get("redundancy", []):
            rows.append(["redundancy", d["sector"], ", ".join(d["by"]), f"{100 * d['fraction']:.0f} % held",
                         "drop" if d["full"] else (f"trim to {len(d['pieces'])} box(es)" if d.get("pieces") else "-"),
                         validation.redundancy_text(d)])
        for o in vd.get("overlap", []):
            if o["takeable"] <= 0:
                continue
            rows.append(["overlap", o["face"], o["neighbour"], f"{100 * o['takeable']:.0f} % takeable",
                         f"S time -{100 * o['relief_s_time']:.2f} %", validation.overlap_text(o)])
        self.table_overlap.setRowCount(len(rows))
        for i, vals in enumerate(rows):
            for col, val in enumerate(vals):
                self.table_overlap.setItem(i, col, QTableWidgetItem(val))

    def _fill_advice(self) -> None:
        """The advice sits under its constraint in the verdict tree (5.5 Q6): redrawn with it."""
        adv = (self.result.get("verdict") or {}).get("advice", [])
        self.btn_verify.setEnabled(bool(adv) and not self.partial)
        self._fill_verdict()

    @staticmethod
    def _advice_text(a: dict) -> Tuple[str, str]:
        """(change, law / note / verified) of one advice."""
        change = validation.changes_text(a, most=len(a["changes"])) if a["changes"] else "-"
        ver = a.get("verified")
        ver_txt = ("" if ver is None else "verified: holds: " + ", ".join(
            f"{c['key']} {c['verified']:.4g}" if isinstance(c["verified"], (int, float)) and not isinstance(
                c["verified"], bool) else c["key"] if c["key"] in ("removed", "pieces")
            else f"{c['key']} {c['verified']}" for c in ver["changes"])
            if ver["holds"] else "verified: does not hold")
        note = "; ".join(x for x in (a["kind"] + (f" on {a['item']}" if a.get("item") else ""), a["law"],
                                     "approximate" if a["approximate"] else "", a["note"],
                                     ", ".join(a["others_left"]), ver_txt) if x)
        return change, note

    def attach_selection(self, sel) -> None:
        """5.5 E1 (user, 13 November 2026): the window's shared selection: the 3D view, the verdict tree and the
        per-sector table set it; they all show it (and an open Timeline its face)."""
        self.selection = sel
        self.view.sector_selected.connect(lambda sid: sel.set("sector", sid))
        self.view.face_selected.connect(lambda k: sel.set("face", k))
        sel.changed.connect(self._show_selection)
        if sel.kind:
            self._show_selection(sel.kind, sel.id)

    def _show_selection(self, kind: str, ident: str) -> None:
        self.view.show_selection(kind, ident)
        target = None
        for i in range(self.tree_verdict.topLevelItemCount()):
            top = self.tree_verdict.topLevelItem(i)
            if kind == "face" and top.text(0) == f"F{int(ident) + 1}":
                target = top
            if kind == "sector" and top.text(0) == "Volumes":
                for j in range(top.childCount()):
                    if top.child(j).text(0) == ident:
                        target = top.child(j)
        if target is not None:
            self.tree_verdict.setCurrentItem(target)
            self.tree_verdict.scrollToItem(target)
        if kind == "sector":
            for i in range(self.table_sectors.rowCount()):
                it = self.table_sectors.item(i, 0)
                if it is not None and (it.data(Qt.UserRole) == ident or it.text() == ident):
                    if self.table_sectors.currentRow() != i:
                        self.table_sectors.selectRow(i)
                        self._on_sector_row(i)
                    break
        for w in self.findChildren(QDialog):
            if hasattr(w, "set_focus_face"):
                w.set_focus_face(int(ident) if kind == "face" else None)

    def _on_verdict_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        """A line naming a volume selects it (the shared selection, 5.5 E1; the per-sector table follows), a face's
        branch the face."""
        sid = item.data(0, ROLE_SECTOR)
        sel = getattr(self, "selection", None)
        if not sid:
            top = item
            while top.parent() is not None:
                top = top.parent()
            name = top.text(0)
            if sel is not None and len(name) == 2 and name[0] == "F" and name[1] in "1234":
                sel.set("face", int(name[1]) - 1)
            return
        if sel is not None:
            sel.set("sector", sid)
            return
        for i in range(self.table_sectors.rowCount()):
            it = self.table_sectors.item(i, 0)
            if it is not None and (it.data(Qt.UserRole) == sid or it.text() == sid):
                self.table_sectors.selectRow(i)
                self._on_sector_row(i)
                return

    def _on_verdict_double_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        """A face of the verdict (F1-F4, or one of its lines) double-clicked: its timeline (5.5 B, B2 c)."""
        top = item
        while top.parent() is not None:
            top = top.parent()
        name = top.text(0)
        if len(name) == 2 and name[0] == "F" and name[1] in "1234":
            self._open_timeline(int(name[1]) - 1)

    def _open_timeline(self, face) -> None:
        from ui.common.timeline_window import TimelineWindow
        if not self.result.get("scheduler"):
            self.lbl_verify.setText("No scheduler output in this result: no timeline.")
            return
        w = TimelineWindow(self.mission, self.result, face, self)
        w.setAttribute(Qt.WA_DeleteOnClose)
        w.show()

    def _verify_advice(self) -> None:
        adv = (self.result.get("verdict") or {}).get("advice", [])
        it = self.tree_verdict.currentItem()
        n = it.data(0, ROLE_ADVICE) if it is not None else None
        a = next((x for x in adv if x["n"] == n), None)
        if a is None or not a["changes"]:
            self.lbl_verify.setText("Select an advice with a change first (under its constraint in the verdict).")
            return
        self.btn_verify.setEnabled(False)
        self.lbl_verify.setText(f"Verifying advice {a['n']} (each step recomputes the whole mission)...")
        from ui.common.widgets import detach
        self._verify_worker = detach(VerifyWorker(self.mission, a, self))   # (audit 2 N1: survives a closed tab)
        self._verify_worker.progress.connect(lambda s: self.lbl_verify.setText(f"advice {a['n']}: {s}"))
        self._verify_worker.done.connect(lambda res: self._on_verified(a, res))
        self._verify_worker.failed.connect(lambda msg: (self.lbl_verify.setText(msg), self.btn_verify.setEnabled(True)))
        self._verify_worker.start()

    def _on_verified(self, a: dict, res: dict) -> None:
        a["verified"] = res
        self.lbl_verify.setText(f"advice {a['n']}: " + ("holds" if res["holds"] else "does not hold")
                                + f" after {len(res['runs'])} recomputations")
        self.btn_verify.setEnabled(True)
        self._fill_advice()

    def _run_montecarlo(self) -> None:
        from ui.common.widgets import detach
        self._mc_worker = detach(MonteCarloWorker(self.mission, self))
        self._mc_worker.progress.connect(lambda t: self.lbl_mc.setText(f"Monte-Carlo: {t}"))
        self._mc_worker.done.connect(self._on_mc_done)
        self._mc_worker.failed.connect(self._on_mc_failed)
        self.btn_mc.setEnabled(False)
        self.btn_mc_cancel.setEnabled(True)
        self.lbl_mc.setText("Monte-Carlo: plan computed again with its plans kept...")
        self._mc_worker.start()

    def _on_mc_done(self, mc: dict) -> None:
        from radar.plan import montecarlo
        self.result["montecarlo"] = montecarlo._clean({k: v for k, v in mc.items()})
        if self.result.get("verdict"):
            self.result["verdict"] = validation.merge_montecarlo(self.mission, self.result["verdict"], mc)
        self.btn_mc.setEnabled(True)
        self.btn_mc_cancel.setEnabled(False)
        self.btn_mc_report.setEnabled(True)
        c = mc.get("load_ceiling") or {}
        self.lbl_mc.setText(f"Monte-Carlo {mc['state']} ({mc['runtime_s']:.0f} s)"
                            + (f"; load ceiling proposed {100 * c['proposed']:.1f} % (not applied)"
                               if c.get("proposed") is not None else ""))
        self.exported = False
        self._fill_verdict()

    def _on_mc_failed(self, msg: str) -> None:
        self.btn_mc.setEnabled(True)
        self.btn_mc_cancel.setEnabled(False)
        self.lbl_mc.setText(f"Monte-Carlo: {msg}")

    def _show_mc_report(self) -> None:
        from radar.plan import montecarlo
        mc = self.result.get("montecarlo")
        if not mc:
            return
        box = QMessageBox(self)
        box.setWindowTitle("Monte-Carlo report")
        box.setText(f"Monte-Carlo {mc.get('state')} (seed {mc.get('seed')})")
        box.setDetailedText("\n".join(montecarlo.report_lines(mc)))
        box.exec_()

    def _fill_verdict(self) -> None:
        vd = self.result.get("verdict")
        if not vd:
            self.lbl_verdict.setText("No verdict in this result.")
            self.tree_verdict.clear()
            return
        lim = vd.get("limiting")
        sat = vd.get("saturation") or {}
        c = vd["counts"]
        txt = (f"{vd['state']}: {c['NOK']} NOK, {c.get('DEGRADED', 0)} degraded, {c['ALERT']} alert, {c['OK']} OK "
               f"(load ceiling {100 * vd['load_ceiling']:.0f} %)")
        if lim:
            txt += f"\nLimiting resource: {lim['object']} {lim['resource']} at {100 * lim['load']:.1f} %"
        if vd.get("nok_priorities"):
            txt += "\nPriorities failed: " + ", ".join(vd["nok_priorities"])
        txt += f"\nSaturation at the specification: {sat.get('state_at_spec')} (mode {sat.get('mode')})"
        pk = self.result.get("peak")                         # just need (user, 12 November 2026)
        if pk:
            txt += ("\nPlan with no target present; peak of targets (new_targets_per_rr, n_targets): "
                    + ("absorbed" if pk.get("status") == "ABSORBED" else "NOT absorbed")
                    + (", P4 shed while it lasts: " + ", ".join(sorted(pk["shed"])) if pk.get("shed") else ""))
        m = vd.get("montecarlo")
        if m:
            c = m.get("load_ceiling") or {}
            txt += (f"\nMonte-Carlo: {m.get('state')}"
                    + (f"; load ceiling proposed {100 * c['proposed']:.1f} % of the transmit time (not applied)"
                       if c.get("proposed") is not None else ""))
        wr = vd.get("with_reuse")                            # (user, 13 November 2026: the state played, every figure)
        if wr and wr.get("sectors"):
            gs = [v["g"] for v in wr["sectors"].values() if v.get("g")]
            lim_r = wr.get("limiting") or {}
            txt += (f"\nMargin reuse ({(self.result.get('margin_reuse') or {}).get('realloc_mode', 'PRIO_SEARCH')}): "
                    f"search revisits x{min(gs):.3g}" + (f"-{max(gs):.3g}" if max(gs) > min(gs) * 1.001 else "")
                    + " (" + ", ".join(f"{s} {v['rr_target_s']:g} -> {v['rr_real_s']:.3g} s, {v['limited_by']}"
                                       for s, v in wr["sectors"].items()) + ")"
                    + (f"; most loaded then: {lim_r['object']} {lim_r['resource']} {100 * lim_r['load']:.1f} %"
                       if lim_r else "")
                    + "; the verdict stays at the revisits asked (columns 'reuse': the state played)")
        elif vd and self.result.get("margin_reuse") and not wr:
            txt += "\nMargin reuse: its figures per constraint need a new calculation (result older than 13 Nov 2026)"
        if vd.get("tight"):                                  # pass R3d (M2)
            txt += "\nAt the limit: " + "; ".join(vd["tight"])
        self.lbl_verdict.setText(txt)
        colour = {"OK": "#2fa35a", "ALERT": "#e08a1e", "DEGRADED": "#c8551e", "NOK": "#d6453d"}   # R3d: between
        self.lbl_verdict.setStyleSheet(f"color: {colour.get(vd['state'], '#d6453d')}; font-weight: bold;")
        def num(x) -> str:
            return f"{x:.4g}" if isinstance(x, (int, float)) and not isinstance(x, bool) else ("-" if x is None else str(x))
        open_ = {}                                           # (the branches the operator opened stay open)
        for i in range(self.tree_verdict.topLevelItemCount()):
            t = self.tree_verdict.topLevelItem(i)
            open_[t.text(0)] = t.isExpanded()
        self.tree_verdict.clear()
        ids = [r["id"] for r in self.result.get("sectors", [])] + [s_.get("id") for s_ in self.mission.get("sectors", [])]
        n_col = len(VERDICT_COLS)

        def line(parent, texts, state=None, sector=None, advice=None) -> QTreeWidgetItem:
            it = QTreeWidgetItem(parent, [str(t) for t in texts] + [""] * (n_col - len(texts)))
            if state:
                it.setForeground(1, QColor(colour.get(state, "#d6453d")))
            if sector:
                it.setData(0, ROLE_SECTOR, str(sector))
            if advice is not None:
                it.setData(0, ROLE_ADVICE, advice)
            return it
        for br in validation.verdict_tree(vd, ids):
            n_bad = sum(1 for g in br["groups"] for r, _a in g["rows"] if r["state"] != "OK")
            n_all = sum(len(g["rows"]) for g in br["groups"])
            top = line(self.tree_verdict, [br["branch"], br["state"], "", "", "", "", "", "",
                                           "", "", "", f"{n_bad} of {n_all} in alert or failed" if n_bad else f"{n_all} OK"],
                       br["state"])
            for g in br["groups"]:
                parent = top
                if br["branch"] == "Volumes":
                    nb = sum(1 for r, _a in g["rows"] if r["state"] != "OK")
                    parent = line(top, [str(g["sector"]), g["state"], "", "", "", "", "", "", "", "", "",
                                        f"{nb} in alert or failed" if nb else ""], g["state"], sector=g["sector"])
                    parent.setExpanded(g["state"] != "OK")
                for r, advs in g["rows"]:
                    ci = r.get("ci")
                    obj = "" if str(r["object"]) in (str(g["sector"]), br["branch"]) else f"{r['object']} "
                    wr = r.get("with_reuse") or {}
                    it = line(parent, [obj + str(r["quantity"]), r["state"], r.get("source", "model"),
                                       r["priority"] or "-", "-" if r["load"] is None else f"{100 * r['load']:.1f}",
                                       "-" if wr.get("load") is None else f"{100 * wr['load']:.1f}",
                                       num(r["value"]) + (f" {r['unit']}" if r["unit"] and r["value"] is not None else ""),
                                       "-" if not wr else num(wr.get("value"))
                                       + (f" {wr['unit']}" if wr.get("unit") and wr.get("value") is not None else ""),
                                       num(r["limit"]), num(r.get("analytic")),
                                       f"[{num(ci[0])}, {num(ci[1])}]" if ci else "-", r["note"]],
                              r["state"], sector=g["sector"])
                    if wr.get("state") and wr["state"] != "OK":
                        it.setForeground(5, QColor(colour.get(wr["state"], "#d6453d")))
                    for a in advs:
                        change, note = self._advice_text(a)
                        ad = line(it, [f"advice {a['n']}", "", "estimate", "", "", "", change, "", "", "", "", note],
                                  sector=g["sector"], advice=a["n"])
                        ad.setForeground(0, QColor(colour["ALERT"]))
                    it.setExpanded(bool(advs) and r["state"] != "OK")
            top.setExpanded(open_.get(br["branch"], br["state"] != "OK"))

    def _build_sector_table_group(self) -> QGroupBox:
        box = QGroupBox("Per-sector summary")
        v = QVBoxLayout(box)
        self.table_sectors = QTableWidget()
        self.table_sectors.setEditTriggers(QAbstractItemView.NoEditTriggers)   # a result: read only (user, 29 Nov 2026)
        cols = ["id", "status", "WF", "energy, % of the face limit (worst face)", "time on air % (worst face)",
                "worst range (km)", "best range (km)", "target RR (s)", "RR alone (s)", "RR in mission (s)",
                "executed by face / hole", "flags"]
        self.table_sectors.setColumnCount(len(cols))
        self.table_sectors.setHorizontalHeaderLabels(cols)
        self.table_sectors.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table_sectors.horizontalHeader().setStretchLastSection(True)
        self.table_sectors.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_sectors.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table_sectors.currentCellChanged.connect(lambda row, *_: self._on_sector_row(row))
        self.table_sectors.currentCellChanged.connect(lambda row, *_: self._row_to_selection(row))
        v.addWidget(self.table_sectors)
        return box

    def _build_bin_table_group(self) -> QGroupBox:
        self.grp_bins = QGroupBox("Waveforms by scan-angle bin (select a sector above)")
        v = QVBoxLayout(self.grp_bins)
        self.table_bins = QTableWidget()
        self.table_bins.setEditTriggers(QAbstractItemView.NoEditTriggers)   # a result: read only (user, 29 Nov 2026)
        cols = ["scan angle (deg)", "positions", "WF", "integration", "tau (us)", "N", "PRI (ms)", "B (MHz)",
                "TX beams", "dwell (ms)", "range at bin max (km)", "pulse scale"]
        self.table_bins.setColumnCount(len(cols))
        self.table_bins.setHorizontalHeaderLabels(cols)
        self.table_bins.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        v.addWidget(self.table_bins)
        return self.grp_bins

    def _build_face_table_group(self) -> QGroupBox:
        box = QGroupBox("Per-face totals")
        v = QVBoxLayout(box)
        self.table_faces = QTableWidget()
        self.table_faces.setEditTriggers(QAbstractItemView.NoEditTriggers)   # a result: read only (user, 29 Nov 2026)
        cols = ["face", "positions", "search energy, % of the face limit", "search TX power (kW)", "time on air %",
                "status",
                "tracking margin (kW / Ku duty %)"]
        self.table_faces.setColumnCount(len(cols))
        self.table_faces.setHorizontalHeaderLabels(cols)
        self.table_faces.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table_faces.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.table_faces)
        return box

    def _build_tracking_group(self) -> QGroupBox:
        box = QGroupBox("Search + confirmation + active tracking (AT)")
        v = QVBoxLayout(box)
        self.lbl_trk_verdict = QLabel("")
        self.lbl_trk_verdict.setWordWrap(True)
        v.addWidget(self.lbl_trk_verdict)
        self.table_trk_faces = QTableWidget()
        self.table_trk_faces.setEditTriggers(QAbstractItemView.NoEditTriggers)   # a result: read only (user, 29 Nov 2026)
        cols = ["face", "search E", "confirm E", "AT E", "total E (incl. always-on)", "S time %", "Ku time %",
                "status"]                                 # (E: % of the face limit, user 11 November 2026)
        self.table_trk_faces.setColumnCount(len(cols))
        self.table_trk_faces.setHorizontalHeaderLabels(cols)
        self.table_trk_faces.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table_trk_faces.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.table_trk_faces)
        self.table_trk_sectors = QTableWidget()
        self.table_trk_sectors.setEditTriggers(QAbstractItemView.NoEditTriggers)   # a result: read only (user, 29 Nov 2026)
        cols = ["id", "confirmation", "reason", "P confirm", "margin (dB)", "false alarms / RR", "Ku looks / target"]
        self.table_trk_sectors.setColumnCount(len(cols))
        self.table_trk_sectors.setHorizontalHeaderLabels(cols)
        self.table_trk_sectors.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table_trk_sectors.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.table_trk_sectors)
        self.grp_at = QGroupBox("AT range brackets (select a sector above)")
        pv = QVBoxLayout(self.grp_at)
        self.table_at = QTableWidget()
        self.table_at.setEditTriggers(QAbstractItemView.NoEditTriggers)   # a result: read only (user, 29 Nov 2026)
        cols = ["bracket (km)", "targets", "RR (s)", "RR held", "zone (deg)", "sR (m)", "sV (m/s)", "J / update", "kW",
                "driver", "pointing (HPBW)", "loss / update", "init looks", "Ku waveform"]
        self.table_at.setColumnCount(len(cols))
        self.table_at.setHorizontalHeaderLabels(cols)
        self.table_at.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table_at.horizontalHeader().setStretchLastSection(True)
        self.table_at.setToolTip("driver = term setting the SNR of a track update: DET (detection), ANG (angle zone), "
                                 "DOP (velocity accuracy), RNG (range accuracy)")
        pv.addWidget(self.table_at)
        v.addWidget(self.grp_at)
        return box

    def _build_warnings_group(self) -> QGroupBox:
        box = QGroupBox("Warnings")
        v = QVBoxLayout(box)
        self.lbl_warnings = QLabel("None" if not self.result.get("warnings") else "")
        self.lbl_warnings.setWordWrap(True)
        v.addWidget(self.lbl_warnings)
        return box

    def set_outdated(self, outdated: bool) -> None:
        """One file: a result reopened with its mission, the mission edited since (the result kept, said outdated)."""
        self.outdated = bool(outdated)
        kind = getattr(self, "_kind", "exact")
        uc.set_source(self.badge, kind if not outdated else kind + "_outdated" if kind != "exact" else "outdated",
                      self._badge_detail,
                      _KIND_NAMES[kind] + " of the mission at this instant" + (
                          "; the mission was edited since: calculate again" if outdated else ""))

    def set_kept(self, labels: List[str], current: int) -> None:
        """5.7 F1: the selector of the kept calculations (one line each, oldest first), this one selected; hidden
        when none is kept (shown with one: its Delete button)."""
        self.cb_kept.blockSignals(True)
        self.cb_kept.clear()
        self.cb_kept.addItems(labels)
        self._kept_current = int(current)
        if 0 <= current < len(labels):
            self.cb_kept.setCurrentIndex(int(current))
        self.cb_kept.blockSignals(False)
        self._kept_row.setVisible(len(labels) >= 1)

    def file_commands(self) -> list:
        """(text, slot, icon) of the results in the window's menu (B14)."""
        return [("Export::Mission report (HTML)...", self.export_report, "SP_DialogSaveButton"),
                ("Export::Results as JSON (full)...", self.export_json, "SP_DialogSaveButton"),
                ("Export::Results as CSV (summary)...", self._export_csv, "SP_DialogSaveButton")]

    # ------------------------------------------------------------------ 3D scene
    def _sector_energy(self, r: dict) -> float:
        """Worst energy fraction of this sector alone, over the faces it uses."""
        return max((fc["energy_fraction"] for fc in r.get("faces", {}).values()), default=0.0)

    def _sector_time(self, r: dict) -> float:
        """Worst time-on-air fraction of this sector alone, over the faces it uses."""
        return max((fc["time_fraction"] for fc in r.get("faces", {}).values()), default=0.0)

    def _achieved_exact(self) -> dict:
        return achieved_of(self.result)

    def _e_pct(self, k, frac: float) -> float:
        """An energy given as a fraction of the face's reference TX power (the optimiser's unit) as a percentage of
        the face's own limit, drawn from the bus (feeder or operator cap): the verdict's base (user, 11 November
        2026: two bases in the same tab, 17 % and 4.9 % for the same face)."""
        p_ref = float(self.result["global"]["face_elec_avail_kW"]) * 1e3
        fa = ((self.result.get("power_allocation") or {}).get("faces") or {}).get(str(k), {})
        cap = float(fa.get("cap_MW") or rm.FACE_FEEDER_MAX_MW) * 1e6
        return 100.0 * float(frac) * p_ref / rm.CHAIN_EFF / cap

    def _face_total_energy(self, r: dict) -> float:
        """Total load (all sectors) of the most loaded face this sector uses."""
        totals = self.result["faces_total"]
        return max((totals[k]["energy_fraction"] for k in r.get("faces", {})), default=0.0)

    def _sector_color(self, r: dict) -> str:
        metric = self.cb_metric.currentIndex()
        if metric == 0:
            rr_t = r.get("rr_target_s") or 1.0
            return _metric_color((r.get("rr_est_mission_s") or rr_t) / rr_t)
        if metric == 1:
            return _energy_color(self._sector_energy(r))
        return _energy_color(self._face_total_energy(r))

    def _sector_text(self, r: dict) -> str:
        sid = r["id"]
        if r["status"] != "OK":
            return f"{sid}\n{r['status']}"
        w = r["wf"]
        rg = r["range_km"]
        n_wf = len(r.get("wf_set", [w]))
        text = (f"{sid}  {w['freq_ghz']} GHz, " +
                (f"{n_wf} WFs" if n_wf > 1 else w["integration"][:4]) + "\n"
                f"range: worst {rg['at_worst_scan']} / best {rg['at_best_scan']} km | RX sidelobes "
                f"{r.get('rx_sll_db', rm.RX_SLL_DEFAULT_DB):g} dB\n"
                f"RR: target {r['rr_target_s']:.0f}s alone {r['rr_alone_s']:.0f}s "
                f"mission {r.get('rr_est_mission_s', r['rr_target_s']):.0f}s\n"
                f"sector: energy {100 * self._sector_energy(r):.0f} % / time {100 * self._sector_time(r):.0f} %"
                f" | face total energy {100 * self._face_total_energy(r):.0f} %")
        mr = self.reuse_by_id.get(sid)
        if mr and mr["g"] > 1.0:
            text += f"\nRR real {mr['rr_real_s']:.3g}s (margin reuse x{mr['g']:.3g}, {mr['limited_by']})"
        trk = self.tracking_by_id.get(sid)
        if trk:
            n_tr = sum(b["n_targets"] for b in trk["at"])
            text += (f"\nconfirm {trk['confirm_mode'] or '-'} ({trk['false_alarms_per_rr']:.0f} FA/RR)"
                     + (f" | AT {n_tr:g} tracks" if trk["at"] else ""))
        if r.get("flags"):
            text += f"\n! {len(r['flags'])} flag(s)"
        return text

    def _update_scene(self) -> None:
        draws = [SectorDraw(r["id"], self.sectors_by_id[r["id"]],
                            self._sector_color(r) if r["status"] == "OK" else "#8a95a3", self._sector_text(r))
                 for r in self.result["sectors"] if r["id"] in self.sectors_by_id]
        self.view.set_scene(self.eps_min, self.eps_max, draws, hidden=self._hidden_sectors)

    # ------------------------------------------------------------------ 3D visibility
    def _on_sector_check_changed(self, item: QTableWidgetItem) -> None:
        if item.column() != 0:
            return
        sid = item.data(Qt.UserRole)
        if item.checkState() == Qt.Checked:
            self._hidden_sectors.discard(sid)
        else:
            self._hidden_sectors.add(sid)
        self.view.set_hidden(self._hidden_sectors)

    def _set_all_sectors_visible(self, visible: bool) -> None:
        self._hidden_sectors = set() if visible else {r["id"] for r in self.result["sectors"]}
        self.table_sectors.blockSignals(True)
        for row in range(self.table_sectors.rowCount()):
            self.table_sectors.item(row, 0).setCheckState(Qt.Checked if visible else Qt.Unchecked)
        self.table_sectors.blockSignals(False)
        self.view.set_hidden(self._hidden_sectors)

    # ------------------------------------------------------------------ tables
    def _split_text(self, sid: str) -> str:
        """E4 (user, 10 November 2026): the watched volume's executed volumes, the share of its solid angle each face
        scans at the mission's attitude, and its coverage hole."""
        sec = self.sectors_by_id.get(sid)
        if sec is None:
            return "-"
        try:
            cov = mo.split_by_face(self.grid, sec, self.eps_min, self.eps_max)
        except (KeyError, TypeError, ValueError):
            return "-"
        parts = ", ".join(f"{geo.FACE_NAMES[k]} {100 * v:.0f} %" for k, v in sorted(cov["faces"].items()))
        return f"{parts or 'none'}; hole {100 * cov['hole']:.0f} %"

    def _fill_tables(self) -> None:
        secs = self.result["sectors"]
        self.table_sectors.setRowCount(len(secs))
        for i, r in enumerate(secs):
            if r["status"] != "OK":
                vals = [r["id"], r["status"], "-", "-", "-", "-", "-", "-", "-", "-", self._split_text(r["id"]),
                        r.get("note", "")]
            else:
                w, rg = r["wf"], r["range_km"]
                n_wf = len(r.get("wf_set", [w]))
                vals = [r["id"], r["status"],
                        (f"{n_wf} WFs, {w['freq_ghz']} GHz" if n_wf > 1 else
                         f"{w['freq_ghz']} GHz {w['integration'][:4]} tau{w['tau_us']}us N{w['n_pulses']}"),
                        f"{max((self._e_pct(k, fc['energy_fraction']) for k, fc in r.get('faces', {}).items()), default=0.0):.1f}",
                        f"{100 * self._sector_time(r):.1f}",
                        str(rg["at_worst_scan"]), str(rg["at_best_scan"]),
                        f"{r['rr_target_s']:.0f}", f"{r['rr_alone_s']:.0f}",
                        f"{r.get('rr_est_mission_s', r['rr_target_s']):.0f}",
                        self._split_text(r["id"]), "; ".join(r.get("flags", [])) or "-"]
            for c, val in enumerate(vals):
                item = QTableWidgetItem(str(val))
                if c == 0:   # tick box = show the sector's volume in 3D
                    item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                    item.setCheckState(Qt.Unchecked if r["id"] in self._hidden_sectors else Qt.Checked)
                    item.setData(Qt.UserRole, r["id"])
                    item.setToolTip("Tick / untick to show / hide this sector's volume in the 3D view")
                self.table_sectors.setItem(i, c, item)

        ft = self.result["faces_total"]
        self.table_faces.setRowCount(len(ft))
        for i, (k, v) in enumerate(sorted(ft.items(), key=lambda kv: int(kv[0]))):
            load = max(v["energy_fraction"], v["time_fraction"])
            status = "OK" if load <= 1 else f"OVER-SUBSCRIBED x{load:.2f}"
            margin = (f"{v['p_available_kW']:.0f} kW / {v['ku_duty_pct']:.1f} %" if "p_available_kW" in v else "-")
            vals = [geo.FACE_NAMES[int(k)], f"{v['positions']:.0f}", f"{self._e_pct(k, v['energy_fraction']):.1f}",
                    f"{v['avg_power_kW']:.0f}", f"{100 * v['time_fraction']:.1f}", status, margin]
            for c, val in enumerate(vals):
                self.table_faces.setItem(i, c, QTableWidgetItem(str(val)))

        self._fill_verdict()
        self._fill_advice()
        self._fill_overlap()
        self._fill_tracking_tables()
        warnings = self.result.get("warnings", [])
        self.lbl_warnings.setText("\n".join(warnings) if warnings else "None")
        if secs:
            self.table_sectors.selectRow(0)
            self._on_sector_row(0)

    def _row_to_selection(self, row: int) -> None:
        sel = getattr(self, "selection", None)
        it = self.table_sectors.item(row, 0) if row >= 0 else None
        if sel is not None and it is not None:
            sel.set("sector", it.data(Qt.UserRole) or it.text())

    def _on_sector_row(self, row: int) -> None:
        self._fill_bin_table(row)
        self._fill_at_table(row)

    def _fill_tracking_tables(self) -> None:
        trk = self.tracking_shown
        if not trk:
            self.lbl_trk_verdict.setText("No confirmation / AT budget in this result.")
            return
        faces = [(k, v) for k, v in sorted(trk["faces"].items(), key=lambda kv: int(kv[0]))
                 if self.result["faces_total"][k]["positions"] > 0]
        over = [geo.FACE_NAMES[int(k)] for k, v in faces if v["status"] != "OK"]
        if over:
            self.lbl_trk_verdict.setText("Does NOT fit on " + ", ".join(over) + ":\n" + "\n".join(trk["advice"]))
            self.lbl_trk_verdict.setStyleSheet("color: #d6453d; font-weight: bold;")
        else:
            worst = max((v["load"] for _k, v in faces), default=0.0)
            self.lbl_trk_verdict.setText(f"Search + confirmation + AT fit on every face (most loaded: {100 * worst:.0f} %)"
                                         + (" at the peak of targets." if trk.get("targets_view") == "peak" else "."))
            self.lbl_trk_verdict.setStyleSheet("color: #2fa35a; font-weight: bold;")
        self.table_trk_faces.setRowCount(len(faces))
        for i, (k, v) in enumerate(faces):
            status = "OK" if v["status"] == "OK" else f"OVER x{v['load']:.2f}"
            vals = [geo.FACE_NAMES[int(k)], f"{self._e_pct(k, v['search_energy']):.1f}",
                    f"{self._e_pct(k, v['confirm_energy']):.1f}", f"{self._e_pct(k, v['at_energy']):.1f}",
                    f"{100 * v['total_energy']:.1f}", f"{100 * v['total_s_time']:.1f}",
                    f"{100 * v['total_ku_time']:.1f}", f"{status} ({v['binding']})"]
            for c, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if c == 7 and v["status"] != "OK":
                    item.setForeground(QColor("#d6453d"))
                self.table_trk_faces.setItem(i, c, item)
        self.table_trk_sectors.setRowCount(len(trk["sectors"]))
        for i, s_ in enumerate(trk["sectors"]):
            c_ = s_["confirmation"]
            m = c_.get("margin_db")
            m_txt = "-" if m is None else (f"S {m[0]:g} / Ku {m[1]:g}" if isinstance(m, list) else f"{m:g}")
            vals = [s_["id"], s_["confirm_mode"] or "-", s_["reason"], f"{c_.get('success', 0):.3f}", m_txt,
                    f"{s_['false_alarms_per_rr']:.0f}", f"{c_.get('ku_looks_true', 0):.2f}"]
            for c, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if c == 2:
                    alts = "\n".join(f"{mm}: " + (f"mission max load {a['mission_max_load']:.3f}" if "mission_max_load" in a
                                                  else "-") + ("" if a["admissible"] else f" (not admissible: {a['why_not']})")
                                     for mm, a in s_["alternatives"].items())
                    item.setToolTip(alts)
                self.table_trk_sectors.setItem(i, c, item)

    def _fill_at_table(self, row: int) -> None:
        secs = self.result["sectors"]
        r = secs[row] if 0 <= row < len(secs) else None
        brackets = self.tracking_by_id[r["id"]]["at"] if r and r["id"] in self.tracking_by_id else []
        self.grp_at.setTitle(f"AT range brackets -- {r['id']}" if r else "AT range brackets (select a sector above)")
        self.table_at.setRowCount(len(brackets))
        for i, b in enumerate(brackets):
            # step 3.3: the operator's period held, or the longest tenable one (alert)
            held = ("yes" if b.get("rr_tenable", True) else
                    f"no, {b['rr_alert_s']:.3g} s" if b.get("rr_alert_s") else "no")
            vals = [f"{b['r_min_km']:g}-{b['r_max_km']:g}", f"{b['n_targets']:g}", f"{b['rr_s']:g}", held,
                    f"{b['angle_zone_deg']:g}", f"{b['range_acc_m']:g}", f"{b['vr_acc_mps']:g}",
                    f"{b['energy_per_update_J']:.3g}", f"{b['avg_power_kW']:.3g}", b["driver"],
                    f"{b.get('pointing_sigma_hpbw', 0.0):.2f}", f"{b.get('p_loss_per_update', 0.0):.2g}",
                    f"{b.get('init_looks') if b.get('init_looks') is not None else '-'}", b["wf"]]
            for c, val in enumerate(vals):
                self.table_at.setItem(i, c, QTableWidgetItem(val))

    def _fill_bin_table(self, row: int) -> None:
        secs = self.result["sectors"]
        r = secs[row] if 0 <= row < len(secs) else None
        bins = r.get("wf_by_bin", []) if r and r["status"] == "OK" else []
        self.grp_bins.setTitle(f"Waveforms by scan-angle bin -- {r['id']}" if r else
                               "Waveforms by scan-angle bin (select a sector above)")
        self.table_bins.setRowCount(len(bins))
        for i, b in enumerate(bins):
            w = b["wf"]
            vals = [f"{b['theta_lo_deg']:.0f}-{b['theta_hi_deg']:.0f}", f"{b['positions']:.0f}", w["name"],
                    w["integration"], w["tau_us"], w["n_pulses"], w["pri_ms"], f"{w['sig_bw_mhz']:.0f}", mo.tx_label(w),
                    w["dwell_ms"], b["range_km_at_bin_max"], f"{b['pulse_scale']:.2f}"]
            for c, val in enumerate(vals):
                self.table_bins.setItem(i, c, QTableWidgetItem(str(val)))

    # ------------------------------------------------------------------ export
    def _view_png(self) -> Optional[bytes]:
        """The 3D view as shown (the sphere or the global view), PNG; None when it cannot be read."""
        try:
            import io
            from PIL import Image
            sim = getattr(self.view, "_sim", None)
            plotter = sim.plotter if sim is not None and self.view._global_shown() else self.view.plotter
            img = plotter.screenshot(None, return_img=True)
            buf = io.BytesIO()
            Image.fromarray(img).save(buf, format="PNG", optimize=True)
            return buf.getvalue()
        except Exception:  # noqa: BLE001 -- no image rather than no report
            return None

    def export_report(self) -> None:
        """Step 5.5 C (user, 13 November 2026): the mission report, one self-contained HTML page (infra/report.py)."""
        ctx = self.report_context() if callable(getattr(self, "report_context", None)) else {}
        stem = os.path.splitext(os.path.basename(ctx.get("file") or "mission"))[0] or "mission"
        path, _ = QFileDialog.getSaveFileName(self, "Export the mission report", f"{stem}_report.html",
                                              "HTML (*.html)")
        if not path:
            return
        box = QMessageBox(self)
        box.setWindowTitle("Mission report")
        box.setText("Write the mission report (verdict, constraints and advice, volumes, faces, 3D view, profile).")
        cb = QCheckBox("Annex: every parameter of radar_system.toml (value, unit, status, source, date)")
        box.setCheckBox(cb)
        box.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel)
        if box.exec_() != QMessageBox.Ok:
            return
        from infra import report
        t_s = (self.mission.get("scenario_link") or {}).get("t_s")
        meta = {"file": ctx.get("file"), "t_s": t_s, "utc": ctx.get("utc"), "outdated": getattr(self, "outdated", False)}
        try:
            page = report.build_html(self.mission, self.result, meta, self._view_png(), ctx.get("profile"),
                                     params_annex=cb.isChecked())
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(page)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Mission report", f"Report failed: {exc}")
            return
        self.exported = True

    def export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export the result", "mission_report.json",
                                               "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(self.result, fh, indent=2, ensure_ascii=False)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Export", f"Export failed: {exc}")
            return
        self.exported = True

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export the summary", "mission_report.csv",
                                               "CSV (*.csv)")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["id", "status", "freq_ghz", "integration", "tau_us", "n_pulses", "n_wf",
                            "energy_pct_worst_face", "time_pct_worst_face",
                            "range_worst_km", "range_best_km", "rr_target_s", "rr_alone_s",
                            "rr_mission_s", "confirm_mode", "false_alarms_per_rr", "at_tracks", "at_kW", "flags"])
                for r in self.result["sectors"]:
                    if r["status"] != "OK":
                        w.writerow([r["id"], r["status"]] + [""] * 16 + [r.get("note", "")])
                        continue
                    t_ = self.tracking_by_id.get(r["id"], {"confirm_mode": "", "false_alarms_per_rr": "", "at": []})
                    wf_, rg = r["wf"], r["range_km"]
                    w.writerow([r["id"], r["status"], wf_["freq_ghz"], wf_["integration"], wf_["tau_us"],
                                wf_["n_pulses"], len(r.get("wf_set", [wf_])),
                                round(100 * self._sector_energy(r), 2), round(100 * self._sector_time(r), 2),
                                rg["at_worst_scan"], rg["at_best_scan"], r["rr_target_s"],
                                r["rr_alone_s"], r.get("rr_est_mission_s", r["rr_target_s"]),
                                t_["confirm_mode"], t_["false_alarms_per_rr"],
                                sum(b["n_targets"] for b in t_["at"]),
                                round(sum(b["avg_power_kW"] for b in t_["at"]), 2),
                                "; ".join(r.get("flags", []))])
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Export", f"Export failed: {exc}")
            return
        self.exported = True

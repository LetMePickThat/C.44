#!/usr/bin/env python3
"""RCS bubble -- 3D view of the RCS of a model around it, from the S1 results (VTK).

For every direction (az, el) of the regular grid a point is drawn at distance r from the centre of the model along
u (ship frame since 1 December 2026: (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ, ser.frame), r proportional to sigma_dB - view.floor_dbsm
(0 below), r = view.radius_at_top model diagonals at view.top_dbsm; colour = sigma (dBsm) on [floor, top]. Quantity
view.quantity (total = HH + VV + HV + VH), frequency view.frequency (band_mean: mean in m2 over the
frequencies of the band; band_center: its centre point; key F switches them in the window). The model (repaired mesh) is drawn
inside, in the same frame. Reference circles (view.ring_levels_dbsm) in the three principal planes (el 0, az 0 / 180
and az 90 / 270), labelled with their RCS: a point of the bubble in such a plane on a circle has that RCS.

Outputs (view.outputs): PNG captures <tool.out_dir>/<model>/<stage>/<model>_bubble_<band>_<view>.png (front = seen from the nose,
side = from az 90 (+X OBJ, face 0), top = from el 90 (+Y OBJ, face 90), three-quarter = from az 45, el 30) and an interactive window.
The PNGs of one object share one framing (user, 5 Dec 2026), whatever the band, view or stage: half-height = the largest
bubble radius of the object over every band and stage computed (object_frame_radius) x (1 + view.png_frame_margin).

  python s1_view.py MODEL [BAND ...] [--no-window | --window-only] [--stage S1|S2|S3]     (--no-window: PNG captures only, whatever view.outputs;
  in the window, key X exports the current free view as out/<stage>/<model>_bubble_<band>_free_<date>.png)
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import frame as F                        # noqa: E402
from ser.units import label as rcs_label, ticks as rcs_ticks  # noqa: E402
from ser.params import load                       # noqa: E402
from ser import outpaths as OP                    # noqa: E402
from ser.fonts import set_vtk as set_font         # noqa: E402

VIEWS = {"front": (0.0, 0.0), "side": (90.0, 0.0), "top": (0.0, 90.0), "three-quarter": (45.0, 30.0)}


def quantity_dbsm(P, S: np.ndarray) -> np.ndarray:
    q = P.get("view.quantity")
    if q == "total":
        s = 4 * np.pi * (np.abs(S) ** 2).sum(axis=(-2, -1))
    elif q in ("HH", "VV", "HV", "VH"):
        i, j = "HV".index(q[0]), "HV".index(q[1])
        s = 4 * np.pi * np.abs(S[..., i, j]) ** 2
    else:
        raise ValueError(f"{P.path}: view.quantity '{q}' unknown (total, HH, VV, HV, VH)")
    return 10 * np.log10(np.maximum(s, 1e-30))


KERNEL_SIGMA_DEG = float(1.0 / np.sqrt(2.0 * np.pi))   # 0.399 deg: a Gaussian of the area of a 1 deg cell (disc_mean)
REF_PRESETS = ("track", "detection")           # view.ref_preset: the values of the reference dots (key C)
FREQ_MODES = ("band_mean", "band_center")      # view.frequency: what the bubble shows (user, 1 Dec 2026)
STAGES = {"S1": "PO first bounce", "S2": "PO-SBR, up to 3 bounces", "S3": "PO-SBR + edges"}


FRAME_STAGES = ("S1", "S2", "S3")


def object_frame_radius(P, name: str) -> float:
    """Radius (m) that every bubble PNG of the object frames (user, 5 Dec 2026: one framing per object, the same for
    every band, view and stage): the largest bubble radius over every stage and band computed (the field the bubble
    shows, view.frequency, on the grid and the fine directions; the drawn bubble, cell means, is never larger), or the
    farthest point of the model from the centre if larger."""
    out = OP.root(P)
    lo, hi = float(P.get("view.floor_dbsm")), float(P.get("view.top_dbsm"))
    V = np.load(OP.mesh(out, name))["V"]
    diag = float(np.linalg.norm(V.max(0) - V.min(0)))
    rtop = float(P.get("view.radius_at_top")) * diag
    mode = P.get("view.frequency")
    R = 0.0
    for st in FRAME_STAGES:
        fn = OP.result(out, name, st)
        if not os.path.exists(fn):
            continue
        with np.load(fn) as z:
            R = max(R, float(np.max(np.linalg.norm(V - z["centre_obj_m"], axis=1))))
            for band in [b for b in P.bands() if f"S_{b}" in z.files]:
                ic = len(z[f"f_{band}_hz"]) // 2
                for key in (f"S_{band}", f"S_cone_{band}", f"S_peak_{band}"):
                    if key not in z.files or not z[key].size:
                        continue
                    lin = 10.0 ** (quantity_dbsm(P, z[key]) / 10.0)
                    db = 10.0 * np.log10(np.maximum(lin.mean(axis=-1) if mode == "band_mean" else lin[..., ic], 1e-30))
                    R = max(R, float(np.clip(db.max() - lo, 0.0, None) / (hi - lo) * rtop))
    return R


def take_stage(argv):
    """--stage S1 | S2 (default S1) -> (stage, remaining argv)."""
    if "--stage" in argv:
        i = argv.index("--stage")
        st = argv[i + 1] if i + 1 < len(argv) else ""
        if st not in STAGES:
            raise SystemExit(f"--stage must be one of {', '.join(STAGES)}")
        return st, argv[:i] + argv[i + 2:]
    return "S1", argv


def build(P, name: str, band: str, stage: str = "S1"):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    out = P.path_of("tool.out_dir")
    z = np.load(OP.result(out, name, stage))
    m = np.load(OP.mesh(out, name))
    mode = P.get("view.frequency")
    if mode not in FREQ_MODES:
        raise ValueError(f"{P.path}: view.frequency '{mode}' unknown ({', '.join(FREQ_MODES)})")
    f = z[f"f_{band}_hz"]
    ic = len(f) // 2
    # the two fields the bubble can show (user, 1 Dec 2026): the mean over every frequency of the band (in m2, the
    # expected RCS, interference dips smoothed) and the band centre alone; key F switches them in the window
    lin_raw = 10.0 ** (quantity_dbsm(P, z[f"S_{band}"]) / 10.0)        # (n_el, n_az, n_f), m2, the main grid
    # a model computed at a step finer than BUBBLE_STEP_DEG: the bubble on a coarser grid (cell means in m2; user,
    # 2 Dec 2026: millions of facets otherwise); the maps and the polar cuts keep the full step
    lin_raw, az_g, el_g = coarsen(lin_raw, np.asarray(z["az_deg"], float), np.asarray(z["el_deg"], float))
    # the fine directions (nose cone, side band; stored as 'cone' by the stages): in their zones each grid point takes
    # the mean in m2 of the fine samples weighted by a Gaussian of the area of a 1 deg cell (disc_mean; user, 1 Dec 2026: the
    # same sampling everywhere, the narrow nose and broadside lobes no longer depend on the place of the grid poles)
    lin_fine = 10.0 ** (quantity_dbsm(P, z[f"S_cone_{band}"]) / 10.0)  # (n_fine, n_f)
    U_fine = np.asarray(F.obj_vectors(F.basis(P), z["cone_az_deg"], z["cone_el_deg"])[0], float)
    if f"S_peak_{band}" in z.files and len(z[f"peak_az_deg_{band}"]):   # narrow-peak directions of the band (3 Dec 2026)
        lin_fine = np.concatenate([lin_fine, 10.0 ** (quantity_dbsm(P, z[f"S_peak_{band}"]) / 10.0)])
        U_fine = np.concatenate([U_fine, np.asarray(F.obj_vectors(F.basis(P), z[f"peak_az_deg_{band}"],
                                                                   z[f"peak_el_deg_{band}"])[0], float).reshape(-1, 3)])
    AZ0, EL0 = np.meshgrid(az_g, el_g)
    lin_f = disc_mean(P, lin_raw, lin_fine, F.obj_vectors(F.basis(P), AZ0, EL0)[0], U_fine)
    dbs = {"band_mean": 10.0 * np.log10(np.maximum(lin_f.mean(axis=-1), 1e-30)),
           "band_center": 10.0 * np.log10(np.maximum(lin_f[..., ic], 1e-30))}
    db = dbs[mode]                                                       # (n_el, n_az)
    lo, hi = float(P.get("view.floor_dbsm")), float(P.get("view.top_dbsm"))
    V = m["V"]
    diag = float(np.linalg.norm(V.max(0) - V.min(0)))
    rtop = float(P.get("view.radius_at_top")) * diag
    r = np.clip(db - lo, 0.0, None) / (hi - lo) * rtop
    AZ, EL = np.meshgrid(az_g, el_g)
    u = F.obj_vectors(F.basis(P), AZ, EL)[0]
    pts = z["centre_obj_m"] + r[..., None] * u
    ne, na = AZ.shape
    idx = np.arange(ne * na).reshape(ne, na)
    q = np.stack([idx[:-1, :], np.roll(idx[:-1, :], -1, 1), np.roll(idx[1:, :], -1, 1), idx[1:, :]], -1).reshape(-1, 4)
    def poly(points, cells, k):
        pd = vtk.vtkPolyData()
        p = vtk.vtkPoints()
        p.SetData(numpy_to_vtk(np.ascontiguousarray(points, np.float64), deep=True))
        pd.SetPoints(p)
        ca = vtk.vtkCellArray()
        ca.SetCells(len(cells), numpy_to_vtkIdTypeArray(np.hstack([np.full((len(cells), 1), k), cells]).astype(np.int64).ravel(), deep=True))
        pd.SetPolys(ca)
        return pd
    bub = poly(pts.reshape(-1, 3), q, 4)
    sc = numpy_to_vtk(np.ascontiguousarray(db.ravel(), np.float64), deep=True)
    sc.SetName("RCS (dBsm)")
    bub.GetPointData().SetScalars(sc)
    lut = vtk.vtkLookupTable()
    from s1_po import view_cmap
    cm = view_cmap(P)
    step = float(P.get("view.color_step_db"))
    n = int(round((hi - lo) / step)) if step > 0 else 256    # bands of color_step_db, or a continuous scale
    lut.SetNumberOfTableValues(n)
    lut.SetTableRange(lo, hi)
    lut.Build()
    for i in range(n):
        r_, g_, b_, _ = cm((i + 0.5) / n if step > 0 else i / (n - 1.0))
        lut.SetTableValue(i, r_, g_, b_, 1.0)
    bm = vtk.vtkPolyDataMapper()
    bm.SetInputData(bub)
    bm.SetLookupTable(lut)
    bm.SetScalarRange(lo, hi)
    bm.InterpolateScalarsBeforeMappingOn()           # colour from the interpolated dB (exact scale, crisp bands)
    ba = vtk.vtkActor()
    ba.SetMapper(bm)
    ba.GetProperty().SetInterpolationToGouraud()
    ba.GetProperty().SetOpacity(float(P.get("view.bubble_opacity")))
    ba.GetProperty().SetAmbient(0.55)                # soft, bright shading (no dark folds through the layers)
    ba.GetProperty().SetDiffuse(0.5)
    ba.GetProperty().SetSpecular(0.0)
    mm = vtk.vtkPolyDataMapper()
    mm.SetInputData(poly(V, m["T"], 3))
    ma = vtk.vtkActor()
    ma.SetMapper(mm)
    ma.GetProperty().SetColor(*[float(c) for c in P.get("view.model_rgb")])
    ma.GetProperty().SetAmbient(0.25)
    ma.GetProperty().SetDiffuse(0.75)
    ma.GetProperty().SetSpecular(0.35)
    ma.GetProperty().SetSpecularPower(25)
    edge_actors = []
    if P.get("view.model_edges"):                  # sharp edges and outline of the model drawn as lines
        fe = vtk.vtkFeatureEdges()
        fe.SetInputData(poly(V, m["T"], 3))
        fe.SetFeatureAngle(float(P.get("physics.sharp_edge_deg")))
        fe.BoundaryEdgesOn()
        fe.FeatureEdgesOn()
        fe.NonManifoldEdgesOff()
        fe.ManifoldEdgesOff()
        fe.ColoringOff()
        em = vtk.vtkPolyDataMapper()
        em.SetInputConnection(fe.GetOutputPort())
        em.ScalarVisibilityOff()
        ea = vtk.vtkActor()
        ea.SetMapper(em)
        ea.GetProperty().SetColor(*[float(c) for c in P.get("view.model_edge_rgb")])
        ea.GetProperty().LightingOff()
        ea.GetProperty().SetLineWidth(1.0)
        edge_actors.append(ea)
    bar = vtk.vtkScalarBarActor()
    bar.SetLookupTable(lut)
    # the bar's own title is centred over its whole box, which held an empty strip for tick labels (none drawn) at the
    # right of the bar: the bar is now flush with the right edge of the window, its box no wider than the bar, and
    # its title a text of its own, right-aligned on the bar (user, 1 Dec 2026: white space right of the scale)
    bar.SetTitle("")
    bar_title = vtk.vtkTextActor()
    bar_title.SetInput(f"{'Total RCS' if P.get('view.quantity') == 'total' else P.get('view.quantity')} (dBsm)")
    bar_title.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
    bar_title.SetPosition(1.0 - BAR_MARGIN, BAR_Y + BAR_H + BAR_TITLE_GAP)
    btp_ = bar_title.GetTextProperty()
    btp_.SetFontSize(BAR_TITLE_FS)
    btp_.SetColor(0.0, 0.0, 0.0)
    btp_.SetJustificationToRight()
    btp_.SetVerticalJustificationToBottom()
    set_font(btp_, P)
    for lev in rcs_ticks(P):                                                # dBsm with the m2 equivalent
        lut.SetAnnotation(float(lev), rcs_label(float(lev)))
    bar.SetDrawAnnotations(1)
    bar.SetDrawTickLabels(0)
    bar.SetAnnotationTextScaling(0)
    bar.SetTextPositionToSucceedScalarBar()          # vertical bar: labels on its left (inside the window)
    bar.SetUnconstrainedFontSize(True)
    bar.SetPosition(1.0 - BAR_MARGIN - BAR_W, BAR_Y)  # over the full-window scene, right side (user, 1 Dec 2026:
    bar.SetWidth(BAR_W)                              # the scene was cut at the edge of a separate bar strip)
    bar.SetHeight(BAR_H)
    bar.SetBarRatio(1.0)                             # the whole box is the bar (no tick label strip)
    def title_of(md):
        # no stage name (S1..S3, unclear to a reader outside the tool; user, 5 Dec 2026)
        return (f"{name}  |  {STAGES[stage]}  |  {band} band, " +
                (f"mean of {len(f)} frequencies {f[0] / 1e9:.3f}-{f[-1] / 1e9:.3f} GHz" if md == "band_mean"
                 else f"center {f[ic] / 1e9:.3f} GHz"))

    def shown_of(md):
        return (f"Shown: mean over the band ({len(f)} frequencies, in m²)" if md == "band_mean"
                else f"Shown: {f[ic] / 1e9:.3f} GHz (band center)")
    title = title_of(mode)
    # interactive window: the parameters at the top centre (user, 1 Dec 2026): model, computation, band; every
    # frequency computed in the band; the one the bubble shows (view.frequency)
    mhz = np.asarray(f, float) / 1e6                     # in MHz, whole numbers unless a value needs decimals
    dec = next((d for d in range(4) if np.allclose(np.round(mhz, d), mhz, atol=0.5 * 10.0 ** -(d + 1))), 3)
    header = []
    for k, text in enumerate((f"{name}, {stage} ({STAGES[stage]}), {band} band",
                              "Frequencies computed: [" + ", ".join(f"{v:.{dec}f}" for v in mhz) + "] MHz",
                              shown_of(mode))):
        a = vtk.vtkTextActor()
        a.SetInput(text)
        a.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        a.SetPosition(0.5, 1.0 - HEAD_TOP - k * HEAD_DY)
        tp = a.GetTextProperty()
        tp.SetFontSize(HEAD_FS[0] if k == 0 else HEAD_FS[1])
        tp.SetColor(0.0, 0.0, 0.0)
        tp.BoldOff()
        tp.ItalicOff()
        tp.SetJustificationToCentered()
        tp.SetVerticalJustificationToTop()
        set_font(tp, P)
        header.append(a)
    # reference circles in the three principal planes (user, 1 Dec 2026), each with its own colour: plane el = 0
    # (nose, az 90), plane az = 0 / 180 (nose, el 90) and plane az = 90 / 270 (az 90, el 90, normal to the nose; the
    # third plane of the polar cuts). The labels are billboards (always upright, facing the viewer) placed on their
    # circle per view (place_labels).
    Bm = F.basis(P)
    xs, ys, zs = Bm[:, 0], Bm[:, 1], Bm[:, 2]                  # nose, az 90, el 90 in the OBJ frame
    planes = [("el0", xs, ys, -ys, xs, P.get("view.ring_rgb_el0")),
              ("az0_180", xs, zs, -xs, zs, P.get("view.ring_rgb_az0")),
              ("az90_270", ys, zs, ys, zs, P.get("view.ring_rgb_az90"))]     # third plane (user, 1 Dec 2026)
    c0 = np.asarray(z["centre_obj_m"], float)
    rings, labels = [], []
    th = np.linspace(0, 2 * np.pi, 361)
    for _, a1, b1, tx, ty, rgb in planes:
        tz = np.cross(tx, ty)
        for lev in P.get("view.ring_levels_dbsm"):
            rr = (float(lev) - lo) / (hi - lo) * rtop
            if rr <= 0:
                continue
            pts = c0 + rr * (np.cos(th)[:, None] * a1 + np.sin(th)[:, None] * b1)
            pl = vtk.vtkPolyLineSource()
            pl.SetNumberOfPoints(len(pts))
            for k_, q in enumerate(pts):
                pl.SetPoint(k_, *q)
            pos = c0 + rr * (np.cos(np.radians(45)) * tx + np.sin(np.radians(45)) * ty)
            mp = vtk.vtkPolyDataMapper()
            mp.SetInputConnection(pl.GetOutputPort())
            act = vtk.vtkActor()
            act.SetMapper(mp)
            act.GetProperty().SetColor(*[float(c) for c in rgb])
            act.GetProperty().SetLineWidth(1.5)
            act.GetProperty().LightingOff()
            rings.append(act)
            lab = vtk.vtkBillboardTextActor3D()           # upright and facing the viewer, at its point of the circle
            lab.SetInput(rcs_label(float(lev)))
            lab.SetPosition(*pos)
            lab.GetTextProperty().SetColor(*[float(c) for c in rgb])
            lab.GetTextProperty().SetFontSize(13)
            lab.GetTextProperty().BoldOn()
            set_font(lab.GetTextProperty(), P)
            lab.circle = (c0, a1, b1, rr)                  # its circle: the label is placed per view (place_labels)
            labels.append(lab)
    # the 6 reference values on the bubble (user, 1 Dec 2026): a dot on the bubble at the grid point nearest to each
    # principal direction and, beside it, the MEAN RCS in a cone of view.ref_cone_deg around that direction over every
    # frequency of the band (user, 1 Dec 2026: one grid sample at one frequency sat in an interference dip, e.g. FR_B
    # 3 dB under FR at az 90 while higher around it): mean in m2 weighted by the solid angle of each grid point, shown
    # in dBsm (billboard on the top layer, always readable)
    from ser.units import m2
    refs, dots, sph_ij = [], [], []
    an = F.axis_names(P)
    lin = lin_f
    w = solid_angle_weights(el_g, len(az_g))                               # (n_el, 1)
    U = F.obj_vectors(F.basis(P), AZ, EL)[0]                               # (n_el, n_az, 3)
    # two presets of the dot values (user, 1 Dec 2026; key C in the window): track = mean in a cone of
    # view.ref_cone_deg (a track of a few seconds) of the disc means, detection = the exact direction (the computed
    # sample nearest to it, grid or fine: one detection sees a fixed aspect); each over the frequency field the bubble
    # shows (band mean or band center, key F: user, 1 Dec 2026)
    LIN = {"band_mean": lin.mean(axis=-1), "band_center": lin[..., ic]}    # (n_el, n_az), m2, disc means
    RAW = {"band_mean": (lin_raw.mean(axis=-1), lin_fine.mean(axis=-1)),
           "band_center": (lin_raw[..., ic], lin_fine[..., ic])}           # the samples themselves
    U_flat = U.reshape(-1, 3)
    nose_u = np.asarray(F.obj_vectors(F.basis(P), 0.0, 0.0)[0], float)
    hc_, hb_ = float(P.get("angles.nose_fine_half_deg")), float(P.get("angles.side_fine_half_deg"))
    cone_deg = float(P.get("view.ref_cone_deg"))

    def cone_mean(uu_, md):
        """Mean in m2 in the cone of view.ref_cone_deg around uu_: over the fine samples when the cone lies in a fine
        zone (evenly spread, equal weights), else over the disc means of the grid weighted by solid angle."""
        off_ = float(np.degrees(np.arccos(np.clip(uu_ @ nose_u, -1.0, 1.0))))
        if len(U_fine) and (off_ <= hc_ - cone_deg + 1e-6 or (hb_ > 0 and abs(off_ - 90.0) <= hb_ - cone_deg + 1e-6)):
            ins_ = (U_fine @ uu_) >= cone - 1e-12
            if ins_.any():
                return float(RAW[md][1][ins_].mean())
        ins_ = (U @ uu_) >= cone
        if not ins_.any():
            return nearest(uu_, md)
        return float((LIN[md][ins_] * w_full[ins_]).sum() / w_full[ins_].sum())

    def nearest(uu_, md):
        """The computed sample (grid or fine) nearest to the direction uu_, field md, m2."""
        g_, fn_ = RAW[md]
        kg, kf = int(np.argmax(U_flat @ uu_)), (int(np.argmax(U_fine @ uu_)) if len(U_fine) else -1)
        if kf >= 0 and float(U_fine[kf] @ uu_) > float(U_flat[kg] @ uu_):
            return float(fn_[kf])
        return float(g_.reshape(-1)[kg])
    w_full = np.broadcast_to(w, LIN["band_mean"].shape)
    preset = P.get("view.ref_preset")
    if preset not in REF_PRESETS:
        raise ValueError(f"{P.path}: view.ref_preset '{preset}' unknown ({', '.join(REF_PRESETS)})")
    cone = np.cos(np.radians(float(P.get("view.ref_cone_deg"))))
    for key, (a_, e_) in REF_DIRECTIONS.items():
        rname = an[key]                                # labelled by its OBJ axis (user, 1 Dec 2026)
        i = int(np.argmin(np.abs(el_g - e_)))
        j = int(np.argmin(np.abs(np.mod(az_g - a_ + 180.0, 360.0) - 180.0)))
        uu = np.asarray(F.obj_vectors(F.basis(P), a_, e_)[0], float)
        inside = (U @ uu) >= cone                                         # grid points within the cone
        ww = np.broadcast_to(w, inside.shape)[inside]
        vals = {}
        for md_, L_ in LIN.items():
            vals[("track", md_)] = float(10.0 * np.log10(max(cone_mean(uu, md_), 1e-30)))
            vals[("detection", md_)] = float(10.0 * np.log10(max(nearest(uu, md_), 1e-30)))
        v = vals[(preset, mode)]
        tip = c0 + float(r[i, j]) * uu
        sph = vtk.vtkSphereSource()
        sph_ij.append((sph, i, j, uu))
        sph.SetCenter(*tip)
        sph.SetRadius(0.003 * (rtop + diag))          # small, discreet mark (user, 1 Dec 2026)
        sph.SetThetaResolution(24)
        sph.SetPhiResolution(16)
        dm = vtk.vtkPolyDataMapper()
        dm.SetInputConnection(sph.GetOutputPort())
        da = vtk.vtkActor()
        da.SetMapper(dm)
        da.GetProperty().SetColor(0.25, 0.25, 0.25)
        da.GetProperty().LightingOff()
        da.u = uu
        dots.append(da)
        lab = vtk.vtkBillboardTextActor3D()
        lab.SetInput(f"{rname}: {v:+.1f} dBsm ({m2(v)})")
        lab.texts = {k_: f"{rname}: {x:+.1f} dBsm ({m2(x)})" for k_, x in vals.items()}   # by (preset, mode)
        lab.tip = tip                                  # placed per view beside its dot (place_refs)
        lab.SetPosition(*tip)
        tp = lab.GetTextProperty()
        tp.SetColor(0.0, 0.0, 0.0)
        tp.SetFontSize(13)
        set_font(tp, P)                                # the single font of the products (view.font)
        tp.SetJustificationToCentered()
        tp.SetVerticalJustificationToCentered()
        lab.u = uu
        lab.ij = (i, j)
        refs.append(lab)
    # the mesh itself (triangle edges of the repaired model), drawn over the bubble when view.model_style = mesh
    wm = vtk.vtkPolyDataMapper()
    wm.SetInputData(poly(V, m["T"], 3))
    wm.ScalarVisibilityOff()
    wa = vtk.vtkActor()
    wa.SetMapper(wm)
    wa.GetProperty().SetRepresentationToWireframe()
    wa.GetProperty().SetColor(*[float(c) for c in P.get("view.model_edge_rgb")])
    wa.GetProperty().LightingOff()
    wa.GetProperty().SetLineWidth(0.5)
    def set_mode(md, s_):
        """Show the other field: bubble points and colours, the dots on it, the header line and the PNG title."""
        d = dbs[md]
        rr = np.clip(d - lo, 0.0, None) / (hi - lo) * rtop
        P_ = bub.GetPoints()
        P_.SetData(numpy_to_vtk(np.ascontiguousarray((z["centre_obj_m"] + rr[..., None] * u).reshape(-1, 3),
                                                     np.float64), deep=True))
        P_.Modified()
        sc_ = numpy_to_vtk(np.ascontiguousarray(d.ravel(), np.float64), deep=True)
        sc_.SetName("RCS (dBsm)")
        bub.GetPointData().SetScalars(sc_)
        bub.Modified()
        for (sp, i_, j_, uu_), lb in zip(sph_ij, refs):
            tp_ = c0 + float(rr[i_, j_]) * uu_
            sp.SetCenter(*tp_)
            lb.tip = tp_
        header[2].SetInput(shown_of(md))
        for lb in refs:                                  # the dot values follow the frequency field
            lb.SetInput(lb.texts[(s_["preset"], md)])
        s_["title"], s_["mode"], s_["db"] = title_of(md), md, d

    def aspect_rcs(uu_, pr, md):
        """RCS seen from the direction uu_ (unit vector from the model toward the observer), as the dots: track =
        mean in the cone of view.ref_cone_deg (cone_mean), detection = the computed sample nearest to uu_;
        field md (band_mean / band_center)."""
        if pr == "track":
            return float(10.0 * np.log10(max(cone_mean(uu_, md), 1e-30)))
        return float(10.0 * np.log10(max(nearest(uu_, md), 1e-30)))

    def set_preset(pr, s_):
        for lb in refs:
            lb.SetInput(lb.texts[(pr, s_["mode"])])
        s_["preset"] = pr

    return dict(set_mode=set_mode, set_preset=set_preset, preset=preset, aspect_rcs=aspect_rcs, actors=[ba, ma] + edge_actors, edges=edge_actors, mesh=wa, rings=rings, labels=labels, refs=refs, dots=dots,
                bar=bar, bar_title=bar_title, header=header, title=title, f_band=f, mode=mode, lut=lut, lo=lo, hi=hi, db=db, centre=z["centre_obj_m"], size=rtop + diag)


# the 6 reference directions shown on the bubble, (az, el) in deg, keyed by their aspect role (ser.frame.axis_names
# gives their OBJ axis: nose +Z, az 90 +X = face 0, el 90 +Y = face 90 in the ship frame)
REF_DIRECTIONS = {"nose": (0.0, 0.0), "tail": (180.0, 0.0), "el90": (0.0, 90.0),
                  "el-90": (0.0, -90.0), "az270": (270.0, 0.0), "az90": (90.0, 0.0)}
HEAD_FS, HEAD_TOP, HEAD_DY = (16, 14), 0.015, 0.03     # interactive window, top centre: sizes (first line, others),
                                                      # gap to the top and line step (shares of the window height)
INFO_FS, INFO_RGB, INFO_X, INFO_Y0, INFO_DY = 14, (0.0, 0.0, 0.0), 10, 10, 22   # bottom-left lines of the window (px)
BAR_TITLE_GAP = 0.035   # interactive window: gap between the top of the colour bar and the bottom of its title (share
                        # of the window height), clear of the top value label centred on the bar's end (user, 1 Dec 2026)
BAR_W = 0.025           # interactive window: width of the colour bar, share of the window width (0.033 before
                        # the scale was reduced, user 1 Dec 2026)
BAR_FS, BAR_TITLE_FS = 12, 14   # its value labels and its title (14 and 18 before)
BAR_MARGIN = 0.015      # its gap to the right edge of the window
BAR_Y, BAR_H = 0.25, 0.50   # its bottom and height, shares of the window height (its title above); centred
                            # vertically, half the height (0.10, 0.78 before; user 1 Dec 2026)
SEEN_FS, SEEN_Y = 16, 0.15    # interactive window: the RCS seen from the viewer's aspect, bottom centre (size, height)
TRIAD_VIEWPORT = (0.78, 0.0, 1.0, 0.23)   # the axes triad, bottom right under the scale (user 1 Dec 2026: was top
                                          # left, under the title lines)
WINDOW_SHIFT = 0.0      # interactive window: the picture centred (user, 1 Dec 2026; was 0.27, moved left of a former
                        # colour bar strip): share of the half-width the picture is moved left by
WINDOW_ZOOM = 1.05      # interactive window: initial zoom after the reset (margin for the labels)
REF_HIDE_DEG = 30.0      # a direction within this angle of the line of sight points at the viewer: its label is hidden


BUBBLE_STEP_DEG = 1.0    # the bubble's grid is never finer than this (cell means in m2 of a finer computation)


def coarsen(lin: np.ndarray, az: np.ndarray, el: np.ndarray):
    """(lin, az, el) of the regular grid (n_el, n_az, ...) in m2 on a grid of k times its step, k the smallest integer
    with k * step >= BUBBLE_STEP_DEG (unchanged when the step is already as coarse): each coarse point at every k-th
    row and column takes the mean of the k x k fine cells around it (rows weighted by cos el, az wrapping round,
    the poles' rows alone)."""
    st = float(np.median(np.diff(el))) if len(el) > 1 else 180.0
    k = int(np.ceil(BUBBLE_STEP_DEG / st - 1e-9))
    if k <= 1:
        return lin, az, el
    ne, na = lin.shape[:2]
    ie, ia = np.arange(0, ne, k), np.arange(0, na, k)
    if ie[-1] != ne - 1:                                           # keep the +90 deg pole row
        ie = np.append(ie, ne - 1)
    h = k // 2
    wr = np.cos(np.radians(el))
    out = np.empty((len(ie), len(ia)) + lin.shape[2:])
    cols = (ia[:, None] + np.arange(-h, k - h)[None, :]) % na      # (n_coarse_az, k)
    for r, i0 in enumerate(ie):
        rows = np.arange(max(i0 - h, 0), min(i0 - h + k, ne)) if abs(abs(el[i0]) - 90.0) > 1e-9 else np.array([i0])
        ww = np.maximum(wr[rows], 1e-12)
        blk = (lin[rows] * ww.reshape((-1,) + (1,) * (lin.ndim - 1))).sum(0) / ww.sum()   # (n_az, ...): rows merged
        out[r] = blk[cols].mean(axis=1)
    return out, az[ia], el[ie]


def disc_mean(P, lin, lin_fine, U_grid, U_fine) -> np.ndarray:
    """lin (n_el, n_az, n_f) of the regular grid where the fine directions cover it (nose cone, side band): each grid
    point takes the mean in m2 of the fine samples around it, weighted by a Gaussian of KERNEL_SIGMA_DEG (the area of
    a 1 deg cell, 2 pi sigma^2 = 1 deg^2), the same everywhere (user, 1 Dec 2026: cell means were pole-dependent, the
    cells shrink near the grid poles; a sharp-edged disc still depended on how many lattice samples it caught). The
    fine samples are evenly spread (equal weights); grid points closer than 3 sigma to the edge of a fine zone keep
    their own sample."""
    if not len(lin_fine):
        return lin
    from scipy.spatial import cKDTree
    sig = np.radians(KERNEL_SIGMA_DEG)
    reach = 3.0 * KERNEL_SIGMA_DEG
    nose = np.asarray(F.obj_vectors(F.basis(P), 0.0, 0.0)[0], float)
    Ug = U_grid.reshape(-1, 3)
    off = np.degrees(np.arccos(np.clip(Ug @ nose, -1.0, 1.0)))
    hc, hb = float(P.get("angles.nose_fine_half_deg")), float(P.get("angles.side_fine_half_deg"))
    inside = (off <= hc - reach) | ((hb > 0) & (np.abs(off - 90.0) <= hb - reach))
    pts = np.flatnonzero(inside)
    out = lin.reshape(-1, lin.shape[-1]).copy()
    tree = cKDTree(U_fine)
    for k, nb in zip(pts, tree.query_ball_point(Ug[pts], 2.0 * np.sin(np.radians(reach) / 2.0))):
        if nb:
            ang = np.arccos(np.clip(U_fine[nb] @ Ug[k], -1.0, 1.0))
            w_ = np.exp(-0.5 * (ang / sig) ** 2)
            out[k] = (w_[:, None] * lin_fine[nb]).sum(axis=0) / w_.sum()
    return out.reshape(lin.shape)


def solid_angle_weights(el_deg: np.ndarray, n_az: int) -> np.ndarray:
    """Solid angle of each point of the regular az / el grid, (n_el, 1): cos(el) d_el d_az, and at a pole its cap of
    half a step shared by the n_az points of that row."""
    el = np.asarray(el_deg, float)
    de = np.radians(float(np.median(np.diff(el)))) if len(el) > 1 else np.pi
    w = np.cos(np.radians(el)) * de * (2.0 * np.pi / n_az)
    pole = np.isclose(np.abs(el), 90.0)
    w[pole] = 2.0 * np.pi * (1.0 - np.cos(0.5 * de)) / n_az
    return w[:, None]


def info_text(actor, line: int, P) -> None:
    """A bottom-left line of the interactive window (0 = the lowest): same font, size and colour for all."""
    tp = actor.GetTextProperty()
    tp.SetFontSize(INFO_FS)
    tp.SetColor(*INFO_RGB)
    tp.BoldOff()
    tp.ItalicOff()
    set_font(tp, P)
    actor.SetPosition(INFO_X, INFO_Y0 + line * INFO_DY)


def place_refs(s, cam) -> None:
    """Hide the reference values whose direction points (nearly) along the line of sight: they would sit on the
    satellite, over the opposite one."""
    fwd = np.array(cam.GetFocalPoint()) - np.array(cam.GetPosition())
    fwd /= np.linalg.norm(fwd)
    up = np.array(cam.GetViewUp(), float)
    up -= (up @ fwd) * fwd
    up /= np.linalg.norm(up)
    right = np.cross(fwd, up)
    for a in s["refs"] + s["dots"]:
        a.SetVisibility(bool(abs(float(a.u @ fwd)) < np.cos(np.radians(REF_HIDE_DEG))))
    for lb in s["refs"]:
        # beside its dot, on the far side from the satellite on screen: text anchored on the side facing the dot
        x, y = float(lb.u @ right), float(lb.u @ up)
        n = np.hypot(x, y) or 1.0
        lb.SetPosition(*(lb.tip + 0.03 * s["size"] * (x / n * right + y / n * up)))
        tp = lb.GetTextProperty()
        if abs(x) >= abs(y):
            tp.SetJustificationToLeft() if x > 0 else tp.SetJustificationToRight()
            tp.SetVerticalJustificationToCentered()
        else:
            tp.SetJustificationToCentered()
            tp.SetVerticalJustificationToBottom() if y > 0 else tp.SetVerticalJustificationToTop()


def place_labels(labels, cam) -> None:
    """Each circle label at the point of its circle that lies furthest toward the top right of the screen, so that the
    labels of concentric circles step apart with the radius whatever the view."""
    import numpy as _np
    fwd = _np.array(cam.GetFocalPoint()) - _np.array(cam.GetPosition())
    fwd /= _np.linalg.norm(fwd)
    up = _np.array(cam.GetViewUp(), float)
    up -= (up @ fwd) * fwd
    up /= _np.linalg.norm(up)
    right = _np.cross(fwd, up)
    d = (up + right) / _np.sqrt(2.0)
    for lb in labels:
        c0, a1, b1, rr = lb.circle
        # a plane seen nearly edge-on shows its circles as a line: its labels would pile up on it, hide them
        lb.SetVisibility(bool(abs(_np.cross(a1, b1) @ fwd) > 0.25))
        x, y = d @ a1, d @ b1
        if abs(x) + abs(y) < 1e-9:                         # plane seen edge-on along d: any point
            x, y = 1.0, 0.0
        n = _np.hypot(x, y)
        lb.SetPosition(*(c0 + rr * (x / n * a1 + y / n * b1)))


def grab(win, sc: int) -> np.ndarray:
    """The window rendered in tiles at sc x its size, as an (h, w, 3) uint8 array, top row first."""
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(win)
    w2i.SetScale(sc)
    w2i.ReadFrontBufferOff()
    w2i.Update()
    im = w2i.GetOutput()
    w, h, _ = im.GetDimensions()
    return vtk_to_numpy(im.GetPointData().GetScalars()).reshape(h, w, -1)[::-1, :, :3].copy()


def layout(P, h_px: int, w_px: int) -> dict:
    """Figure of the bubble PNG on the scale of the az / el maps (user, 1 Dec 2026): the same height
    (s1_po.MAP_FIGSIZE_IN) and dpi (view.map_dpi), the same text sizes in points (matplotlib defaults, as the maps),
    a colour bar as tall as the picture and 1/20 as wide (matplotlib's default for the maps). Sizes in inches."""
    import matplotlib
    from s1_po import MAP_FIGSIZE_IN
    fs = float(matplotlib.rcParams["font.size"])
    H, dpi = MAP_FIGSIZE_IN[1], int(P.get("view.map_dpi"))
    top, bottom, left = 0.5, 0.6, 0.15
    ax_h = H - top - bottom
    ax_w = ax_h * w_px / h_px
    cb_w = ax_h / 20.0
    gap = 0.3
    W = left + ax_w + gap + cb_w + 1.5
    return dict(H=H, W=W, dpi=dpi, fs=fs, fs_title=1.2 * fs, top=top, bottom=bottom, left=left, ax_h=ax_h, ax_w=ax_w,
                cb_w=cb_w, gap=gap, label_px=fs * dpi / 72.0, zoom=ax_h * dpi / h_px)


def compose(P, fn: str, arr: np.ndarray, s, sub: str) -> None:
    """PNG = the cropped 3D render + colour bar in dBsm with the m2 equivalent + title + caption, drawn by matplotlib
    on the scale of the az / el maps (layout)."""
    import textwrap
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ser.fonts import use_in_matplotlib
    use_in_matplotlib(P)                           # the single font of the products (view.font)
    from matplotlib.colors import ListedColormap, Normalize
    from matplotlib.cm import ScalarMappable
    L = layout(P, *arr.shape[:2])
    H, W = L["H"], L["W"]
    lut = s["lut"]
    cmap = ListedColormap([lut.GetTableValue(i)[:3] for i in range(lut.GetNumberOfTableValues())])
    fig = plt.figure(figsize=(W, H), dpi=L["dpi"])
    ax = fig.add_axes([L["left"] / W, L["bottom"] / H, L["ax_w"] / W, L["ax_h"] / H])
    ax.imshow(arr, interpolation="antialiased")
    ax.set_axis_off()
    cx = (L["left"] + L["ax_w"] + L["gap"]) / W
    cax = fig.add_axes([cx, L["bottom"] / H, L["cb_w"] / W, L["ax_h"] / H])
    cb = fig.colorbar(ScalarMappable(Normalize(s["lo"], s["hi"]), cmap), cax=cax)
    ticks = rcs_ticks(P)
    cb.set_ticks(ticks)
    cb.set_ticklabels([rcs_label(float(t), "\n") for t in ticks])        # as the maps
    q = P.get("view.quantity")
    cb.set_label(f"{'Total RCS (HH + VV + HV + VH)' if q == 'total' else q + ' RCS'} in dBsm (m² equivalent)")
    fig.text((L["left"] + L["ax_w"] / 2) / W, 1 - 0.12 / H, s["title"].replace("  |  ", ", "),
             ha="center", va="top", fontsize=L["fs_title"])
    chars = int((L["ax_w"] + 0.2) / (L["fs"] / 72.0 * 0.55))            # under the picture, clear of the colour bar
    lines = [t for part in sub.split("\n") for t in textwrap.wrap(part, chars)]
    fig.text(L["left"] / W, 0.08 / H, "\n".join(lines), ha="left", va="bottom", fontsize=L["fs"])
    tmp = fn[:-4] + ".tmp.png"
    fig.savefig(tmp, dpi=L["dpi"])
    plt.close(fig)
    replace_file(tmp, fn)


def replace_file(tmp: str, fn: str, tries: int = 20) -> None:
    """Move tmp onto fn, retrying while fn is held open by an image viewer (Windows locks open files)."""
    import time
    for k in range(tries):
        try:
            os.replace(tmp, fn)
            return
        except OSError:
            if k == tries - 1:
                raise SystemExit(f"{fn}: held open by another program (an image viewer?); close it and rerun. "
                                 f"The new picture is in {tmp}")
            time.sleep(0.5)


def main(argv):
    import vtk
    P = load()
    if not argv:
        print(__doc__)
        return 2
    outs = list(P.get("view.outputs"))
    if "--no-window" in argv:
        argv = [a for a in argv if a != "--no-window"]
        outs = [o for o in outs if o != "window"]
    if "--window-only" in argv:
        argv = [a for a in argv if a != "--window-only"]
        outs = ["window"]
    stage, argv = take_stage(argv)
    name, bands = argv[0], argv[1:]
    if not bands:                                    # every band computed for this stage
        with np.load(OP.result(OP.root(P), name, stage)) as z_:
            bands = [b for b in P.bands() if f"S_{b}" in z_]
    B = F.basis(P)
    frame_R = object_frame_radius(P, name) if "png" in outs else 0.0
    for band in bands:
        s = build(P, name, band, stage)
        ren = vtk.vtkRenderer()
        ren.SetBackground(1, 1, 1)
        ren.AddActor(s["actors"][0])                 # the bubble
        # the satellite and its edges on a layer above the bubble (same camera): always visible through it
        ren_top = vtk.vtkRenderer()
        ren_top.SetLayer(1)
        # every text on the screen and the colour bar on a third layer, over the bubble AND the model (user, 1 Dec 2026:
        # the model hid the bottom-left lines); not interactive: the mouse acts on the scene's camera
        ren_text = vtk.vtkRenderer()
        ren_text.SetLayer(2)
        ren_text.InteractiveOff()
        ren_top.SetActiveCamera(ren.GetActiveCamera())
        # the shared camera's near / far planes always from the bubble's scene: the mouse style resets them on the top
        # layer (the poked renderer), whose props are only the model and the reference dots, and the dots along the
        # line of sight are hidden (place_refs): seen near a principal axis, the bubble beyond the model's depth was
        # clipped, a hole through it (user, 1 Dec 2026). Reset before every frame, the bubble layer being drawn first.
        ren.AddObserver("StartEvent", lambda *_: ren.ResetCameraClippingRange())
        # the satellite either on the layer above the bubble (always visible) or inside the bubble's scene, where the
        # bubble in front of it hides it (view.model_on_top; user, 1 Dec 2026: try it behind the bubble)
        style = P.get("view.model_style")
        if style == "mesh":                             # no shaded model: its mesh drawn over the bubble (user, 1 Dec 2026)
            ren_top.AddActor(s["mesh"])
        elif style == "solid":
            on_top = bool(P.get("view.model_on_top"))
            ren_top.AddActor(s["actors"][1]) if on_top else ren.AddActor(s["actors"][1])
            for a in s["edges"]:                        # its edge lines always on top: the shape stays readable
                ren_top.AddActor(a)
        else:
            raise ValueError(f"{P.path}: view.model_style '{style}' unknown (solid, mesh)")
        for a in s["dots"] + s["refs"]:                 # reference dots and values always on top
            ren_top.AddActor(a)
        ren_text.AddViewProp(s["bar"])                   # colour bar over the scene, no strip of its own
        # length scale of the model, bottom left above the key lines (user, 3 Dec 2026; the bubble radius is in dB, not m)
        from ser import scale_bar
        sbar = scale_bar.install(ren_text, ren, x=INFO_X + 2, y=INFO_Y0 + 4 * INFO_DY + 8, font=lambda tp: set_font(tp, P))
        ren_text.AddViewProp(s["bar_title"])
        for a in s["header"]:
            ren_text.AddViewProp(a)
        s["bar"].GetTitleTextProperty().SetColor(0, 0, 0)
        s["bar"].GetLabelTextProperty().SetColor(0, 0, 0)
        s["bar"].GetAnnotationTextProperty().SetColor(0, 0, 0)
        s["bar"].GetAnnotationTextProperty().SetFontSize(BAR_FS)
        s["bar"].GetTitleTextProperty().SetFontSize(BAR_TITLE_FS)
        s["bar"].GetTitleTextProperty().ItalicOff()
        s["bar"].GetAnnotationTextProperty().ItalicOff()
        for tp in (s["bar"].GetTitleTextProperty(), s["bar"].GetLabelTextProperty(),
                   s["bar"].GetAnnotationTextProperty()):
            tp.BoldOff()                                # VTK's bar text is bold by default (user, 1 Dec 2026: not bold)
            set_font(tp, P)
        win = vtk.vtkRenderWindow()
        win.SetAlphaBitPlanes(1)
        win.SetMultiSamples(0)
        ren.SetUseDepthPeeling(1)
        ren.SetMaximumNumberOfPeels(12)
        ren.SetOcclusionRatio(0.0)
        ren.UseFXAAOn()
        win.SetNumberOfLayers(3)
        win.AddRenderer(ren)
        win.AddRenderer(ren_top)
        win.AddRenderer(ren_text)
        win.SetSize(1100, 900)
        win.SetWindowName(f"RCS bubble {name} {band}")
        if "window" not in outs:                         # PNGs only: rendered off screen, no window shown (user, 2 Dec 2026)
            win.SetOffScreenRendering(1)
        axes = vtk.vtkAxesActor()
        role = {ax_: k for k, ax_ in F.axis_names(P).items() if ax_[0] == "+"}
        role_txt = {"nose": "nose", "az90": "az 90", "el90": "el+90"}
        axes.SetXAxisLabelText(f"+X ({role_txt.get(role.get('+X'), '-' + role.get('+X', ''))})")
        axes.SetYAxisLabelText(f"+Y ({role_txt.get(role.get('+Y'), '-' + role.get('+Y', ''))})")
        axes.SetZAxisLabelText(f"+Z ({role_txt.get(role.get('+Z'), '-' + role.get('+Z', ''))})")
        # the triad labels in the font of the reference values (matplotlib's), upright, not bold, no shadow, black,
        # fixed size 13 instead of VTK's scaling to the widget (user, 1 Dec 2026)
        for cap in (axes.GetXAxisCaptionActor2D(), axes.GetYAxisCaptionActor2D(), axes.GetZAxisCaptionActor2D()):
            cap.GetTextActor().SetTextScaleModeToNone()
            tp = cap.GetCaptionTextProperty()
            set_font(tp, P)
            tp.SetFontSize(13)
            tp.BoldOff()
            tp.ItalicOff()
            tp.ShadowOff()
            tp.SetColor(0.0, 0.0, 0.0)
        iren = vtk.vtkRenderWindowInteractor()
        iren.SetRenderWindow(win)
        from ser.arcball import make_style
        iren.SetInteractorStyle(make_style(pivot=lambda: s["centre"]))            # rotation by displacement about the model centre (user, 1 then 2 Dec 2026)
        om = vtk.vtkOrientationMarkerWidget()
        om.SetOrientationMarker(axes)
        om.SetInteractor(iren)
        om.SetViewport(*TRIAD_VIEWPORT)
        om.SetEnabled(1)
        om.InteractiveOff()
        cam = ren.GetActiveCamera()
        cam.ParallelProjectionOn()          # no perspective: the reference circles read the outline exactly
        for fo in s["rings"]:
            ren.AddActor(fo)
        for lb in s["labels"]:
            ren.AddActor(lb)
        c = s["centre"]
        sc = int(P.get("view.png_scale"))
        # interactive window only, bottom left, the lines in one style (info_text; user, 1 Dec 2026; the model / stage /
        # band line moved to the top centre): how to export the free view (key X) and the projection (key P, parallel <->
        # perspective, the current view and its apparent size kept; the clickable button removed, user 1 Dec 2026)
        hint = vtk.vtkTextActor()
        hint.SetInput("X: export this view as a PNG")
        info_text(hint, 0, P)
        ren_text.AddViewProp(hint)
        btn = vtk.vtkTextActor()
        info_text(btn, 1, P)
        ren_text.AddViewProp(btn)

        fkey = vtk.vtkTextActor()                     # key F: band mean <-> band center (user, 1 Dec 2026)
        info_text(fkey, 2, P)
        ren_text.AddViewProp(fkey)
        ckey = vtk.vtkTextActor()                     # key C: dot values track <-> detection (user, 1 Dec 2026)
        info_text(ckey, 3, P)
        ren_text.AddViewProp(ckey)
        # interactive window only, bottom centre: the RCS the ship would see from the viewer's place (user, 1 Dec
        # 2026), per the dots' preset (track / detection), band mean; updated after each move and key
        seen = vtk.vtkTextActor()
        seen.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        seen.SetPosition(0.5, SEEN_Y)
        stp = seen.GetTextProperty()
        stp.SetFontSize(SEEN_FS)
        stp.SetColor(0.0, 0.0, 0.0)
        stp.BoldOff()
        stp.ItalicOff()
        stp.SetJustificationToCentered()
        stp.SetVerticalJustificationToBottom()
        set_font(stp, P)
        ren_text.AddViewProp(seen)
        from ser.units import m2 as m2_

        def update_seen() -> None:
            fp_, pos_ = np.array(cam.GetFocalPoint()), np.array(cam.GetPosition())
            if cam.GetParallelProjection():
                d_ = pos_ - fp_                             # every ray along the view direction
            else:
                d_ = pos_ - np.asarray(s["centre"], float)  # from the model's centre toward the eye
            d_ /= np.linalg.norm(d_) or 1.0
            a_az = float(np.degrees(np.arctan2(d_ @ B[:, 1], d_ @ B[:, 0])) % 360.0)
            a_el = float(np.degrees(np.arcsin(np.clip(d_ @ B[:, 2], -1.0, 1.0))))
            v_ = s["aspect_rcs"](d_, s["preset"], s["mode"])
            how = f"track {float(P.get('view.ref_cone_deg')):g}°" if s["preset"] == "track" else "detection"
            seen.SetInput(f"RCS from current aspect (Az {a_az:.0f}°, el {a_el:+.0f}°): {v_:+.1f} dBsm ({m2_(v_)}), "
                          f"{how}, {'band mean' if s['mode'] == 'band_mean' else 'band center'}")

        def btn_text() -> None:
            mode = "parallel" if cam.GetParallelProjection() else "perspective"
            btn.SetInput(f"P: switch the projection (now {mode})")
            fkey.SetInput(f"F: switch the frequency (now {'band mean' if s['mode'] == 'band_mean' else 'band center'})")
            ckey.SetInput("C: switch the dots (now " + (f"track, {float(P.get('view.ref_cone_deg')):g}° cone)"
                                                         if s["preset"] == "track" else "detection, exact direction)"))

        def png_mode(on: bool) -> None:
            """Switch the window between the interactive layout and the PNG layout (tiled render at
            view.png_scale, 2D overlays drawn by compose())."""
            k = sc if on else 1
            for fo in s["rings"]:
                fo.GetProperty().SetLineWidth(1.5 * k)      # tiles: keep the drawn width
            for ea in s["edges"]:
                ea.GetProperty().SetLineWidth(1.0 * k)
            om.SetEnabled(0 if on else 1)                   # 2D overlays do not survive tiled rendering
            if on:
                ren_text.RemoveViewProp(s["bar"])
                ren_text.RemoveViewProp(s["bar_title"])
                for a in s["header"]:
                    ren_text.RemoveViewProp(a)
                ren_text.RemoveViewProp(hint)
                ren_text.RemoveViewProp(btn)
                ren_text.RemoveViewProp(fkey)
                ren_text.RemoveViewProp(ckey)
                ren_text.RemoveViewProp(seen)
                for a in sbar:                              # interactive window only
                    ren_text.RemoveViewProp(a)
            else:
                for lb in s["labels"] + s["refs"]:
                    lb.GetTextProperty().SetFontSize(13)
                ren_text.AddViewProp(s["bar"])
                ren_text.AddViewProp(s["bar_title"])
                for a in s["header"]:
                    ren_text.AddViewProp(a)
                ren_text.AddViewProp(hint)
                ren_text.AddViewProp(btn)
                ren_text.AddViewProp(fkey)
                ren_text.AddViewProp(ckey)
                ren_text.AddViewProp(seen)
                for a in sbar:
                    ren_text.AddViewProp(a)
            cam.SetWindowCenter(0.0, 0.0) if on else cam.SetWindowCenter(WINDOW_SHIFT, 0.0)

        def render_png(fn: str, sub: str) -> None:
            """One PNG of the current camera, the whole (square) window: the framing of the object is fixed
            (frame_R), so no crop (user, 5 Dec 2026: one scale per object for every band, view and stage); the labels
            are sized to the maps' text size (layout), drawn, and composed."""
            w_, h_ = win.GetSize()
            L = layout(P, h_ * sc, w_ * sc)
            for lb in s["labels"] + s["refs"]:
                lb.GetTextProperty().SetFontSize(max(1, int(round(L["label_px"] / L["zoom"]))))
            place_labels(s["labels"], cam)
            place_refs(s, cam)
            win.Render()
            compose(P, fn, grab(win, sc), s, sub)

        an = F.axis_names(P)
        nf = len(s["f_band"])
        def dots_note() -> str:
            what = (f"within {float(P.get('view.ref_cone_deg')):g}° of the axis (track)" if s["preset"] == "track"
                    else "in the exact direction of the axis (detection)")
            freq = (f"over the {nf} frequencies of the band" if s["mode"] == "band_mean"
                    else f"at the band center ({s['f_band'][len(s['f_band']) // 2] / 1e9:.3f} GHz)")
            return (f"Dots: along the OBJ axes ({an['nose']} = nose; ship frame), value = mean total RCS {what} "
                    f"{freq}.")
        if "png" in outs:
            png_mode(True)
            win.SetSize(1300, 1000)                     # wider than tall: room for the values beside the bubble left and right (5 Dec 2026)
            for vname, (az, el) in VIEWS.items():
                u, _, v = F.obj_vectors(B, az, el)
                up = v if el < 89 else F.obj_vectors(B, 0.0, 0.0)[0]
                # fixed framing of the object, centred on its centre (user, 5 Dec 2026): the same scale in every
                # band, view and stage, whatever the size of this bubble
                cam.SetFocalPoint(*c)
                cam.SetPosition(*(c + 4.0 * max(s["size"], frame_R) * u))
                cam.SetViewUp(*up)
                cam.SetParallelScale(frame_R * (1.0 + float(P.get("view.png_frame_margin"))))
                ren.ResetCameraClippingRange()
                fn = OP.sfile(OP.root(P), name, stage, f"{name}_bubble_{band}_{vname}.png")
                sub = (f"View {vname}: from az {az:.0f}°, el {el:.0f}°; up = "
                       f"{an['nose'] + ' OBJ (nose)' if el >= 89 else an['el90'] + ' OBJ (el +90°)'}; parallel projection. " + dots_note())
                if s["rings"]:
                    sub += (f"\nCircles: blue in the plane el 0 (nose, {an['az90']} OBJ), red in the plane az 0/180 "
                            f"(nose, {an['el90']} OBJ), purple in the plane az 90/270 ({an['az90']}, {an['el90']} OBJ); "
                            "the bubble reads on them where it crosses their plane.")
                render_png(fn, sub)
                print(fn, flush=True)
            png_mode(False)
            win.SetSize(1100, 900)
        if "window" in outs:
            # the interactive window with MSAA (view.window_msaa): the model's sharp edges and the dense mesh no longer
            # jagged (user, 1 Dec 2026: less sharp than the GUI preview; FXAA could not rebuild sub-pixel lines). VTK
            # then draws the translucent bubble with OIT instead of depth peeling (approximate blending of its layers);
            # the fixed-view PNGs above keep depth peeling (no MSAA). A change of samples needs a new GL context.
            msaa = int(P.get("view.window_msaa"))
            if msaa != win.GetMultiSamples():
                win.Finalize()
                win.SetMultiSamples(msaa)
            u, _, v = F.obj_vectors(B, *VIEWS["three-quarter"])
            cam.SetFocalPoint(*c)
            cam.SetPosition(*(c + 4.0 * s["size"] * u))
            cam.SetViewUp(*v)
            ren.ResetCamera()
            cam.Zoom(WINDOW_ZOOM)                       # the whole bubble and its labels inside the window
            cam.SetWindowCenter(WINDOW_SHIFT, 0.0)      # picture shifted left, clear of the colour bar
            place_labels(s["labels"], cam)
            place_refs(s, cam)
            iren.AddObserver("EndInteractionEvent", lambda *_: (place_labels(s["labels"], cam), place_refs(s, cam),
                                                                update_seen(), win.Render()))

            def export_free(*_):
                """Key X: the current free view as a PNG of the same layout as the fixed views (user, 1 Dec 2026)."""
                if iren.GetKeySym() not in ("x", "X"):
                    return
                d = np.array(cam.GetPosition()) - np.array(cam.GetFocalPoint())
                d /= np.linalg.norm(d)
                x_, y_, z_ = float(d @ B[:, 0]), float(d @ B[:, 1]), float(d @ B[:, 2])
                az = float(np.degrees(np.arctan2(y_, x_)) % 360.0)
                el = float(np.degrees(np.arcsin(np.clip(z_, -1.0, 1.0))))
                stamp_ = time.strftime("%Y%m%d-%H%M%S")
                fn = OP.sfile(OP.root(P), name, stage, f"{name}_bubble_{band}_free_{stamp_}.png")
                proj = "parallel" if cam.GetParallelProjection() else "perspective"
                sub = f"Free view: from az {az:.0f}°, el {el:.0f}°; {proj} projection. " + dots_note()
                png_mode(True)
                render_png(fn, sub)
                png_mode(False)
                place_labels(s["labels"], cam)
                place_refs(s, cam)
                hint.SetInput(f"X: export this view as a PNG  --  saved {os.path.basename(fn)}")
                win.Render()
                print(fn, flush=True)

            iren.AddObserver("KeyPressEvent", export_free)

            def switch_projection() -> None:
                """Parallel <-> perspective, same direction and focal point; the apparent size at the focal point kept
                (parallel half-height = distance x tan(view angle / 2))."""
                fp = np.array(cam.GetFocalPoint())
                d = np.array(cam.GetPosition()) - fp
                dist = float(np.linalg.norm(d))
                t = float(np.tan(np.radians(cam.GetViewAngle() / 2.0)))
                if cam.GetParallelProjection():
                    cam.SetPosition(*(fp + d / dist * cam.GetParallelScale() / t))
                    cam.ParallelProjectionOff()
                else:
                    cam.SetParallelScale(dist * t)
                    cam.ParallelProjectionOn()
                ren.ResetCameraClippingRange()
                btn_text()
                update_seen()
                place_labels(s["labels"], cam)
                place_refs(s, cam)
                win.Render()

            def on_key_p(obj, _ev):
                """Key P: switch the projection; key F: band mean <-> band center; key C: dots track <-> detection.
                VTK's own P (pick and outline a prop), F (fly to the picked point) and C (camera mode) are blocked."""
                k = iren.GetKeySym()
                if k in ("p", "P"):
                    obj.GetCommand(key_id).SetAbortFlag(1)
                    switch_projection()
                elif k in ("c", "C"):                       # VTK's own C (camera mode) blocked
                    obj.GetCommand(key_id).SetAbortFlag(1)
                    s["set_preset"]("detection" if s["preset"] == "track" else "track", s)
                    update_seen()
                    btn_text()
                    place_refs(s, cam)
                    win.Render()
                elif k in ("f", "F"):
                    obj.GetCommand(key_id).SetAbortFlag(1)
                    s["set_mode"]("band_center" if s["mode"] == "band_mean" else "band_mean", s)
                    update_seen()
                    btn_text()
                    place_labels(s["labels"], cam)
                    place_refs(s, cam)
                    ren.ResetCameraClippingRange()
                    win.Render()

            key_id = iren.AddObserver("CharEvent", on_key_p, 1.0)
            proj0 = P.get("view.window_projection")      # the window opens in this projection (user, 1 Dec 2026)
            if proj0 not in ("perspective", "parallel"):
                raise ValueError(f"{P.path}: view.window_projection '{proj0}' unknown (perspective, parallel)")
            if (proj0 == "perspective") == bool(cam.GetParallelProjection()):
                switch_projection()                       # same view, same apparent size
            btn_text()
            update_seen()
            win.Render()
            iren.Initialize()
            iren.Start()
        win.Finalize()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

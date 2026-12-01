#!/usr/bin/env python3
"""RCS bubble -- 3D view of the RCS of a model around it, from the S1 results (VTK).

For every direction (az, el) of the regular grid a point is drawn at distance r from the centre of the model along
u (ship frame since 1 December 2026: (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ, ser.frame), r proportional to sigma_dB - view.floor_dbsm
(0 below), r = view.radius_at_top model diagonals at view.top_dbsm; colour = sigma (dBsm) on [floor, top]. Quantity
view.quantity (total = HH + VV + HV + VH), frequency view.frequency (band centre). The model (repaired mesh) is drawn
inside, in the same frame. Reference circles (view.ring_levels_dbsm) in the three principal planes (el 0, az 0 / 180
and az 90 / 270), labelled with their RCS: a point of the bubble in such a plane on a circle has that RCS.

Outputs (view.outputs): PNG captures <tool.out_dir>/S1/<model>_bubble_<band>_<view>.png (front = seen from the nose,
side = from az 90 (+X OBJ, face 0), top = from el 90 (+Y OBJ, face 90), three-quarter = from az 45, el 30) and an interactive window.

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


STAGES = {"S1": "PO first bounce", "S2": "PO-SBR, up to 3 bounces", "S3": "PO-SBR + edges"}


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
    z = np.load(os.path.join(out, stage, f"{name}_{stage}.npz"))
    m = np.load(os.path.join(out, "S0", f"{name}_mesh.npz"))
    if P.get("view.frequency") != "band_centre":
        raise ValueError(f"{P.path}: view.frequency '{P.get('view.frequency')}' unknown (only 'band_centre')")
    f = z[f"f_{band}_hz"]
    ic = len(f) // 2
    db = quantity_dbsm(P, z[f"S_{band}"][:, :, ic])                     # (n_el, n_az)
    lo, hi = float(P.get("view.floor_dbsm")), float(P.get("view.top_dbsm"))
    V = m["V"]
    diag = float(np.linalg.norm(V.max(0) - V.min(0)))
    rtop = float(P.get("view.radius_at_top")) * diag
    r = np.clip(db - lo, 0.0, None) / (hi - lo) * rtop
    AZ, EL = np.meshgrid(z["az_deg"], z["el_deg"])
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
    bar.SetTitle(f"{'Total RCS' if P.get('view.quantity') == 'total' else P.get('view.quantity')} (dBsm)")
    for lev in rcs_ticks(P):                                                # dBsm with the m2 equivalent
        lut.SetAnnotation(float(lev), rcs_label(float(lev)))
    bar.SetDrawAnnotations(1)
    bar.SetDrawTickLabels(0)
    bar.SetAnnotationTextScaling(0)
    bar.SetTextPositionToSucceedScalarBar()          # vertical bar: labels on its left (inside the window)
    bar.SetUnconstrainedFontSize(True)
    bar.SetPosition(0.80, 0.10)                      # over the full-window scene, right side (user, 1 Dec 2026:
    bar.SetWidth(0.18)                               # the scene was cut at the edge of a separate bar strip)
    bar.SetHeight(0.80)
    bar.SetBarRatio(0.18)
    txt = vtk.vtkTextActor()
    title = f"{name}  |  {stage} ({STAGES[stage]})  |  {band} {f[ic] / 1e9:.3f} GHz"
    txt.SetInput(title)
    txt.GetTextProperty().SetFontSize(16)
    txt.SetPosition(10, 10)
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
            lab.circle = (c0, a1, b1, rr)                  # its circle: the label is placed per view (place_labels)
            labels.append(lab)
    # the 6 reference values on the bubble (user, 1 Dec 2026): RCS of the grid point nearest to each principal
    # direction, a dot on the bubble there and its value beside it (billboard on the top layer, always readable)
    from ser.units import m2
    refs, dots = [], []
    an = F.axis_names(P)
    for key, (a_, e_) in REF_DIRECTIONS.items():
        rname = an[key]                                # labelled by its OBJ axis (user, 1 Dec 2026)
        i = int(np.argmin(np.abs(z["el_deg"] - e_)))
        j = int(np.argmin(np.abs(np.mod(z["az_deg"] - a_ + 180.0, 360.0) - 180.0)))
        v = float(db[i, j])
        uu = np.asarray(F.obj_vectors(F.basis(P), a_, e_)[0], float)
        tip = c0 + float(r[i, j]) * uu
        sph = vtk.vtkSphereSource()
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
        lab.tip = tip                                  # placed per view beside its dot (place_refs)
        lab.SetPosition(*tip)
        tp = lab.GetTextProperty()
        tp.SetColor(0.0, 0.0, 0.0)
        tp.SetFontSize(13)
        tp.SetFontFamily(vtk.VTK_FONT_FILE)            # the font of the rest of the picture (matplotlib's)
        tp.SetFontFile(mpl_font_file())
        tp.SetJustificationToCentered()
        tp.SetVerticalJustificationToCentered()
        lab.u = uu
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
    return dict(actors=[ba, ma] + edge_actors, edges=edge_actors, mesh=wa, rings=rings, labels=labels, refs=refs, dots=dots,
                bar=bar, txt=txt, title=title, lut=lut, lo=lo, hi=hi, db=db, centre=z["centre_obj_m"], size=rtop + diag)


# the 6 reference directions shown on the bubble, (az, el) in deg, keyed by their aspect role (ser.frame.axis_names
# gives their OBJ axis: nose +Z, az 90 +X = face 0, el 90 +Y = face 90 in the ship frame)
REF_DIRECTIONS = {"nose": (0.0, 0.0), "tail": (180.0, 0.0), "el90": (0.0, 90.0),
                  "el-90": (0.0, -90.0), "az270": (270.0, 0.0), "az90": (90.0, 0.0)}
WINDOW_SHIFT = 0.27     # interactive window: the picture moved left by this share of the half-width (colour bar)
WINDOW_ZOOM = 1.05      # interactive window: initial zoom after the reset (margin for the labels)
REF_HIDE_DEG = 30.0      # a direction within this angle of the line of sight points at the viewer: its label is hidden


def mpl_font_file() -> str:
    """The TrueType file of matplotlib's default font, so that the 3D labels match the title, caption and colour bar."""
    from matplotlib import font_manager, rcParams
    return font_manager.findfont(font_manager.FontProperties(family=rcParams["font.family"]))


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


def crop_box(arr: np.ndarray, margin: float = 0.02):
    """(r0, r1, c0, c1) of the drawn (non-white) part of the render, plus a margin of the larger side."""
    ink = arr.min(axis=-1) < 245
    rows, cols = np.flatnonzero(ink.any(1)), np.flatnonzero(ink.any(0))
    if not len(rows):
        return 0, arr.shape[0], 0, arr.shape[1]
    m = int(margin * max(arr.shape[:2]))
    return (max(rows[0] - m, 0), min(rows[-1] + 1 + m, arr.shape[0]),
            max(cols[0] - m, 0), min(cols[-1] + 1 + m, arr.shape[1]))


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
    name, bands = argv[0], argv[1:] or list(P.bands())
    B = F.basis(P)
    for band in bands:
        s = build(P, name, band, stage)
        ren = vtk.vtkRenderer()
        ren.SetBackground(1, 1, 1)
        ren.AddActor(s["actors"][0])                 # the bubble
        # the satellite and its edges on a layer above the bubble (same camera): always visible through it
        ren_top = vtk.vtkRenderer()
        ren_top.SetLayer(1)
        ren_top.SetActiveCamera(ren.GetActiveCamera())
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
        ren_top.AddViewProp(s["bar"])                   # colour bar over the scene, no strip of its own
        s["txt"].GetTextProperty().SetColor(0, 0, 0)
        ren.AddViewProp(s["txt"])
        s["bar"].GetTitleTextProperty().SetColor(0, 0, 0)
        s["bar"].GetLabelTextProperty().SetColor(0, 0, 0)
        s["bar"].GetAnnotationTextProperty().SetColor(0, 0, 0)
        s["bar"].GetAnnotationTextProperty().SetFontSize(14)
        s["bar"].GetTitleTextProperty().SetFontSize(18)
        s["bar"].GetTitleTextProperty().ItalicOff()
        s["bar"].GetAnnotationTextProperty().ItalicOff()
        for tp in (s["bar"].GetTitleTextProperty(), s["bar"].GetLabelTextProperty(),
                   s["bar"].GetAnnotationTextProperty()):
            tp.BoldOff()                                # VTK's bar text is bold by default (user, 1 Dec 2026: not bold)
        win = vtk.vtkRenderWindow()
        win.SetAlphaBitPlanes(1)
        win.SetMultiSamples(0)
        ren.SetUseDepthPeeling(1)
        ren.SetMaximumNumberOfPeels(12)
        ren.SetOcclusionRatio(0.0)
        ren.UseFXAAOn()
        win.SetNumberOfLayers(2)
        win.AddRenderer(ren)
        win.AddRenderer(ren_top)
        win.SetSize(1100, 900)
        win.SetWindowName(f"RCS bubble {name} {band}")
        axes = vtk.vtkAxesActor()
        role = {ax_: k for k, ax_ in F.axis_names(P).items() if ax_[0] == "+"}
        role_txt = {"nose": "nose", "az90": "az 90", "el90": "el+90"}
        axes.SetXAxisLabelText(f"+X ({role_txt.get(role.get('+X'), '-' + role.get('+X', ''))})")
        axes.SetYAxisLabelText(f"+Y ({role_txt.get(role.get('+Y'), '-' + role.get('+Y', ''))})")
        axes.SetZAxisLabelText(f"+Z ({role_txt.get(role.get('+Z'), '-' + role.get('+Z', ''))})")
        iren = vtk.vtkRenderWindowInteractor()
        iren.SetRenderWindow(win)
        iren.SetInteractorStyle(vtk.vtkInteractorStyleTrackballCamera())
        om = vtk.vtkOrientationMarkerWidget()
        om.SetOrientationMarker(axes)
        om.SetInteractor(iren)
        om.SetViewport(0.0, 0.75, 0.22, 1.0)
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
        hint = vtk.vtkTextActor()                       # interactive window only: how to export the free view
        hint.SetInput("X: export this view as a PNG")
        hint.GetTextProperty().SetFontSize(14)
        hint.GetTextProperty().SetColor(0.2, 0.2, 0.2)
        hint.SetPosition(10, 34)
        ren.AddViewProp(hint)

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
                ren_top.RemoveViewProp(s["bar"])
                ren.RemoveViewProp(s["txt"])
                ren.RemoveViewProp(hint)
            else:
                for lb in s["labels"] + s["refs"]:
                    lb.GetTextProperty().SetFontSize(13)
                ren_top.AddViewProp(s["bar"])
                ren.AddViewProp(s["txt"])
                ren.AddViewProp(hint)
            cam.SetWindowCenter(0.0, 0.0) if on else cam.SetWindowCenter(WINDOW_SHIFT, 0.0)

        def render_png(fn: str, sub: str) -> None:
            """One PNG of the current camera: pass 1 without the labels gives the crop, hence the zoom of the
            render in the PNG; the labels are then sized to the maps' text size (layout), drawn, and composed."""
            for lb in s["labels"] + s["refs"]:
                lb.SetVisibility(False)
            win.Render()
            r0, r1, c0_, c1 = crop_box(grab(win, sc))
            L = layout(P, r1 - r0, c1 - c0_)
            for lb in s["labels"] + s["refs"]:
                lb.GetTextProperty().SetFontSize(max(1, int(round(L["label_px"] / L["zoom"]))))
            place_labels(s["labels"], cam)
            place_refs(s, cam)
            win.Render()
            img = grab(win, sc)
            r0, r1, c0_, c1 = crop_box(img)                 # the labels may reach past the bubble
            compose(P, fn, img[r0:r1, c0_:c1], s, sub)

        an = F.axis_names(P)
        dots_note = f"Dots: total RCS along the OBJ axes ({an['nose']} = nose; ship frame)."
        if "png" in outs:
            png_mode(True)
            win.SetSize(1000, 1000)
            for vname, (az, el) in VIEWS.items():
                u, _, v = F.obj_vectors(B, az, el)
                up = v if el < 89 else F.obj_vectors(B, 0.0, 0.0)[0]
                cam.SetFocalPoint(*c)
                cam.SetPosition(*(c + 4.0 * s["size"] * u))
                cam.SetViewUp(*up)
                ren.ResetCameraClippingRange()
                ren.ResetCamera()
                fn = os.path.join(P.path_of("tool.out_dir"), stage, f"{name}_bubble_{band}_{vname}.png")
                sub = (f"View {vname}: from az {az:.0f}°, el {el:.0f}°; up = "
                       f"{an['nose'] + ' OBJ (nose)' if el >= 89 else an['el90'] + ' OBJ (el +90°)'}; parallel projection. " + dots_note)
                if s["rings"]:
                    sub += (f"\nCircles: blue in the plane el 0 (nose, {an['az90']} OBJ), red in the plane az 0/180 "
                            f"(nose, {an['el90']} OBJ), purple in the plane az 90/270 ({an['az90']}, {an['el90']} OBJ); "
                            "the bubble reads on them where it crosses their plane.")
                render_png(fn, sub)
                print(fn, flush=True)
            png_mode(False)
            win.SetSize(1100, 900)
        if "window" in outs:
            u, _, v = F.obj_vectors(B, *VIEWS["three-quarter"])
            cam.SetFocalPoint(*c)
            cam.SetPosition(*(c + 4.0 * s["size"] * u))
            cam.SetViewUp(*v)
            ren.ResetCamera()
            cam.Zoom(WINDOW_ZOOM)                       # the whole bubble and its labels inside the window
            cam.SetWindowCenter(WINDOW_SHIFT, 0.0)      # picture shifted left, clear of the colour bar
            place_labels(s["labels"], cam)
            place_refs(s, cam)
            iren.AddObserver("EndInteractionEvent", lambda *_: (place_labels(s["labels"], cam), place_refs(s, cam), win.Render()))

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
                fn = os.path.join(P.path_of("tool.out_dir"), stage, f"{name}_bubble_{band}_free_{stamp_}.png")
                sub = f"Free view: from az {az:.0f}°, el {el:.0f}°; parallel projection. " + dots_note
                png_mode(True)
                render_png(fn, sub)
                png_mode(False)
                place_labels(s["labels"], cam)
                place_refs(s, cam)
                hint.SetInput(f"X: export this view as a PNG  --  saved {os.path.basename(fn)}")
                win.Render()
                print(fn, flush=True)

            iren.AddObserver("KeyPressEvent", export_free)
            win.Render()
            iren.Initialize()
            iren.Start()
        win.Finalize()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

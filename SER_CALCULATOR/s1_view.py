#!/usr/bin/env python3
"""RCS bubble -- 3D view of the RCS of a model around it, from the S1 results (VTK).

For every direction (az, el) of the regular grid a point is drawn at distance r from the centre of the model along
u (convention of 30 November 2026: (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ), r proportional to sigma_dB - view.floor_dbsm
(0 below), r = view.radius_at_top model diagonals at view.top_dbsm; colour = sigma (dBsm) on [floor, top]. Quantity
view.quantity (total = HH + VV + HV + VH), frequency view.frequency (band centre). The model (repaired mesh) is drawn
inside, in the same frame. Reference circles (view.ring_levels_dbsm) face the camera and carry their RCS: a point of the
bubble on a circle has that RCS.

Outputs (view.outputs): PNG captures <tool.out_dir>/S1/<model>_bubble_<band>_<view>.png (front = seen from the nose,
side = from +Z OBJ, top = from +X OBJ, three-quarter = from az 45, el 30) and an interactive window.

  python s1_view.py MODEL [BAND ...] [--no-window | --window-only] [--stage S1|S2|S3]     (--no-window: PNG captures only, whatever view.outputs)
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import frame as F                        # noqa: E402
from ser.units import label as rcs_label          # noqa: E402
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
    lut.SetHueRange(0.667, 0.0)
    lut.SetTableRange(lo, hi)
    lut.Build()
    bm = vtk.vtkPolyDataMapper()
    bm.SetInputData(bub)
    bm.SetLookupTable(lut)
    bm.SetScalarRange(lo, hi)
    ba = vtk.vtkActor()
    ba.SetMapper(bm)
    ba.GetProperty().SetInterpolationToGouraud()
    ba.GetProperty().SetOpacity(float(P.get("view.bubble_opacity")))
    mm = vtk.vtkPolyDataMapper()
    mm.SetInputData(poly(V, m["T"], 3))
    ma = vtk.vtkActor()
    ma.SetMapper(mm)
    ma.GetProperty().SetColor(0.80, 0.52, 0.13)
    bar = vtk.vtkScalarBarActor()
    bar.SetLookupTable(lut)
    bar.SetTitle(f"{'Total RCS' if P.get('view.quantity') == 'total' else P.get('view.quantity')} (dBsm)")
    for lev in np.arange(np.ceil(lo / 10) * 10, hi + 1e-9, 10.0):          # dBsm with the m2 equivalent
        lut.SetAnnotation(float(lev), rcs_label(float(lev)))
    bar.SetDrawAnnotations(1)
    bar.SetDrawTickLabels(0)
    bar.SetAnnotationTextScaling(0)
    bar.SetTextPositionToPrecedeScalarBar()          # vertical bar: labels on its right
    bar.SetUnconstrainedFontSize(True)
    bar.SetPosition(0.04, 0.16)                      # in its own viewport (right strip of the window)
    bar.SetWidth(0.92)
    bar.SetHeight(0.68)
    bar.SetBarRatio(0.16)
    txt = vtk.vtkTextActor()
    title = f"{name}  |  {stage} ({STAGES[stage]})  |  {band} {f[ic] / 1e9:.3f} GHz"
    txt.SetInput(title)
    txt.GetTextProperty().SetFontSize(16)
    txt.SetPosition(10, 10)
    rings = []
    for lev in P.get("view.ring_levels_dbsm"):
        rr = (float(lev) - lo) / (hi - lo) * rtop
        if rr <= 0:
            continue
        circ = vtk.vtkRegularPolygonSource()
        circ.SetNumberOfSides(180)
        circ.SetRadius(rr)
        circ.GeneratePolygonOff()
        txt3 = vtk.vtkVectorText()
        txt3.SetText(rcs_label(float(lev), unit="m2"))
        tt = vtk.vtkTransform()
        tt.Translate(rr * 0.72, rr * 0.72, 0)
        tt.Scale(0.035 * diag, 0.035 * diag, 0.035 * diag)
        tf = vtk.vtkTransformPolyDataFilter()
        tf.SetInputConnection(txt3.GetOutputPort())
        tf.SetTransform(tt)
        app = vtk.vtkAppendPolyData()
        app.AddInputConnection(circ.GetOutputPort())
        app.AddInputConnection(tf.GetOutputPort())
        mp = vtk.vtkPolyDataMapper()
        mp.SetInputConnection(app.GetOutputPort())
        fo = vtk.vtkFollower()
        fo.SetMapper(mp)
        fo.SetPosition(*z["centre_obj_m"])
        fo.GetProperty().SetColor(0.15, 0.15, 0.2)
        fo.GetProperty().SetLineWidth(1.5)
        fo.GetProperty().LightingOff()
        rings.append(fo)
    return dict(actors=[ba, ma], rings=rings, bar=bar, txt=txt, title=title, lut=lut, lo=lo, hi=hi, centre=z["centre_obj_m"], size=rtop + diag)


def compose(P, fn: str, image, s, sub: str) -> None:
    """PNG = the 3D render (VTK image) + colour bar in dBsm with the m2 equivalent + title, drawn by matplotlib."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap, Normalize
    from matplotlib.cm import ScalarMappable
    from vtk.util.numpy_support import vtk_to_numpy
    w, h, _ = image.GetDimensions()
    arr = vtk_to_numpy(image.GetPointData().GetScalars()).reshape(h, w, -1)[::-1, :, :3]
    lut = s["lut"]
    cmap = ListedColormap([lut.GetTableValue(i)[:3] for i in range(lut.GetNumberOfTableValues())])
    dpi = 200
    fig = plt.figure(figsize=(w / dpi * 1.22, h / dpi * 1.08), dpi=dpi)
    ax = fig.add_axes([0.0, 0.06, 0.80, 0.88])
    ax.imshow(arr)
    ax.set_axis_off()
    cax = fig.add_axes([0.83, 0.18, 0.025, 0.64])
    cb = fig.colorbar(ScalarMappable(Normalize(s["lo"], s["hi"]), cmap), cax=cax)
    ticks = np.arange(np.ceil(s["lo"] / 10) * 10, s["hi"] + 1e-9, 10.0)
    cb.set_ticks(ticks)
    cb.set_ticklabels([rcs_label(float(t)) for t in ticks], fontsize=9)
    q = P.get("view.quantity")
    cb.set_label(f"{'Total RCS (HH + VV + HV + VH)' if q == 'total' else q + ' RCS'} in dBsm (m² equivalent)", fontsize=10)
    fig.text(0.01, 0.965, s["title"].replace("  |  ", ",  "), fontsize=12, weight="bold")
    fig.text(0.01, 0.02, sub, fontsize=8.5)
    fig.savefig(fn, dpi=dpi)
    plt.close(fig)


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
        for a in s["actors"]:
            ren.AddActor(a)
        ren.SetViewport(0.0, 0.0, 0.78, 1.0)
        ren_bar = vtk.vtkRenderer()
        ren_bar.SetViewport(0.78, 0.0, 1.0, 1.0)
        ren_bar.SetBackground(1, 1, 1)
        ren_bar.AddViewProp(s["bar"])
        s["txt"].GetTextProperty().SetColor(0, 0, 0)
        ren.AddViewProp(s["txt"])
        s["bar"].GetTitleTextProperty().SetColor(0, 0, 0)
        s["bar"].GetLabelTextProperty().SetColor(0, 0, 0)
        s["bar"].GetAnnotationTextProperty().SetColor(0, 0, 0)
        s["bar"].GetAnnotationTextProperty().SetFontSize(14)
        s["bar"].GetTitleTextProperty().SetFontSize(18)
        s["bar"].GetTitleTextProperty().ItalicOff()
        s["bar"].GetAnnotationTextProperty().ItalicOff()
        win = vtk.vtkRenderWindow()
        win.SetAlphaBitPlanes(1)
        win.SetMultiSamples(0)
        ren.SetUseDepthPeeling(1)
        ren.SetMaximumNumberOfPeels(12)
        ren.SetOcclusionRatio(0.0)
        ren.UseFXAAOn()
        win.AddRenderer(ren)
        win.AddRenderer(ren_bar)
        win.SetSize(1100, 900)
        win.SetWindowName(f"RCS bubble {name} {band}")
        axes = vtk.vtkAxesActor()
        axes.SetXAxisLabelText("+X (el+90)")
        axes.SetYAxisLabelText("+Y (nose)")
        axes.SetZAxisLabelText("+Z (az 90)")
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
            fo.SetCamera(cam)
            ren.AddActor(fo)
        c = s["centre"]
        if "png" in outs:
            sc = int(P.get("view.png_scale"))
            for fo in s["rings"]:
                fo.GetProperty().SetLineWidth(1.5 * sc)     # tiles: keep the drawn width
            om.SetEnabled(0)                    # 2D overlays do not survive tiled rendering: drawn by compose()
            win.RemoveRenderer(ren_bar)
            ren.RemoveViewProp(s["txt"])
            ren.SetViewport(0.0, 0.0, 1.0, 1.0)
            win.SetSize(1000, 1000)
            for vname, (az, el) in VIEWS.items():
                u, _, v = F.obj_vectors(B, az, el)
                up = v if el < 89 else F.obj_vectors(B, 0.0, 0.0)[0]
                cam.SetFocalPoint(*c)
                cam.SetPosition(*(c + 4.0 * s["size"] * u))
                cam.SetViewUp(*up)
                ren.ResetCameraClippingRange()
                ren.ResetCamera()
                win.Render()
                w2i = vtk.vtkWindowToImageFilter()
                w2i.SetInput(win)
                w2i.SetScale(sc)
                w2i.ReadFrontBufferOff()
                w2i.Update()
                fn = os.path.join(P.path_of("tool.out_dir"), stage, f"{name}_bubble_{band}_{vname}.png")
                sub = (f"view {vname}: from az {az:.0f}°, el {el:.0f}°; up = "
                       f"{'+Y OBJ (nose)' if el >= 89 else '+X OBJ (el +90°)'}; parallel projection. "
                       "Circles: RCS of the outline of the bubble in the plane facing the viewer.")
                compose(P, fn, w2i.GetOutput(), s, sub)
                print(fn, flush=True)
            for fo in s["rings"]:
                fo.GetProperty().SetLineWidth(1.5)
            win.SetSize(1100, 900)
            ren.SetViewport(0.0, 0.0, 0.78, 1.0)
            win.AddRenderer(ren_bar)
            ren.AddViewProp(s["txt"])
            om.SetEnabled(1)
        if "window" in outs:
            u, _, v = F.obj_vectors(B, *VIEWS["three-quarter"])
            cam.SetFocalPoint(*c)
            cam.SetPosition(*(c + 4.0 * s["size"] * u))
            cam.SetViewUp(*v)
            ren.ResetCamera()
            win.Render()
            iren.Initialize()
            iren.Start()
        win.Finalize()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

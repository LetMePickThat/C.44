"""EDGE2_GPU -- double diffraction from edge to edge along a common face, monostatic (step S3, option B of the user,
30 November 2026), on the GPU (NVIDIA Warp).

Mechanism: the incident wave diffracts at piece a of an edge into a wave grazing along a face F of that edge; the
grazing wave reaches piece b of another edge of the same face side and diffracts back toward the radar. Keller's
wedge coefficients (ser.edge_gpu) at both ends, the grazing incidence at b counted half (incident + reflected waves
coincide), hard polarisation only (H along the edges: the soft grazing field vanishes on the face; its slope term is
not modelled). With the conventions of ser.edge_gpu (element scattering E_out = (l / 2 pi) d_h (E_in . h_in) h_out,
h = k x s, s = edge direction normal to the propagation k):

  S_qp += (l_a / 2 pi)(l_b / 2 pi) d_h^a(graz_a, phi_a) (1/2) d_h^b(phi_b, graz_b) / R_ab
          (q . h_out_b)(h_out_a . h_in_b)(p . h_in_a) sinc(k l_a (u + r).t_a / 2) sinc(k l_b (u - r).t_b / 2)
          exp(j k (u.r_a + u.r_b - R_ab))

summed over the ordered pairs (a, b) of pieces sharing a face side (both orders: reciprocity), r = (r_b - r_a) / R_ab,
both pieces visible from the radar, r leaving a along the face and reaching b along the face (within 5 deg), the
straight path on the same planar face (checked at 1/4, 1/2, 3/4), pairs closer than max(longer piece, r_min) left out
(r_min = physics.edge_pair_min_lambda wavelengths: the spherical wave of a piece does not hold nearer), and a pair
left out at a frequency when either end lies in the transition zone of a shadow / reflection boundary (angular
distance below sqrt(2 / kR)), where Keller's coefficients are infinite (a uniform theory would be needed). Normalisation checked analytically against the 2D strip (stationary phase of
the sum along two long parallel edges gives (L / 4 pi^2) sqrt(lambda / w) |d_a d_b / 2|, the 2D GTD result).
"""
from __future__ import annotations

import time

import numpy as np

import warp as wp

wp.config.quiet = True
wp.init()

PAIRS_PER_THREAD = 2048
_MAX_PART_BYTES = 1.0e9


@wp.func
def _hard(phi: float, phip: float, al: float):
    pi = 3.14159265358979
    nn = al / pi
    cn = wp.cos(pi / nn)
    a0 = wp.sin(pi / nn) / nn
    d1 = cn - wp.cos((phi - phip) / nn)
    d2 = cn - wp.cos((phi + phip) / nn)
    if wp.abs(d1) < 1.0e-3:
        d1 = wp.sign(d1) * 1.0e-3 + 1.0e-12
    if wp.abs(d2) < 1.0e-3:
        d2 = wp.sign(d2) * 1.0e-3 + 1.0e-12
    return a0 * (1.0 / d1 + 1.0 / d2)


@wp.func
def _sb_dist(phi: float, phip: float, al: float):
    """Angular distance to the nearest shadow / reflection boundary of the wedge (where Keller's terms are infinite)."""
    pi = 3.14159265358979
    p2 = 2.0 * al
    dmin = float(10.0)
    for s in range(2):
        x = phi - phip
        if s == 1:
            x = phi + phip
        for sg in range(2):
            y = x - pi
            if sg == 1:
                y = x + pi
            y = y - p2 * wp.floor(y / p2 + 0.5)
            dmin = wp.min(dmin, wp.abs(y))
    return dmin


@wp.func
def _angle(d: wp.vec3, t: wp.vec3, e1: wp.vec3, y1: wp.vec3):
    dp = d - wp.dot(d, t) * t
    a = wp.atan2(wp.dot(dp, y1), wp.dot(dp, e1))
    if a < 0.0:
        a = a + 6.28318530717959
    return a


@wp.kernel
def _vis_kernel(mesh: wp.uint64, U: wp.array(dtype=wp.vec3), MID: wp.array(dtype=wp.vec3), TT: wp.array(dtype=wp.vec3),
                E1: wp.array(dtype=wp.vec3), Y1: wp.array(dtype=wp.vec3), ALPHA: wp.array(dtype=float), R: float,
                eps: float, vis: wp.array(dtype=wp.int8, ndim=2), phi_out: wp.array(dtype=float, ndim=2)):
    i, j = wp.tid()
    u = U[i]
    t = TT[j]
    vis[i, j] = wp.int8(0)
    if 1.0 - wp.dot(u, t) * wp.dot(u, t) > 1.0e-6:
        al = ALPHA[j]
        phi = _angle(u, t, E1[j], Y1[j])
        phi_out[i, j] = phi
        if phi < al - 1.0e-6:
            bis = wp.cos(0.5 * al) * E1[j] + wp.sin(0.5 * al) * Y1[j]
            q = wp.mesh_query_ray(mesh, MID[j] + eps * bis, u, 4.0 * R)
            if not q.result:
                vis[i, j] = wp.int8(1)


@wp.kernel
def _pair_kernel(U: wp.array(dtype=wp.vec3), HV: wp.array(dtype=wp.vec3), VV: wp.array(dtype=wp.vec3),
                 MID: wp.array(dtype=wp.vec3), TT: wp.array(dtype=wp.vec3), E1: wp.array(dtype=wp.vec3),
                 Y1: wp.array(dtype=wp.vec3), LEN: wp.array(dtype=float), ALPHA: wp.array(dtype=float),
                 PA: wp.array(dtype=int), PB: wp.array(dtype=int), GA: wp.array(dtype=float), GB: wp.array(dtype=float),
                 npair: int, vis: wp.array(dtype=wp.int8, ndim=2), phi: wp.array(dtype=float, ndim=2),
                 k: wp.array(dtype=float), nf: int, rmin: float, ok: wp.array(dtype=wp.int8),
                 part: wp.array(dtype=wp.float64, ndim=3), nused: wp.array(dtype=int, ndim=2)):
    i, blk = wp.tid()
    u = U[i]
    hq = HV[i]
    vq = VV[i]
    pi = 3.14159265358979
    tol = 0.0873                                    # 5 deg
    for s in range(nf * 8):
        part[i, blk, s] = wp.float64(0.0)
    cnt = int(0)
    for jj in range(PAIRS_PER_THREAD):
        p = blk * PAIRS_PER_THREAD + jj
        if p < npair:
            a = PA[p]
            b = PB[p]
            if ok[p] == wp.int8(1) and vis[i, a] == wp.int8(1) and vis[i, b] == wp.int8(1):
                rv = MID[b] - MID[a]
                Rab = wp.length(rv)
                la = LEN[a]
                lb = LEN[b]
                if Rab > wp.max(wp.max(la, lb), rmin):
                    r = rv / Rab
                    ta = TT[a]
                    tb = TT[b]
                    ga = GA[p]
                    gb = GB[p]
                    # r leaves a along its face, -r reaches b along its face
                    oa = _angle(r, ta, E1[a], Y1[a])
                    ob = _angle(-r, tb, E1[b], Y1[b])
                    da = wp.min(wp.abs(oa - ga), 6.28318530717959 - wp.abs(oa - ga))
                    db = wp.min(wp.abs(ob - gb), 6.28318530717959 - wp.abs(ob - gb))
                    if da < tol and db < tol and (1.0 - wp.dot(r, ta) * wp.dot(r, ta)) > 1.0e-6 and (1.0 - wp.dot(r, tb) * wp.dot(r, tb)) > 1.0e-6:
                        cnt += 1
                        dA = _hard(ga, phi[i, a], ALPHA[a])
                        dB = 0.5 * _hard(phi[i, b], gb, ALPHA[b])
                        sbA = _sb_dist(ga, phi[i, a], ALPHA[a])
                        sbB = _sb_dist(phi[i, b], gb, ALPHA[b])
                        sia = wp.normalize(ta - wp.dot(ta, u) * u)
                        hia = wp.cross(-u, sia)
                        soa = wp.normalize(ta - wp.dot(ta, r) * r)
                        hoa = wp.cross(r, soa)
                        sib = wp.normalize(tb - wp.dot(tb, r) * r)
                        hib = wp.cross(r, sib)
                        sob = wp.normalize(tb - wp.dot(tb, u) * u)
                        hob = wp.cross(u, sob)
                        mid = wp.dot(hoa, hib)
                        cHH = wp.dot(hq, hob) * mid * wp.dot(hq, hia)
                        cHV = wp.dot(hq, hob) * mid * wp.dot(vq, hia)
                        cVH = wp.dot(vq, hob) * mid * wp.dot(hq, hia)
                        cVV = wp.dot(vq, hob) * mid * wp.dot(vq, hia)
                        base = la * lb / (4.0 * pi * pi) * dA * dB / Rab
                        xa0 = 0.5 * la * wp.dot(u + r, ta)
                        xb0 = 0.5 * lb * wp.dot(u - r, tb)
                        ph0 = wp.dot(u, MID[a]) + wp.dot(u, MID[b]) - Rab
                        for f in range(nf):
                            kk = k[f]
                            xa = kk * xa0
                            xb = kk * xb0
                            s1 = float(1.0)
                            s2 = float(1.0)
                            if wp.abs(xa) > 1.0e-6:
                                s1 = wp.sin(xa) / xa
                            if wp.abs(xb) > 1.0e-6:
                                s2 = wp.sin(xb) / xb
                            # inside the transition zone of a shadow / reflection boundary (width sqrt(2 / kR))
                            # Keller's coefficients do not hold: the pair is left out at this frequency
                            zw = wp.sqrt(2.0 / (kk * Rab))
                            amp = base * s1 * s2
                            if sbA < zw or sbB < zw:
                                amp = 0.0
                            ph = kk * ph0
                            cr = amp * wp.cos(ph)
                            ci = amp * wp.sin(ph)
                            o = f * 8
                            part[i, blk, o + 0] = part[i, blk, o + 0] + wp.float64(cHH * cr)
                            part[i, blk, o + 1] = part[i, blk, o + 1] + wp.float64(cHH * ci)
                            part[i, blk, o + 2] = part[i, blk, o + 2] + wp.float64(cHV * cr)
                            part[i, blk, o + 3] = part[i, blk, o + 3] + wp.float64(cHV * ci)
                            part[i, blk, o + 4] = part[i, blk, o + 4] + wp.float64(cVH * cr)
                            part[i, blk, o + 5] = part[i, blk, o + 5] + wp.float64(cVH * ci)
                            part[i, blk, o + 6] = part[i, blk, o + 6] + wp.float64(cVV * cr)
                            part[i, blk, o + 7] = part[i, blk, o + 7] + wp.float64(cVV * ci)
    nused[i, blk] = cnt


@wp.kernel
def _geom_kernel(MID: wp.array(dtype=wp.vec3), TT: wp.array(dtype=wp.vec3), E1: wp.array(dtype=wp.vec3),
                 Y1: wp.array(dtype=wp.vec3), LEN: wp.array(dtype=float), PA: wp.array(dtype=int),
                 PB: wp.array(dtype=int), GA: wp.array(dtype=float), GB: wp.array(dtype=float),
                 ok: wp.array(dtype=wp.int8), rmin: float, valid: wp.array(dtype=wp.int8),
                 BASE: wp.array(dtype=float), XAR: wp.array(dtype=float), XBR: wp.array(dtype=float),
                 RAB: wp.array(dtype=float)):
    """The part of a pair that does not depend on the direction (speed, user 3 Dec 2026): the tests of _pair_kernel
    on the path (on the face, length, leaving a and reaching b along the face, pieces not along the path) and the
    factors l_a l_b (h_out_a . h_in_b) / (4 pi^2 R_ab), l_a (r . t_a) / 2, -l_b (r . t_b) / 2, R_ab."""
    p = wp.tid()
    valid[p] = wp.int8(0)
    a = PA[p]
    b = PB[p]
    if ok[p] == wp.int8(1):
        rv = MID[b] - MID[a]
        Rab = wp.length(rv)
        la = LEN[a]
        lb = LEN[b]
        if Rab > wp.max(wp.max(la, lb), rmin):
            r = rv / Rab
            ta = TT[a]
            tb = TT[b]
            tol = 0.0873                                # 5 deg
            oa = _angle(r, ta, E1[a], Y1[a])
            ob = _angle(-r, tb, E1[b], Y1[b])
            da = wp.min(wp.abs(oa - GA[p]), 6.28318530717959 - wp.abs(oa - GA[p]))
            db = wp.min(wp.abs(ob - GB[p]), 6.28318530717959 - wp.abs(ob - GB[p]))
            if da < tol and db < tol and (1.0 - wp.dot(r, ta) * wp.dot(r, ta)) > 1.0e-6 and (1.0 - wp.dot(r, tb) * wp.dot(r, tb)) > 1.0e-6:
                soa = wp.normalize(ta - wp.dot(ta, r) * r)
                hoa = wp.cross(r, soa)
                sib = wp.normalize(tb - wp.dot(tb, r) * r)
                hib = wp.cross(r, sib)
                pi = 3.14159265358979
                valid[p] = wp.int8(1)
                BASE[p] = la * lb / (4.0 * pi * pi) * wp.dot(hoa, hib) / Rab
                XAR[p] = 0.5 * la * wp.dot(r, ta)
                XBR[p] = -0.5 * lb * wp.dot(r, tb)
                RAB[p] = Rab


@wp.kernel
def _pair_fast_kernel(U: wp.array(dtype=wp.vec3), HV: wp.array(dtype=wp.vec3), VV: wp.array(dtype=wp.vec3),
                      MID: wp.array(dtype=wp.vec3), TT: wp.array(dtype=wp.vec3), LEN: wp.array(dtype=float),
                      ALPHA: wp.array(dtype=float), PA: wp.array(dtype=int), PB: wp.array(dtype=int),
                      GA: wp.array(dtype=float), GB: wp.array(dtype=float), BASE: wp.array(dtype=float),
                      XAR: wp.array(dtype=float), XBR: wp.array(dtype=float), RAB: wp.array(dtype=float),
                      npair: int, vis: wp.array(dtype=wp.int8, ndim=2), phi: wp.array(dtype=float, ndim=2),
                      k: wp.array(dtype=float), nf: int, uni: int, dk: float,
                      part: wp.array(dtype=wp.float64, ndim=3), nused: wp.array(dtype=int, ndim=2)):
    """_pair_kernel on the pairs kept by _geom_kernel (same sums): the direction-free factors read, and for evenly
    spaced frequencies (uni = 1) the sines and cosines of the two sinc arguments and of the phase taken at the first
    frequency, then turned by the step dk (as the SBR kernel); the transition-zone test as k < 2 / (R_ab sb^2)."""
    i, blk = wp.tid()
    u = U[i]
    hq = HV[i]
    vq = VV[i]
    for s in range(nf * 8):
        part[i, blk, s] = wp.float64(0.0)
    cnt = int(0)
    for jj in range(PAIRS_PER_THREAD):
        p = blk * PAIRS_PER_THREAD + jj
        if p < npair:
            a = PA[p]
            b = PB[p]
            if vis[i, a] == wp.int8(1) and vis[i, b] == wp.int8(1):
                cnt += 1
                ga = GA[p]
                gb = GB[p]
                ta = TT[a]
                tb = TT[b]
                dA = _hard(ga, phi[i, a], ALPHA[a])
                dB = 0.5 * _hard(phi[i, b], gb, ALPHA[b])
                sbm = wp.min(_sb_dist(ga, phi[i, a], ALPHA[a]), _sb_dist(phi[i, b], gb, ALPHA[b]))
                Rab = RAB[p]
                kth = 2.0 / (Rab * wp.max(sbm * sbm, 1.0e-30))     # sb < sqrt(2 / kR)  <=>  k < kth
                sia = wp.normalize(ta - wp.dot(ta, u) * u)
                hia = wp.cross(-u, sia)
                sob = wp.normalize(tb - wp.dot(tb, u) * u)
                hob = wp.cross(u, sob)
                cHH = wp.dot(hq, hob) * wp.dot(hq, hia)
                cHV = wp.dot(hq, hob) * wp.dot(vq, hia)
                cVH = wp.dot(vq, hob) * wp.dot(hq, hia)
                cVV = wp.dot(vq, hob) * wp.dot(vq, hia)
                base = BASE[p] * dA * dB
                xa0 = 0.5 * LEN[a] * wp.dot(u, ta) + XAR[p]
                xb0 = 0.5 * LEN[b] * wp.dot(u, tb) + XBR[p]
                ph0 = wp.dot(u, MID[a]) + wp.dot(u, MID[b]) - Rab
                k0 = k[0]
                ca = wp.cos(k0 * xa0)
                sa = wp.sin(k0 * xa0)
                cb = wp.cos(k0 * xb0)
                sb = wp.sin(k0 * xb0)
                cp = wp.cos(k0 * ph0)
                sp_ = wp.sin(k0 * ph0)
                cda = wp.cos(dk * xa0)
                sda = wp.sin(dk * xa0)
                cdb = wp.cos(dk * xb0)
                sdb = wp.sin(dk * xb0)
                cdp = wp.cos(dk * ph0)
                sdp = wp.sin(dk * ph0)
                for f in range(nf):
                    kk = k[f]
                    xa = kk * xa0
                    xb = kk * xb0
                    s1 = float(1.0)
                    s2 = float(1.0)
                    cph = float(0.0)
                    sph = float(0.0)
                    if uni == 1:
                        if wp.abs(xa) > 1.0e-6:
                            s1 = sa / xa
                        if wp.abs(xb) > 1.0e-6:
                            s2 = sb / xb
                        cph = cp
                        sph = sp_
                        t_ = ca * cda - sa * sda
                        sa = sa * cda + ca * sda
                        ca = t_
                        t_ = cb * cdb - sb * sdb
                        sb = sb * cdb + cb * sdb
                        cb = t_
                        t_ = cp * cdp - sp_ * sdp
                        sp_ = sp_ * cdp + cp * sdp
                        cp = t_
                    else:
                        if wp.abs(xa) > 1.0e-6:
                            s1 = wp.sin(xa) / xa
                        if wp.abs(xb) > 1.0e-6:
                            s2 = wp.sin(xb) / xb
                        cph = wp.cos(kk * ph0)
                        sph = wp.sin(kk * ph0)
                    amp = base * s1 * s2
                    if kk < kth:
                        amp = 0.0
                    cr = amp * cph
                    ci = amp * sph
                    o = f * 8
                    part[i, blk, o + 0] = part[i, blk, o + 0] + wp.float64(cHH * cr)
                    part[i, blk, o + 1] = part[i, blk, o + 1] + wp.float64(cHH * ci)
                    part[i, blk, o + 2] = part[i, blk, o + 2] + wp.float64(cHV * cr)
                    part[i, blk, o + 3] = part[i, blk, o + 3] + wp.float64(cHV * ci)
                    part[i, blk, o + 4] = part[i, blk, o + 4] + wp.float64(cVH * cr)
                    part[i, blk, o + 5] = part[i, blk, o + 5] + wp.float64(cVH * ci)
                    part[i, blk, o + 6] = part[i, blk, o + 6] + wp.float64(cVV * cr)
                    part[i, blk, o + 7] = part[i, blk, o + 7] + wp.float64(cVV * ci)
    nused[i, blk] = cnt


@wp.kernel
def _path_kernel(mesh: wp.uint64, MID: wp.array(dtype=wp.vec3), FN: wp.array(dtype=wp.vec3), FREG: wp.array(dtype=int),
                 PA: wp.array(dtype=int), PB: wp.array(dtype=int), PR: wp.array(dtype=int), PS: wp.array(dtype=float),
                 h: float, ok: wp.array(dtype=wp.int8)):
    """1 if the straight path from a to b runs on the face side of the pair: its points at 1/4, 1/2, 3/4, seen from
    just off the face along its normal, fall on a triangle of the same planar region."""
    p = wp.tid()
    a = PA[p]
    b = PB[p]
    good = int(1)
    for q in range(3):
        x = MID[a] + (0.25 * float(q + 1)) * (MID[b] - MID[a])
        n = PS[p] * FN[p]
        r = wp.mesh_query_ray(mesh, x + h * n, -n, 4.0 * h)
        if r.result:
            if FREG[r.face] != PR[p]:
                good = 0
        else:
            good = 0
    ok[p] = wp.int8(good)


def face_regions(V: np.ndarray, T: np.ndarray, coplanar_deg: float = 0.5) -> np.ndarray:
    """Planar region of every face: faces sharing an edge with normals within coplanar_deg."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    n = c / np.maximum(np.linalg.norm(c, axis=1), 1e-300)[:, None]
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    tri = np.tile(np.arange(len(T)), 3)
    _, inv, cnt = np.unique(np.sort(E, 1), axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    o = np.argsort(inv, kind="stable")
    st = np.concatenate([[0], np.cumsum(cnt)])
    m2 = np.nonzero(cnt == 2)[0]
    a, b = tri[o[st[m2]]], tri[o[st[m2] + 1]]
    same = (n[a] * n[b]).sum(1) > np.cos(np.radians(coplanar_deg))
    g = coo_matrix((np.ones(int(same.sum())), (a[same], b[same])), shape=(len(T), len(T)))
    return connected_components(g, directed=False)[1]


def pairs(seg: dict, reg: np.ndarray, nrm: np.ndarray):
    """Ordered pairs (a, b) of pieces on a common face side, with the grazing angle of that face at each end."""
    n = len(seg["mid"])
    side_a = reg[seg["fa"]] * 2                                     # face 1 of a piece (phi = 0)
    open_ = seg["fb"] < 0
    side_b = np.where(open_, reg[seg["fa"]] * 2 + 1, reg[np.maximum(seg["fb"], 0)] * 2)   # face 2 (phi = alpha)
    ids = np.concatenate([side_a, side_b])
    piece = np.concatenate([np.arange(n), np.arange(n)])
    graz = np.concatenate([np.zeros(n), seg["alpha"]])
    face = np.concatenate([seg["fa"], np.where(open_, seg["fa"], np.maximum(seg["fb"], 0))])
    sgn = np.concatenate([np.ones(n), np.where(open_, -1.0, 1.0)])         # side of the face (open sheets: both)
    o = np.argsort(ids, kind="stable")
    ids, piece, graz, face, sgn = ids[o], piece[o], graz[o], face[o], sgn[o]
    starts = np.nonzero(np.concatenate([[True], ids[1:] != ids[:-1]]))[0]
    ends = np.concatenate([starts[1:], [len(ids)]])
    PA, PB, GA, GB, PR, FN, PS = [], [], [], [], [], [], []
    edge = seg["edge"]
    for s0, s1 in zip(starts, ends):
        if s1 - s0 < 2:
            continue
        p, g = piece[s0:s1], graz[s0:s1]
        f0, sg0 = face[s0], sgn[s0]
        A, Bm = np.meshgrid(np.arange(len(p)), np.arange(len(p)), indexing="ij")
        keep = edge[p[A]] != edge[p[Bm]]
        nk = int(keep.sum())
        PA.append(p[A][keep])
        PB.append(p[Bm][keep])
        GA.append(g[A][keep])
        GB.append(g[Bm][keep])
        PR.append(np.full(nk, reg[f0]))
        FN.append(np.repeat(nrm[f0][None], nk, 0))
        PS.append(np.full(nk, sg0))
    if not PA:
        z = np.zeros(0)
        return z.astype(np.int32), z.astype(np.int32), z, z, z.astype(np.int32), np.zeros((0, 3)), z
    return (np.concatenate(PA).astype(np.int32), np.concatenate(PB).astype(np.int32), np.concatenate(GA),
            np.concatenate(GB), np.concatenate(PR).astype(np.int32), np.concatenate(FN), np.concatenate(PS))


def pair_count(seg: dict, reg: np.ndarray) -> int:
    """Number of pairs pairs() would build (no arrays): for the progress plan of the double diffraction."""
    n = len(seg["mid"])
    if n == 0:
        return 0
    open_ = seg["fb"] < 0
    side_a = reg[seg["fa"]] * 2
    side_b = np.where(open_, reg[seg["fa"]] * 2 + 1, reg[np.maximum(seg["fb"], 0)] * 2)
    ids = np.concatenate([side_a, side_b]).astype(np.int64)
    edge = np.concatenate([seg["edge"], seg["edge"]]).astype(np.int64)
    per_id = np.bincount(ids)
    _, per_id_edge = np.unique(ids * (int(edge.max()) + 1) + edge, return_counts=True)
    return int((per_id.astype(np.int64) ** 2).sum() - (per_id_edge.astype(np.int64) ** 2).sum())


def _batch(batch: int, npair: int, nf: int, ns: int) -> int:
    nblk = (npair + PAIRS_PER_THREAD - 1) // PAIRS_PER_THREAD
    return max(1, min(batch, int(_MAX_PART_BYTES // (nblk * nf * 8 * 8 + ns * 5))))


class Edge2Engine:
    """fast = True (default, user 3 Dec 2026): direction-free pair factors computed once, the pairs failing the
    direction-free tests dropped before the direction loop, frequency recurrence (_geom_kernel, _pair_fast_kernel);
    fast = False: the former kernel (_pair_kernel), kept for the checks."""

    def __init__(self, V: np.ndarray, T: np.ndarray, device: str = "cuda:0", batch: int = 256, fast: bool = True):
        self.device, self.batch, self.fast = device, batch, fast
        self.points = wp.array(V.astype(np.float32), dtype=wp.vec3, device=device)
        self.indices = wp.array(T.astype(np.int32).ravel(), dtype=int, device=device)
        self.mesh = wp.Mesh(points=self.points, indices=self.indices)
        self.R = float(np.linalg.norm(V, axis=1).max()) * 1.01 + 1e-3
        self.reg = face_regions(V, T)
        c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        self.nrm = c / np.maximum(np.linalg.norm(c, axis=1), 1e-300)[:, None]

    def n_chunks(self, n_dirs: int, nf: int, seg: dict) -> int:
        """The chunks run() will report for these pieces (0 if no pair): the progress plan (user, 2 Dec 2026)."""
        npair = pair_count(seg, self.reg)
        if npair == 0:
            return 0
        b = _batch(self.batch, npair, nf, len(seg["mid"]))
        return (n_dirs + b - 1) // b

    def run(self, U, Hs, Vs, freqs, seg, on_chunk=None, rmin: float = 0.0):
        k = 2 * np.pi * np.asarray(freqs, float) / 299792458.0
        nf, n, ns = len(k), len(U), len(seg["mid"])
        PA, PB, GA, GB, PR, FN, PS = pairs(seg, self.reg, self.nrm)
        npair = len(PA)
        S = np.zeros((n, nf, 2, 2), np.complex128)
        used = np.zeros(n, np.int64)
        if npair == 0:
            return S, used, 0, 0.0
        dev = self.device
        arr = lambda x, dt: wp.array(np.ascontiguousarray(x.astype(np.float32) if x.dtype.kind == "f" else x), dtype=dt, device=dev)
        P = dict(MID=arr(seg["mid"], wp.vec3), TT=arr(seg["t"], wp.vec3), E1=arr(seg["e1"], wp.vec3),
                 Y1=arr(seg["y1"], wp.vec3), LEN=arr(seg["length"], float), AL=arr(seg["alpha"], float))
        pa, pb, ga, gb = arr(PA, int), arr(PB, int), arr(GA, float), arr(GB, float)
        okp = wp.zeros(npair, dtype=wp.int8, device=dev)
        hstep = max(1.0e-4, 1.0e-4 * self.R)
        wp.launch(_path_kernel, dim=npair, device=dev,
                  inputs=[self.mesh.id, P["MID"], arr(FN, wp.vec3), arr(self.reg.astype(np.int32), int), pa, pb,
                          arr(PR, int), arr(PS, float), float(hstep), okp])
        self.n_pairs_on_face = int(okp.numpy().astype(int).sum())
        nloop = npair                                    # pairs the direction loop goes through
        if self.fast:
            val = wp.zeros(npair, dtype=wp.int8, device=dev)
            g4 = [wp.zeros(npair, dtype=float, device=dev) for _ in range(4)]
            wp.launch(_geom_kernel, dim=npair, device=dev,
                      inputs=[P["MID"], P["TT"], P["E1"], P["Y1"], P["LEN"], pa, pb, ga, gb, okp, float(rmin), val] + g4)
            keep = np.flatnonzero(val.numpy())
            self.n_pairs_valid = nloop = len(keep)
            if nloop == 0:
                return S, used, npair, 0.0
            kp = wp.array(keep.astype(np.int32), dtype=int, device=dev)
            gat = lambda x: wp.array(x.numpy()[keep], dtype=x.dtype, device=dev)
            pa, pb, ga, gb = gat(pa), gat(pb), gat(ga), gat(gb)
            BASE, XAR, XBR, RAB = (gat(x) for x in g4)
            del val, g4, kp
            dkk = np.diff(k)
            uni = int(len(k) > 1 and np.allclose(dkk, dkk[0], rtol=1e-6, atol=0.0))
            dk = float(dkk[0]) if len(k) > 1 else 0.0
        nblk = (nloop + PAIRS_PER_THREAD - 1) // PAIRS_PER_THREAD
        batch = _batch(self.batch, nloop, nf, ns)
        kd = wp.array(k.astype(np.float32), dtype=float, device=dev)
        n_chunks = (n + batch - 1) // batch
        t0 = time.perf_counter()
        for c, i0 in enumerate(range(0, n, batch)):
            sl = slice(i0, min(n, i0 + batch))
            m = sl.stop - sl.start
            Ud = arr(U[sl], wp.vec3)
            vis = wp.zeros((m, ns), dtype=wp.int8, device=dev)
            phi = wp.zeros((m, ns), dtype=float, device=dev)
            wp.launch(_vis_kernel, dim=(m, ns), device=dev,
                      inputs=[self.mesh.id, Ud, P["MID"], P["TT"], P["E1"], P["Y1"], P["AL"], float(self.R), 1.0e-4,
                              vis, phi])
            part = wp.zeros((m, nblk, nf * 8), dtype=wp.float64, device=dev)
            nu = wp.zeros((m, nblk), dtype=int, device=dev)
            if self.fast:
                wp.launch(_pair_fast_kernel, dim=(m, nblk), device=dev,
                          inputs=[Ud, arr(Hs[sl], wp.vec3), arr(Vs[sl], wp.vec3), P["MID"], P["TT"], P["LEN"], P["AL"],
                                  pa, pb, ga, gb, BASE, XAR, XBR, RAB, nloop, vis, phi, kd, nf, uni, dk, part, nu])
            else:
                wp.launch(_pair_kernel, dim=(m, nblk), device=dev,
                          inputs=[Ud, arr(Hs[sl], wp.vec3), arr(Vs[sl], wp.vec3), P["MID"], P["TT"], P["E1"], P["Y1"],
                                  P["LEN"], P["AL"], pa, pb, ga, gb, npair, vis, phi, kd, nf, float(rmin), okp, part, nu])
            p = part.numpy().sum(1).reshape(m, nf, 4, 2)
            S[sl] = (p[..., 0] + 1j * p[..., 1]).reshape(m, nf, 2, 2)
            used[sl] = nu.numpy().sum(1)
            if on_chunk:
                on_chunk(c + 1, n_chunks)
        return S, used, npair, time.perf_counter() - t0

"""SBR_GPU -- shooting and bouncing rays with physical optics at every hit, full polarisation (step S2, NVIDIA Warp).

The ray grid of S1 (ser.po_gpu: spacing d = lambda_top / rays_per_lambda over the projection of the model's extent)
is shot along -u. Every ray carries the incident electric field of BOTH transmit polarisations (H and V of the
direction, frame convention of 30 November 2026), unit amplitude, and its tube axes f1, f2 (the tube stays a d x d
square: facets are flat, reflection keeps the cross section). At hit n (n = 1 .. physics.max_bounces):

  * contribution: the PO current J = 2 n x H_n of the hit facet (n facing the incoming ray, direction dirn) radiates
    toward the radar if the return path to the radar is clear (one visibility ray; always clear at the first hit):
        A_qp += -(j k / 2 pi) (d^2 / |n.dirn|) [ (q.dirn)(n.E_p) - (q.E_p)(n.dirn) ] sinc(k d c1 / 2) sinc(k d c2 / 2)
                exp(j k (R - L_n + u.r_n))
    with L_n the path from the shooting plane, c_i = w.f_i - (w.dirn)(n.f_i)/(n.dirn), w = u - dirn (exact phase
    over the tube footprint on the facet). At the first hit this is exactly the S1 formula (S_HH = S_VV, no HV).
  * reflection on the PEC: E <- 2 (n.E) n - E, dirn <- dirn - 2 (n.dirn) n, f_i mirrored likewise.
  * with materials (step M2, _sbr_mat_kernel): the reflection of the tangential field by gamma_TE / gamma_TM of the hit
    triangle's material and the PO currents of the total field; the same results for a perfect conductor.

sigma_qp = 4 pi |S_qp|^2, S[..., i, j]: i = receive (0 H, 1 V), j = transmit. Phases and sincs in float32,
accumulation in float64 (per thread over its row of rays, then over rows, on the GPU).
Speed (2 Dec 2026, tools/bench_sbr.py, results within 1e-4 of the earlier kernels): table abscissa (acos) once per
node and angle in the material kernels; evenly spaced frequencies: phases / sincs rotated from one frequency to the
next in the perfect-conductor kernel; row sums on the GPU; work arrays with the row of rays last (coalesced memory
access); branch test of the ray tree stopped at the first coefficient reaching BRANCH_MIN.
"""
from __future__ import annotations

import time
from typing import Tuple

import numpy as np

import warp as wp

wp.config.quiet = True
wp.init()

_MAX_PART_BYTES = 1.5e9          # GPU memory for the partial sums of one launch (speed only, no effect on the results)


@wp.kernel
def _sbr_kernel(mesh: wp.uint64, U: wp.array(dtype=wp.vec3), HV: wp.array(dtype=wp.vec3), VV: wp.array(dtype=wp.vec3),
                E1: wp.array(dtype=wp.vec3), E2: wp.array(dtype=wp.vec3), A0: wp.array(dtype=float),
                B0: wp.array(dtype=float), NA: wp.array(dtype=int), NB: wp.array(dtype=int),
                k: wp.array(dtype=float), nf: int, nbounce: int, d: float, R: float, eps: float,
                uni: int, dk: float,
                part: wp.array(dtype=wp.float64, ndim=3), nhit: wp.array(dtype=int, ndim=3)):
    i, row = wp.tid()
    if row >= NA[i]:
        return
    u = U[i]
    hq = HV[i]
    vq = VV[i]
    e1 = E1[i]
    e2 = E2[i]
    base = R * u + (A0[i] + float(row) * d) * e1
    nslot = nbounce * nf * 8
    for s in range(nslot):
        part[i, s, row] = wp.float64(0.0)
    for b in range(nbounce):
        nhit[i, b, row] = 0
    for col in range(NB[i]):
        pos = base + (B0[i] + float(col) * d) * e2
        dirn = -u
        f1 = e1
        f2 = e2
        EH = hq
        EV = vq
        L = float(0.0)
        alive = int(1)
        for b in range(nbounce):
            if alive == 1:
                q = wp.mesh_query_ray(mesh, pos, dirn, 4.0 * R)
                if q.result:
                    n = q.normal
                    nd = wp.dot(n, dirn)
                    if nd > 0.0:
                        n = -n
                        nd = -nd
                    if nd < -1.0e-9:
                        L = L + q.t
                        pos = pos + q.t * dirn
                        vis = int(1)
                        if b > 0:
                            qv = wp.mesh_query_ray(mesh, pos + eps * n, u, 4.0 * R)
                            if qv.result:
                                vis = 0
                        if vis == 1:
                            nhit[i, b, row] = nhit[i, b, row] + 1
                            w = u - dirn
                            wd = wp.dot(w, dirn)
                            c1 = wp.dot(w, f1) - wd * wp.dot(n, f1) / nd
                            c2 = wp.dot(w, f2) - wd * wp.dot(n, f2) / nd
                            area = d * d / (-nd)
                            qdh = wp.dot(hq, dirn)
                            qdv = wp.dot(vq, dirn)
                            neh = wp.dot(n, EH)
                            nev = wp.dot(n, EV)
                            aHH = area * (qdh * neh - wp.dot(hq, EH) * nd)
                            aHV = area * (qdh * nev - wp.dot(hq, EV) * nd)
                            aVH = area * (qdv * neh - wp.dot(vq, EH) * nd)
                            aVV = area * (qdv * nev - wp.dot(vq, EV) * nd)
                            ur = wp.dot(u, pos)
                            # evenly spaced frequencies (uni = 1): sin / cos of the phase and of the two sinc arguments
                            # at the first frequency, then rotated by the step dk (speed, 2 Dec 2026)
                            a1 = 0.5 * d * c1
                            a2 = 0.5 * d * c2
                            pl = R - L + ur
                            k0 = k[0]
                            cp = wp.cos(k0 * pl)
                            sp_ = wp.sin(k0 * pl)
                            c1r = wp.cos(k0 * a1)
                            s1r = wp.sin(k0 * a1)
                            c2r = wp.cos(k0 * a2)
                            s2r = wp.sin(k0 * a2)
                            cdp = wp.cos(dk * pl)
                            sdp = wp.sin(dk * pl)
                            cd1 = wp.cos(dk * a1)
                            sd1 = wp.sin(dk * a1)
                            cd2 = wp.cos(dk * a2)
                            sd2 = wp.sin(dk * a2)
                            for f in range(nf):
                                kk = k[f]
                                x1 = 0.5 * kk * d * c1
                                x2 = 0.5 * kk * d * c2
                                s1 = float(1.0)
                                s2 = float(1.0)
                                cph = float(0.0)
                                sph = float(0.0)
                                if uni == 1:
                                    if wp.abs(x1) > 1.0e-6:
                                        s1 = s1r / x1
                                    if wp.abs(x2) > 1.0e-6:
                                        s2 = s2r / x2
                                    cph = cp
                                    sph = sp_
                                    t_ = cp * cdp - sp_ * sdp
                                    sp_ = sp_ * cdp + cp * sdp
                                    cp = t_
                                    t_ = c1r * cd1 - s1r * sd1
                                    s1r = s1r * cd1 + c1r * sd1
                                    c1r = t_
                                    t_ = c2r * cd2 - s2r * sd2
                                    s2r = s2r * cd2 + c2r * sd2
                                    c2r = t_
                                else:
                                    if wp.abs(x1) > 1.0e-6:
                                        s1 = wp.sin(x1) / x1
                                    if wp.abs(x2) > 1.0e-6:
                                        s2 = wp.sin(x2) / x2
                                    ph = kk * pl
                                    cph = wp.cos(ph)
                                    sph = wp.sin(ph)
                                cr = s1 * s2 * cph
                                ci = s1 * s2 * sph
                                o = (b * nf + f) * 8
                                part[i, o + 0, row] = part[i, o + 0, row] + wp.float64(aHH * cr)
                                part[i, o + 1, row] = part[i, o + 1, row] + wp.float64(aHH * ci)
                                part[i, o + 2, row] = part[i, o + 2, row] + wp.float64(aHV * cr)
                                part[i, o + 3, row] = part[i, o + 3, row] + wp.float64(aHV * ci)
                                part[i, o + 4, row] = part[i, o + 4, row] + wp.float64(aVH * cr)
                                part[i, o + 5, row] = part[i, o + 5, row] + wp.float64(aVH * ci)
                                part[i, o + 6, row] = part[i, o + 6, row] + wp.float64(aVV * cr)
                                part[i, o + 7, row] = part[i, o + 7, row] + wp.float64(aVV * ci)
                        EH = 2.0 * wp.dot(n, EH) * n - EH
                        EV = 2.0 * wp.dot(n, EV) * n - EV
                        f1 = f1 - 2.0 * wp.dot(f1, n) * n
                        f2 = f2 - 2.0 * wp.dot(f2, n) * n
                        dirn = dirn - 2.0 * nd * n
                        pos = pos + eps * n
                    else:
                        alive = 0
                else:
                    alive = 0


# --------------------------------------------------------------------------------------------------------------------
# materials (step M2, user 2 Dec 2026): the same rays and footprints, the PEC reflection replaced by the reflection of
# the tangential electric field with gamma_TE / gamma_TM of the hit triangle's material (ser.materials.tables), and the
# contribution of a hit by the PO currents of the total field J = n x (H_i + H_r), M = (E_i + E_r) x n (eta = 1):
#     A_qp += -(j k / 2 pi) (d^2 / |n.dirn|) (1/2) q . (J + M x u) sinc sinc exp(j phase)
# identical to the PEC formula when gamma_TE = gamma_TM = -1 (checked to 1e-13). The fields are complex and depend on
# the frequency, so each ray's path (hits, normals, tube axes, visibility) is traced once and the fields are then
# carried frequency by frequency along it.
@wp.func
def _gamma(tab: wp.array(dtype=float), mat: int, f: int, nf: int, nang: int, step: float, cosi: float, c: int):
    th = wp.acos(wp.clamp(cosi, 0.0, 1.0)) / step
    return _gamma_th(tab, mat, f, nf, nang, th, c)


@wp.func
def _th(cosi: float, step: float):
    """Table abscissa of an incidence (angle from the normal / table step): computed once per node and angle, then
    read for every coefficient and frequency (speed, 2 Dec 2026: the acos of every lookup was most of the work of
    the material kernels; same arithmetic, same results)."""
    return wp.acos(wp.clamp(cosi, 0.0, 1.0)) / step


@wp.func
def _gamma_th(tab: wp.array(dtype=float), mat: int, f: int, nf: int, nang: int, th: float, c: int):
    i0 = wp.min(int(th), nang - 2)
    w = th - float(i0)
    base = ((mat * nf + f) * nang + i0) * 8 + c
    return (1.0 - w) * tab[base] + w * tab[base + 8]


@wp.func
def _cdot(ar: wp.vec3, ai: wp.vec3, b: wp.vec3):
    return wp.vec2(wp.dot(ar, b), wp.dot(ai, b))


@wp.kernel
def _sbr_mat_kernel(mesh: wp.uint64, U: wp.array(dtype=wp.vec3), HV: wp.array(dtype=wp.vec3), VV: wp.array(dtype=wp.vec3),
                    E1: wp.array(dtype=wp.vec3), E2: wp.array(dtype=wp.vec3), A0: wp.array(dtype=float),
                    B0: wp.array(dtype=float), NA: wp.array(dtype=int), NB: wp.array(dtype=int),
                    k: wp.array(dtype=float), nf: int, nbounce: int, d: float, R: float, eps: float,
                    tri_mat: wp.array(dtype=int), tab: wp.array(dtype=float), nang: int, step: float,
                    sp: wp.array(dtype=wp.vec3, ndim=3), sn: wp.array(dtype=wp.vec3, ndim=3),
                    sd: wp.array(dtype=wp.vec3, ndim=3), sf1: wp.array(dtype=wp.vec3, ndim=3),
                    sf2: wp.array(dtype=wp.vec3, ndim=3), sL: wp.array(dtype=float, ndim=3),
                    sm: wp.array(dtype=int, ndim=3), sv: wp.array(dtype=int, ndim=3),
                    part: wp.array(dtype=wp.float64, ndim=3), nhit: wp.array(dtype=int, ndim=3)):
    i, row = wp.tid()
    if row >= NA[i]:
        return
    u = U[i]
    hq = HV[i]
    vq = VV[i]
    e1 = E1[i]
    e2 = E2[i]
    base = R * u + (A0[i] + float(row) * d) * e1
    nslot = nbounce * nf * 8
    for s in range(nslot):
        part[i, s, row] = wp.float64(0.0)
    for b in range(nbounce):
        nhit[i, b, row] = 0
    for col in range(NB[i]):
        # 1. the geometric path of the ray (as the PEC kernel)
        pos = base + (B0[i] + float(col) * d) * e2
        dirn = -u
        f1 = e1
        f2 = e2
        L = float(0.0)
        nh = int(0)
        alive = int(1)
        for b in range(nbounce):
            if alive == 1:
                q = wp.mesh_query_ray(mesh, pos, dirn, 4.0 * R)
                alive = 0
                if q.result:
                    n = q.normal
                    nd = wp.dot(n, dirn)
                    if nd > 0.0:
                        n = -n
                        nd = -nd
                    if nd < -1.0e-9:
                        L = L + q.t
                        pos = pos + q.t * dirn
                        vis = int(1)
                        if b > 0:
                            qv = wp.mesh_query_ray(mesh, pos + eps * n, u, 4.0 * R)
                            if qv.result:
                                vis = 0
                        sp[i, b, row] = pos
                        sn[i, b, row] = n
                        sd[i, b, row] = dirn
                        sf1[i, b, row] = f1
                        sf2[i, b, row] = f2
                        sL[i, b, row] = L
                        sm[i, b, row] = tri_mat[q.face]
                        sv[i, b, row] = vis
                        if vis == 1:
                            nhit[i, b, row] = nhit[i, b, row] + 1
                        nh = nh + 1
                        f1 = f1 - 2.0 * wp.dot(f1, n) * n
                        f2 = f2 - 2.0 * wp.dot(f2, n) * n
                        dirn = dirn - 2.0 * nd * n
                        pos = pos + eps * n
                        alive = 1
        # 2. the fields along the path, frequency by frequency
        for f in range(nf):
            kk = k[f]
            hr = hq                                       # transmit H: real and imaginary parts of E
            hi = wp.vec3(0.0, 0.0, 0.0)
            vr = vq                                       # transmit V
            vi = wp.vec3(0.0, 0.0, 0.0)
            for b in range(nh):
                pb = sp[i, b, row]
                n = sn[i, b, row]
                dn = sd[i, b, row]
                nd = wp.dot(n, dn)
                dr = dn - 2.0 * nd * n
                mt = sm[i, b, row]
                thb = _th(-nd, step)
                gter = _gamma_th(tab, mt, f, nf, nang, thb, 0)
                gtei = _gamma_th(tab, mt, f, nf, nang, thb, 1)
                gtmr = _gamma_th(tab, mt, f, nf, nang, thb, 2)
                gtmi = _gamma_th(tab, mt, f, nf, nang, thb, 3)
                t = wp.cross(n, dn)
                tl = wp.length(t)
                if tl > 1.0e-6:
                    t = t / tl
                else:
                    t0 = sf1[i, b, row]
                    t = wp.normalize(t0 - wp.dot(t0, n) * n)
                sv_ = wp.cross(n, t)
                ndr = wp.dot(n, dr)
                for p in range(2):
                    er = hr
                    ei = hi
                    if p == 1:
                        er = vr
                        ei = vi
                    # reflected field: tangential components times gamma, normal part keeps it transverse to dr
                    at = _cdot(er, ei, t)
                    as_ = _cdot(er, ei, sv_)
                    rtr = (gter * at[0] - gtei * at[1]) * t + (gtmr * as_[0] - gtmi * as_[1]) * sv_
                    rti = (gter * at[1] + gtei * at[0]) * t + (gtmr * as_[1] + gtmi * as_[0]) * sv_
                    rr = rtr - (wp.dot(rtr, dr) / ndr) * n
                    ri = rti - (wp.dot(rti, dr) / ndr) * n
                    if sv[i, b, row] == 1:
                        # J = n x (dn x E + dr x Er), M = (E + Er) x n ; contribution (1/2) q . (J + M x u)
                        jr = wp.cross(n, wp.cross(dn, er) + wp.cross(dr, rr))
                        ji = wp.cross(n, wp.cross(dn, ei) + wp.cross(dr, ri))
                        mr = wp.cross(er + rr, n)
                        mi = wp.cross(ei + ri, n)
                        gr = jr + wp.cross(mr, u)
                        gi = ji + wp.cross(mi, u)
                        area = d * d / (-nd)
                        w = u - dn
                        wd = wp.dot(w, dn)
                        c1 = wp.dot(w, sf1[i, b, row]) - wd * wp.dot(n, sf1[i, b, row]) / nd
                        c2 = wp.dot(w, sf2[i, b, row]) - wd * wp.dot(n, sf2[i, b, row]) / nd
                        x1 = 0.5 * kk * d * c1
                        x2 = 0.5 * kk * d * c2
                        s1 = float(1.0)
                        s2 = float(1.0)
                        if wp.abs(x1) > 1.0e-6:
                            s1 = wp.sin(x1) / x1
                        if wp.abs(x2) > 1.0e-6:
                            s2 = wp.sin(x2) / x2
                        ph = kk * (R - sL[i, b, row] + wp.dot(u, pb))
                        cr = 0.5 * area * s1 * s2 * wp.cos(ph)
                        ci = 0.5 * area * s1 * s2 * wp.sin(ph)
                        for qq in range(2):
                            qv_ = hq
                            if qq == 1:
                                qv_ = vq
                            ar = wp.dot(qv_, gr)
                            ai = wp.dot(qv_, gi)
                            o = (b * nf + f) * 8 + (qq * 2 + p) * 2
                            part[i, o + 0, row] = part[i, o + 0, row] + wp.float64(ar * cr - ai * ci)
                            part[i, o + 1, row] = part[i, o + 1, row] + wp.float64(ar * ci + ai * cr)
                    if p == 0:
                        hr = rr
                        hi = ri
                    else:
                        vr = rr
                        vi = ri


# --------------------------------------------------------------------------------------------------------------------
# transparent materials (step M3, user 2 Dec 2026): at a slab or resistive sheet the ray splits into a reflected and a
# transmitted ray (same direction, t_TE / t_TM; the slab's lateral shift neglected), a branch whose coefficient stays
# under ser.materials.BRANCH_MIN over the band is not made; every interaction counts as a bounce. The way back to the
# radar crosses at most ser.materials.MAX_CROSSINGS transparent surfaces, each multiplying the radiated field by its
# transmission. The tree of a ray (at most 2^(n_bounce+1) - 2 nodes) is traced once; the fields are then carried
# frequency by frequency from each node to its children (nodes in creation order: a parent before its children).
@wp.func
def _tperp(n: wp.vec3, d: wp.vec3):
    t = wp.cross(n, d)
    tl = wp.length(t)
    if tl > 1.0e-6:
        return t / tl
    a = wp.vec3(1.0, 0.0, 0.0)
    if wp.abs(n[0]) > 0.9:
        a = wp.vec3(0.0, 1.0, 0.0)
    return wp.normalize(wp.cross(n, a))


@wp.func
def _apply(er: wp.vec3, ei: wp.vec3, n: wp.vec3, dout: wp.vec3, t: wp.vec3, ar: float, ai: float, br: float, bi: float,
           part: int):
    """Tangential components of the complex field (er, ei) times (a = TE, b = TM) coefficients, the normal part
    making it transverse to the outgoing direction dout; part 0 returns the real part, 1 the imaginary one."""
    s = wp.cross(n, t)
    at = _cdot(er, ei, t)
    bs = _cdot(er, ei, s)
    xr = (ar * at[0] - ai * at[1]) * t + (br * bs[0] - bi * bs[1]) * s
    xi = (ar * at[1] + ai * at[0]) * t + (br * bs[1] + bi * bs[0]) * s
    nd = wp.dot(n, dout)
    if wp.abs(nd) > 1.0e-9:
        xr = xr - (wp.dot(xr, dout) / nd) * n
        xi = xi - (wp.dot(xi, dout) / nd) * n
    if part == 0:
        return xr
    return xi


@wp.kernel
def _sbr_tree_kernel(mesh: wp.uint64, U: wp.array(dtype=wp.vec3), HV: wp.array(dtype=wp.vec3), VV: wp.array(dtype=wp.vec3),
                     E1: wp.array(dtype=wp.vec3), E2: wp.array(dtype=wp.vec3), A0: wp.array(dtype=float),
                     B0: wp.array(dtype=float), NA: wp.array(dtype=int), NB: wp.array(dtype=int),
                     k: wp.array(dtype=float), nf: int, nbounce: int, d: float, R: float, eps: float,
                     tri_mat: wp.array(dtype=int), tab: wp.array(dtype=float), nang: int, step: float,
                     transp: wp.array(dtype=int), bmin: float, maxc: int, nn: int,
                     sp: wp.array(dtype=wp.vec3, ndim=3), sn: wp.array(dtype=wp.vec3, ndim=3),
                     sd: wp.array(dtype=wp.vec3, ndim=3), sf1: wp.array(dtype=wp.vec3, ndim=3),
                     sf2: wp.array(dtype=wp.vec3, ndim=3), sL: wp.array(dtype=float, ndim=3),
                     sm: wp.array(dtype=int, ndim=3), spar: wp.array(dtype=int, ndim=3), skind: wp.array(dtype=int, ndim=3),
                     sdep: wp.array(dtype=int, ndim=3), svis: wp.array(dtype=int, ndim=3),
                     cn0: wp.array(dtype=wp.vec3, ndim=3), cn1: wp.array(dtype=wp.vec3, ndim=3),
                     cm0: wp.array(dtype=int, ndim=3), cm1: wp.array(dtype=int, ndim=3),
                     fhr: wp.array(dtype=wp.vec3, ndim=3), fhi: wp.array(dtype=wp.vec3, ndim=3),
                     fvr: wp.array(dtype=wp.vec3, ndim=3), fvi: wp.array(dtype=wp.vec3, ndim=3),
                     part: wp.array(dtype=wp.float64, ndim=3), nhit: wp.array(dtype=int, ndim=3)):
    i, row = wp.tid()
    if row >= NA[i]:
        return
    u = U[i]
    hq = HV[i]
    vq = VV[i]
    e1 = E1[i]
    e2 = E2[i]
    base = R * u + (A0[i] + float(row) * d) * e1
    nslot = nbounce * nf * 8
    for s in range(nslot):
        part[i, s, row] = wp.float64(0.0)
    for b in range(nbounce):
        nhit[i, b, row] = 0
    for col in range(NB[i]):
        # 1. the tree of the ray: the first hit, then breadth first its reflected and transmitted children
        cnt = int(0)
        org = base + (B0[i] + float(col) * d) * e2
        q = wp.mesh_query_ray(mesh, org, -u, 4.0 * R)
        if q.result:
            n = q.normal
            if wp.dot(n, -u) > 0.0:
                n = -n
            if wp.dot(n, -u) < -1.0e-9:
                sp[i, 0, row] = org - q.t * u
                sn[i, 0, row] = n
                sd[i, 0, row] = -u
                sf1[i, 0, row] = e1
                sf2[i, 0, row] = e2
                sL[i, 0, row] = q.t
                sm[i, 0, row] = tri_mat[q.face]
                spar[i, 0, row] = -1
                skind[i, 0, row] = 0
                sdep[i, 0, row] = 0
                cnt = 1
        j = int(0)
        while j < cnt:
            dep = sdep[i, j, row]
            if dep + 1 < nbounce:
                pj = sp[i, j, row]
                nj = sn[i, j, row]
                dj = sd[i, j, row]
                mj = sm[i, j, row]
                ndj = wp.dot(nj, dj)
                # a branch is made when one of its coefficients reaches bmin at one frequency: the test stops at the
                # first one found, the transmission is not tested on an opaque material (speed, same decisions)
                thj = _th(-ndj, step)
                rmk = int(0)
                tmk = int(0)
                for f in range(nf):
                    for c in range(2):
                        if rmk == 0:
                            g_r = _gamma_th(tab, mj, f, nf, nang, thj, 2 * c)
                            g_i = _gamma_th(tab, mj, f, nf, nang, thj, 2 * c + 1)
                            if wp.sqrt(g_r * g_r + g_i * g_i) >= bmin:
                                rmk = 1
                if transp[mj] == 1:
                    for f in range(nf):
                        for c in range(2, 4):
                            if tmk == 0:
                                g_r = _gamma_th(tab, mj, f, nf, nang, thj, 2 * c)
                                g_i = _gamma_th(tab, mj, f, nf, nang, thj, 2 * c + 1)
                                if wp.sqrt(g_r * g_r + g_i * g_i) >= bmin:
                                    tmk = 1
                for br in range(2):
                    make = int(0)
                    if br == 0 and rmk == 1:
                        make = 1
                    if br == 1 and tmk == 1:
                        make = 1
                    if make == 1 and cnt < nn:
                        dn = dj
                        g1 = sf1[i, j, row]
                        g2 = sf2[i, j, row]
                        st = pj - eps * nj
                        if br == 0:
                            dn = dj - 2.0 * ndj * nj
                            g1 = g1 - 2.0 * wp.dot(g1, nj) * nj
                            g2 = g2 - 2.0 * wp.dot(g2, nj) * nj
                            st = pj + eps * nj
                        qc = wp.mesh_query_ray(mesh, st, dn, 4.0 * R)
                        if qc.result:
                            nc = qc.normal
                            if wp.dot(nc, dn) > 0.0:
                                nc = -nc
                            if wp.dot(nc, dn) < -1.0e-9:
                                sp[i, cnt, row] = st + qc.t * dn
                                sn[i, cnt, row] = nc
                                sd[i, cnt, row] = dn
                                sf1[i, cnt, row] = g1
                                sf2[i, cnt, row] = g2
                                sL[i, cnt, row] = sL[i, j, row] + qc.t
                                sm[i, cnt, row] = tri_mat[qc.face]
                                spar[i, cnt, row] = j
                                skind[i, cnt, row] = br
                                sdep[i, cnt, row] = dep + 1
                                cnt = cnt + 1
            j = j + 1
        # 2. the way back of every node: clear, through at most maxc transparent surfaces, or blocked
        for jj in range(cnt):
            svis[i, jj, row] = 1
            cm0[i, jj, row] = -1
            cm1[i, jj, row] = -1
            if sdep[i, jj, row] > 0 and transp[sm[i, jj, row]] == 1 and wp.dot(sn[i, jj, row], u) <= 0.0:
                svis[i, jj, row] = 0                      # a transparent facet with the radar on its unlit side would
                                                          # radiate forward through itself (an opaque one blocks its own
                                                          # return ray, as in the perfect-conductor kernel)
            if sdep[i, jj, row] > 0 and svis[i, jj, row] == 1:
                cur = sp[i, jj, row] + eps * sn[i, jj, row]
                ncr = int(0)
                go = int(1)
                for kk in range(maxc + 1):
                    if go == 1:
                        qv = wp.mesh_query_ray(mesh, cur, u, 4.0 * R)
                        if qv.result:
                            mv = tri_mat[qv.face]
                            if transp[mv] == 1 and ncr < maxc:
                                if ncr == 0:
                                    cn0[i, jj, row] = qv.normal
                                    cm0[i, jj, row] = mv
                                else:
                                    cn1[i, jj, row] = qv.normal
                                    cm1[i, jj, row] = mv
                                ncr = ncr + 1
                                cur = cur + (qv.t + eps) * u
                            else:
                                svis[i, jj, row] = 0
                                go = 0
                        else:
                            go = 0
            if svis[i, jj, row] == 1:
                nhit[i, sdep[i, jj, row], row] = nhit[i, sdep[i, jj, row], row] + 1
        # 3. the fields, frequency by frequency: arriving field of every node from its parent, then its contribution
        for f in range(nf):
            kk_ = k[f]
            for jj in range(cnt):
                pa = spar[i, jj, row]
                if pa < 0:
                    fhr[i, jj, row] = hq
                    fhi[i, jj, row] = wp.vec3(0.0, 0.0, 0.0)
                    fvr[i, jj, row] = vq
                    fvi[i, jj, row] = wp.vec3(0.0, 0.0, 0.0)
                else:
                    np_ = sn[i, pa, row]
                    dp = sd[i, pa, row]
                    mp = sm[i, pa, row]
                    cp = -wp.dot(np_, dp)
                    kd_ = skind[i, jj, row]
                    o = 4 * kd_                                   # r (0) or t (4) coefficients
                    thp = _th(cp, step)
                    ar = _gamma_th(tab, mp, f, nf, nang, thp, o + 0)
                    ai = _gamma_th(tab, mp, f, nf, nang, thp, o + 1)
                    br_ = _gamma_th(tab, mp, f, nf, nang, thp, o + 2)
                    bi = _gamma_th(tab, mp, f, nf, nang, thp, o + 3)
                    dout = sd[i, jj, row]
                    tp = _tperp(np_, dp)
                    hr0 = fhr[i, pa, row]
                    hi0 = fhi[i, pa, row]
                    vr0 = fvr[i, pa, row]
                    vi0 = fvi[i, pa, row]
                    fhr[i, jj, row] = _apply(hr0, hi0, np_, dout, tp, ar, ai, br_, bi, 0)
                    fhi[i, jj, row] = _apply(hr0, hi0, np_, dout, tp, ar, ai, br_, bi, 1)
                    fvr[i, jj, row] = _apply(vr0, vi0, np_, dout, tp, ar, ai, br_, bi, 0)
                    fvi[i, jj, row] = _apply(vr0, vi0, np_, dout, tp, ar, ai, br_, bi, 1)
                if svis[i, jj, row] == 1:
                    n = sn[i, jj, row]
                    dn = sd[i, jj, row]
                    nd = wp.dot(n, dn)
                    dr = dn - 2.0 * nd * n
                    mt = sm[i, jj, row]
                    thn = _th(-nd, step)
                    gter = _gamma_th(tab, mt, f, nf, nang, thn, 0)
                    gtei = _gamma_th(tab, mt, f, nf, nang, thn, 1)
                    gtmr = _gamma_th(tab, mt, f, nf, nang, thn, 2)
                    gtmi = _gamma_th(tab, mt, f, nf, nang, thn, 3)
                    t = _tperp(n, dn)
                    if wp.length(wp.cross(n, dn)) <= 1.0e-6:
                        t0 = sf1[i, jj, row]
                        t = wp.normalize(t0 - wp.dot(t0, n) * n)
                    area = d * d / (-nd)
                    w = u - dn
                    wd = wp.dot(w, dn)
                    c1 = wp.dot(w, sf1[i, jj, row]) - wd * wp.dot(n, sf1[i, jj, row]) / nd
                    c2 = wp.dot(w, sf2[i, jj, row]) - wd * wp.dot(n, sf2[i, jj, row]) / nd
                    x1 = 0.5 * kk_ * d * c1
                    x2 = 0.5 * kk_ * d * c2
                    s1 = float(1.0)
                    s2 = float(1.0)
                    if wp.abs(x1) > 1.0e-6:
                        s1 = wp.sin(x1) / x1
                    if wp.abs(x2) > 1.0e-6:
                        s2 = wp.sin(x2) / x2
                    ph = kk_ * (R - sL[i, jj, row] + wp.dot(u, sp[i, jj, row]))
                    cr = 0.5 * area * s1 * s2 * wp.cos(ph)
                    ci = 0.5 * area * s1 * s2 * wp.sin(ph)
                    b = sdep[i, jj, row]
                    for p in range(2):
                        er = fhr[i, jj, row]
                        ei = fhi[i, jj, row]
                        if p == 1:
                            er = fvr[i, jj, row]
                            ei = fvi[i, jj, row]
                        rr = _apply(er, ei, n, dr, t, gter, gtei, gtmr, gtmi, 0)
                        ri = _apply(er, ei, n, dr, t, gter, gtei, gtmr, gtmi, 1)
                        jr = wp.cross(n, wp.cross(dn, er) + wp.cross(dr, rr))
                        ji = wp.cross(n, wp.cross(dn, ei) + wp.cross(dr, ri))
                        gr = jr + wp.cross(wp.cross(er + rr, n), u)
                        gi = ji + wp.cross(wp.cross(ei + ri, n), u)
                        # the way back through the transparent surfaces crossed
                        for cc in range(2):
                            mc = cm0[i, jj, row]
                            ncv = cn0[i, jj, row]
                            if cc == 1:
                                mc = cm1[i, jj, row]
                                ncv = cn1[i, jj, row]
                            if mc >= 0:
                                thc = _th(wp.abs(wp.dot(ncv, u)), step)
                                tr = _gamma_th(tab, mc, f, nf, nang, thc, 4)
                                ti = _gamma_th(tab, mc, f, nf, nang, thc, 5)
                                mr = _gamma_th(tab, mc, f, nf, nang, thc, 6)
                                mi = _gamma_th(tab, mc, f, nf, nang, thc, 7)
                                tc = _tperp(ncv, u)
                                g0r = gr
                                g0i = gi
                                gr = _apply(g0r, g0i, ncv, u, tc, tr, ti, mr, mi, 0)
                                gi = _apply(g0r, g0i, ncv, u, tc, tr, ti, mr, mi, 1)
                        for qq in range(2):
                            qv_ = hq
                            if qq == 1:
                                qv_ = vq
                            a_r = wp.dot(qv_, gr)
                            a_i = wp.dot(qv_, gi)
                            oo = (b * nf + f) * 8 + (qq * 2 + p) * 2
                            part[i, oo + 0, row] = part[i, oo + 0, row] + wp.float64(a_r * cr - a_i * ci)
                            part[i, oo + 1, row] = part[i, oo + 1, row] + wp.float64(a_r * ci + a_i * cr)


@wp.kernel
def _row_sum(part: wp.array(dtype=wp.float64, ndim=3), out: wp.array(dtype=wp.float64, ndim=2)):
    """Sum over the rows of rays of the partial sums (speed, 2 Dec 2026: the whole array, up to ~0.7 GB per chunk,
    was copied to the host and summed by numpy)."""
    i, s = wp.tid()
    acc = wp.float64(0.0)
    for r in range(part.shape[2]):
        acc = acc + part[i, s, r]
    out[i, s] = acc


def _frame(u: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    a = np.array([1.0, 0, 0]) if abs(u[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(u, a)
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(u, e1)


class SbrEngine:
    """Ray-tracing scene of one model on the GPU. run(U, H, V, f, d, corners, n_bounce) ->
    (S (n, n_bounce, nf, 2, 2) complex, rays (n,), hits (n, n_bounce) contributing, seconds)."""

    def __init__(self, V: np.ndarray, T: np.ndarray, device: str = "cuda:0", batch: int = 256, tri_mat=None,
                 mat_table=None, transparent=None):
        """tri_mat: material index of every triangle and mat_table(freqs) -> (n_mat, n_f, n_angle, 2, 2) tables
        (ser.materials.tables), or None for an all perfect-conductor model (the PEC kernel)."""
        self.device, self.batch = device, batch
        self.tri_mat, self.mat_table = tri_mat, mat_table
        # transparent: 0 / 1 per material (ser.materials.transparent_flags); one used -> the ray-tree kernel (M3)
        self.tree = transparent is not None and bool(np.any(transparent))
        if self.tree:
            self.transp_d = wp.array(np.ascontiguousarray(transparent, np.int32), dtype=int, device=device)
        if tri_mat is not None:
            self.tri_mat_d = wp.array(np.ascontiguousarray(tri_mat, np.int32), dtype=int, device=device)
        self.points = wp.array(V.astype(np.float32), dtype=wp.vec3, device=device)
        self.indices = wp.array(T.astype(np.int32).ravel(), dtype=int, device=device)
        self.mesh = wp.Mesh(points=self.points, indices=self.indices)
        self.R = float(np.linalg.norm(V, axis=1).max()) * 1.01 + 1e-3
        self.eps = 1.0e-5 * max(1.0, self.R)

    def run(self, U, Hs, Vs, freqs, d, corners, n_bounce: int, on_chunk=None):
        k = 2 * np.pi * np.asarray(freqs, float) / 299792458.0
        nf, n = len(k), len(U)
        E1, E2 = np.zeros((n, 3)), np.zeros((n, 3))
        A0, B0 = np.zeros(n), np.zeros(n)
        NA, NB = np.zeros(n, np.int32), np.zeros(n, np.int32)
        for i, u in enumerate(U):
            e1, e2 = _frame(u)
            pa, pb = corners @ e1, corners @ e2
            na = max(1, int(np.ceil((pa.max() - pa.min()) / d)))
            nb = max(1, int(np.ceil((pb.max() - pb.min()) / d)))
            E1[i], E2[i] = e1, e2
            A0[i] = (pa.min() + pa.max()) / 2 - (na - 1) / 2 * d
            B0[i] = (pb.min() + pb.max()) / 2 - (nb - 1) / 2 * d
            NA[i], NB[i] = na, nb
        nslot = n_bounce * nf * 8
        mat = self.tri_mat is not None
        nn = 2 ** (n_bounce + 1) - 2                      # nodes of a full ray tree
        per_dir = int(NA.max()) * (nslot * 8 + (nn * (11 * 12 + 9 * 4) if self.tree else
                                                (n_bounce * 5 * 12 + n_bounce * 12 if mat else 0)))
        batch = max(1, min(self.batch, int(_MAX_PART_BYTES // max(per_dir, 1))))
        S = np.zeros((n, n_bounce, nf, 2, 2), np.complex128)
        hits = np.zeros((n, n_bounce), np.int64)
        kd = wp.array(k.astype(np.float32), dtype=float, device=self.device)
        dk = float(k[1] - k[0]) if nf > 1 else 0.0          # exact step (float64): its rounding made a 1.8e-4 gap
        uni = int(nf > 1 and np.abs(k - (k[0] + dk * np.arange(nf))).max() <= 1e-9 * k[0])
        if mat:
            from ser.materials import ANGLE_STEP_DEG
            tb = np.asarray(self.mat_table(freqs), np.float32)
            nang = tb.shape[2]
            tab_d = wp.array(np.ascontiguousarray(tb.ravel()), dtype=float, device=self.device)
        arr = lambda x, dt: wp.array(np.ascontiguousarray(x), dtype=dt, device=self.device)
        n_chunks = (n + batch - 1) // batch
        t0 = time.perf_counter()
        for j, i0 in enumerate(range(0, n, batch)):
            sl = slice(i0, min(n, i0 + batch))
            m = sl.stop - sl.start
            max_na = int(NA[sl].max())
            # the row of rays (thread index) last: neighbouring threads write neighbouring addresses (speed, 2 Dec 2026)
            part = wp.zeros((m, nslot, max_na), dtype=wp.float64, device=self.device)
            nh = wp.zeros((m, n_bounce, max_na), dtype=int, device=self.device)
            f32 = lambda x: x.astype(np.float32)
            common = [self.mesh.id, arr(f32(U[sl]), wp.vec3), arr(f32(Hs[sl]), wp.vec3), arr(f32(Vs[sl]), wp.vec3),
                      arr(f32(E1[sl]), wp.vec3), arr(f32(E2[sl]), wp.vec3), arr(f32(A0[sl]), float),
                      arr(f32(B0[sl]), float), arr(NA[sl], int), arr(NB[sl], int), kd, nf, n_bounce,
                      float(d), float(self.R), float(self.eps)]
            if self.tree:
                from ser.materials import BRANCH_MIN, MAX_CROSSINGS
                shp = (m, nn, max_na)                         # row of rays last (coalesced)
                v3 = lambda: wp.zeros(shp, dtype=wp.vec3, device=self.device)
                it = lambda: wp.zeros(shp, dtype=int, device=self.device)
                sc = [v3(), v3(), v3(), v3(), v3(), wp.zeros(shp, dtype=float, device=self.device),
                      it(), it(), it(), it(), it(), v3(), v3(), it(), it(), v3(), v3(), v3(), v3()]
                wp.launch(_sbr_tree_kernel, dim=(m, max_na), device=self.device,
                          inputs=common + [self.tri_mat_d, tab_d, nang, float(np.radians(ANGLE_STEP_DEG)), self.transp_d,
                                           float(BRANCH_MIN), int(MAX_CROSSINGS), int(nn)] + sc + [part, nh])
            elif mat:
                shp = (m, n_bounce, max_na)
                sc = [wp.zeros(shp, dtype=wp.vec3, device=self.device) for _ in range(5)] +                      [wp.zeros(shp, dtype=float, device=self.device), wp.zeros(shp, dtype=int, device=self.device),
                      wp.zeros(shp, dtype=int, device=self.device)]
                wp.launch(_sbr_mat_kernel, dim=(m, max_na), device=self.device,
                          inputs=common + [self.tri_mat_d, tab_d, nang, float(np.radians(ANGLE_STEP_DEG))] + sc + [part, nh])
            else:
                wp.launch(_sbr_kernel, dim=(m, max_na), device=self.device, inputs=common + [uni, dk, part, nh])
            red = wp.zeros((m, nslot), dtype=wp.float64, device=self.device)
            wp.launch(_row_sum, dim=(m, nslot), device=self.device, inputs=[part, red])
            p = red.numpy().reshape(m, n_bounce, nf, 4, 2)
            I = (p[..., 0] + 1j * p[..., 1]).reshape(m, n_bounce, nf, 2, 2)
            S[sl] = -(1j * k[None, None, :, None, None] / (2 * np.pi)) * I
            hits[sl] = nh.numpy().sum(2)
            if on_chunk:
                on_chunk(j + 1, n_chunks)
        return S, NA.astype(np.int64) * NB, hits, time.perf_counter() - t0


# --------------------------------------------------------------------------------------------------------------------
# symmetries with the full polarisation
def symmetry_bases(U, Hs, Vs, first, inv, mats):
    """For every direction i, the 2x2 matrix M_i such that S_i = M_i S_rep M_i^T, rep = first[inv[i]] (S1 merged the
    poles and the symmetric directions by their direction alone; with cross polarisation the H / V bases differ).
    M[a, b] = a_i . (g b_rep), a in (H_i, V_i), b in (H_rep, V_rep), g the symmetry with g u_rep = u_i."""
    from ser.po import _group, _keys
    G = _group(mats)
    rep = first[inv]
    ku = _keys(U)
    g_of = np.full(len(U), -1)
    for gi, g in enumerate(G):
        hit = (g_of < 0) & (_keys(U[rep] @ g.T) == ku)
        g_of[hit] = gi
    if (g_of < 0).any():
        raise RuntimeError(f"{int((g_of < 0).sum())} directions without a symmetry mapping their representative")
    M = np.zeros((len(U), 2, 2))
    for gi, g in enumerate(G):
        sel = g_of == gi
        if not sel.any():
            continue
        gh, gv = Hs[rep[sel]] @ g.T, Vs[rep[sel]] @ g.T
        M[sel, 0, 0] = (Hs[sel] * gh).sum(1)
        M[sel, 0, 1] = (Hs[sel] * gv).sum(1)
        M[sel, 1, 0] = (Vs[sel] * gh).sum(1)
        M[sel, 1, 1] = (Vs[sel] * gv).sum(1)
    return M


def expand(S_first: np.ndarray, inv: np.ndarray, M: np.ndarray) -> np.ndarray:
    """S of the computed directions (n_first, ..., 2, 2) -> every direction, S_i = M_i S_rep M_i^T."""
    S = S_first[inv]
    return np.einsum("iab,i...bc,idc->i...ad", M, S, M, optimize=True)

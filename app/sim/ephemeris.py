#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EPHEMERIS -- analytical Sun and Moon (roadmap step 6.3, pass S3b, G8 validated by the user on 29 October 2026):
J. Meeus, Astronomical Algorithms (2nd ed.), geocentric, geometric (no aberration, no nutation, no light time):
  - Sun: chapter 25, low accuracy (~0.01 deg): mean longitude, equation of the centre, radius vector;
  - Moon: chapter 47, ELP-2000/82 truncated as in the book (tables 47.A and 47.B, the terms above ~0.001 deg kept);
    ~10 arcsec in longitude, ~0.1 km class in distance;
  - ecliptic and mean equinox OF DATE -> mean equator of date (mean obliquity, 22.2) -> J2000 / ICRF axes by the
    IAU 1976 precession (21.2-21.4); the frame bias ICRF - J2000 (~20 mas) is left out.
Planets (user, 29 October 2026): Mercury to Pluto from the JPL approximate Keplerian elements (Standish, table
2a / 2b, 3000 BC - AD 3000), heliocentric, ecliptic of J2000 -> ICRF, geocentric with the Sun above (within 0.1 %
of the known distances of Mars and Jupiter at their close approaches).
Time: the scenario epoch is UTC; TT = UTC + sim.tai_utc_s + 32.184 s (future leap seconds unknown: constant).
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

import numpy as np

from core.infra.params import P

AU_KM = 149597870.7
TAI_UTC_S = float(P.get("sim.tai_utc_s"))
TT_TAI_S = 32.184
_J2000 = datetime(2000, 1, 1, 12, 0, 0, tzinfo=timezone.utc)     # J2000.0 as a TT instant, read on the same scale


def centuries_tt(epoch_utc: datetime, t_s: float) -> float:
    """Julian centuries of TT from J2000.0 at epoch_utc + t_s."""
    d = (epoch_utc - _J2000).total_seconds() + t_s + TAI_UTC_S + TT_TAI_S
    return d / (86400.0 * 36525.0)


def _rx(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def _ry(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def _rz(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def obliquity_rad(T: float) -> float:
    """Mean obliquity of the ecliptic of date (22.2)."""
    return math.radians(23.0 + 26.0 / 60.0 + (21.448 - 46.8150 * T - 0.00059 * T * T + 0.001813 * T ** 3) / 3600.0)


def precession_to_j2000(T: float) -> np.ndarray:
    """Matrix mean equator of date -> J2000 (IAU 1976; 21.2-21.4, active form v_date = Rz(z) Ry(-theta) Rz(zeta) v0)."""
    a = math.radians(1.0 / 3600.0)
    zeta = (2306.2181 * T + 0.30188 * T * T + 0.017998 * T ** 3) * a
    z = (2306.2181 * T + 1.09468 * T * T + 0.018203 * T ** 3) * a
    theta = (2004.3109 * T - 0.42665 * T * T - 0.041833 * T ** 3) * a
    return _rz(-zeta) @ _ry(theta) @ _rz(-z)


def ecliptic_to_icrf(lon_deg: float, lat_deg: float, dist_km: float, T: float) -> np.ndarray:
    """ICRF-axes vector (km) of a point in ecliptic coordinates of date."""
    l, b = math.radians(lon_deg), math.radians(lat_deg)
    v = dist_km * np.array([math.cos(b) * math.cos(l), math.cos(b) * math.sin(l), math.sin(b)])
    return precession_to_j2000(T) @ (_rx(obliquity_rad(T)) @ v)


# ----------------------------------------------------------------------------- Sun (chapter 25)
def sun_ecliptic(T: float):
    """(true geometric longitude deg, latitude 0, distance km), mean equinox of date."""
    l0 = 280.46646 + 36000.76983 * T + 0.0003032 * T * T
    m = 357.52911 + 35999.05029 * T - 0.0001537 * T * T
    e = 0.016708634 - 0.000042037 * T - 0.0000001267 * T * T
    mr = math.radians(m)
    c = ((1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(mr) + (0.019993 - 0.000101 * T) * math.sin(2 * mr)
         + 0.000289 * math.sin(3 * mr))
    nu = math.radians(m + c)
    r_au = 1.000001018 * (1.0 - e * e) / (1.0 + e * math.cos(nu))
    return (l0 + c) % 360.0, 0.0, r_au * AU_KM


def sun_icrf_km(T: float) -> np.ndarray:
    """Geocentric position of the Sun (km, ICRF axes)."""
    return ecliptic_to_icrf(*sun_ecliptic(T), T)


# ----------------------------------------------------------------------------- Moon (chapter 47)
# Table 47.A: D, M, M', F, sum_l (1e-6 deg), sum_r (1e-3 km)
_LR = (
    (0, 0, 1, 0, 6288774, -20905355), (2, 0, -1, 0, 1274027, -3699111), (2, 0, 0, 0, 658314, -2955968),
    (0, 0, 2, 0, 213618, -569925), (0, 1, 0, 0, -185116, 48888), (0, 0, 0, 2, -114332, -3149),
    (2, 0, -2, 0, 58793, 246158), (2, -1, -1, 0, 57066, -152138), (2, 0, 1, 0, 53322, -170733),
    (2, -1, 0, 0, 45758, -204586), (0, 1, -1, 0, -40923, -129620), (1, 0, 0, 0, -34720, 108743),
    (0, 1, 1, 0, -30383, 104755), (2, 0, 0, -2, 15327, 10321), (0, 0, 1, 2, -12528, 0),
    (0, 0, 1, -2, 10980, 79661), (4, 0, -1, 0, 10675, -34782), (0, 0, 3, 0, 10034, -23210),
    (4, 0, -2, 0, 8548, -21636), (2, 1, -1, 0, -7888, 24208), (2, 1, 0, 0, -6766, 30824),
    (1, 0, -1, 0, -5163, -8379), (1, 1, 0, 0, 4987, -16675), (2, -1, 1, 0, 4036, -12831),
    (2, 0, 2, 0, 3994, -10445), (4, 0, 0, 0, 3861, -11650), (2, 0, -3, 0, 3665, 14403),
    (0, 1, -2, 0, -2689, -7003), (2, 0, -1, 2, -2602, 0), (2, -1, -2, 0, 2390, 10056),
    (1, 0, 1, 0, -2348, 6322), (2, -2, 0, 0, 2236, -9884), (0, 1, 2, 0, -2120, 5751),
    (0, 2, 0, 0, -2069, 0), (2, -2, -1, 0, 2048, -4950), (2, 0, 1, -2, -1773, 4130),
    (2, 0, 0, 2, -1595, 0), (4, -1, -1, 0, 1215, -3958), (0, 0, 2, 2, -1110, 0),
    (3, 0, -1, 0, -892, 3258), (2, 1, 1, 0, -810, 2616), (4, -1, -2, 0, 759, -1897),
    (0, 2, -1, 0, -713, -2117), (2, 2, -1, 0, -700, 2354), (2, 1, -2, 0, 691, 0),
    (2, -1, 0, -2, 596, 0), (4, 0, 1, 0, 549, -1423), (0, 0, 4, 0, 537, -1117),
    (4, -1, 0, 0, 520, -1571), (1, 0, -2, 0, -487, -1739), (2, 1, 0, -2, -399, 0),
    (0, 0, 2, -2, -381, -4421), (1, 1, 1, 0, 351, 0), (3, 0, -2, 0, -340, 0),
    (4, 0, -3, 0, 330, 0), (2, -1, 2, 0, 327, 0), (0, 2, 1, 0, -323, 1165),
    (1, 1, -1, 0, 299, 0), (2, 0, 3, 0, 294, 0), (2, 0, -1, -2, 0, 8752),
)
# Table 47.B: D, M, M', F, sum_b (1e-6 deg), terms down to ~0.001 deg
_B = (
    (0, 0, 0, 1, 5128122), (0, 0, 1, 1, 280602), (0, 0, 1, -1, 277693), (2, 0, 0, -1, 173237),
    (2, 0, -1, 1, 55413), (2, 0, -1, -1, 46271), (2, 0, 0, 1, 32573), (0, 0, 2, 1, 17198),
    (2, 0, 1, -1, 9266), (0, 0, 2, -1, 8822), (2, -1, 0, -1, 8216), (2, 0, -2, -1, 4324),
    (2, 0, 1, 1, 4200), (2, 1, 0, -1, -3359), (2, -1, -1, 1, 2463), (2, -1, 0, 1, 2211),
    (2, -1, -1, -1, 2065), (0, 1, -1, -1, -1870), (4, 0, -1, -1, 1828), (0, 1, 0, 1, -1794),
    (0, 0, 0, 3, -1749), (0, 1, -1, 1, -1565), (1, 0, 0, 1, -1491), (0, 1, 1, 1, -1475),
    (0, 1, 1, -1, -1410), (0, 1, 0, -1, -1344), (1, 0, 0, -1, -1335), (0, 0, 3, 1, 1107),
    (4, 0, 0, -1, 1021), (4, 0, -1, 1, 833),
)


def moon_ecliptic(T: float):
    """(geometric longitude deg, latitude deg, distance km of the centres), mean equinox of date (47.1-47.7)."""
    lp = 218.3164477 + 481267.88123421 * T - 0.0015786 * T * T + T ** 3 / 538841.0 - T ** 4 / 65194000.0
    d = 297.8501921 + 445267.1114034 * T - 0.0018819 * T * T + T ** 3 / 545868.0 - T ** 4 / 113065000.0
    m = 357.5291092 + 35999.0502909 * T - 0.0001536 * T * T + T ** 3 / 24490000.0
    mp = 134.9633964 + 477198.8675055 * T + 0.0087414 * T * T + T ** 3 / 69699.0 - T ** 4 / 14712000.0
    f = 93.2720950 + 483202.0175233 * T - 0.0036539 * T * T - T ** 3 / 3526000.0 + T ** 4 / 863310000.0
    a1, a2, a3 = (math.radians(x) for x in (119.75 + 131.849 * T, 53.09 + 479264.290 * T, 313.45 + 481266.484 * T))
    e = 1.0 - 0.002516 * T - 0.0000074 * T * T
    D, M, MP, F, LP = (math.radians(x % 360.0) for x in (d, m, mp, f, lp))
    sl = sr = sb = 0.0
    for cd, cm, cmp_, cf, kl, kr in _LR:
        arg = cd * D + cm * M + cmp_ * MP + cf * F
        w = e ** abs(cm)
        sl += kl * w * math.sin(arg)
        sr += kr * w * math.cos(arg)
    for cd, cm, cmp_, cf, kb in _B:
        sb += kb * e ** abs(cm) * math.sin(cd * D + cm * M + cmp_ * MP + cf * F)
    sl += 3958.0 * math.sin(a1) + 1962.0 * math.sin(LP - F) + 318.0 * math.sin(a2)
    sb += (-2235.0 * math.sin(LP) + 382.0 * math.sin(a3) + 175.0 * math.sin(a1 - F) + 175.0 * math.sin(a1 + F)
           + 127.0 * math.sin(LP - MP) - 115.0 * math.sin(LP + MP))
    return (lp + sl / 1e6) % 360.0, sb / 1e6, 385000.56 + sr / 1000.0


def moon_icrf_km(T: float) -> np.ndarray:
    """Geocentric position of the Moon (km, ICRF axes)."""
    return ecliptic_to_icrf(*moon_ecliptic(T), T)


# ----------------------------------------------------------------------------- planets (user, 29 October 2026)
# E. M. Standish, JPL "Keplerian Elements for Approximate Positions of the Major Planets", table 2a (3000 BC to
# AD 3000; heliocentric, mean ecliptic and equinox of J2000): a (au), e, I, L, long. of perihelion, long. of node
# (deg), each with its rate per Julian century; table 2b: the terms b, c, s, f added to the mean anomaly of Jupiter
# to Neptune. Mercury to Neptune as read on ssd.jpl.nasa.gov/planets/approx_pos.html (29 October 2026); Pluto from
# the former version of the same table (no longer published there: not checked against the source).
PLANET_ELEMENTS = {
    "mercury": ((0.38709843, 0.20563661, 7.00559432, 252.25166724, 77.45771895, 48.33961819),
                (0.00000000, 0.00002123, -0.00590158, 149472.67486623, 0.15940013, -0.12214182)),
    "venus": ((0.72332102, 0.00676399, 3.39777545, 181.97970850, 131.76755713, 76.67261496),
              (-0.00000026, -0.00005107, 0.00043494, 58517.81560260, 0.05679648, -0.27274174)),
    "mars": ((1.52371243, 0.09336511, 1.85181869, -4.56813164, -23.91744784, 49.71320984),
             (0.00000097, 0.00009149, -0.00724757, 19140.29934243, 0.45223625, -0.26852431)),
    "jupiter": ((5.20248019, 0.04853590, 1.29861416, 34.33479152, 14.27495244, 100.29282654),
                (-0.00002864, 0.00018026, -0.00322699, 3034.90371757, 0.18199196, 0.13024619)),
    "saturn": ((9.54149883, 0.05550825, 2.49424102, 50.07571329, 92.86136063, 113.63998702),
               (-0.00003065, -0.00032044, 0.00451969, 1222.11494724, 0.54179478, -0.25015002)),
    "uranus": ((19.18797948, 0.04685740, 0.77298127, 314.20276625, 172.43404441, 73.96250215),
               (-0.00020455, -0.00001550, -0.00180155, 428.49512595, 0.09266985, 0.05739699)),
    "neptune": ((30.06952752, 0.00895439, 1.77005520, 304.22289287, 46.68158724, 131.78635853),
                (0.00006447, 0.00000818, 0.00022400, 218.46515314, 0.01009938, -0.00606302)),
    "pluto": ((39.48686035, 0.24885238, 17.14104260, 238.96535011, 224.09702598, 110.30167986),
              (0.00449751, 0.00006016, 0.00000501, 145.18042903, -0.00968827, -0.00809981)),
}
PLANET_M_TERMS = {                                # b (deg/Cy2), c, s (deg), f (deg/Cy)
    "jupiter": (-0.00012452, 0.06064060, -0.35635438, 38.35125000),
    "saturn": (0.00025899, -0.13434469, 0.87320147, 38.35125000),
    "uranus": (0.00058331, -0.97731848, 0.17689245, 7.67025000),
    "neptune": (-0.00041348, 0.68346318, -0.10162547, 7.67025000),
    "pluto": (-0.01262724, 0.0, 0.0, 0.0),
}
PLANETS = tuple(PLANET_ELEMENTS)
_EPS_J2000 = math.radians(23.43928)               # ecliptic of J2000 -> equator of J2000 (Standish)


def _kepler(m: float, e: float) -> float:
    """Eccentric anomaly (rad) of the mean anomaly m (rad)."""
    E = m + e * math.sin(m)
    for _ in range(30):
        d = (E - e * math.sin(E) - m) / (1.0 - e * math.cos(E))
        E -= d
        if abs(d) < 1e-12:
            break
    return E


def planet_helio_icrf_km(name: str, T: float) -> np.ndarray:
    """Heliocentric position (km, ICRF axes) of a planet at T (Julian centuries from J2000; TT taken as TDB)."""
    el, rate = PLANET_ELEMENTS[name]
    a, e, inc, L, varpi, node = (x + r * T for x, r in zip(el, rate))
    m = L - varpi
    if name in PLANET_M_TERMS:
        b, c, s, f = PLANET_M_TERMS[name]
        m += b * T * T + c * math.cos(math.radians(f * T)) + s * math.sin(math.radians(f * T))
    m = math.radians((m + 180.0) % 360.0 - 180.0)
    E = _kepler(m, e)
    xp, yp = a * (math.cos(E) - e), a * math.sqrt(1.0 - e * e) * math.sin(E)
    w, O, i = math.radians(varpi - node), math.radians(node), math.radians(inc)
    cw, sw, cO, sO, ci, si = math.cos(w), math.sin(w), math.cos(O), math.sin(O), math.cos(i), math.sin(i)
    ecl = np.array([(cw * cO - sw * sO * ci) * xp + (-sw * cO - cw * sO * ci) * yp,
                    (cw * sO + sw * cO * ci) * xp + (-sw * sO + cw * cO * ci) * yp,
                    (sw * si) * xp + (cw * si) * yp])
    return AU_KM * (_rx(_EPS_J2000) @ ecl)


def planet_icrf_km(name: str, T: float) -> np.ndarray:
    """Geocentric position of a planet (km, ICRF axes): heliocentric + the geocentric Sun."""
    return planet_helio_icrf_km(name, T) + sun_icrf_km(T)


# ----------------------------------------------------------------------------- the major moons (user, 29 October 2026)
# JPL mean elements ([sim.moons]): a precessing ellipse in a reference plane (the Laplace plane of a given pole, the
# planet's equator, or the ecliptic of J2000), the node measured from that plane's ascending node on the ICRF
# equator; the mean anomaly, the argument of periapsis and the node at their rates (_precession: how the table's
# period and precessions read). Not an ephemeris: shape and orientation right, the phase drifts.
def moons() -> dict:
    """{name: elements} of [sim.moons] ({} without the section)."""
    try:
        return {k: dict(v) for k, v in P.section("sim.moons").items()}
    except KeyError:
        return {}


_MOONS = moons()
MOON_NAMES = tuple(_MOONS)


def _plane(pole: np.ndarray) -> np.ndarray:
    """Columns: the plane's ascending node on the ICRF equator, the third axis, its pole (plane -> ICRF)."""
    n = np.cross([0.0, 0.0, 1.0], pole)
    n = n / np.linalg.norm(n) if np.linalg.norm(n) > 1e-12 else np.array([1.0, 0.0, 0.0])
    return np.column_stack([n, np.cross(pole, n), pole])


def _radec(ra: float, dec: float) -> np.ndarray:
    a, d = math.radians(ra), math.radians(dec)
    return np.array([math.cos(d) * math.cos(a), math.cos(d) * math.sin(a), math.sin(d)])


_PREC: dict = {}
_PLANET_J2 = {"mars": 1.956e-3, "jupiter": 1.4696e-2, "saturn": 1.6291e-2, "uranus": 3.343e-3, "neptune": 3.411e-3}


def _precession(name: str) -> tuple:
    """deg/day of the mean anomaly, the argument of periapsis and the node. The node regresses (advances on a
    retrograde orbit). The table's period is the sidereal one (the mean longitude's) for every system but Jupiter's,
    whose period is the precessing ellipse's mean anomaly's (both checked against the known mean motions, 29 October
    2026: to 1e-4 deg/day where the period has enough digits). The apsis advances, but for Jupiter the table gives
    no sense (Io's and Europa's regress, forced by their resonance): the sense whose mean longitude rate is nearer the
    Keplerian mean motion of a with the planet's J2 (_PLANET_J2, at its mean radius)."""
    if name not in _PREC:
        el = _MOONS[name]
        inc = float(el["i_deg"])
        n_rate = 0.0
        if float(el["p_node_y"]) > 0:
            n_rate = (-1.0 if math.cos(math.radians(inc)) > 0 else 1.0) * 360.0 / (365.25 * float(el["p_node_y"]))
        w_abs = 360.0 / (365.25 * float(el["p_apsis_y"])) if float(el["p_apsis_y"]) > 0 else 0.0
        p_rate = 360.0 / float(el["period_d"])
        if el["planet"] != "jupiter":
            _PREC[name] = (p_rate - w_abs - n_rate, w_abs, n_rate)          # P sidereal, the apsis advancing
        else:
            pl = P.get(f"sim.planets.{el['planet']}")
            a = float(el["a_km"])
            j2 = _PLANET_J2["jupiter"] * (float(pl["radius_km"]) / a) ** 2
            n_kep = math.degrees(math.sqrt((float(pl["mu_km3_s2"]) + float(el["mu_km3_s2"])) / a ** 3)) * 86400.0
            n_kep *= 1.0 + 1.5 * j2
            w = min((w_abs, -w_abs), key=lambda x: (abs(p_rate + x + n_rate - n_kep), x < 0))
            _PREC[name] = (p_rate, w, n_rate)                                # P the mean anomaly's
    return _PREC[name]


def satellite_planetocentric_km(name: str, T: float) -> np.ndarray:
    """A moon's position from its planet (km, ICRF axes) at T (Julian centuries from J2000)."""
    el = _MOONS[name]
    d = T * 36525.0 - float(el["epoch_d"])
    inc = float(el["i_deg"])
    m_rate, w_rate, n_rate = _precession(name)
    w, node = float(el["w_deg"]) + w_rate * d, float(el["node_deg"]) + n_rate * d
    m = float(el["m_deg"]) + m_rate * d
    e = float(el["e"])
    E = _kepler(math.radians((m + 180.0) % 360.0 - 180.0), e)
    a = float(el["a_km"])
    xp, yp = a * (math.cos(E) - e), a * math.sqrt(1.0 - e * e) * math.sin(E)
    w, O, i = math.radians(w), math.radians(node), math.radians(inc)
    cw, sw, cO, sO, ci, si = math.cos(w), math.sin(w), math.cos(O), math.sin(O), math.cos(i), math.sin(i)
    r = np.array([(cw * cO - sw * sO * ci) * xp + (-sw * cO - cw * sO * ci) * yp,
                  (cw * sO + sw * cO * ci) * xp + (-sw * sO + cw * cO * ci) * yp,
                  (sw * si) * xp + (cw * si) * yp])
    if el["frame"] == "laplace":
        pole = _radec(float(el["pole_ra_deg"]), float(el["pole_dec_deg"]))
    elif el["frame"] == "equatorial":
        pl = P.get(f"sim.planets.{el['planet']}")
        pole = _radec(float(pl["pole_ra_deg"]), float(pl["pole_dec_deg"]))
    else:
        pole = _rx(_EPS_J2000) @ np.array([0.0, 0.0, 1.0])       # the ecliptic of J2000
    return _plane(pole) @ r


def _kepler_many(m: np.ndarray, e: float) -> np.ndarray:
    """_kepler on an array of mean anomalies (rad)."""
    E = m + e * np.sin(m)
    for _ in range(30):
        d = (E - e * np.sin(E) - m) / (1.0 - e * np.cos(E))
        E = E - d
        if float(np.max(np.abs(d), initial=0.0)) < 1e-12:
            break
    return E


def _satellite_pole(name: str) -> np.ndarray:
    el = _MOONS[name]
    if el["frame"] == "laplace":
        return _radec(float(el["pole_ra_deg"]), float(el["pole_dec_deg"]))
    if el["frame"] == "equatorial":
        pl = P.get(f"sim.planets.{el['planet']}")
        return _radec(float(pl["pole_ra_deg"]), float(pl["pole_dec_deg"]))
    return _rx(_EPS_J2000) @ np.array([0.0, 0.0, 1.0])       # the ecliptic of J2000


def satellite_planetocentric_many_km(name: str, T: np.ndarray) -> np.ndarray:
    """satellite_planetocentric_km at every T of an array at once, (n, 3) km (the 3D views' orbits of the moons, user
    8 November 2026: 23 000 calls one by one when a lunar scenario opened, 1.4 s); the same formulas."""
    el = _MOONS[name]
    d = np.asarray(T, float) * 36525.0 - float(el["epoch_d"])
    inc = float(el["i_deg"])
    m_rate, w_rate, n_rate = _precession(name)
    w, node = float(el["w_deg"]) + w_rate * d, float(el["node_deg"]) + n_rate * d
    m = float(el["m_deg"]) + m_rate * d
    e = float(el["e"])
    E = _kepler_many(np.radians((m + 180.0) % 360.0 - 180.0), e)
    a = float(el["a_km"])
    xp, yp = a * (np.cos(E) - e), a * math.sqrt(1.0 - e * e) * np.sin(E)
    w, O, i = np.radians(w), np.radians(node), math.radians(inc)
    cw, sw, cO, sO, ci, si = np.cos(w), np.sin(w), np.cos(O), np.sin(O), math.cos(i), math.sin(i)
    r = np.stack([(cw * cO - sw * sO * ci) * xp + (-sw * cO - cw * sO * ci) * yp,
                  (cw * sO + sw * cO * ci) * xp + (-sw * sO + cw * cO * ci) * yp,
                  (sw * si) * xp + (cw * si) * yp], axis=1)
    return r @ _plane(_satellite_pole(name)).T


def satellite_icrf_km(name: str, T: float) -> np.ndarray:
    """Geocentric position of a moon (km, ICRF axes): its planet's + its own about it."""
    return planet_icrf_km(_MOONS[name]["planet"], T) + satellite_planetocentric_km(name, T)


# ----------------------------------------------------------------------------- any body (user, 30 October 2026)
def body_icrf_km(name: str, T: float) -> np.ndarray:
    """Geocentric position (km, ICRF axes) of any body of the simulator: the Sun, the Earth (0), the Moon, a planet,
    a major moon."""
    if name == "earth":
        return np.zeros(3)
    if name == "sun":
        return sun_icrf_km(T)
    if name == "moon":
        return moon_icrf_km(T)
    if name in PLANET_ELEMENTS:
        return planet_icrf_km(name, T)
    return satellite_icrf_km(name, T)


def orbit_pole(name: str, T: float) -> np.ndarray:
    """A moon's orbit normal at T (ICRF; its pole: the moons are locked on their planets)."""
    r0 = satellite_planetocentric_km(name, T)
    r1 = satellite_planetocentric_km(name, T + 60.0 / 86400.0 / 36525.0)
    n = np.cross(r0, r1 - r0)
    return n / np.linalg.norm(n)

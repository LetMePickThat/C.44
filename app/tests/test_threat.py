"""Threat score and threat level of a track (row 6.4-DI, step DI-4a, user 9 December 2026; core/track/threat.py)."""
import math

import pytest

from core.track import threat as th
from core.infra.params import P

KKV = {"KKV": 1.0}


def _view(**kw):
    base = dict(r_km=(2000.0, 0.0, 0.0), v_kmps=(-10.0, 0.0, 0.0), class_probs=KKV, identity="hostile")
    base.update(kw)
    return th.TrackView(**base)


def test_capability_follows_the_users_order_and_the_worst_plausible_class():
    """Weights in the user's order (debris = decoy < generic = ST < ship << KKV); C = (1 - lam) expected + lam worst
    plausible (p >= p_min); probabilities normalised; an unknown class refused."""
    w = th.class_weights()
    assert w["DEBRIS"] == w["DECOY"] < w["GENERIC"] == w["ST"] < w["SHIP"] < w["KKV"]
    for c in w:
        assert th.capability({c: 1.0}) == pytest.approx(w[c])
    lam, pmin = P.get("threat.lam"), P.get("threat.p_min")
    mix = {"KKV": 0.3, "DEBRIS": 0.7}
    exp = 0.3 * w["KKV"] + 0.7 * w["DEBRIS"]
    assert th.capability(mix) == pytest.approx((1 - lam) * exp + lam * w["KKV"])
    rare = {"KKV": pmin / 2, "DEBRIS": 1 - pmin / 2}                  # KKV not plausible: the worst is the debris
    exp2 = rare["KKV"] * w["KKV"] + rare["DEBRIS"] * w["DEBRIS"]
    assert th.capability(rare) == pytest.approx((1 - lam) * exp2 + lam * w["DEBRIS"])
    assert th.capability({"KKV": 3.0, "DEBRIS": 7.0}) == pytest.approx(th.capability(mix))
    with pytest.raises(ValueError):
        th.capability({"UFO": 1.0})


def test_intent_identity_order_and_behaviour_cues():
    """Identity weights in the user's order (friendly = neutral < pending < unknown < suspect < hostile); the cues
    raise the intent by a noisy OR (an unknown that manoeuvres clearly: 1 - 0.5 x 0.4 = 0.8)."""
    w = th.identity_weights()
    assert w["friendly"] == w["neutral"] < w["pending"] < w["unknown"] < w["suspect"] < w["hostile"]
    for k in w:
        assert th.intent(_view(identity=k)) == pytest.approx(w[k])
    z1 = P.get("threat.manoeuvre_z1")
    i_man = th.intent(_view(identity="unknown", accel_z=z1))
    assert i_man == pytest.approx(1 - (1 - w["unknown"]) * (1 - P.get("threat.b_manoeuvre")))
    assert th.cue_manoeuvre(P.get("threat.manoeuvre_z0")) == 0.0 and th.cue_manoeuvre(z1 + 5) == 1.0
    both = th.intent(_view(identity="unknown", accel_z=z1, jamming=True))
    assert both > i_man
    tau = P.get("threat.tau_separation_s")
    assert th.cue_separation(0.0) == 1.0 and th.cue_separation(tau) == pytest.approx(math.exp(-1))
    assert th.cue_separation(None) == 0.0
    assert th.intent(_view(identity="pending", hostile_origin=True)) > w["pending"]
    with pytest.raises(ValueError):
        th.intent(_view(identity="ally"))


def test_opportunity_closest_approach_and_prudent_distance():
    """t_cpa, d_cpa of the straight relative motion; d* = d_cpa - k sigma; closing O = P x U; opening rho_open x
    proximity of the present distance; a still object is not closing."""
    d0, t0 = P.get("threat.d0_km"), P.get("threat.t0_s")
    closing, t, d = th.closest_approach((1000.0, 30.0, 0.0), (-5.0, 0.0, 0.0))
    assert closing and t == pytest.approx(200.0) and d == pytest.approx(30.0)
    o, cl, t2, d2, ds = th.opportunity(_view(r_km=(1000.0, 30.0, 0.0), v_kmps=(-5.0, 0.0, 0.0), sigma_dcpa_km=5.0))
    assert ds == pytest.approx(30.0 - P.get("threat.k_sigma") * 5.0)
    assert o == pytest.approx(1 / (1 + (ds / d0) ** 2) / (1 + 200.0 / t0))
    o_open, cl_open, *_ = th.opportunity(_view(v_kmps=(10.0, 0.0, 0.0)))
    assert not cl_open and o_open == pytest.approx(P.get("threat.rho_open") / (1 + (2000.0 / d0) ** 2))
    assert not th.closest_approach((10.0, 0.0, 0.0), (0.0, 0.0, 0.0))[0]
    near_soon = th.opportunity(_view(r_km=(300.0, 0.0, 0.0)))[0]
    far_late = th.opportunity(_view(r_km=(30000.0, 0.0, 0.0)))[0]
    wide = th.opportunity(_view(r_km=(2000.0, 200.0, 0.0)))[0]
    assert near_soon > th.opportunity(_view())[0] > far_late and th.opportunity(_view())[0] > wide


def test_score_examples_and_monotony():
    """A hostile KKV closing on the ship is in the top level, a receding debris in the bottom one; S never
    decreases when one factor grows; the floors keep a debris on a collision course above zero."""
    n = th.n_levels()
    kkv = th.score(_view(r_km=(300.0, 0.0, 0.0)))
    assert th.level_of(kkv.score) == n - 1
    deb = th.score(_view(class_probs={"DEBRIS": 1.0}, identity="neutral", v_kmps=(3.0, 0.0, 0.0)))
    assert th.level_of(deb.score) == 0
    hit = th.score(_view(class_probs={"DEBRIS": 1.0}, identity="pending"))
    assert hit.score > deb.score > 0.0
    a = th.score(_view(identity="unknown", class_probs={"GENERIC": 1.0}))
    assert th.score(_view(identity="suspect", class_probs={"GENERIC": 1.0})).score >= a.score
    assert th.score(_view(identity="unknown", class_probs={"SHIP": 1.0})).score >= a.score
    assert th.score(_view(identity="unknown", class_probs={"GENERIC": 1.0}, r_km=(500.0, 0.0, 0.0))).score >= a.score
    c, i, o = a.capability, a.intent, a.opportunity
    f = lambda x, k: max(x, P.get(f"threat.floor_{k}")) ** P.get(f"threat.a_{k}")           # noqa: E731
    assert a.score == pytest.approx(f(c, "capability") * f(i, "intent") * f(o, "opportunity"))


def test_overrides():
    """Friendly / neutral capped unless on a collision course; a kill assessment lifts S; designated S = 1."""
    cap = P.get("threat.s_friend_cap")
    fr = th.score(_view(identity="friendly", r_km=(2000.0, 300.0, 0.0)))
    assert fr.score <= cap + 1e-15
    on_course = th.score(_view(identity="friendly"))                  # head-on, passing distance 0
    assert on_course.score > cap and on_course.override == ""
    ka = th.score(_view(class_probs={"DEBRIS": 1.0}, identity="neutral", v_kmps=(3.0, 0.0, 0.0), kill_assessment=True))
    assert ka.score == pytest.approx(P.get("threat.s_kill_assessment")) and ka.override == "kill assessment"
    ds = th.score(_view(class_probs={"DEBRIS": 1.0}, identity="neutral", v_kmps=(3.0, 0.0, 0.0), designated=True))
    assert ds.score == 1.0 and ds.override == "designated"


def test_levels_and_hysteresis():
    """L_k for S in [k/n, (k+1)/n), S = 1 in the top level; from a previous level a track moves only when S passes
    the threshold by the hysteresis; a large jump moves at once."""
    n, h = th.n_levels(), P.get("threat.hysteresis")
    assert n == 10
    assert [th.level_of(k / n) for k in range(n)] == list(range(n)) and th.level_of(1.0) == n - 1
    assert th.level_of(0.0) == 0 and th.level_of(0.5 - 1e-9) == 4
    assert th.level_of(0.5 + h / 2, previous=4) == 4                  # just above the threshold: stays
    assert th.level_of(0.5 + h + 1e-9, previous=4) == 5               # passed by h: moves up
    assert th.level_of(0.5 - h / 2, previous=5) == 5                  # just below: stays
    assert th.level_of(0.5 - h - 1e-9, previous=5) == 4               # passed by h: moves down
    assert th.level_of(0.95, previous=2) == 9 and th.level_of(0.05, previous=8) == 0


def test_level_parameter_sets():
    """DI-4b: L0 and the top level as set; between, geometric for the period, zone and accuracies, linear for the
    Pd; the rank in P3 is the level; a level's own section overrides its keys; a level out of range refused."""
    n = th.n_levels()
    lo, hi = P.section("threat.level_L0"), P.section(f"threat.level_L{n - 1}")
    l0, l9 = th.level_params(0), th.level_params(n - 1)
    for key in th.LEVEL_KEYS:
        assert getattr(l0, key) == pytest.approx(lo[key]) and getattr(l9, key) == pytest.approx(hi[key])
    ps = [th.level_params(k) for k in range(n)]
    assert all(a.period_s > b.period_s and a.range_acc_m > b.range_acc_m and a.pd_update < b.pd_update
               for a, b in zip(ps, ps[1:]))
    k = 6
    x = k / (n - 1)
    assert ps[k].period_s == pytest.approx(lo["period_s"] * (hi["period_s"] / lo["period_s"]) ** x)
    assert ps[k].pd_update == pytest.approx(lo["pd_update"] + (hi["pd_update"] - lo["pd_update"]) * x)
    assert [p.rank for p in ps] == list(range(n))
    with pytest.raises(ValueError):          # levels above the score's (L10, CMS only) exist: refused past the last
        th.level_params(th.max_level() + 1)


def test_a_level_section_overrides_its_keys(monkeypatch):
    real = th._level_section
    monkeypatch.setattr(th, "_level_section", lambda k: {"period_s": 7.0} if k == 4 else real(k))
    p4 = th.level_params(4)
    assert p4.period_s == 7.0 and p4.pd_update == pytest.approx(real(0)["pd_update"] + (real(th.n_levels() - 1)
                                                                  ["pd_update"] - real(0)["pd_update"]) * 4 / 9)


def test_domain_of_interest_radius_is_a_mission_option():
    """DI-3a: global.di_radius_km of the mission, else the default of [tool.mission_defaults]; checked > 0 by the
    mission validation."""
    from core.infra import mission as md
    dflt = P.get("tool.mission_defaults.di_radius_km")
    assert th.di_radius_km(None) == dflt and th.di_radius_km({"global": {}}) == dflt
    assert th.di_radius_km({"global": {"di_radius_km": 1234.0}}) == 1234.0
    g = md.empty_mission()["global"]
    assert not md.validate_global(dict(g, di_radius_km=500.0))
    assert any("di_radius_km" in e for e in md.validate_global(dict(g, di_radius_km=0.0)))
    assert any("di_radius_km" in e for e in md.validate_global(dict(g, di_radius_km="far")))


def test_domain_and_cut_offs():
    """DI-4c: dropped when it leaves the domain of interest (even protected); protected (designated or level >=
    protected_from_level) never cut else; cut when cost > kappa x S; cut when S < s_drop for t_drop_s; the cut order
    is cost / S."""
    R = th.di_radius_km(None)
    kap, sd, td = P.get("threat.kappa"), P.get("threat.s_drop"), P.get("threat.t_drop_s")
    top = P.get("threat.protected_from_level")
    inside, outside = (R * 0.5, 0.0, 0.0), (0.0, R * 1.01, 0.0)
    assert th.in_domain(inside) and not th.in_domain(outside)
    assert th.in_domain(outside, {"global": {"di_radius_km": R * 2}})
    assert th.cut_reason(outside, 1.0, 9, 0.0, 0.0, designated=True) == th.OUT_OF_DOMAIN
    assert th.cut_reason(inside, 0.5, 5, 0.0, 0.0) is None
    assert th.cut_reason(inside, 0.5, 5, kap * 0.5 * 1.01, 0.0) == th.TOO_COSTLY
    assert th.cut_reason(inside, 0.5, 5, kap * 0.5 * 0.99, 0.0) is None
    assert th.cut_reason(inside, 0.5, top, 1.0, 0.0) is None                       # protected level
    assert th.cut_reason(inside, 0.5, 3, 1.0, 0.0, designated=True) is None         # designated
    s = sd / 2
    since = th.low_since(None, 100.0, s)
    assert since == 100.0 and th.low_since(since, 110.0, s) == 100.0 and th.low_since(since, 120.0, sd) is None
    assert th.cut_reason(inside, s, 0, 0.0, 100.0 + td * 0.9, low_since_s=since) is None
    assert th.cut_reason(inside, s, 0, 0.0, 100.0 + td, low_since_s=since) == th.LOW_THREAT
    assert th.cost_per_threat(0.02, 0.1) > th.cost_per_threat(0.02, 0.5) > th.cost_per_threat(0.01, 0.5)

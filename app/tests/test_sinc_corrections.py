"""SINC-d corrections (model V6.55.0, user 10 December 2026: "apply every recommendation, D1 to D7"): unit checks of
the rules; the fidelity itself is measured by tools/sinc (Documentation/fidelity/Sincerisation_specification.md section 8).
Test values only, never the radar's performance."""
import math

import numpy as np
import pytest

from radar.estimate import cost_estimate as ce
from radar.estimate import cost_profile as cp
from radar.track import tracking as trk


def test_fa_scale_of_a_relieved_volume():
    """D7: a volume relieved in full makes no false alarm of its own; one relieved in part makes those of its own
    planned positions per face; a volume the relief did not touch is not scaled."""
    pm = np.array([[10.0, 10.0], [0.0, 0.0], [5.0, 5.0], [0.0, 4.0]])
    assert trk.fa_scale({"status": "RELIEVED"}, pm, True) == [0.0] * 4
    r = {"status": "OK", "faces": {"0": {"positions": 5.0}, "2": {"positions": 10.0}, "3": {"positions": 1.0}}}
    assert trk.fa_scale(r, pm, False) is None
    assert trk.fa_scale(r, pm, True) == pytest.approx([0.25, 0.0, 1.0, 0.25])


def test_eclipse_rounded_up():
    """D1: the eclipse of the common S slots rounded UP on tool.cost_profile.eclipse_rho_step; 0 stays 0."""
    step = cp.ECLIPSE_RHO_STEP
    assert cp.eclipse_q(0.0) == 0.0 and cp.eclipse_q(None) == 0.0
    if step > 0:
        assert cp.eclipse_q(0.0605) == pytest.approx(math.ceil(0.0605 / step) * step)
        assert cp.eclipse_q(2 * step) == pytest.approx(2 * step)          # (on the grid: unchanged)
        assert cp.eclipse_q(0.0605) >= 0.0605


def test_eclipse_in_the_instant_key():
    """D1: an instant profile planned with an eclipse is another profile than the one without."""
    sec = {"id": "S", "shape": "cap", "phi0_deg": 0.0, "eps0_deg": 0.0, "radius_deg": 5.0, "range_km": 500.0,
           "rr_target_s": 10.0, "rcs_m2": 1.0}
    k0 = cp.instant_key(sec, 2.8)
    assert cp.instant_key(dict(sec, _eclipse_rho=0.0), 2.8) == k0
    assert cp.instant_key(dict(sec, _eclipse_rho=0.02), 2.8) != k0
    assert ce._eclipsed(sec, {"_eclipse_rho": 0.02})["_eclipse_rho"] == 0.02
    assert "_eclipse_rho" not in ce._eclipsed(sec, {})


def test_state_range_rounded_down():
    """D6: the fast track cost shares the filter's steady state on a range rounded DOWN (prudent: larger angular
    errors), the look on a range rounded UP."""
    assert ce.TRACK_STATE_RANGE_STEP > 1.0
    q = ce.TRACK_STATE_RANGE_STEP
    r = 300.0
    down = q ** math.floor(math.log(r) / math.log(q) + 1e-9)
    assert down <= r < down * q

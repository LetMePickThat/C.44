"""Range ambiguity of the search looks in the play (user, 13 December 2026, Documentation/radar/Range_ambiguity_model.md):
an echo beyond the range a look processes is folded in its own train or offered to the looks listening when it returns.
Fast tests on a synthetic look table (no plan computed)."""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from radar.loop import outcome as lo
from radar.loop.interface import Echo, Look
from radar.loop.tables import LookTables, SectorTable
from radar.plan import montecarlo as mc
from radar.plan import optimizer as mo
from radar.rf import radar_model as rm

F_GHZ = 2.7
R_BIN = 500.0


def _outcome(n_pulses: int = 1, pri_s: float = 1e-3, tau_s: float = 1e-5, n_blocks: int = 1, beams: bool = False,
             seed: int = 3) -> "lo.Outcome":
    """An Outcome on one sector "X" with one scan bin: 30 dB at R_BIN for the reference RCS, no position losses; beams:
    the S TX and RX patterns (lattice 1.4 TX beamwidths), else no gain loss at any offset."""
    tx = rm.PATTERNS["S"].tx
    rx = rm.rx_beam("S")
    bm = mc.BinModel(n=n_blocks, shape=math.inf, threshold=0.0, x_req_db=30.0, x_avail_db=30.0, r_bin_km=R_BIN,
                     short=False, pos_l=(0.0,), pos_w=(1.0,), pfa=1e-6,
                     tx_cell=1.4 * tx.hpbw if beams else 0.0, tx_beam=tx if beams else None,
                     rx_cell=rm.RX_BEAM_SPACING_HPBW * rx.hpbw if beams else 0.0, rx_beam=rx if beams else None)
    from radar.rf import detection
    thr = float(detection.threshold(n_blocks, 1e-6))
    st = SectorTable(sid="X", freq_ghz=F_GHZ, band="S", rcs_ref_dbsm=0.0, theta_bin_deg=float(mo.THETA_BIN_DEG),
                     theta_deg=np.array([0.0, 90.0]), h=np.array([1.0, 1.0]), valid=np.array([True]),
                     x_avail_db=np.array([30.0]), r_bin_km=np.array([R_BIN]), n_samples=np.array([n_blocks]),
                     threshold=np.array([thr]), pfa=np.array([1e-6]), shape=np.array([math.inf]),
                     short=np.array([False]), waveform=["w"], models={0: bm})
    oc = lo.Outcome(LookTables(1, None, None, {"X": st}), seed=seed)
    wf = SimpleNamespace(n=n_pulses, pri_s=pri_s, tx_block_s=tau_s, staggered=False)
    oc.plans = {"X": {"wf": [wf]}}
    return oc


def _look(look_id: int, t: float, d=(1.0, 0.0, 0.0)) -> Look:
    d = np.asarray(d, float) / np.linalg.norm(d)
    return Look(look_id=look_id, t_s=t, face=0, band="S", dir_ship=tuple(float(x) for x in d), freq_ghz=F_GHZ,
                pol="V", waveform="X:0", hpbw_deg=1.0)


def _echo(look_id: int, r_km: float, rcs: float = 0.0) -> Echo:
    return Echo(look_id=look_id, range_km=r_km, range_rate_mps=-100.0, off_u_deg=0.0, off_v_deg=0.0, rcs_dbsm=rcs)


def test_range_ambiguity_no_change_inside_the_window():
    """An echo within the range the look processes is judged as before, bit for bit: same SNR, same detections,
    same draws of the outcome's generator (with or without the model), and the model's generator untouched."""
    lk = _look(0, 1.0)
    echoes = [_echo(0, 100.0), _echo(0, 300.0, -25.0), _echo(0, 499.0, 5.0)]
    a = _outcome()
    b = _outcome()
    ra = a.look(lk, echoes, [], None, None)                # the model off (no listening range given)
    rb = b.look(lk, echoes, [], None, 500.0)               # the model on, every echo inside 500 km
    assert ra == rb
    assert a.rng.bit_generator.state == b.rng.bit_generator.state
    assert b.rng_amb.bit_generator.state == _outcome().rng_amb.bit_generator.state
    assert not any(b.strays.values()) and all(d.amb == lo.AMB_CLEAN for d in rb[1])
    # a far echo added after them leaves their draws and detections as they were
    c = _outcome()
    rc = c.look(lk, echoes + [_echo(0, 1500.0, 40.0)], [], None, 500.0)
    assert rc[0][:3] == rb[0] and [d for d in rc[1] if d.echo_index < 3] == rb[1]


def test_range_ambiguity_in_dwell_fold():
    """A train of 4 pulses at PRI (R_ua = c PRI / 2 = 500 km), processed to 450 km: an echo at 1200 km returns two
    PRIs late (m = 2), plot at 200 km, in the same beam, with the integration of n - m = 2 pulses (coherent block of
    4: -20 log(4 / 2) = -6 dB); at 2100 km (m = 4 = n) no pulse returns in the train: a stray echo, no plot."""
    pri = 2.0 * 500.0 / lo.C_KMPS
    oc = _outcome(n_pulses=4, pri_s=pri, tau_s=1e-5, n_blocks=1)
    lk = _look(0, 1.0)
    e = _echo(0, 1200.0, 30.0)
    got = [oc.look(lk, [e], [], None, 450.0)[1] for _ in range(50)]
    dets = [d for det in got for d in det]
    assert dets and all(d.amb == lo.AMB_FOLDED and d.echo_index == 0 for d in dets)
    assert all(d.range_km == pytest.approx(200.0, abs=1e-6) for d in dets)
    assert all(d.off_u_deg == 0.0 and d.off_v_deg == 0.0 for d in dets)
    snr_full = oc.mean_snr_db(lk, e)
    assert all(d.snr_db == pytest.approx(snr_full - 20.0 * math.log10(2.0), abs=1e-9) for d in dets)
    oc2 = _outcome(n_pulses=4, pri_s=pri, tau_s=1e-5, n_blocks=4)     # noncoherent: 2 of 4 samples, -3 dB
    d2 = [d for _ in range(50) for d in oc2.look(lk, [e], [], None, 450.0)[1]]
    assert d2 and all(d.snr_db == pytest.approx(snr_full - 10.0 * math.log10(2.0), abs=1e-9) for d in d2)
    oc3 = _outcome(n_pulses=4, pri_s=pri, tau_s=1e-5)
    assert oc3.look(lk, [_echo(0, 2100.0, 40.0)], [], None, 450.0)[1] == []
    assert oc3.amb_counts.get("strays") == 4                  # (each pulse returns after the train)
    oc4 = _outcome(n_pulses=4, pri_s=pri, tau_s=1e-5)         # folded beyond the processed cells: lost
    assert oc4.look(lk, [_echo(0, 1480.0, 40.0)], [], None, 450.0)[1] == []
    assert oc4.amb_counts.get("lost_unprocessed") == 1


def test_range_ambiguity_eclipse_per_pulse():
    """The folded echo of a train is lost when its delay modulo the PRI falls in a pulse (the confirmation looks'
    rule): at m R_ua + 1 km with a pulse of 20 us (3 km) it returns while the train transmits."""
    pri = 2.0 * 500.0 / lo.C_KMPS
    oc = _outcome(n_pulses=4, pri_s=pri, tau_s=2e-5)
    lk = _look(0, 1.0)
    assert not any(oc.look(lk, [_echo(0, 1001.0, 40.0)], [], None, 450.0)[1] for _ in range(20))
    assert oc.amb_counts.get("eclipsed_in_train") == 20
    assert any(oc.look(lk, [_echo(0, 1010.0, 40.0)], [], None, 450.0)[1] for _ in range(5))


def test_range_ambiguity_offered_to_the_next_look_sidelobe():
    """A single pulse whose echo returns after its 500 km window (1500 km: 10 ms) is offered to the look of the same
    face and band listening then: apparent range c (t_rx - t_B) / 2, received in that look's RX sidelobes (far below
    its main lobe), eclipsed when the band transmits then, lost when nothing listens; looked along its own axis by the
    next look it is detected at the apparent range."""
    oc = _outcome(beams=True)
    a = _look(0, 1.0)
    e = _echo(0, 1500.0, 40.0)
    assert oc.look(a, [e], [], None, 500.0)[1] == []
    t_rx = 1.0 + 2.0 * 1500.0 / lo.C_KMPS
    assert oc.amb_counts.get("strays") == 1 and oc.strays[(0, "S")][0][0] == pytest.approx(t_rx)
    # the next look, 30 deg away on the face, listening at t_rx: sidelobes
    b = _look(1, t_rx - 0.002, (math.cos(math.radians(30.0)), math.sin(math.radians(30.0)), 0.0))
    snr_main = oc.mean_snr_db(a, e)
    side = oc.look(b, [], [], None, 500.0)[1]
    assert oc.amb_counts.get("offers") == 1 and oc.amb_counts.get("strays_offered") == 1
    off = np.array([math.sin(math.radians(30.0)), 0.0]) / (rm.lambda_m(F_GHZ) / rm.ARRAY_ENVELOPE_M)
    loss, _off_rx = oc._rx_far_loss_db(oc.tables.sectors["X"].models[0], off, F_GHZ)
    assert loss > 30.0                                         # (a far sidelobe, well below the main lobe)
    assert all(d.snr_db < snr_main - 30.0 for d in side)
    assert all(d.amb == lo.AMB_STRAY and d.src == (0, 0) and d.echo_index == -1 for d in side)
    # the same echo seen by a look along the target's axis: main lobe, detected at the apparent range
    oc2 = _outcome(beams=True)
    oc2.look(a, [e], [], None, 500.0)
    c = _look(2, t_rx - 0.002)
    got = oc2.look(c, [], [], None, 500.0)[1]
    assert len(got) == 1 and got[0].amb == lo.AMB_STRAY
    assert got[0].range_km == pytest.approx(0.5 * lo.C_KMPS * 0.002, abs=1e-6)
    assert got[0].snr_db == pytest.approx(snr_main, abs=1e-9)        # (main lobe, one pulse of one)
    # eclipsed when the band transmits at t_rx
    oc3 = _outcome(beams=True)
    oc3.look(a, [e], [], None, 500.0)
    assert oc3.look(c, [], [(t_rx - 1e-6, t_rx + 1e-6)], None, 500.0)[1] == []
    assert oc3.amb_counts.get("strays_eclipsed") == 1
    # nothing listens: dropped as lost when a much later look is judged
    oc4 = _outcome(beams=True)
    oc4.look(a, [e], [], None, 500.0)
    oc4.look(_look(3, t_rx + 5.0), [], [], None, 500.0)
    assert oc4.amb_counts.get("strays_lost") == 1 and not oc4.strays[(0, "S")]

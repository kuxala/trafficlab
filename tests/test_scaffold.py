"""Conventions: one file per package under tests/, plain pytest, no mocks of SUMO.
Anything that simulates more than a few seconds is marked @pytest.mark.slow (`make test` skips it)."""
import numpy as np
import pytest

from trafficlab.contracts import Phase, Scenario, SignalPlan, Site
from trafficlab.model import analytic
from trafficlab.optim import experiment
from trafficlab.sim import network
from trafficlab.vision import extract, synth


def test_site_round_trips_and_rejects_unknown_movement():
    site = synth.synthetic_site()
    assert Site.model_validate_json(site.model_dump_json()) == site
    broken = site.model_dump()
    broken["signal"]["phases"][0]["green"].append("N_X")
    with pytest.raises(ValueError, match="unknown movements"):
        Site.model_validate(broken)


def test_pedestrian_minimum_green_is_enforced():
    site = synth.synthetic_site()
    phase = site.signal.phases[0]
    assert analytic.min_green(site, phase) == pytest.approx(7 + 14 / 1.2)
    short = SignalPlan(phases=[phase.model_copy(update={"green_s": 10.0}), site.signal.phases[1]])
    assert any("minimum" in v for v in experiment.violations(site, short))
    assert experiment.violations(site, site.signal) == []


def test_turn_ban_without_reassignment_is_refused():
    site = synth.synthetic_site()
    with pytest.raises(NotImplementedError):
        network.effective(site, Scenario(id="ban", label="ban", kind="turn_ban", banned_movements=["N_E"]))


def test_identical_arms_have_zero_delta():
    values = np.array([40.0, 42.0, 45.0, 39.0])
    delta = experiment.bootstrap_delta(values, values, "mean_delay_s")
    assert (delta.mean, delta.ci95_low, delta.ci95_high) == (0.0, 0.0, 0.0)


def test_point_in_polygon():
    square = [(0, 0), (10, 0), (10, 10), (0, 10)]
    assert extract.inside(np.array([5.0, 15.0]), np.array([5.0, 5.0]), square).tolist() == [True, False]


def test_green_states_never_give_two_conflicting_protected_greens():
    site = synth.synthetic_site()
    phase: Phase = site.signal.phases[0]
    lefts = [m for m in phase.green if site.movement(m).turn == "left"]
    assert lefts and all(network._green_char(site, phase, m) == "g" for m in lefts)

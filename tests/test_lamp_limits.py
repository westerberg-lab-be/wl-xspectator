"""The behavior lamp's two current limits, in SIMULATION (`tools/simulate_lamp.py`, ngspice; nothing is measured).

No single fault may bring the light at the eyes over 90 W/m2 (docs/superpowers/specs/2026-12-27-lamp-limit-design.md). The runs here
are the faults that lean on one limit alone; the committed tables hold all of them, and must be the tables of today's circuit."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

import simulate_lamp as sim

needs_ngspice = pytest.mark.skipif(sim.ngspice() is None, reason="ngspice is not installed: the lamp's faults are not simulated here")


def fault_table(head: str, after: str) -> list[dict[str, str]]:
    text = sim.TABLES.read_text()
    part = text[text.index(head):text.index(after)]
    rows = [[c.strip() for c in line.strip("|").split("|")] for line in part.splitlines() if line.startswith("|")]
    return [dict(zip(rows[0], r)) for r in rows[2:]]


def over(rows: list[dict[str, str]]) -> dict[str, str]:
    """The faults that are not known to be safe: over 90, or without any figure."""
    figure = lambda r: re.match(r"[\d.]+", r["Light, W/m2"])
    return {r["Fault"]: r["Light, W/m2"] for r in rows if figure(r) is None or float(figure(r)[0]) > sim.LIGHT_MAX}


def test_a_fault_without_a_result_is_no_pass():
    def fails(_):
        raise sim.SimError("no solver finished")
    text, worst, _, _ = sim.section_faults(fails, sim.Lamp(rows=2), (sim.LIMIT2_GONE,))
    cells = [c.strip() for c in text.splitlines()[2].strip("|").split("|")]
    assert cells[1] == sim.NO_RESULT and worst > sim.LIGHT_MAX
    assert over([{"Fault": cells[0], "Light, W/m2": cells[1]}, {"Fault": "safe", "Light, W/m2": "82.4"}]) == {sim.LIMIT2_GONE: sim.NO_RESULT}


def test_the_tables_are_of_todays_circuit():
    assert sim.set_values(sim.Lamp()) in sim.TABLES.read_text(), "run tools/simulate_lamp.py again: a value changed since the tables were written"


def test_no_single_fault_in_the_tables_passes_90():
    two, one = fault_table("## 2. One fault at a time", "## 2a. "), fault_table("## 2a. ", "## 2b. ")
    assert {r["Fault"] for r in two} == set(sim.all_faults())
    assert {r["Fault"] for r in one} == set(sim.ONE_ROW)
    assert over(two) == {} and over(one) == {}


def test_limit_2_at_its_highest_stays_the_lower_limit():
    p = sim.Lamp()
    assert sim.limit2(sim.limit2_max(p)) < sim.LIMIT2_MOST < sim.LIMIT1_LOW


@needs_ngspice
def test_each_limit_alone_keeps_the_light_under_90():
    assert sim.over_the_limit(sim.Lamp(rows=2)) == {}


PAST_LIMIT_2 = ("P1 onto LA1", "N2 onto LA1", "N1 onto LB12", "ND onto LA2")  # 24 V reaches a row's LEDs behind limit 2


@needs_ngspice
@pytest.mark.parametrize("rows, names", [(2, PAST_LIMIT_2), (1, PAST_LIMIT_2[:3])])
def test_24_v_onto_the_leds_is_held_by_limit_1(rows, names):
    assert sim.over_the_limit(sim.Lamp(rows=rows), names) == {}


@needs_ngspice
def test_24_v_onto_the_leds_passes_without_limit_1():
    assert set(sim.over_the_limit(sim.Lamp(rows=2, limit1=1.5), ("P1 onto LA1",))) == {"P1 onto LA1"}


@needs_ngspice
def test_the_light_is_read_in_the_leds_wherever_the_current_comes_in():
    # the string's own current, ahead of the LEDs, reads none of it: it once called this fault dark
    steady = sim.measure_fault("P1 onto LA1", sim.Lamp(rows=1), sim.all_faults()["P1 onto LA1"])[1]
    assert steady.average > 0.9
    late = steady.run["t"] > steady.run.lamp.end - 0.04
    assert abs(steady.run["i(vstr1)"][late].mean()) < 0.05


def test_the_24_v_side_onto_every_point_of_both_rows_is_in_the_list():
    faults = set(sim.all_faults())
    points = ("VC", "LA1", "LB11", "LB12", "LD1", "LA2", "LB21", "LB22", "LD2")
    missing = {f"{a} onto {b}" for a in ("P1", "N1", "ND", "N2") for b in points} - faults
    assert missing == {"N2 onto VC"} and sim.LIMIT2_GONE in faults  # the same thing by its other name


@needs_ngspice
def test_a_wrong_resistor_in_limit_2_is_seen():
    # limit 1 hides it until limit 1 is the one that failed
    assert set(sim.over_the_limit(sim.Lamp(rows=2, r1=1.6))) == {sim.LIMIT1_SHORT}


@needs_ngspice
def test_a_limit_1_set_too_high_is_seen():
    assert set(sim.over_the_limit(sim.Lamp(rows=2, limit1=1.5))) == {sim.LIMIT2_GONE, "R1A short"}


@needs_ngspice
def test_both_limits_gone_is_over():
    p = sim.fault_corner(sim.Lamp(rows=2, faults=("limit1", "tie:N2:VC"), trigger="on", fault_at=0.08, end=0.2, blind=True))
    assert sim.measure("both", p).light > 95


@needs_ngspice
def test_the_hold_off_is_not_counted_as_a_limit():
    # without limit 2 the hold-off darkens the lamp for 0.3 s, longer than these runs: that must not pass for a safe lamp
    steady = sim.measure_fault("gone", sim.Lamp(rows=2), sim.all_faults()[sim.LIMIT2_GONE])[1]
    assert steady.average > 0.9


@needs_ngspice
def test_the_light_waits_for_the_supply_and_comes_on_once():
    p = dict(sim.start_cases())["start, trigger already high, 2 rows"]
    r = sim.simulate(p)
    lit = r["i(vled1)"] + r["i(vled2)"] > 0.05
    assert not lit[r["t"] < 0.25].any()
    assert lit[r["t"] > 0.6].all()


def marked(faults: tuple[str, ...], marks: tuple[float, ...] = (1e3, 1e3, 1e3)) -> float:
    """The light's current, A, half a second after the supply came on with the trigger held on."""
    return sim.measure("marks", sim.Lamp(marks=marks, faults=faults, fault_at=1e-5, trigger="on", warm=False, end=0.5, step=5e-5)).average


@needs_ngspice
def test_right_marks_light_and_each_way_alone_refuses_a_missing_one():
    way1, way2, missing = ("tie:EN:SB1",), ("tie:SB1:RT1",), (1e3, 1e7, 1e3)  # bridges over one way's two switches
    assert marked(()) > 0.7
    assert marked(way1, missing) < 0.001 and marked(way2, missing) < 0.001
    assert marked(way1 + way2, missing) > 0.7  # without both ways nothing refuses it: the test can see a light


@needs_ngspice
@pytest.mark.parametrize("gone", ["U7A,U7B", "U8A,U8B", "U7A,U7B,U8A,U8B", "Q7", "Q10"])
def test_marks_fitted_by_half_are_dark(gone):
    assert marked((f"gone:{gone}",)) < 0.001


@needs_ngspice
def test_the_choke_keeps_a_surge_off_u1():
    case = next(p for n, p in sim.surge_cases() if "store still empty | 28.3 | 1 | C1 cold" in n)
    across = lambda p: float((lambda r: r["v(n2u)"] - r["v(n3a)"])(sim.simulate(p)).max())
    allowed = sim.U1_MOST * (1 - sim.SURGE_MARGIN)
    assert across(replace(case, opening=2e-7)) < allowed < across(replace(case, opening=2e-7, l1=1e-3))


def drawn(way: str | None, rows: int, volts: float, dv: float) -> float:
    r = sim.simulate(sim.lost_reading(way, rows, volts, dv))
    return r.mean(r["i(v1)"], 0.2, 0.3)


@needs_ngspice
@pytest.mark.parametrize("way", list(sim.LOST))
def test_the_check_before_a_session_finds_a_lost_limit_2_with_two_rows(way):
    # the lowest supply and units of the highest voltage, cold: the least a lamp without limit 2 can draw
    assert drawn(way, 2, sim.PLUG_DIP, sim.LED.dv_high + sim.LED.dv_cold) * (1 - sim.READ_ERROR) > sim.READ_FAIL


@needs_ngspice
def test_with_one_row_only_the_test_at_24_v_finds_every_way():
    worst, dv = "U1A adj open", sim.LED.dv_high + sim.LED.dv_cold
    assert drawn(worst, 1, 24.0, dv) * (1 - sim.READ_ERROR) > sim.READ_FAIL
    assert drawn(worst, 1, 21.1, dv) < sim.READ_FAIL  # the gap that the circuit document states


@needs_ngspice
def test_a_sound_lamp_at_its_highest_passes_the_check():
    p = sim.limit2_max(sim.Lamp(rows=2, supply=sim.BRICK_FAILED, driver=1.0, led_dv=sim.LED.dv_low, trigger="on", end=0.3, step=5e-5))
    r = sim.simulate(p)
    assert r.mean(r["i(v1)"], 0.2, 0.3) * (1 + sim.READ_ERROR) < sim.READ_FAIL

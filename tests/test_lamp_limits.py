"""The behavior lamp's two current limits, in SIMULATION (`tools/simulate_lamp.py`, ngspice; nothing is measured).

No single fault may bring the light at the eyes over 90 W/m2 (docs/superpowers/specs/2026-12-27-lamp-limit-design.md). The runs here
are the faults that lean on one limit alone; the committed tables hold all of them, and must be the tables of today's circuit."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

import simulate_lamp as sim

needs_ngspice = pytest.mark.skipif(sim.ngspice() is None, reason="ngspice is not installed: the lamp's faults are not simulated here")


def fault_table() -> list[list[str]]:
    text = sim.TABLES.read_text()
    part = text[text.index("## 2. One fault at a time"):text.index("## 3. ")]
    rows = [[c.strip() for c in line.strip("|").split("|")] for line in part.splitlines() if line.startswith("|")]
    return [dict(zip(rows[0], r)) for r in rows[2:]]


def test_the_tables_are_of_todays_circuit():
    p = sim.Lamp()
    want = (f"limit 1 {p.limit1:g} A, R1A beside R1B {p.r1:g} ohm (limit 2 {sim.limit2(p):.3f} A), R2A + R2B {p.r2:g} ohm, "
            f"R3 {p.r3:g} ohm, C2 {p.c2 * 1e6:g} uF.")
    assert want in sim.TABLES.read_text() and p.led.name in sim.TABLES.read_text(), "run tools/simulate_lamp.py again: a value changed since the tables were written"


def test_no_single_fault_in_the_tables_passes_90():
    rows = fault_table()
    assert {r["Fault"] for r in rows} == set(sim.all_faults())
    over = {r["Fault"]: r["Light, W/m2"] for r in rows if float(re.match(r"[\d.]+", r["Light, W/m2"])[0]) > sim.LIGHT_MAX}
    assert not over


@needs_ngspice
def test_each_limit_alone_keeps_the_light_under_90():
    assert sim.over_the_limit(sim.Lamp()) == {}


@needs_ngspice
def test_a_wrong_resistor_in_limit_2_is_seen():
    # limit 1 hides it until limit 1 is the one that failed
    assert set(sim.over_the_limit(replace(sim.Lamp(), r1=2.0))) == {"limit 1 shorted (nothing limits in the box)"}


@needs_ngspice
def test_a_limit_1_set_too_high_is_seen():
    assert set(sim.over_the_limit(replace(sim.Lamp(), limit1=0.60))) == {"limit 2 bypassed as a whole (24 V behind D1 to the store)",
                                                                         "R1A short"}


@needs_ngspice
def test_both_limits_gone_is_far_over():
    p = sim.fault_corner(sim.Lamp(faults=("limit1", "tie:N2:VC"), trigger="on", fault_at=0.1, end=0.25))
    assert sim.measure("both", p).light > 120

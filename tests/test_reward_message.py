"""The message of a reward (`docs/contracts/reward-message.md`): the Python side, the golden bytes, and what C++ makes of the
same bytes (`xspectator_replay --reward-messages`). C++'s own half: `tests/cpp/reward_message_test.cpp`."""

from __future__ import annotations

import json
import re
import struct
import subprocess
import zlib
from dataclasses import fields, replace
from pathlib import Path

import numpy as np
import pytest

import make_golden_reward as golden
import signals_replay as rp
from wl_xspectator import rewardmsg as r

CONTRACT = Path(__file__).resolve().parent.parent / "docs" / "contracts" / "reward-message.md"
MESSAGES = golden.session()
NONE_YET, BEGINS, ENDED, BUTTON_BEGINS, BUTTON_ENDED = MESSAGES[:5]
MOST = 2**16 - 1
_FORMATS = {"4 bytes": "4s", "u8": "B", "u16": "H", "u32": "I", "u64": "Q", "i64": "q"}


def _documented() -> dict[str, tuple[int, str]]:
    section = CONTRACT.read_text(encoding="utf-8").split("## The message\n", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| (\d+) \| (`\w+`|zero) \| ([^|]+?) \|", section, re.M)
    return {field.strip("`") + (offset if field == "zero" else ""): (int(offset), "<" + _FORMATS[kind]) for offset, field, kind in rows}


def _again(data: bytes) -> bytes:
    """With the checksum made right."""
    return data[:60] + struct.pack("<I", zlib.crc32(data[:60]))


def _written_over(message: r.Message, **values) -> bytes:
    data, table = bytearray(r.encode(message)), _documented()
    for field, value in values.items():
        at, form = table[field]
        struct.pack_into(form, data, at, value)
    return _again(bytes(data))


def _cpp_decodes(tmp_path, messages: list[bytes]) -> list[bytes | None]:
    """What C++ makes of each: the bytes it writes again, or none where it refuses."""
    (tmp_path / "in").write_bytes(b"".join(messages))
    subprocess.run([rp.REPLAY, "--reward-messages", tmp_path / "in", "--out", tmp_path / "out"], check=True)
    out = (tmp_path / "out").read_bytes()
    assert len(out) == 65 * len(messages)
    return [out[k + 1 : k + 65] if out[k] else None for k in range(0, len(out), 65)]


def _python_decodes(data: bytes) -> bytes | None:
    try:
        return r.encode(r.decode(data))
    except r.FormatError:
        return None


def test_golden_files_are_the_codes_own():
    assert golden.check() == []


def test_python_reads_its_own_bytes_again():
    data = (golden.FOLDER / "messages.bin").read_bytes()
    said = json.loads((golden.FOLDER / "messages.json").read_text())["messages"]
    assert len(data) == 64 * len(said) and {(m["state"], m["source"]) for m in said} == {(0, 0), (1, 0), (2, 0), (1, 1), (2, 1)}
    for k, one in enumerate(said):
        message = r.decode(data[64 * k : 64 * k + 64])
        assert message == MESSAGES[k] and r.encode(message) == data[64 * k : 64 * k + 64]
        assert {f.name: getattr(message, f.name) for f in fields(message)} == one


def test_each_field_sits_at_its_documented_offset():
    table = _documented()
    spans = sorted((at, at + struct.calcsize(form)) for at, form in table.values())
    assert spans[0][0] == 0 and spans[-1][1] == r.BYTES == 64 and all(x[1] == y[0] for x, y in zip(spans, spans[1:]))
    assert all(at % struct.calcsize(form) == 0 for name, (at, form) in table.items() if name != "magic")
    assert set(table) == {f.name for f in fields(r.Message)} | {"magic", "version", "zero44", "zero56", "crc"}
    base = r.encode(BUTTON_ENDED)  # of a button's any one field may change alone
    for field, value in {"run": 2**31 + 7, "sequence": 9, "reward": 2**40 + 1, "lab_ns": 2**62 + 3, "lab_error_ns": 5, "asked": 258,
                         "given": 259, "not_given": 260, "unsure": 261, "last_dose_lab_ns": 2**48 + 5}.items():
        other = r.encode(replace(BUTTON_ENDED, **{field: value}))
        at, form = table[field]
        assert struct.unpack_from(form, other, at)[0] == value, field
        size = struct.calcsize(form)
        assert base[:at] + base[at + size : 60] == other[:at] + other[at + size : 60] and base != other, field
    assert (base[table["state"][0]], base[table["source"][0]]) == (2, 1)
    assert r.encode(BEGINS)[table["state"][0]] == 1 and r.encode(BEGINS)[table["source"][0]] == 0
    assert base[:6] == b"XSRW\x01\x00" and struct.unpack_from("<I", base, table["crc"][0])[0] == zlib.crc32(base[:60])


#: (a good message, what is written over it, its checksum made right)
WRONG = [
    (BEGINS, {"magic": b"XSBM"}), (BEGINS, {"version": 0}), (BEGINS, {"version": 2}), (BEGINS, {"state": 3}), (BEGINS, {"source": 2}),
    *((BEGINS, {zero: one}) for zero in ("zero44", "zero56") for one in (b"\1\0\0\0", b"\0\0\0\1")),
    (BEGINS, {"lab_ns": -1}), (BEGINS, {"lab_ns": 0}), (ENDED, {"lab_ns": 0}), (BUTTON_BEGINS, {"lab_error_ns": 5}),
    # nothing yet: nothing of a reward
    (NONE_YET, {"reward": 1}), (NONE_YET, {"source": 1}), (NONE_YET, {"sequence": 1}), (NONE_YET, {"lab_ns": 1}), (NONE_YET, {"lab_error_ns": 0}),
    *((NONE_YET, {name: 1}) for name in ("asked", "given", "not_given", "unsure")),
    # begun: only `asked` can be known, a button's too
    *((m, {name: 1}) for m in (BEGINS, BUTTON_BEGINS) for name in ("given", "not_given", "unsure")),
    # ended: each dose asked for is one of the three
    (ENDED, {"asked": 4}), (ENDED, {"asked": 2}), (ENDED, {"given": 2}), (ENDED, {"not_given": 1}), (ENDED, {"unsure": 1}),
    (ENDED, {"asked": 0, "given": MOST, "unsure": 1}),  # in 16 bits this sum is 0
    (BUTTON_ENDED, {"source": 0}),
    # the last dose's time: of one that is known to be given, and not after the end
    (NONE_YET, {"last_dose_lab_ns": 1}), (BEGINS, {"last_dose_lab_ns": 1}), (BUTTON_BEGINS, {"last_dose_lab_ns": 1}),
    (ENDED, {"last_dose_lab_ns": -1}), (ENDED, {"last_dose_lab_ns": ENDED.lab_ns + 1}), (ENDED, {"given": 0, "not_given": 3}),
    (ENDED, {"given": 0, "unsure": 3}), (BUTTON_ENDED, {"given": 0}),
]


def test_what_breaks_a_rule_is_refused_in_both_languages(tmp_path):
    bad = [_written_over(m, **over) for m, over in WRONG]
    for (_, over), data in zip(WRONG, bad):
        with pytest.raises(r.FormatError):
            r.decode(data)
            pytest.fail(f"taken: {over}")
    said = _cpp_decodes(tmp_path, bad)
    assert [over for (_, over), got in zip(WRONG, said) if got is not None] == []


def test_what_the_contract_allows_is_taken_in_both_languages(tmp_path):
    good = [_written_over(m, **over) for m, over in (
        (BEGINS, {}), (BEGINS, {"asked": 0}), (BEGINS, {"reward": 0}), (BEGINS, {"sequence": 0}), (BEGINS, {"lab_error_ns": r.UNKNOWN_ERROR}),
        (BUTTON_BEGINS, {"asked": 2}), (BUTTON_ENDED, {"asked": 9}), (ENDED, {"given": 1, "not_given": 1, "unsure": 1}),
        (BUTTON_ENDED, {"given": MOST, "not_given": MOST, "unsure": MOST}),
        (ENDED, {"last_dose_lab_ns": 0}), (ENDED, {"last_dose_lab_ns": ENDED.lab_ns}), (ENDED, {"given": 1, "unsure": 2}),
        (ENDED, {"lab_ns": 0, "lab_error_ns": r.UNKNOWN_ERROR}))]
    assert [_python_decodes(data) for data in good] == good == _cpp_decodes(tmp_path, good)


def test_2000_random_messages_are_the_same_in_both_languages(tmp_path):
    """Half keep every rule; the other half has a field or two of them written over, by an edge value or by chance."""
    rng = np.random.default_rng(11)

    def whole(bits: int) -> int:
        return int(rng.integers(0, 2**bits, dtype=np.uint64)) if bits < 64 else int.from_bytes(rng.bytes(8), "little")

    def good() -> r.Message:
        state, source = r.State(int(rng.integers(3))), r.Source(int(rng.integers(2)))
        if state is r.State.NONE_YET:
            return r.Message(state, whole(32), 0)
        doses = [int(x) for x in rng.integers(0, 20_000, 3)] if state is r.State.ENDED else [0, 0, 0]
        asked = sum(doses) if state is r.State.ENDED and source is r.Source.REQUEST else whole(16)
        lab = (whole(62) + 1, whole(32)) if rng.random() < 0.7 else (0, r.UNKNOWN_ERROR)
        last = int(rng.integers(1, lab[0] + 1 if lab[0] else 2**62)) if doses[0] and rng.random() < 0.7 else 0
        return r.Message(state, whole(32), whole(32), source, whole(64), *lab, asked, *doses, last)

    table = {k: v for k, v in _documented().items() if k != "crc"}
    edges = {"B": [0, 1, 2, 3, 255], "H": [0, 1, 2, MOST], "I": [0, 1, 2**32 - 1], "Q": [0, 1, 2**64 - 1],
             "q": [0, 1, -1, 2**63 - 1, -(2**63)], "4s": [b"XSRW", b"XSBM", bytes(4)]}
    made = []
    for k in range(2000):
        over = {}
        if k % 2:
            for field in rng.choice(list(table), rng.integers(1, 3), replace=False):
                form = table[field][1][1:]
                over[str(field)] = edges[form][rng.integers(len(edges[form]))]
        made.append(_written_over(good(), **over))
    ours = [_python_decodes(data) for data in made]
    assert ours[::2] == made[::2] and 300 < sum(o is None for o in ours) < 900
    assert _cpp_decodes(tmp_path, made) == ours


@pytest.mark.parametrize("change", [{"run": 2**32}, {"sequence": -1}, {"reward": 2**64}, {"lab_ns": 2**63}, {"lab_error_ns": 2**32},
                                    {"asked": 2**16}, {"given": -1}, {"last_dose_lab_ns": 2**63}, {"state": 256}, {"state": 3}, {"source": 2}, {"asked": 1.5}])
def test_a_number_that_does_not_fit_its_field_is_refused(change):
    with pytest.raises(r.FormatError):
        r.encode(replace(BUTTON_ENDED, **change))


def test_a_message_of_another_length_or_with_a_changed_byte_is_refused():
    good = r.encode(ENDED)
    for bad in (b"", good[:-1], good + b"\0", *(good[:i] + bytes([good[i] ^ 1]) + good[i + 1 :] for i in range(64))):
        with pytest.raises(r.FormatError):
            r.decode(bad)

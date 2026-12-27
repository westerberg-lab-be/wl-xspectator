"""The page program's memory and settings: `wl_xspectator.page` and its store, `docs/contracts/page-server.md`."""

from __future__ import annotations

import io
import math
import time

import pytest
from PIL import Image

from wl_xspectator import pagemsg as m
from wl_xspectator.page import SettingsError, load_settings
from wl_xspectator.page.source import FolderError, FolderSource, write_folder
from wl_xspectator.page.store import LIVE_KEPT, WINDOW_STEPS, Picture, Store

LAB = 1_766_102_400_000_000
KEYPOINTS = (("eye_l", "nose"), ("eye_l",), ("hand_l",), (), ())
SETTINGS = {
    "bind": '"127.0.0.1"', "port": "0", "host_names": '["127.0.0.1", "rig.test"]',
    "allow_origins": '["http://console.test"]', "keep_s": "2", "keep_per_s": "10", "past_within_ms": "150",
    "gap_s": "2", "live_after_s": "60", "jpeg_quality": "75", "display_floor": "0.6",
    "most_connections": "64",
}


def config_text(changes: dict | None = None, drop: str | None = None, more: str = "") -> str:
    values = {**SETTINGS, **(changes or {})}
    return "".join(f"{k} = {v}\n" for k, v in values.items() if k != drop) + more


def settings(tmp_path, changes=None, drop=None, more=""):
    path = tmp_path / "page.toml"
    path.write_text(config_text(changes, drop, more))
    return load_settings(path)


def table(run=7, names=("licking", "voice")) -> m.PageTable:
    cameras = tuple(
        m.PageCamera(role, points, (0.6,) * len(points))
        for role, points in zip(("face_l", "face_r", "body_l", "body_r", "face_f"), KEYPOINTS)
    )
    return m.PageTable(run, tuple(m.SignalEntry(n, "confidence") for n in names), cameras)


def step(number, of=None, lab_us=None, on=1, head=None, body=m.PageBody()) -> m.PageStep:
    of = of or table()
    rows = tuple(m.PageSignal(on, 0, 0.9, 0.6) for _ in of.signals)
    calm = tuple(m.PageState(0, 0, 0, ()) for _ in m.STATES)
    lab = LAB + number * 50_000 if lab_us is None else lab_us
    return m.PageStep(of.run, m.table_id(of), number, lab, rows, calm, head, body)


def picture(slot=0, number=0, lab_us=LAB, keypoints=None, width=8, height=4, gray=None, scale=0.25) -> Picture:
    if keypoints is None:
        keypoints = tuple((10.0, 20.0, 0.9) for _ in KEYPOINTS[slot])
    gray = bytes(range(width * height)) if gray is None else gray
    return Picture(slot, number, lab_us, width, height, gray, scale, keypoints)


def store_with_table(tmp_path, **kw) -> Store:
    store = Store(settings(tmp_path, **kw))
    store.add_message(m.pack_table(table()))
    return store


# ---- Settings ---------------------------------------------------------------------------------------------------------


def test_every_setting_is_required_by_name(tmp_path):
    for key in SETTINGS:
        with pytest.raises(SettingsError, match=f"missing: {key}"):
            settings(tmp_path, drop=key)


@pytest.mark.parametrize("key, value", [
    ("bind", '""'), ("bind", "1"), ("port", "65536"), ("port", "-1"), ("port", "1.5"),
    ("host_names", "[]"), ("host_names", '"rig.test"'), ("host_names", '[""]'),
    ("host_names", '["rig.test:8710"]'), ("host_names", '["http://rig.test"]'),
    ("allow_origins", '["*"]'), ("allow_origins", "[1]"), ("allow_origins", '["http://console.test/"]'),
    ("allow_origins", '["console.test"]'), ("allow_origins", '["null"]'),
    ("keep_s", "0"), ("keep_per_s", "-1"), ("past_within_ms", "true"), ("gap_s", "inf"),
    ("live_after_s", "nan"), ("jpeg_quality", "0"), ("jpeg_quality", "101"), ("display_floor", "1.5"),
    ("display_floor", "-0.1"), ("most_connections", "0"), ("most_connections", "1.5"), ("most_connections", "true"),
    ("keep_s", "9" * 400),
])
def test_a_setting_that_cannot_be_is_refused_by_name(tmp_path, key, value):
    with pytest.raises(SettingsError, match=key):
        settings(tmp_path, {key: value})


def test_an_unknown_setting_and_a_half_given_label_are_refused(tmp_path):
    with pytest.raises(SettingsError, match="unknown: keep_for"):
        settings(tmp_path, more="keep_for = 1\n")
    with pytest.raises(SettingsError, match="missing: group"):
        settings(tmp_path, more='[signal.licking]\nlabel = "Licking"\n')
    with pytest.raises(SettingsError, match="unknown: color"):
        settings(tmp_path, more='[signal.licking]\nlabel = "L"\ngroup = "Mouth"\ncolor = "x"\n')


def test_a_config_that_is_not_there_or_not_toml_is_refused(tmp_path):
    with pytest.raises(SettingsError, match="cannot be read"):
        load_settings(tmp_path / "none.toml")
    (tmp_path / "bad.toml").write_text("bind = \n")
    with pytest.raises(SettingsError, match="is not TOML"):
        load_settings(tmp_path / "bad.toml")


def test_the_example_config_loads_and_binds_only_this_computer():
    example = load_settings("page/example.toml")
    assert example.bind == "127.0.0.1"
    assert (example.keep_s, example.keep_per_s, example.gap_s, example.live_after_s) == (300, 10, 2, 60)


def test_a_label_for_no_signal_is_refused(tmp_path):
    store = Store(settings(tmp_path, more='[signal.lickin]\nlabel = "Licking"\ngroup = "Mouth"\n'))
    with pytest.raises(SettingsError, match="signal.lickin"):
        store.add_message(m.pack_table(table()))
    assert store.table() is None


# ---- Messages and steps -----------------------------------------------------------------------------------------------


def test_a_bad_message_is_counted_and_the_rest_go_on(tmp_path):
    store = Store(settings(tmp_path))
    store.add_message(m.pack_step(step(5)))  # no table yet
    store.add_message(m.pack_table(table()))
    store.add_message(b"not a message")
    store.add_message(m.pack_step(step(6, of=table(names=("licking",)))))  # another table's
    store.add_message(m.pack_step(step(7)))
    assert (store.bad_messages, store.steps_without_table) == (1, 2)
    assert [s.step for s in store.steps(0)] == [7]
    assert store.newest() == 7


def test_a_number_of_hundreds_of_digits_is_a_bad_message(tmp_path):
    store = store_with_table(tmp_path)
    data = m.pack_step(step(1))
    assert b"0.9" in data
    store.add_message(data.replace(b"0.9", b"9" * 400, 1))
    store.add_message(m.pack_step(step(2)))
    assert store.bad_messages == 1 and [s.step for s in store.steps(0)] == [2]


def test_a_step_with_other_rows_than_its_table_is_not_taken(tmp_path):
    store = store_with_table(tmp_path)
    good = step(1)
    short = m.PageStep(good.run, good.table_id, 1, good.lab_us, good.signals[:1], good.states, body=good.body)
    store.add_message(m.pack_step(short))
    assert store.steps(0) == [] and store.newest() is None and store.steps_without_table == 1


def test_a_missing_step_is_no_data_never_off(tmp_path):
    store = store_with_table(tmp_path)
    store.add_message(m.pack_step(step(100)))
    store.add_message(m.pack_step(step(103)))
    rows = store.steps(0)
    assert [s.step for s in rows] == [100, 101, 102, 103]
    for filled in rows[1:3]:
        assert filled.signals == (m.PageSignal(2, 8, None, None),) * 2
        assert filled.states == (m.PageState(2, 8, 0, ()),) * 3
        assert filled.lab_us == LAB + filled.step * 50_000
        assert m.unpack(m.pack_step(filled)) == filled
    assert [s.step for s in store.steps(102)] == [102, 103]


def test_a_missing_step_says_no_data_of_the_head_where_there_is_one(tmp_path):
    store = store_with_table(tmp_path)
    heads = {1: m.PageHead(0, 0, (30.0, -4.0, 1.0), (1.0, 1.0, 1.0), (0.5, 0.5, 0.5), True, None),
             3: m.PageHead(2, 10, None, None, None, False, None), 5: None, 7: None}
    for number, head in heads.items():
        store.add_message(m.pack_step(step(number, head=head)))
    rows = {s.step: s for s in store.steps(0)}
    assert {n: rows[n].head for n in heads} == heads, "what was measured stays with its own step"
    assert rows[2].head == m.PageHead(2, 8, None, None, None, True, None)
    assert rows[4].head == m.PageHead(2, 8, None, None, None, False, None) and rows[6].head is None
    for filled in rows.values():
        assert m.unpack(m.pack_step(filled)) == filled


def test_a_missing_step_says_no_data_of_each_sensor_of_the_body_there_is(tmp_path):
    store = store_with_table(tmp_path)
    measured, starting, lost = m.PageRate(0, 0, 124.0, 2.5), m.PageRate(2, 7, None, None), m.PageRate(2, 8, None, None)
    bodies = {1: m.PageBody(measured, starting), 3: m.PageBody(None, measured), 5: m.PageBody(), 7: m.PageBody()}
    for number, body in bodies.items():
        store.add_message(m.pack_step(step(number, body=body)))
    rows = {s.step: s for s in store.steps(0)}
    assert {n: rows[n].body for n in bodies} == bodies
    assert [rows[n].body for n in (2, 4, 6)] == [m.PageBody(lost, lost), m.PageBody(None, lost), m.PageBody()]
    for filled in rows.values():
        assert m.unpack(m.pack_step(filled)) == filled


def test_a_filled_step_of_unknown_lab_time_says_unknown(tmp_path):
    store = store_with_table(tmp_path)
    store.add_message(m.pack_step(step(1, lab_us=0)))
    store.add_message(m.pack_step(step(3, lab_us=0)))
    assert [s.lab_us for s in store.steps(0)] == [0, 0, 0]


def test_no_more_than_the_last_minute_is_held_or_filled(tmp_path):
    assert WINDOW_STEPS == 1200
    store = store_with_table(tmp_path)
    store.add_message(m.pack_step(step(10)))
    store.add_message(m.pack_step(step(10_000_000)))
    rows = store.steps(-5)
    assert len(rows) == WINDOW_STEPS
    assert (rows[0].step, rows[-1].step) == (10_000_000 - 1199, 10_000_000)
    assert rows[0].signals[0].why == 8
    assert rows[0].lab_us == LAB + rows[0].step * 50_000  # placed from the step that came after it
    store.add_message(m.pack_step(step(10)))  # older than the minute
    assert len(store.steps(0)) == WINDOW_STEPS
    for n in range(10_000_001, 10_002_501):
        store.add_message(m.pack_step(step(n)))
    assert len(store._steps) == WINDOW_STEPS


def test_a_new_run_starts_the_store_over(tmp_path):
    store = store_with_table(tmp_path)
    store.add_message(m.pack_step(step(100)))
    store.add_picture(picture(number=5))
    store.add_message(m.pack_table(table()))  # sent once a second: nothing is lost
    assert store.newest() == 100 and store.picture(0, 5) is not None
    store.add_message(m.pack_table(table(run=8)))
    assert store.table().run == 8
    assert store.newest() is None and store.steps(0) == []
    assert store.picture(0, 5) is None and store.past(LAB) == [None] * 5
    store.add_message(m.pack_step(step(1, of=table(run=8))))
    assert [s.step for s in store.steps(0)] == [1]


def test_a_changed_table_drops_the_steps_laid_out_by_the_old(tmp_path):
    store = store_with_table(tmp_path)
    store.add_message(m.pack_step(step(100)))
    store.add_picture(picture(number=5))
    store.add_message(m.pack_table(table(names=("licking",))))
    assert store.steps(0) == [] and store.picture(0, 5) is not None


# ---- Pictures ---------------------------------------------------------------------------------------------------------


def test_a_picture_before_any_table_is_not_held(tmp_path):
    """Nothing says yet which points it should have: the table that comes may name others."""
    store = Store(settings(tmp_path))
    heard = []
    store.listen(lambda kind, what: heard.append(kind))
    store.add_picture(picture(number=1, keypoints=((1.0, 2.0, 0.5),) * 5))
    assert store.pictures_without_table == 1 and store.bad_pictures == 0
    store.add_message(m.pack_table(table()))
    assert store.past(LAB) == [None] * 5 and store.picture(0, 1) is None and heard == ["table"]
    store.add_picture(picture(number=2))
    assert store.past(LAB)[0].set == 2


def test_past_gives_the_nearest_picture_and_its_true_time(tmp_path):
    store = store_with_table(tmp_path)
    for n in range(10):
        store.add_picture(picture(slot=0, number=n, lab_us=LAB + n * 100_000))
    store.add_picture(picture(slot=2, number=3, lab_us=LAB + 330_000))
    past = store.past(LAB + 360_000)
    assert [p and (p.set, p.lab_us) for p in past] == [(4, LAB + 400_000), None, (3, LAB + 330_000), None, None]
    notice = past[0].notice()
    assert notice == {"slot": 0, "set": 4, "lab_us": LAB + 400_000, "scale": 0.25,
                      "keypoints": [[10.0, 20.0, 0.9], [10.0, 20.0, 0.9]]}


def test_a_moment_not_kept_is_null_not_the_nearest(tmp_path):
    store = store_with_table(tmp_path)
    store.add_picture(picture(number=1, lab_us=LAB))
    assert store.past(LAB + 150_000)[0].set == 1
    assert store.past(LAB - 150_000)[0].set == 1
    assert store.past(LAB + 150_001) == [None] * 5
    assert store.past(LAB - 150_001) == [None] * 5


def test_a_picture_with_no_lab_time_is_shown_live_and_never_as_past(tmp_path):
    store = store_with_table(tmp_path)
    store.add_picture(picture(number=1, lab_us=0))
    assert store.picture(0, 1) is not None
    assert store.past(0) == [None] * 5 and store.past(100_000) == [None] * 5


def test_pictures_are_kept_at_keep_per_s_and_as_jpeg(tmp_path):
    store = store_with_table(tmp_path, changes={"keep_s": "300"})
    for n in range(200):  # 25 a second for 8 s
        store.add_picture(picture(number=n, lab_us=LAB + n * 40_000))
    kept = [p for p in (store.past(LAB + n * 100_000 + 40_000)[0] for n in range(20))]
    assert len({p.set for p in kept}) == 20
    assert store.picture(0, 1) is None  # neither kept nor still live
    assert store.picture(0, 199) is not None  # live, whether kept or not
    decoded = Image.open(io.BytesIO(store.picture(0, 199)))
    assert (decoded.format, decoded.mode, decoded.size) == ("JPEG", "L", (8, 4))


def test_the_quality_setting_is_the_jpegs(tmp_path):
    gray = bytes((i * 97) % 256 for i in range(64 * 64))
    sizes = []
    for quality in ("20", "95"):
        store = store_with_table(tmp_path, changes={"jpeg_quality": quality})
        store.add_picture(picture(number=1, width=64, height=64, gray=gray))
        sizes.append(len(store.picture(0, 1)))
    assert sizes[0] < sizes[1]


def test_memory_stops_growing(tmp_path):
    store = store_with_table(tmp_path)  # 2 s at 10/s: 20 a camera
    bound = 20 + LIVE_KEPT
    for n in range(500):
        for slot in range(5):
            store.add_picture(picture(slot=slot, number=n, lab_us=LAB + n * 100_000))
    assert store.pictures_held() <= 5 * bound
    assert store.picture(0, 474) is None and store.picture(0, 475) is not None and store.picture(0, 499) is not None
    newest = LAB + 499 * 100_000
    assert store.past(newest - 1_900_000)[0].set == 480  # the oldest went first
    assert store.past(newest - 2_100_000) == [None] * 5
    for n in range(500, 1000):  # no lab time: live only
        store.add_picture(picture(number=n, lab_us=0))
    assert store.pictures_held() <= 5 * bound


def test_a_slow_camera_keeps_no_more_than_keep_s(tmp_path):
    store = store_with_table(tmp_path)
    for n in range(100):
        store.add_picture(picture(number=n, lab_us=LAB + n * 1_000_000))
    assert store.past(LAB + 96 * 1_000_000) == [None] * 5
    assert store.past(LAB + 97 * 1_000_000)[0].set == 97


@pytest.mark.parametrize("bad", [
    {"slot": 5}, {"number": -1}, {"lab_us": -1}, {"width": 0, "gray": b""}, {"gray": b"short"},
    {"keypoints": ((1.0, 2.0),)}, {"keypoints": (("a", 1.0, 1.0), (1.0, 1.0, 1.0))},
    {"keypoints": ((10**400, 1.0, 1.0), (1.0, 1.0, 1.0))},
    {"scale": 10**400}, {"scale": float("nan")},
    {"keypoints": ((1.0, 2.0, 0.5),)},  # one point where the table names two
])
def test_a_bad_picture_is_counted_and_dropped(tmp_path, bad):
    store = store_with_table(tmp_path)
    store.add_picture(picture(**{"number": 1, **bad} if "slot" not in bad else {"number": 1, "keypoints": (), **bad}))
    assert store.bad_pictures == 1 and store.pictures_held() == 0


def test_a_point_that_is_not_a_number_is_null(tmp_path):
    store = store_with_table(tmp_path)
    store.add_picture(picture(number=1, keypoints=((math.nan, 2.0, 0.0), (None, None, None))))
    assert store.past(LAB)[0].notice()["keypoints"] == [[None, 2.0, 0.0], [None, None, None]]


# ---- The folder -------------------------------------------------------------------------------------------------------


def test_a_folder_gives_back_what_was_written_in_time_order(tmp_path):
    messages = [m.pack_table(table()), m.pack_step(step(0)), m.pack_step(step(2)), b"a bad one"]
    pictures = [picture(number=1, lab_us=LAB + 50_000), picture(slot=3, number=2, lab_us=LAB + 150_000)]
    write_folder(tmp_path / "run", messages, pictures)
    got = list(FolderSource(tmp_path / "run", math.inf))
    assert got == [messages[0], messages[1], pictures[0], messages[2], messages[3], pictures[1]]


def test_a_folder_is_played_at_its_speed(tmp_path):
    write_folder(tmp_path / "run", [m.pack_table(table()), m.pack_step(step(0)), m.pack_step(step(20))], [])
    start = time.monotonic()
    assert len(list(FolderSource(tmp_path / "run", 4.0))) == 3  # 1 s of steps at four times
    assert time.monotonic() - start >= 0.24


def test_a_folder_that_cannot_be_read_is_refused(tmp_path):
    with pytest.raises(FolderError, match="messages.jsonl"):
        FolderSource(tmp_path, 1.0)
    write_folder(tmp_path / "run", [], [picture(number=1)])
    (tmp_path / "run" / "pictures.gray").write_bytes(b"cut")
    with pytest.raises(FolderError, match="pictures"):
        list(FolderSource(tmp_path / "run", math.inf))
    with pytest.raises(ValueError, match="speed"):
        FolderSource(tmp_path / "run", 0)

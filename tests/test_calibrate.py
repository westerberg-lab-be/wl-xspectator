"""Making a calibration from pictures of a printed board, and checking one (`wl_xspectator/calibrate.py`,
`tools/calibrate.py`, docs/calibrating.md). Every picture is drawn here: the board in a known place, seen through
`calibration.py`'s own cameras, with blur and noise. The five cameras are the fixture's (all ASSUMED), so places and
lenses are the design's. What does not need a picture starts from the corners.

Without OpenCV these are skipped, and with `WLXS_REQUIRE_OPENCV=1` (CI) that fails.
"""

from __future__ import annotations

import ast
import json
import math
import os
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

import calibrate as tool
from test_calibration import EXAMPLE, RIG, example
from wl_xspectator import calibrate as c
from wl_xspectator import calibration as cal
from wl_xspectator.message import SLOTS

ROOT = Path(__file__).resolve().parent.parent
BOARD_FILE = ROOT / "board" / "example.toml"
ROLES = [s.role for s in RIG.slots]
LEFT, RIGHT, BODY_LEFT, BODY_RIGHT, FRONT = range(SLOTS)
CAMERAS = [(s.role, s.camera.width_px, s.camera.height_px) for s in RIG.slots]
PX_MM = c.DRAWN_PX / 20.0  # of the drawn board
BLUR_PX, NOISE = 0.7, 3.0  # ASSUMED: a sharp lens, and 3 gray levels of 255
MADE = "2026-12-24"


@pytest.fixture(scope="module")
def cv2():
    try:
        import cv2
    except ImportError as no:
        if os.environ.get("WLXS_REQUIRE_OPENCV"):
            pytest.fail(f"no OpenCV: {no}")
        pytest.skip("no OpenCV: pip install -e '.[calibrate]'")
    cv2.setNumThreads(2)
    return cv2


@pytest.fixture(scope="module")
def board(cv2):
    return c.load_board(BOARD_FILE)


# ---- Places to hold the board, and what the cameras see of it --------------------------------------------------------


def held(left=0.0, up=0.0, roll=0.0) -> np.ndarray:
    """The board's turn: facing the screen, then turned so many degrees to the animal's left, up, and in its own plane."""
    return c._turn((0, math.radians(left), 0)) @ c._turn((-math.radians(up), 0, 0)) @ c.FACING @ c._turn((0, 0, math.radians(roll)))


def places(board, rng, off_marks=True) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Where a person following docs/calibrating.md holds the board: the marks, near the head for the face cameras, and
    around the chest for the body cameras."""
    out = {}
    for m in board.marks:
        shaky = c._turn(np.radians(rng.normal(0, board.held_deg, 3))) if off_marks else np.eye(3)
        out[m.picture] = (shaky @ held(), np.array(m.at) + (rng.normal(0, board.held_mm, 3) if off_marks else 0))
    face = [(-35, 0, 45, 20, 15), (30, 25, 40, 0, -20), (0, -35, 25, -25, 10), (25, -30, 20, 25, 20), (-30, 30, -45, 0, -15),
            (30, 25, -40, 25, 10), (0, 35, -20, -20, -20), (-25, -30, -25, 20, 0), (15, 0, 10, 30, 90), (-15, -10, -10, -25, 180)]
    for k, (x, y, left, up, roll) in enumerate(face):
        out[f"face_{k}"] = (held(left, up, roll), np.array([x, y, rng.uniform(-25, 25)], float))
    chest = [(-230, -110, 20, 10, 0), (230, -110, -20, 10, 0), (-230, -390, 15, -25, 20), (230, -390, -15, -25, -20),
             (0, -250, 0, 25, 45), (0, -120, 30, -20, 90), (0, -400, -30, 20, 10), (-120, -250, 40, 0, 0), (120, -250, -40, 0, 0)]
    for k, (x, y, left, up, roll) in enumerate(chest):
        out[f"chest_{k}"] = (held(left, up, roll), np.array([x, y, rng.uniform(-60, 60)], float))
    return out


def turned(calibration, slot, degrees=0.0, axis=(0, 1, 0), mm=(0, 0, 0)):
    """The calibration with one camera turned about its own axis, and moved in the rig."""
    camera = calibration.cameras[slot]
    R = c._turn(np.radians(degrees) * np.array(axis, float)) @ camera.matrix()
    t = -R @ (camera.center() + np.array(mm, float))
    moved = replace(camera, R=tuple(map(tuple, R.tolist())), t=tuple(t.tolist()))
    return replace(calibration, cameras=tuple(moved if k == slot else k_ for k, k_ in enumerate(calibration.cameras)))


def corners_seen(calibration, board, where, rng, noise_px=0.1) -> list[c.View]:
    """Each camera's corners without a picture: `project`, noise, and only those inside its picture on the print's side."""
    views, flat = [], board.corners()
    for name, (B, b) in where.items():
        for slot, camera in enumerate(calibration.cameras):
            toward = camera.center() - b
            if -B[:, 2] @ toward < 0.35 * np.linalg.norm(toward):
                continue  # from behind, or too flat to find
            ids, seen = [], []
            for k, corner in enumerate(flat @ B.T + b):
                at = calibration.project(slot, corner)
                if at and 5 < at[0] < camera.width_px - 6 and 5 < at[1] < camera.height_px - 6:
                    ids.append(k)
                    seen.append(at)
            if len(ids) >= board.least_corners and np.linalg.matrix_rank(flat[ids] - flat[ids].mean(axis=0)) == 2:
                views.append(c.View(slot, name, np.array(ids), np.array(seen) + rng.normal(0, noise_px, (len(ids), 2))))
    return views


class Drawer:
    """Pictures of the board through a calibration's cameras: each half pixel's line, from `Camera.direction`, meets the
    board's plane."""

    STEP = 32  # px between the lines asked of `direction`; the lens errors bend by under 0.01 px between them

    def __init__(self, cv2, board, calibration, rng):
        self.cv2, self.print = cv2, c.drawn(board).astype(np.float32)
        self.half = np.array([board.squares_x + 1, board.squares_y + 1]) * board.square_mm / 2
        self.lines, self.noise = [], []
        for camera in calibration.cameras:
            across, down = (np.arange(-self.STEP, side + 2 * self.STEP, self.STEP) for side in (camera.width_px, camera.height_px))
            R = camera.matrix()
            ahead = np.array([[R @ camera.direction(x, y) for x in across] for y in down])
            ahead = (ahead[..., :2] / ahead[..., 2:]).astype(np.float32)
            # Not cv2.remap: it knows places to 1/32 of a step only, here a whole pixel.
            for axis, side in ((0, camera.height_px), (1, camera.width_px)):
                at = ((np.arange(2 * side) / 2 - 0.25 + self.STEP) / self.STEP).astype(np.float32)
                k, part = at.astype(int), (at % 1).reshape((-1, 1, 1) if axis == 0 else (1, -1, 1))
                ahead = ahead.take(k, axis) * (1 - part) + ahead.take(k + 1, axis) * part
            self.lines.append(ahead)
            self.noise.append(rng.normal(0, NOISE, (camera.height_px, camera.width_px)).astype(np.float32))

    def draw(self, calibration, slot, B, b, rng) -> np.ndarray:
        """`calibration` may have the drawer's cameras elsewhere, but not other lenses."""
        cv2, camera = self.cv2, calibration.cameras[slot]
        picture = np.full((camera.height_px, camera.width_px), 97, np.float32)
        R, t = camera.matrix() @ B, camera.matrix() @ (b - camera.center())
        rim = np.array([(x, y, 0) for x in np.linspace(-1, 1, 9) for y in np.linspace(-1, 1, 9)]) * [*self.half, 0]
        rim = np.array([calibration.project(slot, p) or (np.nan, np.nan) for p in rim @ B.T + b])
        if R[:, 2] @ t > 0.2 * np.linalg.norm(t) and not np.isnan(rim).any():  # its print is toward this camera
            x0, y0 = np.maximum(0, rim.min(axis=0).astype(int) - 8)
            x1, y1 = np.minimum((camera.width_px, camera.height_px), rim.max(axis=0).astype(int) + 8)
            if x0 < x1 and y0 < y1:
                # The board's (u, v) of a line (x, y, 1): the plane's homography, turned around.
                H = np.linalg.inv(np.stack([R[:, 0], R[:, 1], t], axis=1))
                lines = self.lines[slot][2 * y0:2 * y1, 2 * x0:2 * x1]
                u, v, w = (H[k, 0] * lines[..., 0] + H[k, 1] * lines[..., 1] + H[k, 2] for k in range(3))
                # The print at one pixel for each half pixel of the camera, or an edge would jump by half pixels.
                px_mm = min(PX_MM, round(2 * camera.fx / t[2]))
                print_ = cv2.resize(self.print, None, fx=px_mm / PX_MM, fy=px_mm / PX_MM, interpolation=cv2.INTER_AREA)
                at = [((a / w + h) * px_mm - 0.5).astype(np.float32) for a, h in zip((u, v), self.half)]
                fine = cv2.remap(print_, *at, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=90)
                part = cv2.resize(fine, (int(x1 - x0), int(y1 - y0)), interpolation=cv2.INTER_AREA)
                picture[y0:y1, x0:x1] = 25 + 0.8 * cv2.GaussianBlur(part, (0, 0), BLUR_PX)
        noise = np.roll(self.noise[slot], tuple(rng.integers(0, 1000, 2)), axis=(0, 1))
        return np.clip(picture + noise, 0, 255).round().astype(np.uint8)

    def write(self, folder, calibration, where, rng, suffix=".pgm"):
        for slot in range(SLOTS):
            (folder / str(slot)).mkdir(parents=True)
            for name, (B, b) in where.items():
                assert self.cv2.imwrite(str(folder / str(slot) / (name + suffix)), self.draw(calibration, slot, B, b, rng))


def apart(found: c.Made, truth) -> np.ndarray:
    """Every lens number and place of a calibration against the truth, in its own stated errors: cameras x 15."""
    out = []
    for camera, true, e in zip(found.calibration.cameras, truth.cameras, found.errors):
        lens = [(getattr(camera, k) - getattr(true, k)) / s for k, s in zip(cal.LENS, e.lens)]
        turn = np.degrees(c._turned(camera.matrix() @ true.matrix().T)) / e.turn_deg
        out.append([*lens, *turn, *((camera.center() - true.center()) / e.place_mm)])
    return np.array(out)


@pytest.fixture(scope="module")
def session(cv2, board, tmp_path_factory):
    """Drawn pictures of the fixture's rig, and the calibration the tool makes of them."""
    folder, truth, rng = tmp_path_factory.mktemp("session"), example(), np.random.default_rng(8)
    drawer = Drawer(cv2, board, truth, rng)
    drawer.write(folder / "pictures", truth, places(board, rng), rng)
    return folder, drawer, c.make(folder / "pictures", BOARD_FILE, RIG, folder / "rig.json", MADE)


def sights(board, seed=1, truth=None, change=None):
    """The corners a session gives, without pictures. `change` may move its boards first."""
    rng = np.random.default_rng(seed)
    where = places(board, rng)
    if change:
        change(where)
    return corners_seen(truth or example(), board, where, rng)


def refused(views, board, *words):
    with pytest.raises(c.CalibrateError) as no:
        c.solve(views, board, RIG, MADE)
    for word in words:
        assert word in str(no.value), no.value


# ---- Making one ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("seed", [206, 234])
def test_each_lens_starts_near_its_own(cv2, board, seed):
    """In these sessions a camera found one row of a board and a single corner beside it. That does not say how the board stands, and
    OpenCV started it anywhere: the focal length came out at a third or five times its own, by the machine. The whole solve then
    came right on one machine, and on another refused good pictures."""
    views, truth = sights(board, seed), example()
    pictures = sorted({v.picture for v in views})
    start = c._start(board, views, [(s.role, s.camera.width_px, s.camera.height_px) for s in RIG.slots], pictures)
    assert start.lens[:, 0] == pytest.approx([camera.fx for camera in truth.cameras], rel=0.05)


def test_a_row_and_one_corner_beside_it_tell_no_pose(board):
    corners, across = board.corners(), board.squares_x - 1
    assert not c._tells_a_pose(corners[:across])
    assert not c._tells_a_pose(corners[:across + 1])
    assert c._tells_a_pose(corners[:across + 2])
    assert c._tells_a_pose(corners)


def test_drawn_pictures_give_the_cameras_back(session):
    folder, _, made = session
    truth, off = example(), apart(session[2], example())
    assert np.abs(off).max() < 4, off.round(1)
    assert np.mean(np.abs(off) < 2) > 0.9, off.round(1)
    for camera, true, e in zip(made.calibration.cameras, truth.cameras, made.errors):
        assert camera.rms_px < 0.3  # a few corners at a picture's edge are far off, and counted less
        assert max(e.turn_deg) < 0.4 and max(e.place_mm) < 6, e  # an error so large that anything is within it proves nothing
        assert e.lens[0] / true.fx < 0.002
    loaded = cal.Calibration.load(folder / "rig.json", RIG)
    assert loaded == made.calibration
    record = json.loads(c.record_path(folder / "rig.json").read_text())
    assert record["calibration"] == loaded.id and record["board"] == BOARD_FILE.read_text()
    assert [r["role"] for r in record["cameras"]] == ROLES
    assert record["cameras"][2]["error"]["fx"] == made.errors[2].lens[0]


def test_the_stated_errors_hold(board):
    """Many sessions, each with its own noise and its own unsteady hand."""
    off = np.array([apart(c.solve(sights(board, seed), board, RIG, MADE), example()) for seed in range(20, 25)])
    assert np.abs(off).max() < 4.5, off.round(1)
    assert np.mean(np.abs(off) < 2) > 0.93
    lens, places_ = off[:, :, [0, 1, 2, 3, 6, 7]], off[:, :, 9:]
    for part in (lens, places_):  # and are not far too large either
        assert 0.6 < math.sqrt(np.mean(part**2)) < 1.4, math.sqrt(np.mean(part**2))


def test_the_stated_errors_of_the_frame_hold(board):
    """What a head's place and direction are off by in every set because of the calibration alone: found by the head fit's reference,
    from points without any error, straight ahead at the usual place. The rule, set before any result: over 40 calibrations, 90 to
    99 of 100 within twice the stated error, for the place and for the angles, each over its three numbers."""
    import head_replay as hr
    from wl_xspectator import headref
    from wl_xspectator.message import State

    board = replace(board, least_cover=0.5)  # a few of these sessions fall short, and would be taken again
    straight, mm, deg = hr.draw(np.zeros((1, 6))), [], []
    for seed in range(100, 140):
        found = c.solve(sights(board, seed), board, RIG, MADE).calibration
        fit = headref.HeadFit(found, hr.HEAD.shape, hr.SETTINGS, hr.table(found))
        head = fit.fit(hr.keypoints(straight)[0], straight.status[0])
        assert head.state == State.OFF
        turn, nod, tilt = np.abs(head.deg)
        mm.append(np.abs(head.mm) / found.place_error_mm)
        deg.append(np.array([nod, turn, tilt]) / found.direction_error_deg)  # about x, y and z
    for off in (np.array(mm), np.array(deg)):
        assert 0.90 <= (off <= 2).mean() <= 0.99, (off <= 2).mean(axis=0)


def test_the_marks_make_most_of_the_frames_errors(board):
    """By arithmetic: four marks of 1 mm each put their middle to 0.5 mm. Held four times better, the frame is known better, and
    marks twice as unsure make it worse."""
    views, stated = sights(board), []
    for times in (0.25, 1, 2):
        found = c.solve(views, replace(board, held_mm=times * board.held_mm, held_deg=times * board.held_deg), RIG, MADE).calibration
        stated.append((*found.place_error_mm, *found.direction_error_deg))
    assert np.array(stated[1][:3]) == pytest.approx(np.full(3, 0.5), rel=0.2)
    assert (np.diff(stated, axis=0) > 0).all()


@pytest.mark.parametrize("seed", [101, 102, 103])
def test_the_frame_is_where_all_the_marked_boards_put_it(board, seed):
    """The pictures say nothing of the frame, and the sharper they are, the less a step toward the marks weighs beside them. The solve
    must get there all the same: with corners found to 0.1 px and to 0.01 px the frame is the same, within a tenth of its error."""
    at = []
    for noise_px in (0.1, 0.01):
        rng = np.random.default_rng(seed)
        found = c.solve(corners_seen(example(), board, places(board, rng), rng, noise_px), board, RIG, MADE).calibration
        seen = [[cal.Seen(k, *example().project(k, p), 1.0) for k in (LEFT, RIGHT, FRONT)] for p in np.diag([0, 60, 60, 60])[:, 1:]]
        at.append([found.triangulate(s)[0] for s in seen])
    assert np.abs(np.subtract(*at)).max() < 0.05, np.round(at, 2)


def test_every_camera_shares_boards_with_the_placements_of_the_docs(board):
    views = sights(board)
    assert c._groups(views, range(SLOTS), board.least_shared) == [[0, 1, 2, 3, 4]]


def test_the_solve_sees_what_the_calibration_says(board):
    truth, rng = example(), np.random.default_rng(3)
    lens = np.array([[getattr(k, key) for key in cal.LENS] for k in truth.cameras])
    now = c.Rigging(lens, np.array([k.matrix() for k in truth.cameras]), np.array([k.center() for k in truth.cameras]),
                    held(10, 5, 20)[None], np.array([[5.0, -60.0, 10.0]]))
    points = board.corners()
    for slot in range(SLOTS):
        at, by_camera, by_board = now.project(slot, 0, points, derive=True)
        want = [truth.project(slot, p) for p in points @ now.B[0].T + now.b[0]]
        assert np.allclose(at, want, atol=1e-8)
        for k in range(c.CAMERA + 6):  # each derivative against a small step
            step = np.zeros(SLOTS * c.CAMERA + 6)
            where = slot * c.CAMERA + k if k < c.CAMERA else SLOTS * c.CAMERA + k - c.CAMERA
            step[where] = 1e-5
            there, back = (now.moved(s * step).project(slot, 0, points) for s in (1, -1))
            by = by_camera[:, :, k] if k < c.CAMERA else by_board[:, :, k - c.CAMERA]
            assert np.allclose((there - back) / 2e-5, by, rtol=1e-4, atol=1e-3), (slot, k)
    w = rng.normal(0, 0.7, 3)
    assert np.allclose(c._turned(c._turn(w)), w)
    assert np.isclose(c._degrees(np.diag([1.0, -1.0, -1.0])), 180)


def test_a_few_corners_far_off_do_not_move_the_answer(board):
    views, rng = sights(board, 5), np.random.default_rng(1)
    for v in views[::3]:
        v.seen[rng.integers(len(v.seen))] += (4, -3)
    made = c.solve(views, board, RIG, MADE)
    off = apart(made, example())
    assert np.abs(off).max() < 4 and sum(made.far) >= len(views[::3])


# ---- Pictures that are refused, with the camera and why --------------------------------------------------------------


def test_too_few_pictures_are_refused(board):
    views, kept = [], 0
    for v in sights(board):
        kept += v.slot == FRONT
        if v.slot != FRONT or kept <= 3:
            views.append(v)
    refused(views, board, "face_front: the board was found in 3 of its pictures, and at least 8 are needed")


def test_a_camera_that_shares_no_board_is_refused(board):
    views = [v._replace(picture="alone_" + v.picture) if v.slot == BODY_RIGHT else v for v in sights(board)]
    refused(views, board, "body_right: cannot be tied to face_left, face_right, body_left, face_front",
            "shares the board with one of the others in 0 pictures at most, and 3 are needed")


@pytest.mark.parametrize("slot", [LEFT, FRONT])
def test_boards_all_at_one_angle_are_refused(board, slot):
    def one_angle(where):
        for name, (_, b) in where.items():
            where[name] = (held(20 if slot == LEFT else 0), b)
    views = [v for v in sights(board) if v.slot != slot] + [v for v in sights(board, change=one_angle) if v.slot == slot]
    refused(views, board, f"{ROLES[slot]}: the board is at one angle in all", "that show more of it than one row and a corner", "tilt it differently")


def cut_to_a_row_and_a_corner(board, views, slot, whole: set):
    """One camera's views, all but `whole` cut to a row of the board and one corner beside it, where it saw that much."""
    out, across = [], board.squares_x - 1
    for v in views:
        if v.slot == slot and v.picture not in whole:
            row = v.ids // across
            keep = np.flatnonzero(row == np.bincount(row).argmax())
            keep = np.append(keep, np.flatnonzero(row != np.bincount(row).argmax())[:1])
            v = v._replace(ids=v.ids[keep], seen=v.seen[keep])
        out.append(v)
    return out


def test_the_refusals_of_a_start_say_which_pictures_they_mean(board):
    """Pictures of one row and a corner tell no angle of the board. So a refusal counts the others, and says so."""
    easy = replace(board, least_corners=4, least_cover=0.1)
    views = cut_to_a_row_and_a_corner(board, sights(board), LEFT, {"face_0", "face_1"})
    refused(views, easy, "face_left: only 2 of its pictures show more of the board than one row and a corner, and 3 are needed")

    def one_angle(where):
        for name in ("face_0", "face_1", "face_2"):
            where[name] = (held(20), where[name][1])
    views = cut_to_a_row_and_a_corner(board, sights(board, change=one_angle), LEFT, {"face_0", "face_1", "face_2"})
    refused(views, easy, "face_left: the board is at one angle in all 3 of its pictures that show more of it than one row and a corner")


def test_boards_in_one_part_of_the_picture_are_refused(board):
    views = [v for v in sights(board) if v.slot != BODY_LEFT or np.all(np.abs(v.seen.mean(axis=0) - (960, 600)) < (350, 300))]
    refused(views, replace(board, least_pictures=3, least_shared=1), "body_left: the board covers", "of its picture's width", "60% is needed")


def test_a_board_that_moved_between_the_cameras_pictures_is_refused(board):
    slipped = sights(board, change=lambda where: where.update(face_0=(where["face_0"][0], where["face_0"][1] + (3, 0, 0))))
    views = [v for v in sights(board) if (v.slot, v.picture) != (LEFT, "face_0")]
    views += [v for v in slipped if (v.slot, v.picture) == (LEFT, "face_0")]
    refused(views, board, "picture face_0 is left", "the board moved between the cameras' pictures")


# ---- The rig's frame: never mirrored, never turned -------------------------------------------------------------------


def with_marks(board, change):
    return replace(board, marks=tuple(m._replace(at=change(m.at)) for m in board.marks))


@pytest.mark.parametrize("sign, words", [((-1, 1, 1), "left and right were swapped"), ((1, -1, 1), "up and down were swapped"),
                                         ((1, 1, -1), "ahead and back were swapped")])
def test_a_mirrored_frame_is_refused(board, sign, words):
    wrong = with_marks(board, lambda at: tuple(a * s for a, s in zip(at, sign)))
    refused(sights(board), wrong, "the marked boards do not fit together", words, "Correct the file")


def test_boards_held_upside_down_are_refused(board):
    over = np.diag([-1.0, -1.0, 1.0])

    def one(where):
        where["mark_left"] = (where["mark_left"][0] @ over, where["mark_left"][1])

    def all_(where):
        for m in board.marks:
            where[m.picture] = (where[m.picture][0] @ over, where[m.picture][1])

    refused(sights(board, change=one), board, "mark_left is at (60, 0, 0) by the board's file", "A board was held turned")
    refused(sights(board, change=all_), board, "the marked boards do not fit together", "held upside down")


def test_two_cameras_folders_swapped_are_refused(board):
    swap = {LEFT: RIGHT, RIGHT: LEFT}
    refused([v._replace(slot=swap.get(v.slot, v.slot)) for v in sights(board)], board,
            "face_left: comes out on the animal's right", "swapped")


def printed(board, times: float):
    """The same board, printed so many times as large as its file says."""
    return replace(board, square_mm=board.square_mm * times, marker_mm=board.marker_mm * times)


def test_how_far_off_the_scale_may_be_follows_from_the_marks(board):
    """Marks at 0, 60 left, 40 up and 60 ahead lie 81 mm from their middle, all taken together, so 1 mm at each is 1.23 % of the
    scale, and three times that 3.7 %."""
    apart_mm = math.sqrt(60**2 + 40**2 + 60**2 - 4 * (15**2 + 10**2 + 15**2))
    assert c.scale_error(board) == pytest.approx(1.0 / apart_mm) == pytest.approx(0.0123, abs=1e-4)
    assert c.SCALE_ERRORS == 3
    assert c.scale_error(replace(board, held_mm=0.25)) == pytest.approx(0.25 / apart_mm)
    assert c.scale_error(with_marks(board, lambda at: tuple(2 * v for v in at))) == pytest.approx(0.5 / apart_mm)


@pytest.mark.parametrize("times", [0.8, 0.92, 1.08, 1.25])
@pytest.mark.parametrize("seed", [1, 2])
def test_a_print_of_the_wrong_size_is_refused(board, times, seed):
    """The marks were measured by hand in true mm, so they say how large a square really is."""
    board = replace(board, least_cover=0.5)  # a smaller print reaches less of a picture, which is refused for itself
    rng = np.random.default_rng(seed)
    where = places(board, rng)
    views = corners_seen(example(), printed(board, times), where, rng)
    refused(views, board, "the print's squares are not 20 mm", "square_mm", "more than the marks' own uncertainty", "3.7 %")
    with pytest.raises(c.CalibrateError) as no:
        c.solve(views, board, RIG, MADE)
    said = float(str(no.value).split("measures ")[1].split(" mm")[0])
    assert said == pytest.approx(20 * times, rel=4 * c.scale_error(board)), "it says how large they are"


def test_better_marks_find_a_smaller_error_of_the_print(board):
    """Held to 0.2 mm, the marks tell 3 %, which passes at 1 mm; and the right size is taken with both."""
    fine = replace(board, held_mm=0.2, held_deg=0.2, least_cover=0.5)
    for times, wrong in ((1.0, False), (0.97, True), (1.03, True)):
        rng = np.random.default_rng(4)
        views = corners_seen(example(), printed(board, times), places(fine, rng), rng)
        if wrong:
            refused(views, fine, "the print's squares are not 20 mm")
        else:
            made = c.solve(views, fine, RIG, MADE)
            assert abs(made.scale - 1) < 3 * c.scale_error(fine)


def test_a_front_camera_behind_the_animal_is_refused():
    now = c.Rigging(np.zeros((1, 9)), np.eye(3)[None], np.array([[0.0, 100.0, -500.0]]), np.zeros((0, 3, 3)), np.zeros((0, 3)))
    with pytest.raises(c.CalibrateError, match="face_front: comes out behind the animal"):
        c._sides(now, [("face_front", 1224, 1024)])


def test_a_mirrored_screen_is_refused(board):
    left_first = [board.screen[k] for k in (1, 0, 3, 2)]
    refused(sights(board), replace(board, screen=tuple(left_first)), "screen: does not start at the top left")


# ---- The board's file ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("old, new, words", [
    ("square_mm = 20.0\n", "", "board: missing: square_mm"),
    ("square_mm = 20.0", "square_mm = 20.0\nink = 1", "board: unknown: ink"),
    ("marker_mm = 15.0", "marker_mm = 20.0", "marker_mm is not below square_mm"),
    ("squares_x = 9", "squares_x = 2", "squares_x and squares_y are not 3 or more"),
    ("least_corners = 8", "least_corners = 5", "least_corners is not 6 or more"),
    ("least_cover = 0.6", "least_cover = 60", "least_cover is not above 0 and at most 1"),
    ("at_mm = [0.0, 0.0, 0.0]", "at_mm = [0.0, 0.0, 9.0]", "none is at [0, 0, 0]"),
    ("at_mm = [60.0, 0.0, 0.0]", "at_mm = [60.0, 0.0]", "at_mm is not 3 numbers"),
    ('"mark_left"', '"mark_up"', "a picture is named twice"),
    ("from_middle_mm = [665.1", "from_middle_mm = [605.1", "the top left corner is 665 mm from the middle by corners_mm, but 605"),
    ("[check]", "[check", "is not TOML"),
])
def test_a_wrong_board_file_is_refused_by_name(old, new, words):
    text = BOARD_FILE.read_text()
    assert old in text
    with pytest.raises(c.CalibrateError) as no:
        c.board_from(text.replace(old, new, 1), "board.toml")
    assert words in str(no.value) and str(no.value).startswith("board.toml")


def test_marks_in_one_line_are_refused():
    text = BOARD_FILE.read_text().replace("[0.0, 40.0, 0.0]", "[120.0, 0.0, 0.0]").replace("[0.0, 0.0, 60.0]", "[-60.0, 0.0, 0.0]")
    with pytest.raises(c.CalibrateError, match="not in one line"):
        c.board_from(text, "board.toml")


def test_markers_opencv_does_not_have_are_refused(board):
    for name, words in (("DICT_9X9_50", "OpenCV has no DICT_9X9_50"), ("DICT_4X4_50", "has 50 markers, and the board needs 200")):
        with pytest.raises(c.CalibrateError, match=words):
            c.drawn(replace(board, dictionary=name, squares_x=20, squares_y=20))


# ---- The pictures' folders -------------------------------------------------------------------------------------------


def test_folders_that_do_not_match_are_refused(cv2, board, tmp_path):
    small = [(role, 64, 48) for role in ROLES]

    def says(words):
        with pytest.raises(c.CalibrateError) as no:
            c.find(tmp_path, board, small)
        assert words in str(no.value), no.value

    says("no such folder; face_left's pictures go there")
    for slot in range(SLOTS):
        (tmp_path / str(slot)).mkdir()
    says("holds no picture")
    for slot in range(SLOTS):
        cv2.imwrite(str(tmp_path / str(slot) / "one.png"), np.zeros((48, 64), np.uint16))  # more than 8 bits are read too
    assert c.find(tmp_path, board, small) == []
    cv2.imwrite(str(tmp_path / "3" / "two.pgm"), np.zeros((48, 64), np.uint8))
    says("picture two is missing for face_left, face_right, body_left, face_front")
    (tmp_path / "3" / "two.pgm").unlink()
    cv2.imwrite(str(tmp_path / "2" / "one.png"), np.zeros((48, 64, 3), np.uint8))
    says("is not gray")
    cv2.imwrite(str(tmp_path / "2" / "one.png"), np.zeros((64, 48), np.uint8))
    says("is 48 x 64, but body_left's pictures are 64 x 48")
    (tmp_path / "2" / "one.png").write_bytes(b"no picture")
    says("cannot be read as a picture")


def test_ten_bits_in_sixteen_and_png_are_read(session, cv2, board, tmp_path):
    folder, drawer, _ = session
    for slot in range(SLOTS):
        (tmp_path / str(slot)).mkdir()
        picture = drawer.draw(example(), slot, held(), np.zeros(3), np.random.default_rng(slot))
        assert cv2.imwrite(str(tmp_path / str(slot) / "one.png"), picture.astype(np.uint16) * 4)
    assert [v.slot for v in c.find(tmp_path, board, CAMERAS)] == [LEFT, RIGHT, FRONT]  # the body cameras look lower


# ---- Checking one ----------------------------------------------------------------------------------------------------


def later(board, truth, seed=9, only=None):
    """New pictures' corners, of a few boards held anywhere."""
    rng = np.random.default_rng(seed)
    where = {k: v for k, v in places(board, rng).items() if only is None or k in only}
    return corners_seen(truth, board, where, rng)


def test_a_rig_that_did_not_move_still_fits(board):
    now = c.compare(later(board, example()), board, example())
    assert now.fits and now.told and not now.moved
    assert max(now.off_px) < 0.3


@pytest.mark.parametrize("slot", range(SLOTS))
def test_a_camera_turned_by_half_a_degree_is_found(board, slot):
    now = c.compare(later(board, turned(example(), slot, 0.5)), board, example())
    assert list(now.moved) == [slot] and now.told and not now.fits, now
    assert now.moved[slot].deg == pytest.approx(0.5, abs=0.1) and now.moved[slot].mm < 1.5
    assert now.off_px[slot] > 10 and max(off for k, off in enumerate(now.off_px) if k != slot) < 0.3


def test_a_camera_shifted_and_two_cameras_moved_are_found(board):
    now = c.compare(later(board, turned(example(), RIGHT, mm=(0, 3, 0))), board, example())
    assert list(now.moved) == [RIGHT] and now.moved[RIGHT].mm == pytest.approx(3, abs=0.7)
    two = turned(turned(example(), LEFT, 0.5), BODY_RIGHT, 1.0, (1, 0, 0))
    now = c.compare(later(board, two), board, example())
    assert sorted(now.moved) == [LEFT, BODY_RIGHT] and now.moved[BODY_RIGHT].deg == pytest.approx(1, abs=0.1)


def test_what_cannot_be_said_is_not_said(board):
    all_moved = example()
    for slot, axis in enumerate([(0, 1, 0), (1, 0, 0), (0, -1, 0), (1, 1, 0), (-1, 0, 0)]):
        all_moved = turned(all_moved, slot, 1.0, axis)
    now = c.compare(later(board, all_moved), board, example())
    assert not now.fits and not now.told and not now.moved and max(now.off_px) > 1.5

    swapped = [v._replace(slot={LEFT: FRONT, FRONT: LEFT}.get(v.slot, v.slot)) for v in later(board, example())]
    assert not c.compare(swapped, board, example()).fits
    away = c.compare(later(board, example()), board, turned(example(), BODY_LEFT, 180))  # the boards are behind it
    assert not away.fits and away.told and list(away.moved) == [BODY_LEFT] and away.off_px[BODY_LEFT] == math.inf
    three = turned(turned(turned(example(), LEFT, 180), RIGHT, 180), FRONT, 180)
    lost = c.compare(later(board, example()), board, three)
    assert not lost.fits and not lost.told and not lost.moved and lost.off_px == (math.inf,) * SLOTS

    three_seen = [v for v in later(board, turned(example(), LEFT, 0.5)) if v.slot in (LEFT, BODY_LEFT, FRONT)]
    now = c.compare(three_seen, board, example())  # two that agree are not enough to say that the third moved
    assert not now.fits and not now.told and not now.moved

    views = [v for v in later(board, example()) if v.slot != FRONT]
    now = c.compare(views, board, example())
    assert now.off_px[FRONT] is None and now.told and not now.fits and not now.moved
    with pytest.raises(c.CalibrateError, match="no picture shows the board to two cameras at once"):
        c.compare([v for v in views if v.slot == LEFT], board, example())


def test_the_tool_checks_new_pictures_and_changes_nothing(session, board, tmp_path, capsys):
    folder, drawer, _ = session
    rng = np.random.default_rng(31)
    where = {k: v for k, v in places(board, rng).items() if k in ("mark_middle", "face_0", "face_2", "chest_1", "chest_4", "chest_6", "chest_8")}
    drawer.write(tmp_path / "same", example(), where, rng)
    drawer.write(tmp_path / "turned", turned(example(), LEFT, 0.5), where, rng)
    held_before = {f: f.read_bytes() for f in folder.glob("*.json")}
    assert tool.main(["--check", str(tmp_path / "same"), str(folder / "rig.json")]) == 0
    assert "The calibration fits." in capsys.readouterr().out
    assert tool.main(["--check", str(tmp_path / "turned"), str(folder / "rig.json"), "--board", str(BOARD_FILE)]) == 1
    said = capsys.readouterr().out.splitlines()
    assert said[0].startswith("face_left: ") and "IT MOVED, by about" in said[0] and " 0.5" in said[0], said
    assert not any("MOVED" in line for line in said[1:]) and "Calibrate again" in said[-1]
    assert {f: f.read_bytes() for f in folder.glob("*.json")} == held_before
    assert {f.name for f in (tmp_path / "same").iterdir()} == {"0", "1", "2", "3", "4"}


def test_the_tool_says_when_a_camera_fits_nowhere(monkeypatch, capsys):
    for moved, told, words in (({LEFT: c.Moved(math.inf, math.inf)}, True, "face_left: FITS NOWHERE: it was moved far"),
                               ({}, False, "these pictures cannot say which one moved")):
        now = c.Checked((math.inf, 0.1, 0.1, 0.1, None), moved, False, told)
        monkeypatch.setattr(c, "check", lambda *_: (example(), now))
        assert tool.main(["--check", "pictures", "file"]) == 1
        said = capsys.readouterr().out
        assert words in said and "face_front: NOT CHECKED" in said


def swung(calibration, slot, degrees, axis):
    """The calibration with one camera swung on its arm about the usual place between the eyes, still aimed at it."""
    turn, camera = c._turn(np.radians(degrees) * np.array(axis, float)), calibration.cameras[slot]
    away = turn @ camera.center()
    R = camera.matrix() @ turn.T
    moved = replace(camera, R=tuple(map(tuple, R.tolist())), t=tuple((-R @ away).tolist()))
    return (replace(calibration, cameras=tuple(moved if k == slot else k_ for k, k_ in enumerate(calibration.cameras))),
            float(np.linalg.norm(away - camera.center())))


@pytest.mark.parametrize("slot, axis", [(LEFT, (0, 1, 0)), (RIGHT, (1, 0, 0)), (FRONT, (0, 1, 0)), (FRONT, (1, 0, 0))])
def test_a_camera_swung_about_the_head_is_found_from_one_degree_on(board, slot, axis):
    """The move that shows least: it still points at the head. docs/calibrating.md says how small a one is not seen."""
    moved, _ = swung(example(), slot, 1.0, axis)
    now = c.compare(later(board, moved), board, example())
    assert list(now.moved) == [slot] and not now.fits
    moved, mm = swung(example(), slot, 0.5, axis)
    now = c.compare(later(board, moved), board, example())
    assert now.fits and 1.5 < mm < 5.5, "WHAT IS TRUE, NOT WHAT IS WANTED: when this is seen, say so in the docs"


@pytest.mark.parametrize("slot", range(SLOTS), ids=ROLES)
def test_a_camera_shifted_sideways_by_3_mm_is_found(board, slot):
    """Across its view, to the side, where a shift looks most like a turn. docs/calibrating.md says what is not seen."""
    side = example().cameras[slot].matrix()[0]
    now = c.compare(later(board, turned(example(), slot, mm=3 * side)), board, example())
    assert list(now.moved) == [slot] and not now.fits


@pytest.mark.parametrize("seed", range(3))
def test_the_right_body_camera_shifted_sideways_by_1_mm_is_not_seen(board, seed):
    side = example().cameras[BODY_RIGHT].matrix()[0]
    now = c.compare(later(board, turned(example(), BODY_RIGHT, mm=side), seed), board, example())
    assert now.fits, "WHAT IS TRUE, NOT WHAT IS WANTED: when this is seen, say so in the docs"


def test_a_check_with_too_few_pictures_is_refused(session, cv2, board, tmp_path):
    """Two boards or five can agree with a camera that moved. A picture without a board seen by two cameras does not count."""
    folder, _, _ = session
    names = ["mark_middle", "face_0", "face_2", "chest_1", "chest_4", "chest_6"]
    for slot in range(SLOTS):
        (tmp_path / str(slot)).mkdir()
        for name in names[:5]:
            (tmp_path / str(slot) / f"{name}.pgm").write_bytes((folder / "pictures" / str(slot) / f"{name}.pgm").read_bytes())
        camera = example().cameras[slot]
        cv2.imwrite(str(tmp_path / str(slot) / "empty.pgm"), np.zeros((camera.height_px, camera.width_px), np.uint8))
    with pytest.raises(c.CalibrateError, match="two cameras see the board in 5 of the pictures, and at least 6 are needed"):
        c.check(tmp_path, folder / "rig.json")
    for slot in range(SLOTS):
        (tmp_path / str(slot) / "chest_6.pgm").write_bytes((folder / "pictures" / str(slot) / "chest_6.pgm").read_bytes())
    assert c.check(tmp_path, folder / "rig.json")[1].fits


def test_a_check_without_its_record_is_refused(session, tmp_path):
    folder, _, _ = session
    alone = tmp_path / "rig.json"
    alone.write_bytes(EXAMPLE.read_bytes())
    with pytest.raises(c.CalibrateError, match="Name the board's file with --board"):
        c.check(folder / "pictures", alone)
    c.record_path(alone).write_bytes(c.record_path(folder / "rig.json").read_bytes())
    with pytest.raises(c.CalibrateError, match=f"not of {example().id}"):
        c.check(folder / "pictures", alone)
    alone.write_text("{}")
    with pytest.raises(c.CalibrateError, match="version: is missing"):
        c.check(folder / "pictures", alone)


# ---- The tool --------------------------------------------------------------------------------------------------------


def test_the_tool_writes_a_calibration_and_never_over_one(session, monkeypatch, tmp_path, capsys):
    folder, _, made = session
    monkeypatch.setattr(tool, "load_rig", lambda path: RIG)
    monkeypatch.setattr(c, "find", lambda *_: sights(c.load_board(BOARD_FILE)))
    out = tmp_path / "new.json"
    asked = [str(folder / "pictures"), str(BOARD_FILE), "rig.toml", "--out", str(out)]
    assert tool.main(asked) == 0
    said = capsys.readouterr().out
    assert "a square of the print measures " in said and " +- 0.25 mm; the board's file says 20" in said
    assert cal.Calibration.load(out, RIG).id in said and all(f"{role}: 0." in said for role in ROLES) and "+-" in said
    before = out.read_bytes()
    assert tool.main(asked) == 2
    assert "never written over" in capsys.readouterr().err and out.read_bytes() == before
    out.unlink()
    assert tool.main(asked) == 2 and not out.exists()  # its record is still there


def test_the_tool_draws_the_board_it_finds(cv2, board, tmp_path, capsys):
    out = tmp_path / "board.png"
    assert tool.main(["--draw", str(BOARD_FILE), "--out", str(out)]) == 0
    picture = cv2.imread(str(out), cv2.IMREAD_UNCHANGED)
    seen, ids, _, _ = cv2.aruco.CharucoDetector(c._charuco(board)).detectBoard(picture)
    assert sorted(ids.ravel()) == list(range(len(board.corners())))
    # Numbered and placed as `Board.corners` has them, up to one shift and one scale.
    want = (board.corners()[ids.ravel(), :2] + [100, 80]) * PX_MM - 0.5
    assert np.allclose(seen.reshape(-1, 2), want, atol=0.5)
    assert tool.main(["--draw", str(BOARD_FILE), "--out", str(out)]) == 2
    assert "is there already" in capsys.readouterr().err


def test_without_opencv_it_says_what_to_install(monkeypatch):
    monkeypatch.setitem(sys.modules, "cv2", None)
    with pytest.raises(c.CalibrateError, match=r"OpenCV is missing .*\[calibrate\]"):
        c.drawn(c.load_board(BOARD_FILE))


# ---- Where it may be used --------------------------------------------------------------------------------------------


def test_nothing_else_of_the_package_imports_it():
    for file in (ROOT / "wl_xspectator").rglob("*.py"):
        if file.name == "calibrate.py":
            continue
        for node in ast.walk(ast.parse(file.read_text())):
            names = [a.name for a in node.names] if isinstance(node, (ast.Import, ast.ImportFrom)) else []
            names += [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            assert not any(n.split(".")[-1] in ("cv2", "calibrate") for n in names), file


def test_ci_runs_these_tests():
    """Every job that runs the Python tests installs OpenCV, and a skip is a failure there."""
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert 'WLXS_REQUIRE_OPENCV: "1"' in text
    installs = [line for line in text.splitlines() if "pip install -e" in line]
    assert len(installs) == text.count("actions/setup-python@") > 0
    assert [line for line in installs if ".[dev,calibrate]" not in line] == []

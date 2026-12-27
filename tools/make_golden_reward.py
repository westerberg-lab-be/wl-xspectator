#!/usr/bin/env python3
"""Writes the golden files of the message of a reward, `tests/golden/reward-v1/`, from `wl_xspectator.rewardmsg`.

    python3 tools/make_golden_reward.py            # write them
    python3 tools/make_golden_reward.py --check    # say what differs from what the code makes now; exit 1 if anything

Every number is a fixture (`docs/contracts/reward-message.md`): no reward's and no animal's.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from wl_xspectator import rewardmsg as r  # noqa: E402

FOLDER = ROOT / "tests" / "golden" / "reward-v1"
LAB_NS = 1_798_300_800_000_000_123
FIRST_RUN, SECOND_RUN = 0xC0FFEE02, 7


def session() -> list[r.Message]:
    """Two starts of the sender: each state, a task's reward and the button's, doses given, not given and unsure, lab time and the last
    dose's known and not."""
    S, BUTTON = r.State, r.Source.BUTTON
    most = 2**16 - 1
    return [
        r.Message(S.NONE_YET, FIRST_RUN, 0),
        r.Message(S.BEGINS, FIRST_RUN, 1, reward=1, lab_ns=LAB_NS, lab_error_ns=250_000, asked=3),
        r.Message(S.ENDED, FIRST_RUN, 2, reward=1, lab_ns=LAB_NS + 750_000_000, lab_error_ns=250_000, asked=3, given=3,
                  last_dose_lab_ns=LAB_NS + 410_000_000),
        r.Message(S.BEGINS, FIRST_RUN, 3, BUTTON, reward=2),  # the button: how much and when are not known yet
        r.Message(S.ENDED, FIRST_RUN, 4, BUTTON, reward=2, lab_ns=LAB_NS + 9_000_000_000, lab_error_ns=80_000_000, given=2, unsure=1,
                  last_dose_lab_ns=LAB_NS + 8_500_000_000),
        r.Message(S.BEGINS, FIRST_RUN, 5, reward=2**64 - 1, asked=most),
        r.Message(S.ENDED, FIRST_RUN, 6, reward=2**64 - 1, asked=most, given=most - 300, not_given=258, unsure=42),
        r.Message(S.NONE_YET, SECOND_RUN, 0),  # the sender was started anew
        r.Message(S.ENDED, SECOND_RUN, 2**32 - 1, reward=3, lab_ns=2**63 - 1, lab_error_ns=0, asked=1, not_given=1),
    ]


def goldens() -> dict[str, bytes]:
    """Each golden file's name and bytes, as the code makes them now."""
    messages = session()
    return {
        "messages.bin": b"".join(map(r.encode, messages)),
        "messages.json": (json.dumps({"messages": [asdict(m) for m in messages]}, indent=1) + "\n").encode(),
    }


def check(folder: Path = FOLDER) -> list[str]:
    """What differs between `folder` and what the code makes now: an empty list if nothing."""
    made = goldens()
    found = {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}
    problems = [f"{name} is missing" for name in made if name not in found]
    problems += [f"{name} is not the code's" for name in made if name in found and found[name] != made[name]]
    problems += [f"{name} is not made by this tool" for name in found if name not in made]
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare, write nothing")
    args = parser.parse_args(argv)
    if args.check:
        problems = check()
        for problem in problems:
            print(problem)
        return 1 if problems else 0
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name, data in goldens().items():
        (FOLDER / name).write_bytes(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())

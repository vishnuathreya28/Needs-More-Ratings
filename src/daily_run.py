"""
Run the writer once, unattended, and spend only what is left of today's limits.

uv run src/daily_run.py              # live (or test, following TEST_MODE in .env)
uv run src/daily_run.py --dry-run    # draft and rank, submit nothing

What it decides by itself, so nobody picks or edits individual notes (contest rule 3):
  - How many notes to submit: DAILY_LIMIT notes per rolling 24 hours (X refused the 11th note within 24 hours
    on 2026-12-01), minus notes already written in the last 24 hours.
  - Before official scoring starts (12 Dec) it also keeps the writer at 19 notes or fewer in total: at 20 notes the
    limit follows the hit rate, and with no Helpful notes it falls to 5 a day.
  - How much Grok to spend: it stops researching new posts after --budget-usd.
  - Which drafts to submit: the best-ranked (src/ranking.py). The rest are kept for the next run (drafts.json).

Only one copy runs at a time (a lock file); a second start exits at once.
"""
import argparse
import datetime as dt
import fcntl
import os
import sys
import time
from pathlib import Path

import dotenv

from check_scores import get_all_test_notes_written

OFFICIAL_SCORING_START = dt.datetime(2026, 12, 12, tzinfo=dt.UTC)
PRE_SCORING_TOTAL_CAP = 19
LOCK_PATH = Path(__file__).resolve().parent.parent / ".daily_run.lock"


def note_age_hours(note_id: str, now: float | None = None) -> float:
    """Note IDs are snowflakes: the top bits are the creation time."""
    created = ((int(note_id) >> 22) + 1288834974657) / 1000
    return ((now or time.time()) - created) / 3600


def slots_left(note_ids: list[str], daily_limit: int, total_cap: int | None, now: float | None = None) -> tuple[int, str]:
    """How many notes may be submitted now, and why."""
    last_day = sum(note_age_hours(n, now) < 24 for n in note_ids)
    slots = daily_limit - last_day
    why = f"{last_day} notes in the last 24 hours (limit {daily_limit}), {len(note_ids)} in total"
    if total_cap is not None and total_cap - len(note_ids) < slots:
        slots = total_cap - len(note_ids)
        why += f", capped at {total_cap} in total"
    return max(slots, 0), why


def main() -> int:
    dotenv.load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="Draft and rank, submit nothing")
    parser.add_argument("--num-posts", type=int, default=300, help="Posts to fetch from the feed")
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--daily-limit", type=int, default=10, help="Notes allowed per rolling 24 hours")
    parser.add_argument("--budget-usd", type=float, default=12.0, help="Stop researching new posts after this much Grok spend")
    parser.add_argument("--total-cap", type=int, default=None, help="Total notes cap (default: 19 until 12 Dec 2026, then none)")
    args = parser.parse_args()

    lock = open(LOCK_PATH, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("Another daily run is already in progress; exiting.")
        return 0

    # Imported here so that `--help` and the lock check do not need the whole pipeline.
    from main import _check_setup
    from main import main as run_writer

    _check_setup()
    test_mode = os.getenv("TEST_MODE", "true").strip().lower() != "false"
    now = dt.datetime.now(dt.UTC)
    total_cap = args.total_cap
    if total_cap is None and now < OFFICIAL_SCORING_START:
        total_cap = PRE_SCORING_TOTAL_CAP
    try:
        note_ids = [n["id"] for n in get_all_test_notes_written(test_mode=test_mode)]
    except Exception as e:
        print(f"Could not list the notes already written, not running: {e}")
        return 1
    slots, why = slots_left(note_ids, args.daily_limit, total_cap)
    print(f"{now:%Y-%m-%d %H:%MZ} test_mode={test_mode}: {why} -> {slots} notes can be submitted")
    if slots <= 0:
        print("No slots left, not running.")
        return 0
    run_writer(
        num_posts=args.num_posts,
        dry_run=args.dry_run,
        concurrency=args.concurrency,
        test_mode=test_mode,
        max_notes=slots,
        budget_usd=args.budget_usd,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

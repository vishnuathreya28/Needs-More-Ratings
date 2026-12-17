"""
Measure the triage on posts we already researched, and set its cutoff.

uv run src/triage_backtest.py

Scores every logged post that produced a draft plus 200 that did not (about 320 posts). Half of them choose the
highest cutoff that keeps 95% of drafts; the other half test it. If the test half keeps under 90% of drafts, or under
30% of all posts would be skipped (the bar in ROADMAP.md), the cutoff is set to 0: posts are reordered, none dropped.
Submits nothing. Caveat: "produced a draft" means it passed our own checks, not that raters found it Helpful.
"""
import argparse
import json
import random
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

import dotenv

from note_writer.llm_util import USAGE
from note_writer.triage import BATCH_SIZE, CONFIG_PATH, MAX_TEXT, score_batch

LOGS = Path(__file__).resolve().parent.parent / "logs"
KEEP_DRAFTS = 0.90
KEEP_WHEN_CHOOSING = 0.95  # a margin, because the test half varies
MIN_SKIPPED = 0.30


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    return raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", errors="replace").replace("\r\n", "\n")


def description(context: str) -> dict:
    texts = re.findall(r"```\n(.*?)\n```", context, re.S)
    d = {"text": (texts[0] if texts else context)[:MAX_TEXT]}
    if len(texts) > 1:
        d["quoted_or_replied_to_post"] = texts[1][:MAX_TEXT]
    return d


def load_examples() -> dict[str, tuple[dict, bool]]:
    """{post_id: (description, produced a draft that passed every check)}"""
    examples = {}
    dataset = LOGS / "filter_dataset.jsonl"
    if dataset.exists():
        for line in dataset.read_text(encoding="utf-8").split("\n"):  # splitlines() also breaks on U+2028 in posts
            if not line.strip():
                continue
            row = json.loads(line)
            examples[row["post_id"]] = (description(row["post_context"]), row["outcome"] == "drafted")
    for path in sorted(LOGS.glob("daily*.log")):
        if "dryrun" in path.name:
            continue
        for block in re.split(r"(?m)^-{20}(?=Post: \d+-{20})", read_text(path))[1:]:
            post_id = re.match(r"Post: (\d+)", block).group(1)
            outcome = re.search(r"(?m)^\*(NOTE|BLOCKED|REFUSAL):\*", block)
            if outcome:
                context = block[: outcome.start()]
                examples[post_id] = (description(context), outcome.group(1) == "NOTE")
    return examples


def rates(rows: list[tuple[int, bool]], cut: int, base: float) -> tuple[float, float]:
    """(share of drafted posts kept, share of all posts skipped when `base` of them would be drafted)"""
    pos, neg = [s for s, y in rows if y], [s for s, y in rows if not y]
    kept = sum(s >= cut for s in pos) / max(len(pos), 1)
    return kept, base * (1 - kept) + (1 - base) * sum(s < cut for s in neg) / max(len(neg), 1)


def choose(rows: list[tuple[int, bool]], base: float) -> int:
    return max((c for c in range(0, 11) if rates(rows, c, base)[0] >= KEEP_WHEN_CHOOSING), default=0)


def auc(rows: list[tuple[int, bool]]) -> float:
    pos, neg = [s for s, y in rows if y], [s for s, y in rows if not y]
    return sum((p > n) + 0.5 * (p == n) for p in pos for n in neg) / max(len(pos) * len(neg), 1)


def main() -> int:
    dotenv.load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, default=200, help="Posts without a draft to score (0 = all)")
    args = parser.parse_args()
    examples = list(load_examples().values())
    random.Random(7).shuffle(examples)
    drafted, others = [e for e in examples if e[1]], [e for e in examples if not e[1]]
    base = len(drafted) / max(len(examples), 1)
    examples = drafted + (others[: args.limit] if args.limit else others)
    random.Random(8).shuffle(examples)
    print(f"{len(examples)} posts, {sum(y for _, y in examples)} produced a draft")
    rows = []
    for start in range(0, len(examples), BATCH_SIZE):
        batch = examples[start : start + BATCH_SIZE]
        scores = score_batch([d for d, _ in batch])
        rows += [(s, y) for s, (_, y) in zip(scores, batch) if s is not None]
        print(f"  scored {len(rows)} (${USAGE['cost_usd']:.3f})", flush=True)
    half = len(rows) // 2
    if not any(y for _, y in rows[:half]) or not any(y for _, y in rows[half:]):
        print("Too few drafted posts to judge. Cutoff unchanged.")
        return 1
    for c in range(0, 11):
        kept, skipped = rates(rows, c, base)
        print(f"  cutoff {c:>2}: keeps {kept:4.0%} of drafts, skips {skipped:4.0%} of posts")
    cut = choose(rows[:half], base)
    kept, skipped = rates(rows[half:], cut, base)
    passed = kept >= KEEP_DRAFTS and skipped >= MIN_SKIPPED
    print(f"AUC {auc(rows):.2f} (0.50 = chance). Cutoff {cut} on held-out half: keeps {kept:.0%} of drafts, skips {skipped:.0%}")
    print(f"{'PASS: dropping posts below ' + str(cut) if passed else 'Bar not met: posts are reordered only, none dropped'}")
    CONFIG_PATH.write_text(
        json.dumps(
            {
                "cutoff": cut if passed else 0,
                "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "posts": len(rows),
                "auc": round(auc(rows), 3),
                "held_out_drafts_kept": round(kept, 3),
                "held_out_posts_skipped": round(skipped, 3),
            },
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

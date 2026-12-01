"""
Look up our live notes in X's public Community Notes data download, to see their status and ratings.

uv run src/check_public_ratings.py              # status of each live note (about 200 MB download)
uv run src/check_public_ratings.py --ratings    # also count ratings per note (streams about 1.4 GB per part, nothing saved)

Why: X's API gives this writer no rating counts (scoring_status.has_access is false until a writer has
a writing impact of 100), so the public data is the only place to see how raters judged our notes.
The download is published daily and lags by about 2 days, so recent notes may not be in it yet.
Notes with no ratings yet are in the status file but have no rows in the ratings files.
"""
import argparse
import csv
import datetime as dt
import json
import sys
import tempfile
import zipfile
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import requests

from cnapi.xurl_util import run_xurl

BASE = "https://ton.twimg.com/birdwatch-public-data"
MAX_RATING_PARTS = 60  # parts run 00000.. until one returns 404


def live_notes() -> dict[str, dict]:
    resp = run_xurl(["xurl", "/2/notes/search/notes_written?test_mode=false&max_results=100&note.fields=id,info,status"])
    return {n["id"]: n for n in resp.get("data", [])}


def note_time(note_id: str) -> dt.datetime:
    """Note IDs are snowflakes: the top bits are the creation time."""
    return dt.datetime.fromtimestamp(((int(note_id) >> 22) + 1288834974657) / 1000, dt.UTC)


def latest_date() -> str:
    today = dt.datetime.now(dt.UTC).date()
    for back in range(6):
        d = (today - dt.timedelta(days=back)).strftime("%Y/%m/%d")
        url = f"{BASE}/{d}/noteStatusHistory/noteStatusHistory-00000.zip"
        if requests.head(url, timeout=30).status_code == 200:
            return d
    sys.exit("No public data found for the last 6 days.")


def download(url: str, path: Path) -> None:
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            f.writelines(r.iter_content(1 << 20))


def status_rows(date: str, ids: set[str]) -> tuple[dict[str, dict], dt.datetime]:
    """Rows for our notes from the status file, and the creation time of the newest note in the file."""
    found: dict[str, dict] = {}
    newest = 0
    csv.field_size_limit(10**9)
    with tempfile.TemporaryDirectory() as tmp:
        zpath = Path(tmp) / "status.zip"
        download(f"{BASE}/{date}/noteStatusHistory/noteStatusHistory-00000.zip", zpath)
        with zipfile.ZipFile(zpath) as z, z.open(z.namelist()[0]) as raw:
            for row in csv.DictReader((line.decode("utf-8") for line in raw), delimiter="\t"):
                newest = max(newest, int(row["createdAtMillis"] or 0))
                if row["noteId"] in ids:
                    found[row["noteId"]] = row
    return found, dt.datetime.fromtimestamp(newest / 1000, dt.UTC)


def stream_tsv_lines(url: str):
    """Yield decoded lines of the single TSV inside a remote zip without saving it (streams the deflate data)."""
    with requests.get(url, stream=True, timeout=120) as r:
        if r.status_code == 404:
            return
        r.raise_for_status()
        header, inflater, tail, started = b"", zlib.decompressobj(-15), b"", False
        for chunk in r.iter_content(1 << 20):
            if not started:
                header += chunk
                if len(header) < 30:
                    continue
                if header[:4] != b"PK\x03\x04" or int.from_bytes(header[8:10], "little") != 8:
                    raise RuntimeError("Unexpected zip layout in the ratings file")
                skip = 30 + int.from_bytes(header[26:28], "little") + int.from_bytes(header[28:30], "little")
                if len(header) < skip:
                    continue
                chunk, started = header[skip:], True
            text = tail + inflater.decompress(chunk)
            *lines, tail = text.split(b"\n")
            for line in lines:
                yield line.decode("utf-8", "replace").rstrip("\r")
            if inflater.eof:
                break
        if tail:
            yield tail.decode("utf-8", "replace")


def _level(fields: list[str], cols: dict[str, int]) -> str:
    """The rating level; the oldest rows leave helpfulnessLevel empty and only set helpful / notHelpful."""
    level = fields[cols["helpfulnessLevel"]]
    if level:
        return level
    return "HELPFUL" if fields[cols["helpful"]] == "1" else "NOT_HELPFUL" if fields[cols["notHelpful"]] == "1" else "UNKNOWN"


def count_ratings(date: str, ids: set[str], max_parts: int = MAX_RATING_PARTS) -> dict[str, Counter]:
    counts: dict[str, Counter] = defaultdict(Counter)
    for part in range(max_parts):
        url = f"{BASE}/{date}/noteRatings/ratings-{part:05d}.zip"
        cols = None
        lines = stream_tsv_lines(url)
        for line in lines:
            fields = line.split("\t")
            if cols is None:
                cols = {name: i for i, name in enumerate(fields)}
                continue
            if fields[cols["noteId"]] in ids:
                counts[fields[cols["noteId"]]][_level(fields, cols)] += 1
        if cols is None:
            break
        print(f"  ratings part {part} scanned", file=sys.stderr)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ratings", action="store_true", help="Also count Helpful / Somewhat / Not helpful ratings (slow, large)")
    parser.add_argument("--date", help="Data date as YYYY/MM/DD (default: newest available)")
    args = parser.parse_args()

    notes = live_notes()
    if not notes:
        sys.exit("No live notes found for this writer.")
    date = args.date or latest_date()
    print(f"Public data of {date}; {len(notes)} live notes\n")
    status, newest = status_rows(date, set(notes))
    ratings = count_ratings(date, set(notes)) if args.ratings else {}

    for note_id, note in sorted(notes.items(), key=lambda kv: kv[0]):
        row = status.get(note_id)
        line = f"{note_id}  written {note_time(note_id):%m-%d %H:%MZ}  X API: {note.get('status')}"
        if row:
            line += f"  | public data: {row['currentStatus']}"
        else:
            line += "  | not in the public data yet"
        if args.ratings and row:
            c = ratings.get(note_id, Counter())
            line += f"  ratings: {c['HELPFUL']} helpful, {c['SOMEWHAT_HELPFUL']} somewhat, {c['NOT_HELPFUL']} not helpful"
        print(line)
        print(f"    {note['info']['text'][:110]}")

    missing = [i for i in notes if i not in status]
    if missing:
        print(f"\n{len(missing)} notes are newer than the data: it only includes notes up to {newest:%Y-%m-%d %H:%MZ}.")
    print(json.dumps(Counter(r["currentStatus"] for r in status.values())))


if __name__ == "__main__":
    main()

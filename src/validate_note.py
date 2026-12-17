"""
Check notes against the platform limits and the starter prompt's rules, offline, before submitting.

  uv run src/validate_note.py --file notes.jsonl          # lines written by main.py --out
  uv run src/validate_note.py --text "..." --tags factual_error
  add --check-urls to GET each link and require HTTP 200 (what the UrlValidity evaluator checks)

Exits 1 if any note fails. This does not reproduce X's ClaimOpinion or HarassmentAbuse scores.
"""
import argparse
import json
import re
from urllib.parse import urlparse
import sys
import unicodedata

import requests

from data_models import MisleadingTag

URL_RE = re.compile(r"https?://\S+")
MAX_CHARS = 280
BANNED_PREFIXES = ("community note:", "note:")
HEDGE_RE = re.compile(r"\b(appears?|seems?|likely|possibly|reportedly|unverified|may be)\b", re.IGNORECASE)


def _has_emoji(text: str) -> bool:
    return any(unicodedata.category(ch) == "So" for ch in text)


BROWSER_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
DEAD_STATUSES = {404, 410}


def dead_link_problems(note_text: str) -> list[str]:
    """
    Narrow link check: flag only links that are clearly dead (HTTP 404 or 410), which usually
    means Grok invented or mistyped the URL. Deliberately ignores 401, 403, 5xx, timeouts and
    connection errors: on 2026-11-24 about 20 links that returned 401/403 to us were still scored
    High by X's UrlValidity, so a strict "must return 200" check would block good links.
    A 404 is confirmed with a second request before it counts.
    """
    problems: list[str] = []
    for url in URL_RE.findall(note_text):
        url = url.rstrip(").,;")
        codes = []
        for headers in ({}, {"User-Agent": BROWSER_UA}):
            try:
                codes.append(requests.get(url, timeout=10, allow_redirects=True, headers=headers).status_code)
            except requests.RequestException:
                break
        if len(codes) == 2 and all(c in DEAD_STATUSES for c in codes):
            problems.append(f"link looks dead (HTTP {codes[1]}): {url}")
    return problems


def validate(note_text: str, tags: list[str], check_urls: bool = False) -> list[str]:
    """Return a list of problems; empty means the note passed."""
    problems: list[str] = []
    text = note_text.strip()
    urls = URL_RE.findall(text)
    if not text:
        problems.append("note is empty")
    if len(text) > MAX_CHARS:
        problems.append(f"{len(text)} chars, platform max is {MAX_CHARS}")
    without_urls = len(URL_RE.sub("", text).strip())
    if without_urls > MAX_CHARS:
        problems.append(f"{without_urls} chars without URLs, prompt max is {MAX_CHARS}")
    if not urls:
        problems.append("no source URL")
    if "#" in URL_RE.sub("", text):
        problems.append("contains a hashtag")
    if _has_emoji(text):
        problems.append("contains an emoji")
    if text.lower().startswith(BANNED_PREFIXES):
        problems.append("starts with a 'Community Note:'-style prefix")
    if "[source]" in text.lower():
        problems.append("contains '[Source]' filler")
    low = URL_RE.sub("", text).lower()
    hedge = HEDGE_RE.search(low)
    if hedge:
        problems.append(f"hedging word '{hedge.group(0)}'")
    if not tags:
        problems.append("no misleading tags")
    valid = {t.value for t in MisleadingTag}
    bad = [t for t in tags if t not in valid]
    if bad:
        problems.append(f"unknown tags: {bad}")
    if check_urls:
        for url in urls:
            url = url.rstrip(").,;")
            try:
                code = requests.get(url, timeout=15, allow_redirects=True).status_code
            except requests.RequestException as e:
                code = type(e).__name__
            if code != 200:
                problems.append(f"URL not HTTP 200 ({code}): {url}")
    return problems


SOCIAL_DOMAINS = ("x.com", "twitter.com", "facebook.com", "instagram.com", "tiktok.com", "reddit.com", "youtube.com", "youtu.be", "t.me")


def weak_source_problem(note_text: str, source_trust: int | None) -> str | None:
    """Block sources raters are unlikely to accept: anything trusted 1, and social media posts trusted below 3."""
    if source_trust is None:
        return None
    if source_trust <= 1:
        return "source trust is 1"
    if source_trust < 3:
        for url in URL_RE.findall(note_text):
            host = (urlparse(url).hostname or "").lower()
            if any(host == d or host.endswith("." + d) for d in SOCIAL_DOMAINS):
                return f"social media source ({host}) with source trust {source_trust}"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--file", help="JSON lines file of notes (post_id, note_text, misleading_tags)")
    parser.add_argument("--text", help="A single note's text")
    parser.add_argument("--tags", nargs="*", default=[], help="Misleading tags for --text")
    parser.add_argument("--check-urls", action="store_true", help="GET each URL and require HTTP 200 (strict: many good links return 403 to scripts)")
    parser.add_argument("--check-dead-links", action="store_true", help="Only flag links that return 404/410 (what the writer uses)")
    args = parser.parse_args()

    notes = []
    if args.file:
        with open(args.file) as f:
            notes = [json.loads(line) for line in f if line.strip()]
    elif args.text:
        notes = [{"post_id": "-", "note_text": args.text, "misleading_tags": args.tags}]
    else:
        parser.error("pass --file or --text")

    failed = 0
    for n in notes:
        problems = validate(n["note_text"], n.get("misleading_tags", []), args.check_urls)
        if args.check_dead_links:
            problems += dead_link_problems(n["note_text"])
        status = "FAIL" if problems else "PASS"
        print(f"[{status}] post {n['post_id']}: {n['note_text'][:80]}...")
        for p in problems:
            print(f"    - {p}")
        failed += bool(problems)
    print(f"\n{len(notes) - failed}/{len(notes)} notes passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import List

import dotenv

import draft_cache
import refusal_cache
from check_scores import get_all_test_notes_written
from cnapi.get_api_eligible_posts import get_posts_eligible_for_notes
from cnapi.submit_note import submit_note
from data_models import NoteResult, PostWithContext
from note_writer.llm_util import USAGE
from note_writer.triage import prioritize
from note_writer.write_note import research_post_and_write_note
from ranking import rank_score


def _xurl_error_details(exc: Exception) -> str:
    """xurl prints the X API's error response to stdout; surface it instead of a bare exit code."""
    if isinstance(exc, subprocess.CalledProcessError):
        return ((exc.stdout or "") + (exc.stderr or "")).strip() or str(exc)
    return str(exc)


def _env_true(name: str) -> bool:
    return os.getenv(name, "").strip().lower() == "true"


def _check_setup() -> None:
    """Fail early, with a clear message, on the most common setup problems."""
    if not _env_true("MOCK_GROK") and not os.getenv("XAI_API_KEY"):
        sys.exit("XAI_API_KEY is not set. Copy .env.example to .env and fill in your xAI API key.")
    if not _env_true("MOCK_X_API") and shutil.which("xurl") is None:
        sys.exit("xurl is not installed, or its folder is not on your PATH. See step A.1 of the README.")
    if not _env_true("MOCK_X_API"):
        from cnapi.xurl_util import ensure_token

        try:
            ensure_token()
        except RuntimeError as e:
            sys.exit(str(e))


class NoteLimit:
    """
    Stop submitting after `max_notes` notes (None = no limit) and stop researching once this run has spent
    `budget_usd` on Grok (None = no limit). Submissions are serialized under the lock.
    """

    def __init__(self, max_notes: int | None, budget_usd: float | None = None):
        self.max_notes = max_notes
        self.budget_usd = budget_usd
        self.submitted = 0
        self.daily_limit_hit = False  # set when X rejects a note for the writer's daily limit
        self.lock = threading.Lock()

    def reached(self) -> bool:
        return self.daily_limit_hit or (self.max_notes is not None and self.submitted >= self.max_notes)

    def over_budget(self) -> bool:
        return self.budget_usd is not None and USAGE["cost_usd"] >= self.budget_usd


def _worker(
    post_with_context: PostWithContext,
    dry_run: bool = False,
    test_mode: bool = True,
    out_path: str | None = None,
    refusals: dict | None = None,
    limit: NoteLimit | None = None,
    defer_submit: bool = False,
    drafts: dict | None = None,
) -> NoteResult | None:
    """
    Fetch and try to write and submit a note for one post.
    If `dry_run` is True, do not submit notes to the API, just print them to the console.
    If `defer_submit` is True, do not submit: return the result so the caller can rank the drafts first.
    `drafts` holds saved drafts from earlier runs; a post with one is not researched again.
    """
    limit = limit or NoteLimit(None)
    if drafts and str(post_with_context.post.post_id) in drafts:
        print(f"Using the saved draft for post {post_with_context.post.post_id}")
        return draft_cache.to_result(post_with_context, drafts[str(post_with_context.post.post_id)])
    if limit.reached():  # before any Grok call
        print(f"Note limit reached, not researching post {post_with_context.post.post_id}")
        return
    if limit.over_budget():
        print(f"Grok budget of ${limit.budget_usd:.2f} reached, not researching post {post_with_context.post.post_id}")
        return
    note_result: NoteResult = research_post_and_write_note(post_with_context)

    log_strings: List[str] = ["-" * 20, f"Post: {post_with_context.post.post_id}", "-" * 20]
    if note_result.context_description is not None:
        log_strings.append(
            f"\n*POST TEXT AND ANY QUOTED OR REPLIED-TO POST:*\n{note_result.context_description}\n"
        )
    if note_result.error is not None:
        log_strings.append(f"\n*{'BLOCKED' if note_result.blocked else 'ERROR'}:* {note_result.error}")
        if note_result.blocked and refusals is not None:
            refusal_cache.record(refusals, post_with_context.post.post_id, refusal_cache.BLOCKED)
            refusal_cache.save(refusals)  # now, not at the end: a killed run must not pay for this post again
    if note_result.refusal:
        log_strings.append(f"\n*REFUSAL:* {note_result.refusal}")
        if refusals is not None:
            refusal_cache.record(refusals, post_with_context.post.post_id, note_result.refusal)
            refusal_cache.save(refusals)
    if note_result.note:
        log_strings.append(f"\n*NOTE:*\n  {note_result.note.note_text}\n")
        log_strings.append(
            f"\n*MISLEADING TAGS:*\n  {[tag.value for tag in note_result.note.misleading_tags]}\n"
        )
        if note_result.claim_opinion_score is not None:
            log_strings.append(f"\n*CLAIMOPINION SCORE:* {note_result.claim_opinion_score:.2f}\n")

    if note_result.note is not None and out_path:
        with open(out_path, "a") as f:
            row = note_result.note.model_dump(mode="json")
            row["claim_opinion_score"] = note_result.claim_opinion_score
            f.write(json.dumps(row) + "\n")

    if note_result.note is not None and defer_submit and drafts is not None:
        draft_cache.record(drafts, note_result)
        draft_cache.save(drafts)
    if note_result.note is not None and not dry_run and not defer_submit:
        log_strings.append(_submit(note_result, test_mode, limit)[0])
    print("".join(log_strings) + "\n")
    return note_result


def _post_is_full(message: str) -> bool:
    """X caps the number of AI notes per post; no retry can succeed."""
    return "ai api notes on this post has reached limit" in message.lower()


def _submit(note_result: NoteResult, test_mode: bool, limit: NoteLimit) -> tuple[str, bool]:
    """Submit one note unless the limit is reached. Returns the text to log and whether the note was submitted."""
    try:
        with limit.lock:
            if limit.reached():
                return "\n*NOT SUBMITTED:* note limit reached\n", False
            # Count the attempt first: a failed call may still have created the note.
            limit.submitted += 1
            try:
                response = submit_note(note=note_result.note, test_mode=test_mode, verbose_if_failed=False)
            except Exception as e:
                # No further note will be accepted today, so stop the whole run.
                if "daily limit" in _xurl_error_details(e).lower():
                    limit.daily_limit_hit = True
                if _post_is_full(_xurl_error_details(e)):
                    limit.submitted -= 1  # certainly not created, so it used no slot
                raise
        return f"\n*SUCCESSFULLY SUBMITTED NOTE*\nNote ID: {response['data']['id']}\n", True
    except Exception as e:
        return (
            "\n*ERROR SUBMITTING NOTE* (if it says a note already exists, we already wrote a note "
            f"on this post; moving on):\n{_xurl_error_details(e)}\n"
        ), False


def _submit_best(
    results: List[NoteResult], dry_run: bool, test_mode: bool, limit: NoteLimit, drafts: dict | None = None,
    refusals: dict | None = None,
) -> None:
    """
    Submit the highest-ranked drafts until the limit is reached. Drafts that were not submitted are saved in
    `drafts` for the next run; submitted ones are removed from it.
    """
    ranked = sorted((r for r in results if r and r.note), key=rank_score, reverse=True)
    print(f"{'=' * 20}\nRanking {len(ranked)} drafts for at most {limit.max_notes} notes\n")
    for position, result in enumerate(ranked, 1):
        line = (
            f"#{position} rank {rank_score(result):.2f} (ClaimOpinion {result.claim_opinion_score}, "
            f"source trust {result.source_trust}) post {result.note.post_id}\n  {result.note.note_text}"
        )
        submitted = full = False
        if dry_run:
            submitted = position <= limit.max_notes
            line += "\n  would submit" if submitted else "\n  below the cut"
        elif limit.reached():
            line += "\n  not submitted: limit reached, saved for the next run"
        else:
            text, submitted = _submit(result, test_mode, limit)
            full = _post_is_full(text)
            line += text
        print(line)
        if full and refusals is not None:
            refusal_cache.record(refusals, result.note.post_id, refusal_cache.POST_FULL)
        if drafts is not None and not full and not (submitted and not dry_run):
            draft_cache.record(drafts, result)
        elif drafts is not None:
            draft_cache.forget(drafts, result.note.post_id)


def _skip_already_noted(posts: List[PostWithContext], test_mode: bool) -> List[PostWithContext]:
    """
    Drop posts this writer already has a note on, before spending a Grok call on them.
    A writer can submit only one note per post, so a second draft would be rejected anyway.
    """
    if _env_true("MOCK_X_API"):
        return posts
    try:
        written = get_all_test_notes_written(test_mode=test_mode)
    except Exception as e:
        print(f"Could not list notes already written, processing all posts anyway:\n{_xurl_error_details(e)}\n")
        return posts
    noted = {str((n.get("info") or {}).get("post_id")) for n in written}
    kept = [p for p in posts if str(p.post.post_id) not in noted]
    skipped = len(posts) - len(kept)
    if skipped:
        print(f"Skipping {skipped} posts that already have a note from this writer")
    return kept


def main(
    num_posts: int = 10,
    dry_run: bool = False,
    concurrency: int = 1,
    test_mode: bool = True,
    out_path: str | None = None,
    recheck_refusals: bool = False,
    max_notes: int | None = None,
    budget_usd: float | None = None,
    triage: bool = False,
):
    """
    Get up to `num_posts` recent posts eligible for notes and write notes for them.
    If `dry_run` is True, do not submit notes to the API, just print them to the console.
    """

    print(f"Getting up to {num_posts} recent posts eligible for notes (test_mode={test_mode})")
    try:
        eligible_posts: List[PostWithContext] = get_posts_eligible_for_notes(
            max_results=num_posts, test_mode=test_mode
        )
    except subprocess.CalledProcessError as e:
        sys.exit(
            "Could not fetch posts eligible for notes. The X API said:\n"
            f"{_xurl_error_details(e)}\n\n"
            "Check that xurl is logged in (`xurl auth status`, README step A.1), that your account is "
            "enrolled as an AI Note Writer (README step 2.2), and that your app has Read and write "
            "permissions (README step 2.1)."
        )
    print(f"Found {len(eligible_posts)} recent posts eligible for notes")
    print(
        f"  Eligible Post IDs: {', '.join([str(post_with_context.post.post_id) for post_with_context in eligible_posts])}\n"
    )
    eligible_posts = _skip_already_noted(eligible_posts, test_mode)
    # Mock runs never touch the real refusal file
    refusals = None if _env_true("MOCK_GROK") else refusal_cache.load()
    if refusals and not recheck_refusals:
        before = len(eligible_posts)
        eligible_posts = [p for p in eligible_posts if str(p.post.post_id) not in refusals]
        if before - len(eligible_posts):
            print(
                f"Skipping {before - len(eligible_posts)} posts recently declined or blocked "
                "(see refusals.json; --recheck-refusals to override)"
            )
    if len(eligible_posts) == 0:
        print("No posts to process.")
        return

    limit = NoteLimit(max_notes, budget_usd)
    # With a note limit, draft every post first and spend the limit on the best drafts.
    ranked = max_notes is not None
    drafts = None if (_env_true("MOCK_GROK") or not ranked) else draft_cache.load()
    results: List[NoteResult] = []
    if triage and not _env_true("MOCK_GROK"):
        eligible_posts = prioritize(eligible_posts, drafts, limit.over_budget)
    try:
        if concurrency > 1:
            with ThreadPoolExecutor(max_workers=concurrency) as executor:
                futures = [
                    executor.submit(_worker, post, dry_run, test_mode, out_path, refusals, limit, ranked, drafts)
                    for post in eligible_posts
                ]
                for future in futures:
                    results.append(future.result())
        else:
            for post in eligible_posts:
                results.append(_worker(post, dry_run, test_mode, out_path, refusals, limit, ranked, drafts))
        if ranked:
            _submit_best(results, dry_run, test_mode, limit, drafts, refusals)
    finally:
        if refusals is not None:
            refusal_cache.save(refusals)
        if drafts is not None:
            draft_cache.save(drafts)
        _print_usage(len(eligible_posts))
    errors = [r.error for r in results if r and r.error and not r.blocked]
    if errors and not USAGE["calls"]:
        # Every Grok call failed (no credits, bad key, outage): fail, so an unattended run sends an alert
        sys.exit(f"No Grok call succeeded, {len(errors)} posts failed. First error: {errors[0][:300]}")
    print("Done.")


def _print_usage(num_posts: int) -> None:
    if not USAGE["calls"]:
        return
    line = (
        f"Grok usage: {USAGE['calls']} calls for {num_posts} posts, "
        f"{USAGE['input_tokens']:,} input / {USAGE['output_tokens']:,} output tokens"
    )
    if USAGE["cost_known"]:
        line += f", cost ${USAGE['cost_usd']:.4f} (${USAGE['cost_usd'] / max(num_posts, 1):.4f} per post)"
    else:
        line += ", cost not reported by the API (check console.x.ai)"
    print(line)


if __name__ == "__main__":
    dotenv.load_dotenv()
    parser = argparse.ArgumentParser(description="Run note‑writing bot once.")
    parser.add_argument(
        "--num-posts", type=int, default=10, help="Number of posts to process"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not submit notes to the API, just print them to the console",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=1,
        help="Number of concurrent tasks to run",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use canned Grok answers and canned posts (same as MOCK_GROK=true MOCK_X_API=true). Forces --dry-run.",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Append each written note as a JSON line to this file (check it with src/validate_note.py)",
    )
    parser.add_argument(
        "--recheck-refusals",
        action="store_true",
        help="Research posts again even if Grok declined them recently (ignores refusals.json)",
    )
    parser.add_argument(
        "--max-notes",
        type=int,
        default=None,
        help="Draft every post, rank the drafts, and make at most this many submission attempts (daily caps)",
    )
    parser.add_argument(
        "--budget-usd",
        type=float,
        default=None,
        help="Stop researching new posts once this run has spent this much on Grok",
    )
    parser.add_argument(
        "--triage",
        action="store_true",
        help="Score posts with one cheap call per 20 posts and research the most promising first",
    )
    args = parser.parse_args()
    if args.mock:
        os.environ["MOCK_GROK"] = "true"
        os.environ["MOCK_X_API"] = "true"
    if _env_true("MOCK_GROK") or _env_true("MOCK_X_API"):
        if not args.dry_run:
            print("Mock mode is on: forcing --dry-run, nothing will be submitted.")
        args.dry_run = True
    _check_setup()
    main(
        num_posts=args.num_posts,
        dry_run=args.dry_run,
        concurrency=args.concurrency,
        test_mode=os.getenv("TEST_MODE", "true").strip().lower() != "false",
        out_path=args.out,
        recheck_refusals=args.recheck_refusals,
        max_notes=args.max_notes,
        budget_usd=args.budget_usd,
        triage=args.triage,
    )

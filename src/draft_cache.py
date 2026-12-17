"""
Keep drafts that passed every check but were not submitted (they ranked below the daily limit), so the next
run can rank them again without paying to research the post a second time.

Stored in drafts.json at the repo root (gitignored). A draft is dropped after DRAFT_TTL_HOURS (default 36):
the post gets older, the sources may change, and other writers may have noted it by then.
"""
import json
import os
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

from data_models import (
    MisleadingTag,
    NoteResult,
    PostWithContext,
    ProposedMisleadingNote,
)
from validate_note import weak_source_problem

CACHE_PATH = Path(__file__).resolve().parent.parent / "drafts.json"
_lock = threading.Lock()


def _ttl() -> timedelta:
    return timedelta(hours=float(os.getenv("DRAFT_TTL_HOURS", "36")))


def load() -> dict:
    """Return {post_id: draft} with expired drafts dropped."""
    try:
        data = json.loads(CACHE_PATH.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    now = datetime.now(UTC)
    return {
        pid: d
        for pid, d in data.items()
        if now - datetime.fromisoformat(d["at"]) < _ttl()
        # Rules added after a draft was saved apply to it too.
        and not weak_source_problem(d["note_text"], d.get("source_trust"))
    }


def record(cache: dict, result: NoteResult) -> None:
    note = result.note
    with _lock:
        cache[str(note.post_id)] = {
            "note_text": note.note_text,
            "misleading_tags": [t.value for t in note.misleading_tags],
            "claim_opinion_score": result.claim_opinion_score,
            "source_trust": result.source_trust,
            "at": datetime.now(UTC).isoformat(),
        }


def forget(cache: dict, post_id: str) -> None:
    with _lock:
        cache.pop(str(post_id), None)


def to_result(post: PostWithContext, draft: dict) -> NoteResult:
    """Rebuild a NoteResult from a saved draft for a post that is still eligible."""
    return NoteResult(
        post=post,
        note=ProposedMisleadingNote(
            post_id=post.post.post_id,
            note_text=draft["note_text"],
            misleading_tags=[MisleadingTag(t) for t in draft["misleading_tags"]],
        ),
        claim_opinion_score=draft.get("claim_opinion_score"),
        source_trust=draft.get("source_trust"),
    )


def save(cache: dict) -> None:
    """Write through a temporary file, so a run killed halfway cannot leave a broken cache."""
    with _lock:
        tmp = CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache, indent=1, sort_keys=True))
        os.replace(tmp, CACHE_PATH)

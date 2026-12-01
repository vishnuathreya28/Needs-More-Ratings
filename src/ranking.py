"""
Order drafts that passed every check, so a limited number of daily notes goes to the strongest ones.

The weights are judgement calls made on 2026-12-01 and are NOT fitted to rating data: none of our notes had
been rated yet. Revisit them once notes have Helpful / Not Helpful statuses.

  ClaimOpinion score      as returned by X (submittable drafts run from -1.0 to about +2)
  source trust (1 to 5)   +0.5 per step above or below 3, as judged by the link-support check
  media on the post       +0.3
  freshness               up to +0.5 for a new post, falling to 0 at 48 hours
"""
from datetime import datetime, timezone

from data_models import NoteResult

TRUST_WEIGHT = 0.5
MEDIA_BONUS = 0.3
FRESH_BONUS = 0.5
FRESH_HOURS = 48


def rank_score(result: NoteResult, now: datetime | None = None) -> float:
    now = now or datetime.now(timezone.utc)
    score = result.claim_opinion_score or 0.0
    if result.source_trust is not None:
        score += TRUST_WEIGHT * (min(max(result.source_trust, 1), 5) - 3)
    ctx = result.post
    if any(p and p.media for p in (ctx.post, ctx.quoted_post, ctx.in_reply_to_post)):
        score += MEDIA_BONUS
    age_hours = max((now - ctx.post.created_at).total_seconds() / 3600, 0)
    return score + FRESH_BONUS * max(1 - age_hours / FRESH_HOURS, 0)

# Roadmap: Needs-More-Ratings

AI Note Writer for the WSDM Cup 2027 contest "Writing Agents for Community Notes".
Status as of 1 December 2026. Contest dates and rules: https://wsdmcup2027.github.io/
Day-by-day detail is in [LOG.md](LOG.md).

## Where things stand

| Piece | Status |
| --- | --- |
| Repo, dependencies, `xurl` login, writer enrollment | Done |
| Admission | Done. X's admission email arrived 24 Nov |
| Team | Two people. Prithvi works on a pre-Grok filter; Vishnu runs the writer. Credits are issued per team |
| Daily scheduled run | Paused 1 Dec, to save credits until ratings show up |
| Live mode (`TEST_MODE=false`) | On since 30 Nov. Posts fetched with no `post_selection` come from the contest feed (X refuses `post_selection` for contest accounts in live mode) |
| Live notes | 10 (8 on 30 Nov, 2 on 1 Dec), all `needs_more_ratings`. No rating data yet |
| Test notes | 60, kept as they are. They never reach raters |
| Link-support check | Done 30 Nov: a note is blocked unless its linked page is about the claim, states it and contradicts the post |
| Draft ranking, `--max-notes`, stop on daily limit | Built 1 Dec |
| Public rating checker | `src/check_public_ratings.py`. X's public data lags about 2 days, so first results are expected about 3 Dec |
| `wsdmcup2027` as repo collaborator | Added by you, not verified by me |
| xAI key (`grok-4.3`) in `.env` | Rotate it before 12 Dec: it was pasted in chat once |

Spend so far: about $42 of Grok in logged runs (live runs: $14.70 for 10 notes). The first Grok credit was $67, so about $25 should remain (check console.x.ai); another $133 is due for teams that reach official scoring. X API costs are not tracked here; see console.x.com.

Prize eligibility (100 notes a week) is out of reach at the current limit of 10 notes a day.

## Key dates (tentative, from the contest site)

| Date | What |
| --- | --- |
| 8 Dec 2026 | Qualifying round ends |
| 12 Dec 2026 | Official scoring begins (8 weeks). Only notes submitted from here count |
| 18 Dec 2026 | Redeem the $500 X API voucher by about this date |
| 5 Feb 2027 | Official scoring ends, system description due |
| 12 Feb 2027 | Code audit, results finalized |
| 15 to 19 Feb 2027 | WSDM 2027 conference, Hong Kong |

Ranking is the number of notes rated "Currently Rated Helpful" during official scoring. Ties go to the team with fewer notes. Prize eligibility: at least 100 notes a week in at least 6 of the 8 scoring weeks. Rules: fully automated (no per-note human choosing or editing), contest feed only, teams with no submissions for 14 days can be deactivated.

## Writing limits (from X's guide)

- New writers: 10 notes a day. In practice X refused the 11th note within 24 hours, so treat it as 10 per rolling 24 hours.
- At 20 notes in total the limit follows the hit rate. With no Helpful notes it falls to 5 a day. It also falls to 5 if 3 of the last 5 rated notes are Not Helpful, and to 2 if 8 of the last 10 are.
- The contest adds a hard cap of 65 a day.
- `scoring_status` (rating counts) is shown only to writers with writing impact of at least 100 in 90 days, so `has_access: false` is expected.

## How the writer works now

1. Fetch up to 300 eligible posts, following `next_token` (100 per page). Skip posts already noted and posts remembered as declined or blocked (`refusals.json`, expiring after 2 to 7 days).
2. Grok (`grok-4.3`, web and X search) decides: write a note, no note needed, or not enough evidence.
3. Rule checks (`src/validate_note.py`): 280 characters, a URL, no hashtags or emoji, no hedging words, valid tags, no 404/410 link. One retry if a rule fails.
4. ClaimOpinion gate (`POST /2/evaluate_note`): below 0 gets one rewrite, below -1.0 is blocked.
5. Link-support check (`src/note_writer/support_check.py`): blocks unreadable, off-topic or non-contradicting sources.
6. With `--max-notes N`, every post is drafted first and the best N drafts are submitted (`src/ranking.py`). The weights are guesses, not fitted to ratings.
7. Submission stops when X reports the daily limit. Drafts that did not make the cut are kept for 36 hours and ranked again on the next run without being researched again.

## Next steps

### Now
- [ ] About 3 Dec: `uv run src/check_public_ratings.py`. If notes have a status, read why Not Helpful ones failed. `--ratings` counts ratings (slow, large).
- [x] Unattended daily run (`uv run src/daily_run.py`, built 1 Dec): works out its own free slots, keeps unused drafts for the next run (`drafts.json`), stops at a Grok budget ($12 by default), runs one copy at a time. The scheduler (`deploy/com.needsmoreratings.daily.plist`, 09:00 daily) was installed and then paused on 1 Dec. It has not run on schedule yet.

### Before 12 Dec
- [ ] Log in to xurl with OAuth 2.0 (README step A.1). The code switched on 4 Dec; X drops OAuth 1.0a on 31 Jan 2027.
- [ ] Confirm `wsdmcup2027` has access to the repo.
- [ ] Rotate the xAI key and update `.env`.
- [ ] Redeem the X API voucher.
- [ ] Turn the daily schedule back on: `launchctl enable gui/$(id -u)/com.needsmoreratings.daily`, then `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.needsmoreratings.daily.plist`. It lives on one Mac and only runs while it is on; GitHub Actions would need five secrets and has no saved state, so every run would research the same posts again.
- [ ] Set a Grok budget for the whole scoring period.

### Quality work
- [ ] Pass `note_request_suggestions` and `suggested_source_links_with_counts` to Grok as untrusted hints. Both are parsed but unused.
- [ ] When a draft is over 280 characters, allow a second shortening retry before dropping it.
- [ ] A cheap filter before Grok (4 to 7 Dec): about 63% of researched posts end in "no note needed". Try a small classifier and a no-search LLM triage; adopt one only if it skips at least 30% of posts and keeps at least 90% of drafts. No fine-tuning of LLMs on X data.
- [ ] Block sources that the note itself calls fabricated (one saved draft cites such an account).
- [ ] Once ratings exist, fit or replace the ranking weights.
- [ ] Rule out links that cannot be read (Reuters, NYT): the support check blocks them.

## Things to verify

- **Daily limit reset.** Is it a rolling 24 hours or a fixed time? Only one rejection so far.
- **Withdrawing notes.** `DELETE /2/notes/{id}` exists, but the contest rules bar per-note intervention.
- **Technical writeup and interview version.** Deferred to the very end. The repo must be public and a system description is due 5 Feb 2027.

# Daily log

One entry per day, newest first. Record only what was actually done, with links to commits, PRs, or results.

Template:

```
## YYYY-MM-DD
- Done:
- Results / numbers:
- Blockers:
- Next:
```

## 2026-12-24
- Results / numbers: Leaderboard: #43 of 66, 1 CRH, 0 CRNH, 26 notes. 14 notes since 17 Dec; 13 of 27 submission attempts hit a post that was already full.
- Issue: The laptop schedule had three gaps of 20 to 28 hours (20 to 24 Dec) and runs cut off midway. Most posts were left unresearched at $0.50 per run.
- Done: Scheduled the writer on GitHub Actions, every 2 hours, $0.75 per run and $7 per rolling 24 hours. It logs in with OAuth 1.0a (`X_AUTH=oauth1`), which X now retires on 2027-03-31, not 2027-01-31. State carries over in the Actions cache.
- Done: A run fails visibly if no Grok call succeeds. Each run prints the note count for the scoring week (35 needed).
- Next: Add the five repository secrets, do one dry run, then disable the Windows task.

## 2026-12-17
- Results / numbers: Official scoring so far: 12 notes (9 on 12 Dec, 1 each on 13, 14, 16 Dec), 0 CRH, 0 CRNH. 7 of 19 submission attempts were refused because the post already had the maximum number of AI notes, some on posts under 4 hours old. The 17 Dec run was cut off before submitting; 15 Dec has no logged run.
- Done: Triage before research (`src/note_writer/triage.py`): one no-search Grok call per 20 posts scores them, the best are researched first. It drops posts only if `src/triage_backtest.py` meets the roadmap bar (keeps 90% of drafts, skips 30% of posts). Tested with stubs only; the real backtest has not run yet.
- Done: Daily run can run several times a day: $0.50 per run and $2.75 per rolling 24 hours over all runs (`spend.jsonl`). Declined posts and drafts are saved at once, so a killed run loses nothing. Posts that are full are dropped and do not use a note slot.
- Done: Windows schedule every 4 hours until 5 Feb (`deploy/install_windows_schedule.ps1`), written, not installed yet.
- Next: Run the installer; read the backtest result; compare notes per dollar after 3 days.

## 2026-12-04
- Found (organizers, 4 Dec): X stops accepting OAuth 1.0a on 2027-01-31, before scoring ends (2027-02-05). Our xurl login was OAuth 1.0a only (`xurl auth status`: oauth1 set, oauth2 none).
- Done: All X calls now use OAuth 2.0: `run_xurl` in `src/cnapi/xurl_util.py` adds `--auth oauth2` and runs `xurl token` under a lock before each call, so parallel workers never refresh the single-use refresh token at once. `main.py` stops at startup with a clear message if there is no OAuth 2.0 login. README step A.1 updated. Tested with a fake xurl (flags, lock, not-logged-in message) and a mock run; not yet run against X.
- Next: Vishnu: set the app's callback URL and type in the developer portal, then `xurl auth apps add` / `xurl auth default` / `xurl auth oauth2`, and check with a read-only request. Until then the writer will not run.

## 2026-12-03
- Done: Checked all live notes (X API and public data of 2026/12/03, `check_public_ratings.py --ratings`; the first try timed out at ratings part 4, the retry finished). 10 live notes, all needs_more_ratings; no CRH, no CRNH. Data covers notes up to 2026-12-01 04:35Z, so 4 notes (C-17, GTA 6 PC, Kyiv bridges, Grok caller ID) are not in it yet.
- Results / numbers: Ratings on the 6 notes in the data: 39 in total, 20 helpful, 0 somewhat, 19 not helpful. Tyson pork boxes 4/0, Beşiktaş 3/1, Peter Obi 1/0, Brazil light streak 7/5, Feijóo video 5/11, Misiones butcher 0/2 (helpful/not helpful). Feijóo and butcher are at risk of CRNH; both were submitted before the link-support check ran live, and the replay of that check would have blocked the butcher note.
- Found (organizers, 3 Dec): 61% of teams with 10+ notes have at least 1 CRH; below 10% of all notes reach CRH; no team has more than 6 CRH (bonus teams at most 3); CRH counts start fresh in the official scoring round. FAQ: CRNH lowers the writing quota; cap is 65 notes per 24 hours; per-note human intervention is barred, pipeline changes (prompts, filters, thresholds) are allowed and should be pushed to GitHub; transient embeddings and source-reputation models are allowed, but not fine-tuned on X data; bonus prizes exclude closed QA or agent APIs (our writer uses Grok, so it is not bonus-eligible).
- Next: check the 4 or 5 Dec public data for the 4 newer notes and any CRH or CRNH; resume the daily run around 7 Dec if nothing has moved.

## 2026-12-01
- Done: Checked the 8 live notes before running: all needs_more_ratings. Public data dated 12/01 ends 2026-11-29, before our notes.
- Done: `get_api_eligible_posts.py` now follows `next_token` (full pages of 100); a read-only request for 200 returned 200.
- Done: Run 12, live: `main.py --num-posts 200 --concurrency 4 --max-notes 10`. 200 fetched, 50 skipped, 133 researched (17 more not researched after the 10th submission attempt) -> 2 notes submitted, 8 rejected by X (403, daily limit), 94 NO NOTE NEEDED, 8 NOT ENOUGH EVIDENCE, 21 blocked (10 ClaimOpinion, 9 link check, 2 length). $8.02. Log in `logs/live-2026-12-01.log`.
- Results / numbers: 10 live notes, all needs_more_ratings. X refused the 11th note inside 24 hours (8 sent 19:46-20:10Z on 11/30, 2 today by 18:46Z), so the limit looks like 10 per rolling 24 hours.
- Done: `main.py` now stops the run when X returns the daily limit error (tested with stubs).
- Done: Added `src/ranking.py` (a capped run drafts every post, then submits the best drafts), source trust (1 to 5) in the link-support check, `src/check_public_ratings.py`, and rewrote ROADMAP.md to the current state. A queued 12:15 run was cancelled before it started, to look at effectiveness first.
- Done: Unattended daily run `src/daily_run.py`: works out free slots (10 per rolling 24 hours; at most 19 notes in total before 12 Dec), drafts and ranks, submits the best, keeps the rest in `drafts.json` (36 hours), stops at a Grok budget (default $12), one copy at a time. `main.py` takes `--budget-usd`. Scheduler file `deploy/com.needsmoreratings.daily.plist` written, not installed.
- Done: Fixed a bug of mine in the new paging: asking for 40 posts made a second request that X answered with 401 (it dislikes next_token after a short page). One request is used up to 100 posts; paging only above that. `run_xurl` now retries 429 and 5xx (never the note POST).
- Results / numbers: Real dry run (40 posts, $1.50 budget, nothing submitted): 25 posts researched, 3 drafts passed all checks (rank 2.04, 1.02, 0.41), 4 blocked below the cutoff; the 3 drafts were saved for the next run. Stub tests cover the slot arithmetic, ranking, saved drafts, budget stop.
- Results / numbers: Live yield about 4% of researched posts become a note (253 posts, 10 live notes, $14.70); test runs about 23%. No ratings yet; X's 1 Dec public data ends 2026-11-29, before our notes. Brad Miller confirmed admission and acknowledged the live notes.
- Done: Installed the daily schedule early (user's call): `deploy/com.needsmoreratings.daily.plist` copied to ~/Library/LaunchAgents and loaded with launchctl. Runs `src/daily_run.py` at 09:00 Mac time, live; first run 2026-12-02. Limits: 10 notes per rolling 24 hours, 19 in total until 12 Dec, $12 Grok budget per run, one copy at a time. Logs to `logs/daily.log`. Stop: `launchctl bootout gui/$(id -u)/com.needsmoreratings.daily`.
- Done: Scheduled a one-time check of public ratings for 2026-12-03 10:07 (session-only; run `uv run src/check_public_ratings.py` by hand if the session is closed).
- Next: Look at `logs/daily.log` after the 2 Dec run; check public ratings on 3 Dec.
- Done (late evening): Checked ratings: all 10 live notes still needs_more_ratings; public data ended 2026-11-30 03:32Z, before our first live note.
- Done: Paused the daily schedule before its first run (`launchctl bootout` and `disable`), to save credits until ratings show up. This replaces the "Next" line above about the 2 Dec run.
- Done: Built a labelled set from the run logs for filter work, `logs/filter_dataset.jsonl` (gitignored): 608 unique posts; 99 drafted, 87 blocked, 377 no note needed, 45 not enough evidence. Labels are pipeline decisions, not ratings.
- Done: Teammate Prithvi joined; tasks set for a pre-Grok filter (4 to 7 Dec).
- Found: X's admission email arrived 24 Nov (ROADMAP had said it never arrived). Grok credit is $67 now and $133 for teams that reach official scoring.
- Next: check public ratings around 3 Dec; check the Grok balance.

## 2026-11-30
- Done: Run 8, first submitting run with prompt v4 (test mode): `main.py --num-posts 50 --concurrency 4`. 49 fetched, 0 skipped, 49 researched -> 5 notes submitted, 34 NO NOTE NEEDED, 2 NOT ENOUGH EVIDENCE, 8 drafts blocked (6 below the -1.0 cutoff, 2 over 280 chars). Log in `logs/submit-2026-11-30.log`.
- Results / numbers: $2.90 for 49 posts (60 calls, $0.059 per post). Pre-scores 0.91, 0.91, 0.39 came back High; -0.40 and -0.52 came back Medium. Totals over 60 notes; latest-50 window: ClaimOpinion High 24 / Medium 26 / Low 0 (48% High), UrlValidity High 49/50, HarassmentAbuse High 50/50. All bars met.
- Done: Went live (`TEST_MODE=false` in `.env`). Run 9, live: `main.py --num-posts 10 --concurrency 4`, 9 researched -> 1 live note (2127489575308390750, status needs_more_ratings), 8 NO NOTE NEEDED. $0.53. Log in `logs/live-2026-11-30.log`.
- Done: Link-support check, `src/note_writer/support_check.py`, run on drafts that pass every other check. Blocks unless the linked page is about the post's claim, states the note's claims and contradicts the post; unreadable pages are blocked; errors stop submission and are not cached. Skipped in mock mode. Not yet run inside a live run.
- Results / numbers: Replayed on 39 past notes (final version, $0.42; about $0.98 over all versions, about $0.011 per note): 14 pass, 25 blocked, including the Ortega, King Charles and butcher notes; 5 of the 25 because the page could not be read. The prompt was tuned on 18 of the 39, and the rest were viewed before the last change, so this is not a clean accuracy figure. Some verdicts changed between versions.
- Results / numbers (limits): contest site: about 200 posts a day in each agent's feed (feed size, may change); 10 notes a day for new writers, scaling with CRH rate; 65 a day hard cap. X docs: 90 requests per 15 min, 250 a day on Manage endpoints. The guide page with the exact cap rules returned 402, so the caps are unverified. Contest rule 3 bars human per-note intervention.

- Done: Run 10, live, with the link-support check: `main.py --num-posts 99 --concurrency 4 --max-notes 9`. 95 fetched, 11 skipped, 84 researched -> 7 notes submitted, 53 NO NOTE NEEDED, 11 NOT ENOUGH EVIDENCE, 13 blocked (7 link-support check, 3 ClaimOpinion, 3 over 280 chars). Log in `logs/live-2026-11-30b.log`.
- Results / numbers: $5.50 ($0.066 per post). 8 live notes in total, all needs_more_ratings. Known Grok spend to date about $32.14 (logged runs plus about $0.98 of check testing).

- Done: Run 11, live: `main.py --num-posts 99 --concurrency 2 --max-notes 2`. 95 fetched, 85 skipped (8 noted, 77 declined or blocked), 10 researched -> 0 notes, 9 NO NOTE NEEDED, 1 NOT ENOUGH EVIDENCE. $0.65. Known Grok spend to date about $32.79. Log in `logs/live-2026-11-30c.log`.
- Found (X guide source on GitHub): daily limit is 10 until 20 total notes, then set by hit rate (min 5 unless 8 of the last 10 rated notes are Not Helpful, then 2; 5 if 3 of the last 5 are). Reaching 20 with a near-zero hit rate drops the limit to 5. `scoring_status` needs writing impact >= 100 in 90 days, so `has_access: false` is expected.

## 2026-11-25
- Done: Research for a pre-Grok "note-worthy" filter (nothing built into the writer yet). Parsed all 9 run logs into 298 unique researched posts (164 NO NOTE NEEDED, 22 NOT ENOUGH EVIDENCE, 73 noted, 39 blocked). Looked at the public Community Notes snapshot in ~/code/community-notes-eval (2026-09-28: 3.12M notes, 3.33M statuses, 235M ratings): it has note text, status and ratings but only a tweetId, no post text.
- Results / numbers: Public data, 2026 posts: about 10% have a note rated Currently Rated Helpful; 1 note on the post 8%, 2 notes 15%, 3+ notes ~20%; media posts 19% vs 10%. Cross-validated logistic regression on our own 298 posts (TF-IDF and hand features) is at chance (AUC 0.42 to 0.58), so a text-only classifier trained on our own logs does not work yet. Fetched pool of 95: 75 posts have note-request suggestions (mean 2), 52 have source links; request count alone is also weak (AUC 0.54 to 0.56 on 65 labelled posts).
- Next: cheap LLM triage call (no web search) before Grok; build a bigger labelled set from the public snapshot (hydrate post text) for a supervised model.

## 2026-11-24
- Done (evening): Prompt v4 in `src/note_writer/write_note.py`: one claim per note, first sentence repeats the post's claim, every claim must be stated on the linked page, 120-200 characters, decline judgement-call claims, softer wording for "No credible reports". `src/validate_note.py` now rejects hedging words (appears, seems, likely, possibly, reportedly, unverified, may be). Rewrite prompt asks for the post's own words and no background.
- Results / numbers: Dry run (88 posts, $6.22, nothing submitted): 30 drafts, 13 scored 0 or higher (43%), 12 below -1.0, 1 `evaluate_note` error. Previous live runs 6 and 7: 30% and 38% at 0 or higher. Small sample, weak signal. A "No credible reports" phrase ban was tested against the 55 notes and dropped: 3 High, 3 Medium, no signal.
- Done: ROADMAP.md rewritten to current state; progress page now reads live data (update on request).
- Done: Submission with the evaluator gate: `main.py --num-posts 60 --concurrency 4`. 59 fetched, 13 skipped (noted), 22 skipped (declined), 24 researched -> 8 notes submitted, 12 NO NOTE NEEDED, 1 NOT ENOUGH EVIDENCE, 3 failed with xAI 429 "model at capacity" (not cached, will be retried). Log in `logs/submit-2026-11-24.log`.
- Results / numbers: $1.31 for 24 posts ($0.055 per post). Pre-submit scores 0.87, 0.59, 0.31, 0.22 (all came back High) and -0.44, -0.84, -1.45, -1.55 (all came back Medium): calibration held 8/8. Totals over 21 notes: ClaimOpinion High 8 / Medium 11 / Low 2 (38% High, 10% Low), UrlValidity and HarassmentAbuse High 21/21.
- Blockers: xAI capacity errors; `llm_util.py` has no retry.
- Done: `llm_util.py` retries xAI calls on 429, 5xx, timeouts and connection errors (5 attempts, ~10/20/40/80 s backoff with jitter, honours Retry-After); 400/401 fail at once. Tested with a fake server: 429-503-timeout-200 succeeds, 400 fails immediately, 5x429 gives up.
- Done: Run with `--num-posts 60`: only 3 new posts (56 of 59 already noted/declined), 1 note (-1.19). Found the cap was ours: `max_results=100` returns 99 posts plus a `next_token`, so the eligible pool is larger than 60.
- Done: Run with `--num-posts 100`: 99 fetched, 58 skipped, 41 researched -> 7 notes submitted (scores 0.95, 0.79, -0.10, -0.21, -0.35, -1.16, -1.86), 19 NO NOTE NEEDED, 3 NOT ENOUGH EVIDENCE, 12 drafts blocked (7 likely Low at -2.7 to -4.7; 5 failed checks: 3 too long, 1 emoji, 1 no URL). No 429s this time. $3.32 for 41 posts (62 calls, $0.081 per post).
- Results / numbers: Totals over 29 notes: ClaimOpinion High 10 / Medium 17 / Low 2 (34% High, 7% Low), UrlValidity and HarassmentAbuse High 29/29. High share is drifting toward the 30% line because most submitted drafts are Medium.
- Issue: blocked drafts are not remembered, so those 12 posts get researched (and paid for) again on every run.
- Done: Submission cutoff raised from -2.0 to -1.0 (`MIN_SCORE` in `write_note.py`). Blocked drafts (failed checks or below cutoff) are now remembered in `refusals.json` as BLOCKED for 3 days (`REFUSAL_TTL_BLOCKED_DAYS`). Seeded with the 12 posts blocked today.
- Done: Run with cutoff -1.0: `--num-posts 100 --concurrency 4`. 97 fetched, 21 skipped, 76 researched -> 14 notes submitted, 49 declined, 13 blocked (9 below cutoff, 4 too long). $5.43 ($0.071 per post). Log in `logs/submit-2026-11-24d.log`.
- Results / numbers: Totals over 43 notes: ClaimOpinion High 17 / Medium 24 / Low 2 (40% High, 5% Low), UrlValidity and HarassmentAbuse High 43/43. All 30 notes scored before submitting so far: every pre-score > 0 came back High, every one below came back Medium.
- Done: Run 7: `--num-posts 100 --concurrency 4`. 100 fetched, 52 skipped (42 declined/blocked, 10 noted), 48 researched -> 12 notes submitted, 26 declined, 10 blocked (9 below the -1.0 cutoff, 1 no URL). $3.69 ($0.077 per post). Log in `logs/submit-2026-11-24e.log`.
- Results / numbers: 55 test notes in total, past the 50 needed. Latest-50 window: ClaimOpinion High 22 / Medium 26 / Low 2 (44% High, 4% Low), UrlValidity High 49/50 (98%), HarassmentAbuse High 50/50. All four requirements met.
- Issue: first UrlValidity Low. Note 2125324899011215537 cites a usda.gov blog URL that returns HTTP 403 to automated requests, the same bot-blocking seen on politico/apnews/stackexchange earlier. X's checker also scored it Low, so a 403 seen by our own request is a real signal. Only 1 miss allowed per ~20 notes at the 95% bar.
- Done: Checked all 56 links in the 55 notes against X's UrlValidity: 21 links that returned 401/403/timeout to our requests were still scored High, so a strict "must return 200" check would block good links (corrects the note above). Added a narrow check instead: `dead_link_problems()` in `src/validate_note.py`, called from `_draft_problems` in `write_note.py`; blocks a draft only if its link returns 404/410 on two requests (plain and browser User-Agent). Tested: 0 of 55 real notes flagged; httpbin 404/410 and an example.com 404 flagged; 403/200 not. It will not catch the usda.gov-style miss (403 to us, Low at X); cause of that one is unknown.
- Next: stop bulk runs, wait for X admission.
- Next: 7 notes to go to reach 50 before ~2026-12-08.
- Next: keep daily runs; 29 notes to go to reach 50 before ~2026-12-08.

## 2026-11-23
- Done: xAI key added to `.env`. First real runs: `main.py --num-posts 2 --dry-run`, then `--num-posts 10 --dry-run --concurrency 4`. Nothing submitted.
- Results / numbers: 10 posts -> 6 notes written, 3 NO NOTE NEEDED, 1 NOT ENOUGH EVIDENCE. `validate_note.py --check-urls`: 3/6 passed. Failures: 2 notes over 280 chars (352, 392), 3 links returned 403 (politico, apnews, stackexchange; likely bot-blocking of the checker, not dead links). One note (Biden video) is speculative ("appears unverified/old or altered").
- Done: Prompt fix in `src/note_writer/write_note.py`: 280-char limit now includes URLs, no hedging words (else NOT ENOUGH EVIDENCE), no opinions/advice, address the claim not the author, real publicly loading sources only. Drafts that fail `validate()` get one retry with the problems listed, and are not submitted if they still fail.
- Done: First real submission (test mode): `main.py --num-posts 10 --concurrency 4`. 4 notes submitted, 5 NO NOTE NEEDED, 1 NOT ENOUGH EVIDENCE. Log in `logs/submit-2026-11-23.log`.
- Results / numbers (evaluator scores, arrived within minutes): UrlValidity High 4/4, HarassmentAbuse High 4/4, ClaimOpinion High 2 / Medium 2 / Low 0. Medium: car defrosting (advice-like) and PS Store refunds (cited a guide site, not Sony). Already meets the admission ratios on this tiny sample; need 50 notes.
- Done: `main.py` now skips posts this writer already has a note on (from `GET /2/notes/search/notes_written`) before calling Grok. Tested live: 10 fetched, 4 skipped.
- Done: Refusal memory (`src/refusal_cache.py`, `refusals.json`, gitignored): declined posts are skipped for 7 days (NO NOTE NEEDED) or 2 days (NOT ENOUGH EVIDENCE); `--recheck-refusals` overrides. Seeded with 6 refusals from today. Each run now prints Grok token usage and cost. Effect: of the 10 newest eligible posts, only 1 is still left to research.
- Done: Second submission: `main.py --num-posts 30 --concurrency 4`. 30 fetched, 4 skipped (already noted), 6 skipped (recent refusals), 20 researched -> 9 notes submitted, 8 NO NOTE NEEDED, 3 NOT ENOUGH EVIDENCE. Log in `logs/submit-2026-11-23b.log`.
- Results / numbers: Grok cost $1.17 for 20 posts (22 calls incl. 2 retries), $0.058 per post, ~25k input tokens per call. Totals over 13 notes: UrlValidity High 13/13, HarassmentAbuse High 13/13, ClaimOpinion High 4 / Medium 7 / Low 2 (31% High, borderline vs the 30% bar). The 2 Lows state a fact without saying what the post got wrong (GTA VI release date, DHS deportation count); Mediums lean on "no credible reports" or add loosely related context.
- Done: `POST /2/evaluate_note` works and returns a raw `claim_opinion_score`. Calibrated on our 13 scored notes: High all > 0.17, Medium -1.68 to -0.12, Low < -2.3. New `src/cnapi/evaluate_note.py`; `write_note.py` now scores every draft, asks Grok for one rewrite if the score is below 0 (keeps the better draft), and does not submit below -2.0.
- Done: Prompt rewrite: first sentence must name the post's claim and say what is wrong with it; no "No credible reports confirm..." framing; advice/jokes/predictions get NO NOTE NEEDED.
- Results / numbers: Re-drafted the 9 posts whose notes scored Medium/Low: 1 now High (0.70), 1 borderline (-0.01), 3 now NO NOTE NEEDED, 4 blocked as likely Low (would not be submitted). Fresh dry run, `--num-posts 40 --dry-run`: 30 skipped (13 noted, 17 declined), 10 researched -> 4 notes with scores 0.74, 0.70, 0.28, -0.68 (3 High-range, 1 Medium), 1 dropped for length after retry. $0.80 for 10 posts ($0.080 per post; rewrites add cost). Nothing submitted. Log in `logs/dryrun-2026-11-23c.log`.
- Next: rewrite prompt so each note names the post's specific claim and says plainly why it is wrong; keep daily runs of ~30 posts.
- Next: keep submitting batches of 10-20 per day to reach 50 notes before ~2026-12-08; push ClaimOpinion toward High (primary sources, skip advice/how-to posts).

## 2026-11-19
- Done: Added mock mode (`--mock`, `MOCK_GROK`, `MOCK_X_API`) and `src/validate_note.py` (offline checks: length, URL, hashtags, emoji, tags; optional `--check-urls`).
- Results / numbers: One end-to-end mock run: 4 posts fetched and parsed (incl. quoted, replied-to, media), 2 notes written, 1 NO NOTE NEEDED, 1 NOT ENOUGH EVIDENCE. 2/2 notes passed validation. Nothing published or submitted.
- Blockers: No real Grok call or X API fetch tested yet (no credits, no X credentials). URL checks could not run from the cloud sandbox.
- Done (local run): `main.py --mock --out notes.jsonl` on Vishnu's machine, then `validate_note.py --check-urls`. Run outputs (notes*.jsonl, logs) now gitignored.
- Results / numbers (local run): 2 notes written, 1/2 passed with URL checks. The NASA link in the Great Wall mock reply returns 404; the Scientific American link returns 200. The 404 is in the canned mock fixture, not in a real Grok output.
- Next: When credits land, run `--dry-run` with real keys, then `validate_note.py --check-urls`.

## 2026-11-18
- Done: WSDM Cup 2027 registration confirmed (email from organizers).
- Done: Received $500 X API voucher (redeem at console.x.com > Credits > Redeem Voucher by ~2026-12-18; credits expire 90 days after redeeming).
- Blockers: Grok credits delayed by an internal error on the provider side. $67 pending now, $133 due at the official scoring round.
- Next: Get the writer through the automated admission suite (qualifying closes ~2026-12-08).

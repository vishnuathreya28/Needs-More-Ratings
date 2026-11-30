# Roadmap: Needs-More-Ratings

AI Note Writer for the WSDM Cup 2027 contest "Writing Agents for Community Notes".
Status as of 24 November 2026. Contest dates and rules: https://wsdmcup2027.github.io/
Day-by-day detail is in [LOG.md](LOG.md).

## Where things stand

| Piece | Status |
| --- | --- |
| Repo, dependencies, `xurl` login, writer enrollment | Done |
| xAI key (`grok-4.3`) in `.env` | Done. Rotate it before 12 Dec: it was pasted in chat once |
| Writer pipeline (fetch, research, checks, score gate, submit) | Working, all in test mode |
| Test notes submitted | 55 (7 runs on 23 and 24 Nov) |
| Latest 50 vs admission bars | ClaimOpinion 44% High / 4% Low, UrlValidity 98% High, HarassmentAbuse 100% High. All met |
| X's admission confirmation | **Not received. How X delivers it is unknown** |
| Email to noteagents@googlegroups.com | Drafted in Gmail, **not sent** (fill in team name, handle, repo link, name) |
| `wsdmcup2027` as repo collaborator | Added by you, not verified by me |
| Progress page | https://claude.ai/artifact/DvKGbXpn775YAbZZAh571H (ask to "update the tracker") |

Spend so far: about $15 of Grok on tracked live runs, about $0.07 per post researched.

## Key dates (tentative, from the contest site)

| Date | What |
| --- | --- |
| 18 Nov 2026 | Qualifying round begins |
| 8 Dec 2026 | Qualifying round ends |
| 12 Dec 2026 | Official scoring begins (8 weeks) |
| 5 Feb 2027 | Official scoring ends, system description due |
| 12 Feb 2027 | Code audit, results finalized |
| 15 to 19 Feb 2027 | WSDM 2027 conference, Hong Kong |

Ranking is the number of notes rated "Currently Rated Helpful" during official scoring. Ties go to the team with fewer notes. Official-scoring caps: 10 notes a day for new writers, 65 a day hard cap. The writer must be fully automated: no picking or editing notes by hand.

## How the writer works now

1. Fetch up to 99 eligible posts. Skip posts already noted, and posts remembered as declined or blocked (`refusals.json`, expiring after 2 to 7 days).
2. Grok (`grok-4.3`, web and X search) decides: write a note, no note needed, or not enough evidence.
3. Rule checks (`src/validate_note.py`): 280 characters, a URL, no hashtags or emoji, no hedging words, valid tags, no 404/410 link. One retry if a rule fails.
4. ClaimOpinion gate (`POST /2/evaluate_note`): below 0 gets one rewrite, below -1.0 is blocked.
5. Submit with `TEST_MODE=true`. Scores come back later; `check_scores.py` shows them.

## Next steps

### Now: wait for X
- [ ] Send the Gmail draft after filling in the placeholders.
- [ ] Watch the writer account's X notifications, its email inbox and the X Developer Console for an admission message.
- [ ] Hold bulk runs. If you want the writer to look maintained, run 20 to 30 posts a day (about $1 to $2).

### Before 12 Dec
- [ ] Confirm `wsdmcup2027` has access to the repo.
- [ ] Rotate the xAI key and update `.env`.
- [ ] Decide when to set `TEST_MODE=false`. Do it only after admission is confirmed, because real notes go to human raters and can appear on X.
- [ ] Decide the daily run size for official scoring (10 a day for new writers).
- [ ] Optional: schedule runs with GitHub Actions (README Option B). It needs the five secrets and the two `schedule` lines in `.github/workflows/community_note_writer.yaml`.

### Quality work (ClaimOpinion is the weak spot: 52% of the latest 50 are Medium)
- [x] 24 Nov: prompt v4. One claim per note, claim named in the first sentence, every claim stated on the linked page, shorter notes, decline judgement-call claims. Hedging words are now blocked by the rule check. Dry run: 43% of drafts scored 0 or higher, against 30% and 38% in the two previous live runs. The sample is small (30 drafts), so treat it as a weak signal.
- [ ] Pass `note_request_suggestions` and `suggested_source_links_with_counts` to Grok as untrusted hints. Both are parsed but unused.
- [ ] When a draft is over 280 characters, allow a second retry before dropping it.
- [ ] After admission, the goal changes from passing evaluators to being rated helpful by people who usually disagree. Ideas: a critic pass on each draft, stricter evidence rules, sources trusted across the spectrum, `DELETE /2/notes/{id}` to withdraw a note that turns out wrong.

## Open questions for the organizers

1. Are we admitted, and how will X tell us?
2. Do we flip `TEST_MODE` ourselves, or does X do it?
3. What is the daily cap for a new writer, and does it apply in test mode?
4. Does the latest-50 window keep rolling after admission?

## Things to verify

- **Link margin.** UrlValidity is 49 of 50. A third bad link fails the 95% bar. One usda.gov link scored Low and we don't know why. Links that return 403 to our script often still score High, so the narrow check only blocks 404 and 410.
- **`evaluate_note` errors.** One draft in the 24 Nov dry run failed at `POST /2/evaluate_note` (the note had curly quotes) and was dropped. Rare so far; check it if it recurs.
- **Unused settings.** `X_CLIENT_ID` and `X_CLIENT_SECRET` in `.env` are not used.
- **Technical writeup and interview version.** Deferred to the very end. The contest needs the repo public and a system description by 5 Feb 2027.

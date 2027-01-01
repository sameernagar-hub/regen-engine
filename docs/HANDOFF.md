# Handoff: 2027-01-01 CLEAN STOP 15:21 (Claude usage 79%)

- Run: 13:26-15:20, gear 2, cap 150, keywords on, Shadow autopilot. All reset at the stop (gear N, cap level 0, keywords off).
- Submitted 14 (Workday 5, Ashby 5, Greenhouse 4). Last status per job: 41 skipped, 15 need an answer, 3 failed, 5 waiting for a retry. Pace 7.4 per active hour against a usual 13.6.
- Why slow: Workday answered 429 to most description reads, so about 680 queued Workday rows waited, and few other jobs could be selected.
- Shipped and in the image: Workday 429 retries and desk order (PR 38), the pay-to-apply fix (PR 39). Docs only: PR 39, PR 40 (REGEN is selective, not a mass applier).
- Open: main's privacy gate rejects the merge commit of PR 40; this branch accepts it. Workday pick-all checkboxes count every unticked box as unanswered. A "previous names" box took a drafted paragraph. A Workday account sign-up failed once.
- Next: first see whether the retryable Workday rows get read; then the two form fixes above.

# Handoff: 2026-12-31 CLEAN STOP 22:46 (user asked, at 56% of the 5-hour usage window)

- Run: about 20:33 to 22:44, gear 2 (user), cap 150. Reset at the stop: gear N, cap 0, keywords off, stack stopped. No batch was waiting and no job was claimed at the stop.
- Submitted today: 33 (Ashby 18, Greenhouse 13, Workday 2); answered by engine 15, shadow 13, user 3, not logged 2. Verified total 1,405 -> 1,438 (previous total plus today's 33). `engine status` and the trend report count differently (1,470 and 1,481).
- Final statuses today: SKIPPED 110, SUBMITTED 33, NEEDS YOU 14, FAILED 13. Outcome events: 24 confirmations, 26 rejections, 2 assessments, 2 scam flags. Only one assessment is real; the other is an application receipt that mentions a test platform. Both scam flags are for one rejection mail, which may be genuine. No interview or offer.
- Shipped and pushed, CI green on 9163aa2: 5d7c940 (accuracy questions park instead of being guessed), b60a71a (Greenhouse scan pacing), 9ad2332 (date-proof oil-change test), 9163aa2 (Rippling pacing, Workable turns). 1,082 tests pass. Pipeline and scout run 9163aa2; recreate the other containers at the next start.
- Scan: Greenhouse unread boards 0 after b60a71a; Rippling 55 -> 4. Workable is NOT proven: it refused after one board (408 unread), probably still blocking after the tests. Check `could not read` and workspace/board_turns.json at the next start. Workday: 1,277 boards unread.
- Workday: security wall at 21:49, six-hour pause until about 03:49 on 01-01. About 798 queued jobs wait on it.
- Supply: 8 selectable of 857 at the end. A Scout run checked 39 live boards and added none.
- Crew tokens: captain 222k (M), lookout 119k (S), shadow 97k (S), oa-hunter 85k (S), scout 80k (S), scout 75k (S), spreader 59k (S), captain's own scout 56k, treasurer 40k (S), two report reviews 101k and 124k. About 1,058k, about 32k per submission, counting a resumed agent once at its last figure. The main session is not included.
- Open, needs a code fix (ask first): Workday social-link boxes (Invalid URL); "Have you..." skill questions default to No; permanent extra investor boards; an assessment label for receipts that only name a test platform.
- Next: recreate all containers with the full env, see whether Workable reads about 65 boards a scan, let the desk work its line, then new supply.

---
# Handoff: 2026-12-29 CLEAN STOP 16:48 (user asked, at 65% of the 5-hour usage window)

- Run: about 13:19 to 16:48, gear 2 (user), cap 150. Reset at the stop: gear N, cap 0, keywords off, stack stopped. No form was open and no job was claimed at the stop.
- Submitted today: 59 (Ashby 49, Greenhouse 7, Workday 3); answered by engine 23, shadow 28, user 5, not logged 3. Verified total 1,346 -> 1,405 (previous total plus today's 59). `engine status` and the trend report count differently (1,437 and 1,448).
- Final statuses today: SKIPPED 121, SUBMITTED 59, FAILED 31, NEEDS YOU 28, FLAGGED 2, ERROR 1. Outcome events: 52 confirmations, 16 rejections. No OA, interview or offer.
- Shipped, CI green on the last three: 0feb837, b2812a6, 58b2d80, 205d18c, 926eb10 (US filter), 4d45246 (own 30-day limit per company), 43c5255 (upload, name and state boxes). 1,056 tests pass. All in the image; the applier ran 43c5255, the pipeline 4d45246, the desk 205d18c. Recreate the other containers at the next start.
- New setting: `workspace/company_caps_30d.json` gives two recruiters 15 per 30 days (user, 12-29); everyone else stays at 5.
- Correction: 18 applications sent before 58b2d80 probably answered a non-compete question with an acknowledgment or "Yes". The user knows; no correction note is written yet.
- Correction: a retry asked for while Ashby is paused is thrown away, not kept (`answer_queue._retry`). Three retries were lost that way today and had not run at the stop.
- Workday: the desk met the security wall at 15:18 and pauses for 6 hours, until about 21:18. 87 requests older than 30 days moved to `desk/held_old_1229/` (69% of such postings were closed); move them back only after the fresh ones. The date fix (205d18c) is not proven on a live form.
- Supply: 16 selectable of 927 queued at the end, 848 of them Workday. Two Scout runs added 2 boards; board names are nearly exhausted.
- Open, needs a code fix (ask first): retries dropped during an Ashby pause; one Ashby text box stays empty although it has an answer (sponsorship type); schedule questions can get resume text; semver alert 4 in apps/web.
- Crew tokens: captain 180k (M, over soft), scout 80k (S, over soft), scout 65k (S, over soft). Total 325k, about 5.5k per submission. The main session is not included.
- Next: recreate all containers with the full env, retry the waiting Ashby jobs once, let the desk work its line (the job queued first tests the date fix), then supply from investor portfolio job pages.

---
# Handoff: 2026-12-28 CLEAN STOP 14:31 (80% of the 5-hour usage window)

- Run: about 11:55 to 14:31, eco mode (gear 2 at most). Reset at the stop: gear N, cap 0, keywords off, stack stopped.
- Submitted today: 90 (Greenhouse 60, Ashby 28, Workday 2); answered by engine 50, shadow 34, user 4, not logged 2. Verified total 1,256 -> 1,346 (previous total plus today's 90).
- Final statuses today: SKIPPED 212, SUBMITTED 90, FAILED 27, NEEDS YOU 26, FLAGGED 1, ERROR 1. Outcome events: 66 confirmations, 11 rejections, 2 actions. One "interview" event is a misread thank-you mail: no interview or offer.
- Shipped: 873cfee (relocation need follows the job's place, no resume text in follow-up boxes, code mail for dashed employer names) and 598db57 (one rule for sponsor-free-later wordings). 989 tests passed. In the image; applier, answers, supervisor and desk ran it. Recreate the other containers at the next start.
- Correction: some sent applications held wrong answers: one sponsorship "No" today and eight older entries, one commuting-distance "Yes", one SQL "No", two source answers, two text boxes with resume lines, one untrue "how did you hear". The saved answers behind the sponsorship, SQL and source ones are fixed.
- Correction: stopping the supervisor in mid-batch lost three email codes; all three were sent again. It reads the codes, so never stop it while a form waits.
- Supply: a slow read of 123 Greenhouse boards (14 days back) gave no new job, then HTTP 429. The engine's own full scan of 9,893 boards kept about 6 jobs per pick. Queue 966, of which 817 Workday. Desk line 36.
- Open, needs a code fix (ask first): race box that appears only after the Hispanic answer; one Workday sign-in page not opened by email; "commuting distance"; Ashby multi-select; some Yes / No button groups read as one option; job location missing for Ashby and Lever relocation questions; a "Transcript" box filled with a paragraph; a form that parks with no question named; Greenhouse 429s hidden by the scan; thank-you mails read as interviews.
- Crew tokens: lookout 96k (S, over soft); scout 81k (S, over soft); shadow 76k (S, over soft); captain 199k (M, over soft); oa-hunter 58k (S, over soft); spreader 62k (S, over soft); captain 200k (M, over soft); mechanic 100k (M); captain 213k (M, over soft); captain 242k (M, over soft). Total 1331k, about 14k per submission (one Captain run was portfolio work, not applying). The main session is not included.
- Next: recreate all containers with the full env, then find supply outside Greenhouse (Lever and Ashby early-career, QA, data, embedded at mid-size companies).

---
# Handoff: 2026-12-26 CLEAN STOP 21:52 (user asked, at 23% of the 5-hour usage window)

- Run: about 19:25 to 21:52, gear 3, Role Keywords on, cap 150. Reset at the stop: gear N, cap 0, keywords off, stack stopped.
- Submitted today: 47 (Greenhouse 33, Ashby 9, Workday 5); answered by engine 22, shadow 18, desk 5, user 2. Verified total 1,209 -> 1,256 (previous total plus today's 47).
- Final statuses today: SKIPPED 113, SUBMITTED 47, NEEDS YOU 26, FAILED 12, ERROR 3, FLAGGED 3. Outcome events: 24 confirmations, 3 rejections. No OA, interview or offer.
- Shipped in this commit: any employer, Field of Study, open to relocating (see CHANGELOG). 982 tests pass. In the image; only the desk ran it. Applier, pipeline and the rest still ran the earlier image: recreate all containers at the next start.
- Correction: one Workday application (abercrombie) was sent after the relocation fix but most likely still said No: a trial fill had saved that page in the Workday draft, and the final fill did not answer it again.
- Correction: the desk was stopped in the middle of a form (Caterpillar, not submitted). A `.taken` file in desk/inbox is removed as soon as a job is claimed, so its absence does not show the desk is idle. Use the desk heartbeat (state "filling" / "pacing") before a restart or stop.
- Workday requests since 12-24 with no result, no place in line and no hold: 10 records, 9 jobs (Caterpillar, everestre, snapchat, thomsonreuters, bakertilly DevSecOps Engineer II, kla, carislifesciences, litera, broadridge). Some may have been lost at a restart; the cause of each is not checked.
- Waiting: 38 Workday requests, 2 answered batches in batches/inbox, about 446 older open postings in the queue as `lead:backfill`. One Greenhouse job (Future) timed out waiting for its email code. Lever is held: its CAPTCHA stops every form.
- Open, needs a code fix (ask first): a saved Workday draft keeps old answers and the record does not show them; a job in hand is lost when the desk stops; "authorized to work permanently" should be No; 21 old resume specs fail `skill_line_text:ai`.
- Crew tokens: Captain 161k + 161k, Shadow aide about 110k, Scout 81k, OA hunter 57k, about 570k in all, about 12k per submission. Spreader, Lookout and Treasurer did not run. The main session is not included.
- Next: recreate all containers with the full env, read Caterpillar's full relocation question before sending it, then work the Workday line and the older postings.

---
# Handoff: 2026-12-25 CLEAN STOP 19:33 (user asked, at 65% of the 5-hour usage window)

- Run: about 16:28 to 19:33, gear 3, cap 150. Reset at the stop: gear N, cap 0, keywords off, stack stopped.
- Submitted today: 27 (Ashby 11, Greenhouse 11, Workday 5); answered by engine 12, shadow 9, desk 5, user 1. Verified total 1,182 -> 1,209 (previous total plus today's 27).
- Final statuses today: SKIPPED 100, SUBMITTED 27, NEEDS YOU 21, FAILED 7, FLAGGED 6, ERROR 6. Outcome events: 31 confirmations, 4 rejections. No OA, interview or offer.
- Shipped and pushed up to 1e747e9: relocation and nationality answers, Workday source list, degree short names, visa follow-ups from presets, one reopen of an empty dropdown. 960 tests pass locally. In the image; desk, applier and answers run it; recreate the other containers at the next start.
- Correction: one Workday application went out with a wrong "Yes" to "younger than 18"; the saved answers are fixed and the user has been told. One application gave the annual salary figure to a monthly EUR question.
- Dropped for good: Workday jobs stopped by form problems after one fix and one retry (user's rule today). About 93 Workday requests remain in the desk line.
- Open, needs a code fix (ask first): unusual degree questions ("is your degree completed", "degree GPA") are answered "Master's"; monthly or non-USD salary questions get the annual USD figure; race checkboxes with a country suffix are not matched.
- Crew tokens: Captain 228k, Shadow aide 122k + 95k, Scout 70k, about 515k in all, about 19k per submission. The Captain's own helpers (about 96k) and the main session are not included.
- Next: recreate all containers, then let the desk work its line. Drop, do not fix, any job that stops twice.

---
# Handoff: 2026-12-24 CLEAN STOP 23:16 (user asked, at 56% of the 5-hour usage window)

- Run: about 21:05 to 23:16, gear 3, Role Keywords on, cap 150. Reset at the stop: gear N, cap 0, keywords off, stack stopped.
- Submitted today: 40 (Ashby 20, Greenhouse 20, Workday 0); answered by engine 24, shadow 15, user 1. Verified total 1,142 -> 1,182.
- Final statuses today: SKIPPED 106, SUBMITTED 40, NEEDS YOU 12, FAILED 9, FLAGGED 4. Outcome events: 26 confirmations, 8 rejections. No OA, interview or offer.
- Shipped and pushed: 488108e (pronouns preset), b18df20 (unrestricted / permanent work-rights questions), 6994273 (5 per company per 30 days, was 3). CI green. Applier, desk and answers ran the first two; pipeline ran all three; supervisor, mcp and the rest still ran the earlier image: recreate them at the next start.
- Correction: 13 past applications gave a wrong "Yes" to unrestricted work rights, 2 of them tonight before the fix. The user is handling the notes.
- Supply: the fast queue starved about 22:18 to 22:43. Adding public job lists as feeds and restarting the pipeline (its first scan looks back 30 days) took one pick from 1 job to 22. Another 192 boards were added at 23:14 and have not been scanned.
- Workday: paused since 21:57 by its security check, 17 requests in line. Held: 40 in workspace/held_1223_desk, 4 off-target in workspace/held_1224_offtarget.
- Open, needs a code fix (ask first): "currently pursuing a degree" is answered "Master's"; "highest education completed" with a graduation-date part is answered with a date; requeue skips labels that carry a "[sign-in screen: ...]" note; free-text pronoun boxes are not filled; one form received resume text in two unrelated fields (not investigated).
- Crew tokens: about 698k in all (Captain 167k, Lookout 101k over its limit, Shadow 81k, Shadow aide 79k, Scout 64k + 58k, OA hunter 59k, Spreader 52k, Treasurer 37k), about 17k per submission. The main session is not included.
- Next: start as usual, so the first 30-day scan covers the 192 new boards. Compare public lists with the watched boards before launching Scout.

---
# Handoff: 2026-12-23 CLEAN STOP 19:39 (user asked at 70% of the 5-hour usage window)

- Run: about 17:20 to 19:39, gear 3, Role Keywords on, cap 150. Reset at the stop: gear N, cap 0, keywords off, stack stopped.
- Submitted today: 31 (Ashby 19, Greenhouse 11, Workday 1, the first one confirmed by the employer); answered by engine 18, shadow 11, desk 1, user 1. Verified total 1,111 -> 1,142.
- Final statuses today: SKIPPED 149, SUBMITTED 31, NEEDS YOU 20, FAILED 13, FLAGGED 1. Outcome events: 23 confirmations, 12 rejections, 1 scam. No OA, interview or offer.
- Correction: four older Workday records were false "sent" and now have FAILED correction events.
- Shipped and pushed: b0b2579..dae52d4 (Workday sent check, history sections, per-employer descriptions, not-listed schools and aliases, job-scoped answers on the desk, late lists; self-ID answers from presets; Other as the last resort; wider citizenship / clearance gate; broken saved pattern no longer stops every application). 850 tests pass. Image rebuilt; the desk ran dae52d4, applier / answers / pipeline ran 4bd25e4: recreate them at the next start.
- Open, Workday: one job is one page from done; its shift answer is now saved, but two dropdowns still sometimes open with no choices even after a 3 s wait. Two accounts need the user to sign in. Required self-ID and screening questions stopped several others.
- Held: 45 Workday requests in workspace/held_1223_desk (about half have no resume file). Feeding the desk was off this run (REGEN_DESK_PER_PASS=0).
- Open, other: one form needs "N/A" for an "If yes, explain" box; one asks about outside commitments and pronouns (user's answer needed).
- Next: tell the user before any code fix; no retry chains on one job. Retry the one-page-left Workday job once, then release held jobs a few at a time.

# Handoff: 2026-12-22 CLEAN STOP 16:40 (82% of the 5-hour usage window)

- Run: 14:34 to 16:40, gear 3, Role Keywords on, cap 150. Reset at the stop: gear N, cap 0, keywords off, stack stopped.
- Submitted today: 38 (Ashby 20, Greenhouse 18, Workday 0); answered by engine 21, shadow 16, user 1. Verified total 1,114.
- Final statuses today: SKIPPED 280, SUBMITTED 38, NEEDS YOU 17, FAILED 13, FLAGGED 2. Outcome events: 32 confirmations, 12 rejections, 1 scam.
- Shipped: 340d8bb onward (serif approved-lines resume + ATS gate, focus rules, own-words answers, Workday form fixes, docs, visa-name sponsorship check). All in the image; pipeline, applier and answers were recreated mid-run, desk was not.
- Crew tokens: Captain 724k in three cycles (cycle 3 over budget), Scout 101k, Spreader 107k, Shadow 70k, Shadow aide 68k + 61k (second over budget), Lookout 68k, OA Hunter 59k, Treasurer 36k, web-fetch 72k.
- Open: two Notion jobs now pass the sponsorship check and wait on "Graduation Date"; one IT Engineer job asks "Office Location" and needs its option list; Workday fixes are untested on a live form.
- Next: after the Workday cooldown (about 21:33 on 12-22) retry extraspace, ringcentral, dtna, raymondjames, regalrexnord once each and drop what fails; recreate desk on the current image; then Notion.

---

Entries from 12-21 back were cut on 01-01. They are in git history (`git show 2741ffa:docs/HANDOFF.md`). The work queue is in [NEXT_STEPS.md](NEXT_STEPS.md).

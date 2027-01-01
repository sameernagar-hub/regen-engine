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

# Handoff: 12-21 CLEAN STOP ~20:32 PST (user rule: shut off if nothing new by 20:30; 5h usage 54%). gear N, cap 0, Role Keywords OFF, stack stopped. 20 submitted today (verified 1050 -> 1076: 20 today + 6 older Ashby records corrected).
#   Run (~2 h 25 m): gear 3, cap 4 (150), keywords on, Shadow autopilot; 1 applier all run (host RAM ~1.1 GB free).
#   Submitted 20: Greenhouse 12, Ashby 8, Workday 0; answered by engine 14, Shadow 5, you(cord) 1. Final statuses today: 20 SUBMITTED, 11 NEEDS YOU, 87 SKIPPED, 10 FAILED.
#   Shipped and PUSHED: 5c21451 desk skips pulled Workday postings, hear-about dropdown fallback, re-reads saved answers; cc53fa9 leads age from lead_at (45 d);
#     00f34c4 Ashby "Success" heading = sent (9 misread records corrected by appended events); 84b329b orchestrator requests in one millisecond keep separate files;
#     7b58bcd "First and Last Name" gets both names, other people's name boxes never get the candidate's; 47ee1bd text boxes take a bare Yes/No for "Were you..." and
#     short-form questions, a list of states takes the home state. 771 pass; CI green. All in the image; every container picks them up at the next start (recreate, not just start).
#   Stall: Workday bot wall ~18:28 -> desk paused 6 h (until ~00:28); ~577 Workday jobs wait. 8 of 655 queued jobs selectable at the stop.
#   Data fixes: 5 too-broad or wrong saved answers removed (school, degree, two "select one required", one school-history answer); 1 job dropped on purpose until the user
#     answers its school-history question (set aside in workspace/held_1221; remove its line from dropped_urls.txt to retry).
#   Not verified: the new desk code has not met a real closed posting or hear-about dropdown; 0 of 4 Workday desk attempts submitted.
#   Crew tokens: Captain 146k (M), Shadow 72.8k + 110.6k (S HARD OVERRUN), Lookout 71.9k (hard overrun), Scout 55.7k + 64.2k, Spreader 47k, OA-hunter 74.9k, Mechanic 124k
#     = ~767k, ~38k per submission. Engine cost per application: 0. Budget: 5h 1% -> 54%, weekly 28% at the stop.
#   Inbox: 16 confirmations, 9 distinct rejections (one logged twice), 1 non-job "action" row (scholarship promo). No OA/interview/offer.
#   Open (user): the school-history question; two no-AI essays; two CAPTCHA forms to finish by hand; two desk sign-ins; ten older submissions carried a wrong name answer.
#   Next: start after ~00:28 so the desk can work the Workday backlog; confirm a desk submission. Non-Workday supply is dry (Scout x2). answer_save cannot delete a pattern.
#     Killing an applier strands its claimed batch: check batches/claimed and move it back to inbox.

# Handoff: 12-20 CLEAN STOP ~20:47 PST (user rule: no new submission by 20:45; 5h usage 47%). gear N, cap 0, Role Keywords OFF, stack stopped. 4 submitted today (1079 -> 1083 tracked SUBMITTED; verified 1046 -> 1050).
#   Run (~2 h): gear 3, cap 4 (150), keywords on, Shadow autopilot; 1 applier all run (governor ceiling 2, host RAM ~0.7-2.3 GB free vs 1.5 GB reserve).
#   Submitted 4: Ashby 2, Greenhouse 1, Workday 1; answered by engine 2, Shadow 1, you(cord) 1. Final statuses today: 4 SUBMITTED, 34 NEEDS YOU, 62 SKIPPED, 11 FAILED, 2 ERROR.
#   Shipped and PUSHED, all in the image (desk/applier/answers/pipeline recreated): 50c6e4c desk 180 s jittered gap between Workday fills (REGEN_WORKDAY_GAP_S);
#     6effb0a REGEN_DESK_PER_PASS 2 -> 6 (desk was fed 2 per multi-minute pass while 1336 Workday jobs were eligible); fd98c4f hidden consent boxes ticked via label/script
#     + bot wall on a later step cools down; 74aef1f no false "signed in after create", activation mail opened for any vault row, first rejection retried once,
#     Select One click fallback, `engine vault reopen`; 201e103 "email has been sent, verify" after create = success; f5ee09c answered/shadow Workday retries and the
#     runner's no-adapter branch go to the desk; bare Month/Year labels carry section ("Work Experience 1 From - Month"). 695 pass, 1 order-dependent flake (test_orchestrator).
#   Drops (drop-and-move): ~100 stuck parks dropped with drop_stuck events; whole tenants dropped then UN-dropped after 74aef1f (122 jobs: micron, asml, gm, citi, fiserv,
#     pwc, zebra, vanguard; vault rows reopened for 7). Still dropped: crowe + vertexinc (Month/Year), northwesternmutual (sign-in), caci (defense).
#   Not verified: no Workday tenant has signed in successfully since 74aef1f (morningstar + fiserv first sign-ins rejected after the fix; second try pending).
#   Crew tokens (measured subagent_tokens): Captain c1 122k (M) incl. Lookout 57k, Treasurer 36k (XS hard overrun), Scout 55k, OA-hunter 55k, Spreader 53k;
#     Captain c2 133k (M; soft overrun by pp) incl. Scout 67.5k; Mechanic t1 63k (M), t2 122k (M), t3 149k (S HARD OVERRUN - resumed long context);
#     Shadow aide 62k (S). Total ~651k, ~163k per submission. Engine cost per application: 0. Budget: 5h 0% -> 47%, weekly 13% -> 19%.
#   Inbox: 3 confirmations, 6 rejections, 2 "complete your application" reminders (one saved draft). No OA/interview/offer.
#   Open (user): Workday sign-ins that fail twice (desk 127.0.0.1:6080); free host RAM for a 2nd applier; Staples saved draft (30 days); Snowflake gov-employment Q (CSUF).
#   Next: confirm a Workday tenant signs in after 74aef1f (vault rows created -> verified); if not, the desk sign-in still needs work. Don't resume long-context crew; brief fresh.
#     Supply: Scout via a large VC portfolio job-board feed (~700 companies). The per-company "3 submissions today" airbag could clear next day on its own (~12 parks).

# Handoff: 12-19 CLEAN STOP ~18:20 PST (user asked; non-Workday supply dry, desk in Workday bot-wall cooldown until ~23:30; 5h usage 56%). gear N, cap 0, Role Keywords OFF, stack stopped. 1 submitted today (1078 -> 1079 tracked SUBMITTED; verified 1045 -> 1046).
#   Run (~1 h 15 m): gear 3, cap 4 (150), keywords on, Shadow autopilot; Docker Desktop had to be started first. 1 applier all run (host ~1.0-1.2 GB free vs 1.5 GB reserve).
#   Submitted 1: Greenhouse 1, answered by engine. Final statuses today: 1 SUBMITTED, 17 NEEDS YOU, 29 SKIPPED, 13 FAILED.
#   Shipped, LOCAL until this push: f200a9c per-company cap 3 per 30 days (REGEN_CO_DAYS) + desk jobs not counted as applier supply in the starvation check;
#     f82a285 inbox ingest keeps voided outcome rows retracted (it read the void-hiding view, so the next poll re-recorded them);
#     2e14060 needs_by_question new_only / since (Shadow sees only jobs parked since its last pass; mark in workspace/shadow_seen_mark.json). 676 tests pass.
#     In the image: all three. Recreated on it: pipeline + supervisor + feedback (f82a285), mcp (2e14060). Pipeline's own copy of 2e14060 loads on next start.
#   Corrections: voided 2 outcome rows (recruiter pitch logged as interview, marketing promo logged as scam); a simulated re-poll records nothing.
#   Code relay: no change needed - the "unused" 04:00 codes were UTC (12-18 20:00 PST) and all 7 were used and submitted.
#   Stall: Workday bot wall ~17:33 -> desk paused 6 h; ~645 Workday jobs wait. harvest_now found 0 new boards on all 9 ATSs; selectable non-Workday ~10.
#     Desk restarted once at its 1 GiB memory limit.
#   Answers: Shadow aide saved a licensure=None pattern and removed bare Year/Month answers that matched "years of experience" (no submitted form had it);
#     cycle 2 answered 6 (18+, referral No, country) and requeued 8.
#   Crew tokens: Captain 157k (M) + crew cycle 1 Treasurer 36.7k (XS hard overrun), Shadow 68.1k (S soft overrun), Lookout 105.8k (S hard overrun),
#     OA-hunter 39.4k, Spreader 40.2k; cycle 2 Shadow 44.3k (XS hard overrun) = ~490k for 1 submission. Engine cost per application: 0. Budget: 5h 0% -> 56%, weekly 6% -> 12%.
#   Inbox: 1 confirmation, 3 rejections, 1 "OA" row on an application-confirmation mail (unverified - check the mail for an assessment link).
#   Open (user): Workday sign-ins (stored password rejected on one; sign-in walls on several more); sponsorship airbags; essays; work-history dates.
#   Next: start after ~23:30 so the desk can work the Workday backlog; make the desk trip the bot wall less (pacing/tabs) - it locked out two nights running;
#     consider cheaper crew per run (one Captain cycle, no Lookout unless mail is pending).

# Handoff: 12-18 CLEAN STOP ~21:55 PST (user asked; desk in Workday bot-wall cooldown until ~02:31, applier starved; 5h usage 36%). gear N, cap 0, Role Keywords OFF, stack stopped. 19 submitted today (1059 -> 1078 tracked SUBMITTED; verified 1026 -> 1045).
#   Run (~2 h): gear 3, cap 4 (150), keywords on, Shadow autopilot; 1 applier all run (host ~1.2-1.7 GB free vs 1.5 GB reserve; user kept ChatGPT/Slack open).
#   Submitted 19: Ashby 12, Greenhouse 7; answered by engine 11, Shadow 6, user 2. Final statuses: 19 SUBMITTED, 18 NEEDS YOU, 97 SKIPPED, 6 FAILED, 1 ERROR, 1 FLAGGED.
#   Shipped, LOCAL ONLY (not pushed at write time), all in the image: 7be5716 desk never queues a dropped Workday job; a37934e Shadow drop notes are never typed
#     into a form (Akuna got a drop note in "work authorization expires" - submitted, cannot undo); cfd7b4b desk rebuilds a missing resume from specs/ before every
#     Workday walk (7 jobs requeued: procore, nba, crowe, axos, analogdevices, raymondjames, canvasinc; 3 un-dropped, backup workspace/dropped_urls.txt.bak1218). 673 tests pass.
#   Stall: Workday bot wall at 20:31 -> desk paused 6 h (REGEN_WORKDAY_COOL_H); ~664 Workday jobs wait. Non-Workday selectable ~0 (Ashby 42/GH 23/Lever 2 parked/dup/blocked).
#   Supply: Scout x3 (Captain's, starvation pass, Workable sweep) added ~5 jobs; boards found by search are already watched; web search ignores site:. Search channels are dry.
#   Answers: Shadow aide saved 20 (in-person Yes, careers-site source, referrals No, camunda/payward modest production picks, Peak FI No);
#     requeue sent only 3 of ~26 back (not investigated). Saved preset spoken_languages from the user.
#   Crew tokens: Captain 157k (M) + its crew Treasurer 37.5k (XS hard overrun), Shadow 65k, Scout 71k, Lookout 140k (S hard overrun), OA-hunter 53k, Spreader 66k;
#     main-dispatched Shadow 57k, Scout 60k, Mechanic 74k, Scout-Workable 59k (all S soft overruns) = ~840k, ~44k per submission. Engine cost per application: 0.
#     Budget: 5h 0% -> 36%, weekly 0% -> 5%.
#   Inbox: 21 confirmations, 10 rejections, 1 OA (expires 12-18 22:00 PT, user only); the Akuna "OA" and the 1 "interview" ("Schedule your availability...") are unverified.
#   Open (user): OPT end date in Fact Bank; Lennar/Crowe Workday work-history dates; camunda post code; essays (Nox, aevius, quartermaster, QuEra);
#     sponsorship airbags (Navan, GitLab, PolyAI and 2 more); Workday sign-in walls (kla, relx, regions, frostbank, fiserv, sec, trinzic, cliftonlarsonallen, thomsonreuters).
#   Next: start after ~02:31 so the desk can work the Workday backlog; supply = non-Workday "starved" metric + 3-per-company-per-30-days cap (pipeline.py);
#     two applier resume-upload failures (Ashby, accenturefederal); why shadow requeue missed ~23 answered jobs.

# Handoff: 12-17 CLEAN STOP ~22:15 PST (user asked; 5h usage 65%). gear N, cap 0, Role Keywords OFF, stack stopped. 20 submitted today (1039 -> 1059 tracked SUBMITTED; verified 1006 -> 1026).
#   Run (~1 h 30 m): gear 3, cap 4 (150), keywords on, Shadow autopilot; 1-2 appliers all run (host ~1.0-1.2 GB free vs 1.5 GB reserve); desk2 restarted for Workday.
#   Submitted 20: Ashby 12, Greenhouse 7, Workday 1; answered by engine 15, Shadow 5. Final statuses: 20 SUBMITTED, 44 NEEDS YOU, 88 SKIPPED, 38 FAILED, 2 ERROR.
#   Shipped + PUSHED (both in the image): 9858360 autodrop timeouts + missing resumes after one retry (never retried on Ashby);
#     86f5b3c desk2 beats as its own role (REGEN_DESK_ROLE), so fleet_status shows it.
#   Ops: 60 dead parks (54 Playwright timeouts, 6 missing resumes) dropped by hand; 36 Workday parks queued to the desks (most FAILED: no Next/Submit on step 1,
#     checkbox did not change, target crashed). Removed 4 general Mistral drop-text answers (a drop note must never match a form field).
#   Bug: Workday jobs dropped on 12-16 (ASML, KLA) came back after the manual desk requeue: workday.request() does not check dropped_urls.txt.
#   Supply: appliers starved late (591 of 600 selectable were Workday desk jobs); Scout added 1 job, the watch list is saturated (companies_probe 0/82).
#   Crew tokens: Captain 158k (cycle 1 + 5 resumes, class M), Treasurer 37k (XS hard overrun), Shadow 53k (S soft overrun), Lookout 72k (S soft overrun),
#     Scout 57k (S soft overrun) = ~377k, ~19k per submission. Engine token cost per application: 0. Budget: 5h 19% -> 65%, weekly 72% -> 78%.
#   Inbox: 30 confirmations, 8 rejections; the 1 "interview" is a layoffs mail and 1 "scam" an experience-letter reply (both misclassified).
#   Open: OPT end date not in the Fact Bank (Akuna dropped); Northwestern Mutual + Citi Workday sign-ins rejected (wrong password or locked);
#     "how did you hear" answer fuzzy-matches essay fields (Formic, NICE: 2 jobs, Mechanic at 3); user-only: kobie/Latitude/Nox checks, quartermaster/QuEra cover letters.
#   Next: make workday.request() skip dropped_urls; new supply from ATS search results (not name guesses); per-company 3-per-30-days cap (Spreader).

# Handoff: 12-16 CLEAN STOP ~22:00 PST (80% rule: 5h usage 85%). gear N, cap 0, Role Keywords OFF, stack stopped. 24 submitted today (1015 -> 1039 tracked SUBMITTED).
#   Run (~2 h): gear 3, cap 4 (150), keywords on, Shadow autopilot; host reserve 300 MB (run env only), Ashby per pass 8 (run env only; compose default 1).
#   Submitted 24: Ashby 14, Greenhouse 9, Workday 1; answered by engine 12, Shadow 9, user 2. Final statuses: 24 SUBMITTED, 31 NEEDS YOU, 107 SKIPPED, 20 FAILED.
#   Shipped + PUSHED (all in the image): 20639ca/fb8a4b7 Engine stats page (/fuel -> /stats, .engine-stats class), 70b6e4b front-page stats tachometer + link lines,
#     a2a1f94/cac13b8 short-field guard (no resume prose in short fields, Workday dates from role dates), 97434ff upload-status text is never a question,
#     c864fcf the upload success banner ([role=alert]) is not a page error after Next (it parked Travelers).
#   Supply: appliers starved late (553 of 562 selectable were Workday desk jobs); Workday converts ~1/63: email verification + sign-in walls, all dropped per drop-and-move.
#   Removed over-broad cord drop answers for bare "month"/"year" from answers.json (never save global answers for one-word labels; reply "skip").
#   Crew tokens (recorded): Treasurer 36.7k (XS hard overrun), Lookout 98.8k (S soft overrun), Scout 52.9k (soft overrun), Shadow aide 48.5k; Captain cycle 1 + Mechanic runs earlier.
#   Open: Akuna OPT-expiry question needs the user's OPT end date. Watch Workday date parts filling from role dates (Lennar came back empty).
#   Next: docs/NEXT_STEPS.md; Workday account walls (email verification mail not found) are the biggest throughput leak.

# Handoff: 12-15 CLEAN STOP ~23:30 PST (user asked; 5h usage 71%). gear N, cap 0, Role Keywords OFF, stack stopped (0 containers). 16 submitted today (966 -> 982).
#   Run (~1 h): gear 3, cap 4 (150), keywords on, Shadow autopilot; 1 applier all run (host ~0.9-1.0 GB free vs 1.5 GB reserve; user kept the reserve).
#   Submitted 16: Greenhouse 12, Ashby 4; answered by engine 7, Shadow 9. Final statuses: 16 SUBMITTED, 15 NEEDS YOU, 58 SKIPPED, 7 FAILED, 1 ERROR.
#   Shipped + PUSHED: 080e804 per-company caps (one tenant 10/day); 8970670 compound "X and Y" skill questions need every tech in the Fact Bank;
#     e40e45f docs/TOKEN_BUDGET.md (soft/hard limits, budget classes XS-L) + wiki page; 58d1186 /fuel page + spend_record/spend_window MCP + /api/spend;
#     51b167a sample spend.json dates; 4758d01/53ced92 NEXT_STEPS 12-15 queue. Live on Render: /fuel (to be replaced by "Engine stats").
#   NOT in the image: 8970670, 58d1186 -> REBUILD IMAGES before the next start. Crew agents got a tools: allowlist (verify it applies in the new session).
#   Budget: 5h 20% -> 71% (51 pp), weekly 45% -> 52%. Crew subagent_tokens: Captain cycle 134k, Captain review 140k (resumed: reloads its transcript,
#     over S hard), Captain design 85k, Treasurer 72k, Mechanic fix 83k, Mechanic build 80k, Scout smoke test 66k = ~660k, ~41k per submission.
#     Engine token cost per application: 0. Lesson: start a fresh agent instead of resuming a long one.
#   Inbox: 18 rejections, 12 confirmations, 2 scams; the 1 "offer" is a volunteer-org relieving-letter mail (misclassified; exclude that sender domain).
#   Next: docs/NEXT_STEPS.md 12-15 queue: (1) Engine stats page (replaces /fuel), (2) rebuild images, (3) start recording crew spend.
#     User to-dos: pending OA due Fri 12-18 10pm PT (check: the same company rejected a different req); claude-mem /login.

# Handoff: 12-14 CLEAN STOP ~21:45 PST (80% of 5h). gear N, cap 0, Role Keywords OFF, stack stopped (0 containers). 19 submitted today (947 -> 966).
#   Run (~1 h 10 m): gear 3, cap 4 (150), keywords on, Shadow autopilot; 1 applier all run (host ~1.4 GB free vs 1.5 GB reserve).
#   Shipped: dd20416 OA-sender priority (oa_weight 4) + `engine requeue --drop-human` (dry by default; NOT applied: needs the user);
#     9fd31a5 answers: sponsorship-aware work auth ("without restriction/any employer/indefinite" -> No, airbag on Yes),
#     domain-limited years -> 0, no resume summary in list/license/rating fields, "meet all requirements" -> Yes;
#     this commit: Workday radio/checkbox _tick (check 3 s, then force) for the "My Information" click timeouts. NOT in the image:
#     REBUILD IMAGES before the next start (compose build). The image already holds dd20416 + 9fd31a5.
#   Supply: board scan lifted the queue 354 -> 710 (309 non-Workday); Scout/OA-hunter/Spreader found GH/Ashby names saturated.
#   Workday: 0 for 7 after the 6 h cooldown (sign-ins rejected/locked, verify mail missing, click timeouts; no Security Check page).
#     Cooldown set by hand, then LIFTED for the user's live desk session (the desk parks its whole inbox while cooling; no per-tenant bypass).
#   Inbox (Lookout): all confirmations, no OA/interview/offer; some rejections still unattached (no submitted application to match).
#   Tests: 630 passed, 1 flaky (test_orchestrator::test_command_is_a_request_the_tick_applies failed in the full run, passes alone).
#   Next (company names + job IDs in workspace/next_session.md, local only):
#     (1) The user is signed in to one big Workday tenant on the desk (saved in the regen-desk profile). Its first fill FAILED on the
#         My Information click timeout (3rd such timeout): rebuild with the _tick fix and confirm, else Mechanic first. Then queue its
#         ~20 fit-passing postings, best first (list in workspace/next_session.md).
#     (2) User approved a per-company cap of 10/day for that tenant: `git stash pop`, then write workspace/company_caps.json (see the file).
#     (3) Workday cooldown is OFF (manual lift); re-set it if other tenants keep failing.
#     (4) User to-dos: two references for one form, one Workday password reset, pending OA due Fri 12-18 10pm PT, claude-mem /login.

# Handoff: 12-13 CLEAN STOP ~00:15 PST 12-14 (user asked; usage ~35% of 5h). gear N, cap 0, Role Keywords OFF, stack stopped (0 containers). 7 submitted (940 -> 947).
#   Run (~1 h): gear 3, cap 4 (150), keywords on, Shadow autopilot; 1 applier all run (host ~0.6 GB free vs 1.5 GB reserve).
#   Shipped + PUSHED: ebc662f requeue URL pins + dead-park drops, verify-mail race, free-text kinds + sponsorship-type answer, docs/wiki refresh;
#     5098a01 Workday silent sign-in opens the activation mail; 4255020 Workday Security Check bot wall -> 6 h cooldown (workspace/workday_cooldown).
#   Desk split (user): desk2 + 8 jobs/pass drew Workday's edge "Security Check" on every tenant -> desk2 now opt-in (--profile desk2), feed back to 2.
#     The cooldown file was written ~00:05 PST 12-14; Workday desk resumes after ~06:05 PST. Consider staying at 1 desk / 2 a pass.
#   Supply: non-Workday queue ~40 (Ashby per-pass cap, fit gate); ~300 Workday jobs wait for the desk. Workable (~108 queued) is skipped by REGEN_SKIP_ATS.
#   Code was docker-cp'd during the run: REBUILD IMAGES before the next start (compose build).
#   User items: pending OA (re-extend offered 12-13, due Fri 12-18 10pm PT; details in local memory); claude-mem /login expired.

# Handoff: 12-11 CLEAN STOP ~23:20 PST (user asked; usage ~64% of 5h). gear N, cap 0, Role Keywords OFF, stack stopped (0 containers). 34 submitted today (885 -> 919).
#   Run: gear 3, cap 4 (150), keywords on, Shadow autopilot; 1 applier all run (host RAM ~1-2 GB free vs 1.5 GB reserve; user chose 1 applier).
#   Shipped (local commits, NOT pushed): a9c640c/7ff245a engine requeue; cef4b89 truthfulness (non-US work eligibility -> No, yes/no never drafted,
#     Italian cities non-US); a57de13 engine shadow fields + requeue --help safe; fcdd4ca Ashby filler (fieldset-only fields, open value-selects);
#     f0b246b alerts --imap reads Indeed/Glassdoor/ZipRecruiter/Handshake/Jobright (Jobright layout is a guess). Images rebuilt at stop (cold build).
#   Filters: DMC Engineering added to exclude_companies (school-specific campus postings, email-code timeouts, ~20 min wasted).
#   Docker build cache pruned to 0 at the user's request.
#   Supply end of run: selectable 2 of 78 (parked 38, blocked 30, dup 8); ~138 parked jobs are human steps (CAPTCHA/hCaptcha) for the user's desk.
#   Requeue of parked jobs did NOT convert: all 13 replays came back NEEDS YOU, and the gate held wrong answers (see NEXT_STEPS 12-11 queue).
#   alerts --imap only works in deploy-supervisor-1 (pipeline has no REGEN_SMTP_* env).

# Handoff: 12-06 CLEAN STOP ~16:20 PST (usage ~76% of 5h). gear N, cap 0, Role Keywords OFF, stack stopped (0 containers). 28 submitted today.
#   Run: gear 3, cap 4 (150), keywords on, Shadow autopilot; 1 applier most of the run (host RAM ~0.9 GB free vs 1.5 GB reserve).
#   Shipped (local commits, not pushed): 3e2e46c MCP stdio bridge strips 2026-07-28 envelope (regen-engine MCP works again in new sessions);
#     0bfe599/9a8a955/e7a47d4/a2cddca/38e5152/7335386/4ee4eee Workday account vault + flow; 6fc7020 starvation guard (+boards_remove MCP tool).
#   Workday: vault (Postgres ats_accounts, Fernet, REGEN_VAULT_KEY in .env) + create/sign-in WORKS (cbrands = verified; human-paced click was the fix).
#     BLOCKER: My Information First Name / Last Name / Phone Number stay empty on cbrands even after 4ee4eee field-id map -> probe real automation ids
#     in the desk headed browser next session, then set targeting.json "accounts": ["workday"] (currently []). deploy/.env has REGEN_WORKDAY_SUBMIT=1.
#     Vault rows: bah (Booz Allen; defense, \bbah\b now excluded, never applied), thomsonreuters, micron (posting gone), cbrands verified, creditacceptance?.
#   Supply: starved end of run (selectable 0 of 70: parked 52, blocked 14). 9,644 boards watched; Scout found ~5 new -> Workday backlog (~1,311) is the supply.
#   User decisions 12-06: Role Keywords prints ALL JD keywords (no Fact Bank filter); any company size; accounts allowed; engine must never idle.
#   User items: TEKsystems screen Mon 12-07 11:00 AM PST; ~20 CAPTCHA jobs; Nox Metals own-words Q; dadavidson refs; inbox_record drops unlinked mail (bug).

# Handoff: 12-04 CLEAN STOP ~21:30 (user asked). gear N, cap 0, Role Keywords OFF, stack stopped (0 containers). 41 submitted today.
#   Run: gear 3, cap 4, keywords on, Shadow autopilot, 2 appliers via REGEN_HOST_RESERVE_MB=300 (default 1500 next ignite; user allows paging).
#   Shipped: regen 130d341 (docs/wiki/crew) + fbfd488 (site exporter guard fix; public feed 786 / 8,192 pushed by hand: container has no git creds).
#   Fact Bank (volume copy only; local profile/ differs): + crew_voice, pinocchio, amortize, oto (merged PRs), skillbuilder evidence. Backup fact_bank.json.bak-20261204.
#   Genfolio e08677a: new Co-built filter + evidence chips (PRs/commits/LinkedIn) on every project.
#   Parked for the user (choice Qs whose options never reach the cord): Payward x4, an AI-infra company start date, Shield export control, EPIC Brokers;
#     Trustly (Brazil PcD-reserved) must NOT be applied to. Fit-gate leaks: Rigetti semiconductor lead, Trustly Brazil -> tighten filters.
#   TEKsystems 15-min screen Dec 7 11:00 PST is NOT in the engine (Lookout missed recording it). Gmail tab relay silent; IMAP codes OK.
#   Idea: give deploy-pipeline-1 a git credential (or host cron) so `engine site --push` keeps the public feed fresh daily.

# Handoff: 12-02 (Captain stopped cycles at 5-hour 77% / weekly 83%). STACK LEFT RUNNING by the user's choice: gear 3, cap 4 (150),
#   Role Keywords ON, Shadow autopilot. Verified today 45 at handoff. Supply: Scout +34 boards (17 GH, 17 Lever), OA Hunter +4 GH.
# 1. The user answered many parked Qs today; answers saved (incl. a 2y Python+Snowflake = Yes). answer_save REFUSED (sensitive) name
#    pronunciation and pronouns (values in the user chat) -> need preset keys.
# 2. User APPROVED Fact-Bank cover letters for ~10 parked cover-letter jobs (6 companies; list in human_queue). Do next run.
# 3. Gmail relay NOT posting codes: 10 email-code timeouts (see pipeline logs / human_queue). Fix the relay, then retry these.
# 4. SKIP two parked jobs: one needs a transcript, one is US-citizen-only (names in the user chat / human_queue).
# 5. OA-first ranking is still NEXT_STEPS item 1 (needs code + tests, Mechanic).
# Also: one sponsorship info form from a recruiter (user action). inbox_record mis-maps companies (several rejections under one job).
#   Uncommitted engine/feedback/answers.py in the tree is not from this run; left as is.

# Handoff: 12-01 STOP POINT (80% rule: 5-hour 80%, weekly 75%). STOPPED: gear N, applier drained, cap 0, Role Keywords off,
#   whole deploy stack stopped (0 containers), host memory feed + cord watch stopped.
# Run 12-01 ~21:45-22:25 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): verified 693 -> 708 (+15 today). Host RAM ~0.9 GB
#   free held the fleet at 1 applier. Shadow aide saved 79 answers (parked jobs re-filled). No code changes this run (user: apply-first,
#   no Mechanic fixes each session).
# ASHBY AUTO-CLEAR ON (user 12-01: keep it on): workspace/ashby_autoclear.json {"on": true}. The ashby_cooldown stamp still exists at
#   stop; the supervisor clears it on its first tick after start. Bot checks still park as FAILED: CAPTCHA for the user.
# SUPPLY at stop: non-Ashby queue ran dry (GH 9, Lever 4, YC 10) vs Ashby 167 -> next run needs Scout + OA Hunter early.
# HONEST OUTCOMES: engine counts "8 interviews, 1 offer" are misclassified (AI-led interview invites/reminders, application acks,
#   a recruiter pitch). Real: 0 interviews, 0 offers, OAs only. outcomes is a DB view (not updatable); classifier fix waits for a fix session.
# NEW: crew agent regen-oa-hunter (~/.claude/agents) wired into /regen-start; OA-first ranking weight APPROVED -> top of NEXT_STEPS.
# OPEN: regen-engine MCP rejects calls ("2026-07-28 envelope" handshake mismatch); regen-bank works. inbox_record silently drops
#   items. User-only: OA due 12-06 09:00 UTC; a recruiter asked for sponsorship details; several no-truthful-answer questions parked.
# START: /regen-start (rebuild images first if code changed). Do NEXT_STEPS 12-01 queue item 1 first.

# Handoff: 11-30 STOP POINT (80% rule: 5-hour 81%, weekly 61%). STOPPED: gear N, claimed 0, cap 0, Role Keywords off,
#   whole deploy stack stopped (0 containers), host memory feed + cord watch stopped.
# Run 11-30 ~19:20-20:20 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): verified 688 -> 693 (+5 today). Host RAM held appliers at 1-2.
# SHIPPED + PUSHED: 862fa09 regen-engine stdio MCP proxies and switches to the container once the stack is up (a session
#   opened with the stack down read stale local data: 74 vs 688). 55d14d3 (Mechanic) "Select a country" failures get one
#   retry. 778329e (Mechanic) Ashby place search spells out the state ("CA" -> "California"). cf53c88 wrong submitted
#   answers: "Have you personally built/implemented X?" reads as a Fact Bank claim (agent/RAG were No), which/what/where
#   questions never get a bare Yes/No, a short saved place answer never fills a yes/no Q, "any other context" -> No.
#   484 tests, privacy clean. Appliers + answers run cf53c88; other services on 778329e-era images -> rebuild all at start.
# SUPPLY: Scout added 60 boards (storage/infra, trading peers, AI infra, robotics, startups); skill regen-supply now has a
#   standing mandate (>= 20 NEW boards per run, rotating channels). one defense board was added (should be removed).
#   Queue 496 waiting, mostly Ashby (cooldown).
# INBOX (Lookout): an early-career OA reopened - hiring assessments due 2026-12-06 09:00 UTC (USER). 21 confirmations,
#   7 rejections. One spurious "Engine" rejection to clean; one GH job blocked on an EEO select (decline).
# NEEDS THE USER: that OA (deadline 12-06); one YC job (apply dialog did not open); ~80 parked (cover letters/essays, hCaptcha,
#   work-auth human-only, skills not in Fact Bank); one "please double-check... Yes" select unfixed.
# NEXT START: /regen-start (rebuild all images); remove the defense board; watch agent/RAG Qs now answer Yes;
#   confirm the 4 "Select a country" jobs retried; re-open Ashby location parks.

# Handoff: 11-29 NIGHT STOP POINT (user: "shut the engine down now"; 5-hour ~76% then reset, weekly ~47%). STOPPED:
#   gear N, cap 0, Role Keywords off, whole deploy stack stopped (0 containers), host memory feed + cord watch stopped.
# Run 11-29 19:43-21:21 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): verified 688 (+7 today), 23 NEEDS YOU,
#   162 SKIPPED by the JD gate (citizenship / clearance / 5+ yrs / weak fit), 3 ERROR (form load timeouts).
# SHIPPED: 0b515d8 (force-draft truthfulness gate, degree/auth rules, supervisor boot grace) and 18f6897 (skill-checked
#   "years with <tool>" -> 0 when not in the Fact Bank, "a minimum two (2) years" yes/no, termination Q -> No, fixed-list
#   GH location selects via region_option, "authorized to work" -> "any employer"). 476 tests, privacy clean. Images
#   rebuilt on 18f6897 for applier/answers/supervisor; pipeline/api/desk/mcp still on the 7385056 image -> rebuild +
#   recreate all at next start.
# Limits seen: host RAM (~1-1.5 GB free) held the governor to 1 applier; supply thin (queue 172, 149 Ashby in cooldown,
#   23 elsewhere; 2-day GH/Lever scan found nothing new on a Sunday night).
# Next: retry the GH jobs parked on Location/Current Location (fix went live 20:15, their last retry was 20:08);
#   saved location/country answers from presets (Shadow, 11 patterns; broad "location" pattern: watch office-list Qs).
#   TODO: store option lists on NEEDS YOU rows; quiz/attention selects get pasted paragraphs (should pick an option).
#
# Handoff: 11-29 STOP POINT (user asked: clean stop, restart tomorrow; 5-hour ~55%, weekly ~36%). Engine STOPPED:
#   gear N, inbox+claimed 0, cap 0, Role Keywords off, whole deploy stack stopped (0 containers).
# Run 11-28 ~23:20 - 11-29 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): verified 681 (7 dated 11-28; +0 new).
#   Every Greenhouse fill parked on a select whose saved answer didn't match its options; Ashby in a bot-check cooldown.
# SHIPPED (this commit): pre-gate at discovery (gatecache.py; live 40 gated, 26 pass / 14 skip), select loop every
#   ~1 min decoupled from scans (hot 3 min / full ~12 min), cord_reply won't save "no truthful answer", CV uploads take
#   the tailored resume, Greenhouse select matching (leading Yes/No, decline synonyms, verify-stuck + re-pick, employer
#   -> Other + name, job-email consent checkbox). 472 tests. Images were built from the uncommitted tree before the
#   select fix: REBUILD before trusting containers.
# CREW (user 11-28): new regen-treasurer (budget: tokens/limits/mem/CPU/disk, skill regen-budget) and regen-shadow
#   (Shadow's aide: owns the whole parked backlog, all ages). All crew report to Captain (= supervisor). /regen-start now
#   wakes both MCPs, checks all 10 agents + skills, starts the host memory feed (host.json; VM can't see Windows RAM).
# ANSWERS: Clerk 33 + Shadow aide 7 saved (~49 jobs unblocked); bare "cv" answer removed from answers.json.
# NEEDS THE USER: one drive-radius select (options not Yes/No); 10 cover-letter uploads (5 companies); tool-years questions with no Fact Bank proof (Terraform/Puppet/Ansible/Go/Ruby, PCI, on-call);
#   quizzes/attention checks; 3 essays; 1 product-experience question; 1 human check.
# NEXT START: Docker Desktop -> /regen-start; rebuild + recreate on this commit (start.sh env + write probe); re-queue
#   the 6 GH jobs parked 11-28 23:41-23:51 + the Ashby CV-upload job; measure dispatch per
#   pass with the pre-gate. TODO: graduation-window options for past years; store option lists on NEEDS YOU rows.
#   Host RAM ~1.1-1.3 GB free holds the governor at 1-2 appliers: close Windows apps before starting.

# Handoff: 11-28 ~00:45 STOP POINT (user asked: mechanic fix, then stop; 5-hour usage ~35%, weekly 15%). Engine STOPPED:
#   gear N, inbox+claimed 0, cap 0, Role Keywords off. LEFT RUNNING: api, web, desk, postgres (desk queue at :3000/desk).
# Run 11-27 23:26 - 11-28 00:45 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): verified 672 -> 681 (+9);
#   7 dated 11-28. 493 waiting.
# SHIPPED + PUSHED: 9d8735b prune keeps captcha-walled ATS jobs (the 3-day wall deleted fresh Ashby finds every pass);
#   92bcd8d saved answers re-open their parked jobs: answers.save -> answers/retry/ mailbox -> the answers container's
#   one retry batch (MCP answer_save / cord replies only wrote batches/requeue.json, read by nothing in Docker); _retry
#   skips walled ATSs + Ashby while cooling; a 3rd stop re-opens once when the bank answers it later, the 4th is final.
#   166ddb9 (Mechanic) Greenhouse location autocomplete + option matching (decline variants, certify boxes, EEO decline,
#   degree-year selects). 455 tests pass, privacy clean. mcp/answers/pipeline run 92bcd8d; regen-applier:local is
#   BUILT from 166ddb9 but the appliers were NOT recreated on it (stack stopped).
# ANSWERS: Clerk saved ~86 Shadow answers. Captain audit: start date fixed to "Immediately" (no notice, per presets);
#   one-word patterns (location/school/degree/discipline/current location/ideal start date) anchored to whole labels
#   (the bank matches with re.search, "location" hit "relocation"); one unsupported tool-years Yes reset to No.
#   Backups: /data/workspace/answers_backup_1128.json, job_extra_backup_1128.json.
# Retry batch (27 GH/Lever): 8 submitted, 16 re-parked on filler gaps (now covered by 166ddb9, untested live),
#   2 failed (1 Lever CAPTCHA), 1 page timeout. Next pass chose 7 of 28 via the 3rd-stop rule.
# SUPPLY: still the bottleneck; queue = parked jobs only. Ashby cooldown ends 11-28 11:11 (autoclear off).
# NEEDS THE USER: ~196 CAPTCHA jobs at the desk; salary questions (draft override keeps them yours); human-check quizzes.
# NEXT START: /regen-start; recreate the appliers on the 166ddb9 image (start.sh env + write probe); then re-queue the
#   ~15 jobs parked on location / select questions (Greenhouse location + Ashby "Missing entry: Location") with
#   answer_queue._retry and watch the first live results of the Mechanic fix. After 11:11 Ashby reopens (5/pass).

# Handoff: 11-27 ~15:05 STOP POINT (80% 5-hour usage rule; weekly 8%). Engine STOPPED: gear N, inbox+claimed 0, cap 0,
#   Role Keywords off. LEFT RUNNING: api, web, desk, postgres (desk queue at :3000/desk; desk still on the 11-26 image).
# Run 11:03-15:00 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): 9 verified today (672 total), 505 waiting.
# SHIPPED + PUSHED: e256350/1e58189 full parked-question text + options in Workday, `engine shadow refresh [n]` (skips
#   queued jobs); e4bd4a5 efficiency: discovered events capped in memory (mcp 512m), scan back-off after 2 empty passes
#   (10 min), save_boards merges dead marks, governor host-memory hold (fleet/host.json, fed from the host while a
#   session runs), scout every 1 h. All engine containers on the e4bd4a5 image. 444 tests pass, privacy clean.
# SUPPLY: bottleneck all day. Ashby cooldown since 11-27 11:11 (24 h, autoclear off). Queue pruned 678 -> 543 (staffing
#   intermediary now in exclude_companies, duplicates); 507 Ashby + 36 others. Scout added 46 GH/Lever boards. 37 answerable
#   parked jobs retried as Shadow; ~43 cut-question jobs refreshed. Clerk saved ~125 Shadow answers.
# NEEDS THE USER: ~196 CAPTCHA jobs at the desk; references, home address, other languages, export-control/citizenship,
#   pronouns, phonetic name, Ruby/on-call years; Captain items awaiting OK: .wslconfig 8 GB cap, other projects' stopped
#   containers/images (~3.5 GB), old proofs/backups archive, desk on demand. Windows had ~1 GB free at peak.
# CHECK NEXT RUN: pipeline log shows "backing off"; dead-board count grows; needs_by_question rows carry options.
# NEXT START: /regen-start, then regen-captain (trust layer still first in NEXT_STEPS).

# Handoff: 11-26 ~14:50 STOP POINT (user asked: engine idle, supply-bound; weekly usage 89%). Engine STOPPED: gear N,
#   inbox+claimed 0, cap 0, Role Keywords off. LEFT RUNNING: api, web, desk, postgres (desk queue at :3000/desk).
# Run 11:02-14:50 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): 1 verified today by proof (663 total).
#   Outcomes now 7 interviews (+1 today), 9 OA, 1 offer, 290 rejections.
# FLEET: images rebuilt from HEAD (regen-applier 35401af5); containers had been on 4d6bd15 code without the desk queue.
#   LESSON: a bare `compose up` drops the start.sh env (mcp lost REGEN_MCP_WRITE, pipeline cap 60). Always recreate
#   with the scripts/start.sh env line + a regen-bank write probe (now in regen-fleet-health skill + captain file).
# CREW SKILLS (new, ~/.claude/skills): regen-supply (scout), regen-answers (clerk), regen-fleet-health (mechanic),
#   regen-inbox-outcomes (lookout), regen-docs-ship (scribe); tailor uses regen-resume. Each agent loads its skill first.
# Crew results: Lookout recorded 24/28 mails (2 may be rejections logged as confirmations; 1 follow-up needs the user;
#   names in the Lookout report, not here). Scout: harvest + SimplifyJobs feed, 50-name probe found 0 new boards; non-Ashby 162.
#   Clerk saved ~92 Shadow answers. User-only: export/ITAR, one arbitration agreement, one EEO question, essays, uploads.
# PROPOSED (not done): inbox_record returns {skipped:[{subject, reason}]}; Scout sources small US GH/Lever employers
#   from unwatched job-list feeds. Bottleneck unchanged: supply (inbox empty most of the run, 1 applier).
# NEXT START: /regen-start, then spawn regen-captain. NEXT_STEPS "11-25 queue" still leads (trust layer first).

# Handoff: 11-25 STOP POINT (80% usage rule, Captain). Engine STOPPED: gear N, inbox+claimed drained, cap 0, Role
#   Keywords off. LEFT RUNNING on purpose: api, web, desk, postgres (desk queue works without the engine; the user can
#   finish pre-filled CAPTCHA jobs at http://127.0.0.1:3000/desk). Appliers, pipeline, scout, supervisor etc. stopped.
# Run 19:22-20:10 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): 11 verified today.
# SHIPPED: 4d6bd15 (Mechanic) web-alive retired, reposync opt-in, pipeline _wait overlap, shared Ashby cooldown path,
#   cord id collision + file perms, needs_by_question full text/filter. 6eed3cb desk queue (pre-fill parked CAPTCHA jobs,
#   focus mode, auto-advance). Both PUSHED (origin/main == 6eed3cb; privacy scan clean, 436 tests pass).
# IMAGES: supervisor/mcp/pipeline run a 4d6bd15 image; api/desk/web carry the desk queue by HOT-COPY (web rebuilt).
#   The NEXT image rebuild must come from HEAD (6eed3cb or later).
# GITHUB: pushes report "2 of 2 required status checks are expected" (branch protection bypassed by an admin push?).
#   Investigate together with the CI flake (test_orchestrator tick test).
# CONFIG: Ashby autoclear OFF (/data/workspace/ashby_autoclear.json on=false, 11-25) so the 24 h cooldown holds after a
#   bot-check. REVIEW / turn back on 11-26. Today's Ashby: 1 submitted, 8 human-check, 3 failed (1 BOT-CHECK).
# Cord: all asks answered. User answered D.A. Davidson licensing/bond = No (by=user). Junk answer pattern "filled in the
#   desk ... press submit" removed from profile/answers.json (backup answers.json.bak-20261125-junkdesk).
# Docker prune done (user OK): 3.0 GB images + 3.8 GB build cache freed.
# Bottlenecks seen: (1) pipeline waited for every batch (fixed in 4d6bd15, verify passes now overlap); (2) non-Ashby
#   supply drained (~106 left, Scout probe saturated, harvest +38 boards); (3) memory: governor ceiling 1-3 appliers
#   on a 7.6 GiB Docker VM; (4) Claude usage: 15% -> 80% in ~45 min, mostly crew runs.
# NEXT START: /regen-start, then spawn regen-captain. Read docs/NEXT_STEPS.md "11-25 queue" first.

# 11-25 UPDATE (read first): the ALIVE revamp / `web-alive` (:3001) is RETIRED and removed (user decision); there is one
#   control room, `web` on :3000. START no longer brings up web-alive. `reposync` is OPT-IN (compose profile `sync`): a plain
#   `up` skips it and the supervisor no longer restarts it. For a GitHub sync run
#   `docker compose -f deploy/bank.compose.yml --profile sync up -d reposync` (public feed -> gh-pages, checked commits ->
#   bot/sync PR, eval-on-commit triggers; `python -m engine site --push` refreshes the feed by hand). Older entries below that
#   mention web-alive, ALIVE phases or docs/ALIVE_PLAN.md are history only.
# Handoff: 11-24 ~20:50 STOP POINT (80% usage rule). Stack STOPPED cleanly: gear N, inbox+claimed 0, cap 0, Role
# Keywords off, Shadow autopilot, `compose stop`, 0 containers.
# Run 19:43-20:45 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): 13 SUBMITTED today (651 verified). Supply-bound:
#   Ashby (541 queued) on cooldown until ~08:00 11-25; non-Ashby passes dispatched 1-3 jobs.
# SHIPPED + PUSHED (main): 09b3d4d Ignition (engine ignite / scripts/ignite.sh / MCP ignite, gear <= 3) + Claude cord
#   (engine/cord.py; Shadow abstains, supervisor problems, orchestrator dead letters -> asks; MCP cord_asks/cord_reply)
#   + `engine resume`; 7133e89 /cord page, GET /api/control/cord, POST /api/control/ignite (request file, supervisor
#   applies), Render demo route, README + wiki (db7c426). Images rebuilt through 7133e89; supervisor recreated.
# Agents: REGEN Captain (~/.claude/agents/regen-captain.md) + crew scout/clerk/mechanic/scribe/lookout/tailor. Main
#   session dispatches; Captain can't spawn crew itself (messages main `CREW <name>: task`).
# Clerk cleared 31 parked answers on 28 old jobs (outside Shadow's 48 h window). User gave facts 11-24 -> presets.json
#   (start immediately, no notice, OPT exp 2027-07-05 + STEM ext, 3 yrs Terraform/AWS, offers = "active interview
#   processes", platform-usage answers). Shadow memory has a stale "August" start date: retire it.
# NEXT IDEA: Shadow sweeps parked jobs older than 48 h itself (WINDOW_H). NEXT START: /regen-start (or
#   `sh scripts/ignite.sh`), then spawn regen-captain.

# Handoff: 11-23 ~21:15 STOP POINT (user asked). Stack STOPPED cleanly: gear N, inbox+claimed 0, cap 0, Role Keywords
# off, Shadow autopilot, `compose stop`, 0 containers. Shadow L2 TRIAL left ON (user's call; `shadow trial off` ends it).
# Run 20:05-21:12 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): 18 SUBMITTED (673 all time by URL, 638 verified
#   with proof). Supply-bound: inbox empty most of the run, 566 of 710 queued are Ashby (few per pass). User: gear 4 is
#   off the table (memory strain); speed comes from supply (harvest, parked answers), not more appliers.
# SHIPPED + PUSHED (main): 7ac98fb Shadow trial grant (thresholds unchanged, max L2, a violation revokes);
#   22ab540 Fuel rail: engine/orchestrator.py, the supervisor's single-writer dispatcher for background agents (hn,
#   outreach, outreach_gmail, learn, report_rate, boards_recheck, Shadow's retry/requeue) with leases, backoff retries,
#   daily budgets, ladder gating, dead letter, operator run/pause/resume as request files; /orchestrator default-theme
#   page + front-page part, GET/POST /api/control/orchestrator, MCP orchestrator_status, proxy dataset (Render live),
#   README row, CHANGELOG, wiki Fuel-rail page; 046f6c8 filler: background-check consent follows presets, "if Other,
#   add source" -> N/A, a human-only (honeypot) field parks the job (never filled, never worked around).
# Images rebuilt through 046f6c8 (applier); web rebuilt. Shadow answered 39 parked questions from presets.
# Open: on a phone the fuel-rail SVG labels are tiny; one application went out with a honeypot field filled before the
#   fix; ~480 parked are mostly CAPTCHAs for the user (desk).
# NEXT: `sh scripts/start.sh` -> wake MCPs -> gear 3 (never 4) -> ask Role Keywords -> cap -> check `engine orch`.

# Handoff: 11-22 ~19:55 STOP POINT (user: close at 70% usage). Stack STOPPED cleanly: gear N, inbox+claimed 0, cap 0,
# Role Keywords off, Shadow autopilot, `compose stop`, 0 containers. Supervisor Ashby auto-clear left ON (user's choice).
# Run 18:19-19:52 (gear 3, cap 4 = 150, keywords on, Shadow autopilot): 22 SUBMITTED (655 all time by URL).
# SHIPPED + PUSHED (main, CI green on de8977a): f18fe41 Greenhouse fields sharing a label are each filled (dedupe keys
#   on the control); de8977a Airtable shared views answer msgpack -> request JSON (newgrad feed reads again);
#   8432828 age / birth-date questions never drafted (decline); d8e8ece supervisor ashby_watch(): clears the Ashby
#   cooldown every minute while `supervise --ashby-autoclear on` (audited ashby_clear; captchas still park for the
#   user); 6cf0abd + 0f4271b work-authorization / visa STATUS question -> work_auth_status preset, not Yes.
#   Images rebuilt through d8e8ece; 6cf0abd was hot-copied only -> rebuild applier before next START.
# Shadow ladder: L1. test_n 21 (user answered 7 test-split Qs) but test precision 0.75 (missed a 24/7 on-call Q:
#   said No, user Yes). Thresholds untouched. L2 needs more user answers on test-split questions.
# Open: free-text cover letters are never written (parks); one Ashby form's start-date picker + location select did not
#   take the answers; Ashby captchas are frequent with auto-clear on (filled forms wait in the desk).
# NEXT: rebuild images -> `sh scripts/start.sh` -> wake MCPs -> gear 3 -> ask Role Keywords -> cap.

# Handoff: 11-21 ~23:20 STOP POINT (80% usage rule). Stack STOPPED cleanly: gear N, inbox+claimed 0, cap 0, Role
# Keywords off, Shadow calls 5, `compose stop`, 0 containers. Ashby cooldown watcher stopped.
# Run 22:41-23:18 (gear 3, cap 4 = 150, keywords on, Shadow autopilot, ASHBY_PER_PASS=5): 17 SUBMITTED (633 all time
#   by URL). Cooldown cleared 5x on the user's call (captchas re-arm it).
# IMAGES REBUILT at start (applier image carries e812142 language gate). LOCAL COMMITS (not pushed):
#   097628b Dockerfile libatomic1 (Playwright 1.65 node driver; base image dropped it, build failed exit 127);
#   a9aec33 START = `sh scripts/start.sh` (waits for api + regen-bank MCP) and regen-engine stdio MCP runs inside
#   deploy-pipeline-1 (scripts/mcp_stdio.py; local fallback); 44f209a relocation "Yes" vs an office list picks the
#   Bay Area office (hot-copied into appliers + pipeline; image NOT rebuilt -> rebuild applier before next START).
# User 11-21: Shadow decides every parked Q on autopilot, incl. ones the Fact Bank lacks (judgment Qs drafted from real
#   work; background/conduct Qs clean); still no invented skills, captchas, EEO beyond decline, defense employers.
# Open: one board repeats its "ever employed by us" question twice; the answer is now the option text but the 2nd copy
#   still failed "required" (filler fills one field per label). A defense-AI employer left parked. 5 captcha'd forms
#   are filled and waiting for the user (Ashby).
# NEXT: rebuild applier image -> `sh scripts/start.sh` -> wake regen-bank/regen-engine MCPs -> gear 3 -> ask Role Keywords -> cap.

# Handoff: 11-19 ~20:40 STOP POINT (user asked). Stack STOPPED cleanly: gear N, inbox+claimed 0, cap 0, Role Keywords
# off, Shadow calls 5, `compose stop`, 0 containers. Ashby cooldown file clear (re-armed 5x tonight; a watcher cleared it
# every minute on the user's call: stopped with the run).
# Run 19:12-20:38 (gear 3, cap 4 = 150, keywords on, Shadow autopilot, ASHBY_PER_PASS=5): 12 SUBMITTED today (614 all
#   time). Supply-bound: Ashby cooldowns + Workday (Reach) dominate the 1,233 queue; ~100 truthful JD skips.
# SHIPPED + PUSHED (main): 616dc79 Test drive = pipeline board (11 clickable stages, full output, live wire; tach/dyno
#   removed, new hero) + input screen (profanity/threats, SSN/card/password/key/bank numbers, non-resumes refused in
#   the browser and by /api/public/try 422). Render verified. e812142 fit gate: JDs requiring a spoken language the
#   user lacks are skipped (presets spoken_languages, default English) after a Spanish-speaking role was submitted.
# IMAGES NOT REBUILT: e812142 was hot-copied into pipeline/applier/scout only. REBUILD applier + pipeline + scout
#   before the next START, or new containers run the old gate.
# Shadow answered from presets: work auth (preset), notice 2 weeks, Mandarin No, cities any US / languages English,
#   based in US, immigration petition No, SJ location, within 50 mi of SF Yes. Ask the user: spoken languages beyond
#   English (set presets spoken_languages), Mandarin answer.
# Shadow ladder: level 1; L2 needs test_n 20 (has 15); L3 needs test_n 40 + live_answers 30 (has 10). User answers in
#   the /shadow training ground are the fast path; never lower thresholds.
# Still for the user: 5 CAPTCHA'd applications (2 Lever, 3 Ashby), forms filled in the desk. `engine fleet` KeyError 'role'
#   (supervisor.py:1100) is back. Filler still drafts resume blurbs into language/city/country fields (gate parks them).
# NEXT: rebuild images -> START -> gear 2/3 -> ask Role Keywords -> cap level.

# Handoff: 11-18 ~22:58 STOP POINT (user asked, after the resume-classifier work). Stack STOPPED cleanly: gear N,
# inbox+claimed 0, no apply/Chrome running, cap 0, Role Keywords off, Shadow calls, `compose stop`, 0 containers.
# Run 21:24-22:56 (gear 3, cap 4 = 150, keywords on, Shadow autopilot, ASHBY_PER_PASS=5): 20 SUBMITTED today
#   (569 all time). Memory-bound at 2-3 appliers. Ashby cooldown cleared twice on the user's call (bot-checks re-arm it).
# FIXED + PUSHED (main b3ca676, CI on push): Ashby yes/no buttons render upper-case ("YES"/"NO") -> filler matched
#   none, every Ashby yes/no question parked (b64153d; applier image rebuilt). Resume classifier for the Test drive
#   (engine/resume_nlp.py + apps/web/lib/resume-nlp.ts, /pipeline page, held-out benchmark): see CHANGELOG 11-18.
# Shadow answered ~13 parked questions from presets (location, employer, grad year, past-employer No, attestations).
# Still for the user: OPT expiry / sponsorship detail questions, spoken languages (not in the Fact Bank), Lever
#   human checks (filled, in the desk), one email-code timeout.
# Known filler gap: free-text fallback puts resume blurbs into demographic / language fields (gate parks them; fix next).
# NEXT: START -> gear 2/3 -> ask Role Keywords -> cap level.

# Handoff: 11-16 ~22:45 STOP POINT (user: stop at 80% or 23:00). Stack STOPPED cleanly: gear N, inbox+claimed 0, cap 0,
# Role Keywords off, Shadow calls 5, `compose stop`, 0 containers (checked twice).
# Run 21:06-22:40 (gear 3, cap 4 = 150, keywords on, Shadow autopilot, ASHBY_PER_PASS=5): 19 SUBMITTED, 57 truthful
#   skips, 27 parks, 7 failed, 3 airbag flags (3/company/day on true-talent x2; Snowflake immigration-status answer).
# Images REBUILT at start (applier/pipeline/scout carry 5a7fe26, f1563e4, 90b00b2); applier image rebuilt again with 9817e8f.
# LOCAL COMMIT 9817e8f (reposync PR): Greenhouse upload fields read their real label (was "Attach"); transcripts are
#   uploaded from profile/docs/ (transcript_undergrad.pdf = B.Tech RGPV, transcript_graduate.pdf = CSUF M.S.); other
#   required uploads park by name. Verkada retry was requeued but never ran before the stop: verify on the next run.
# Ashby: user cleared the cooldown 3x tonight (captchas: a startup 22:02, Goaly 22:23). Cooldown file currently cleared.
# Shadow: ~60 recurring Qs answered positively/from presets (user 11-16: opinion/rating/interest Qs -> most positive
#   option). Plaid rating -> "4 - Among the leaders"; Netic domain -> Infrastructure.
# TODO: Netic "When can you start a new role?" is a required Ashby field the filler misses (date picker?);
#   `engine fleet` crashes with KeyError 'role' (supervisor.py:1100, a heartbeat without role).
# Still parked for the user: Blockhouse trading-firm experience, a fintech's X-years experience Qs, arbitration/export Qs.

# Handoff: 11-15 ~23:08 STOP POINT (user asked). Stack STOPPED cleanly: gear N, inbox+claimed 0, cap 0, Role Keywords
# off, Shadow calls 5, `compose stop` (+ web/mcp stopped by hand: they came back once), 0 containers.
# Run 21:52-23:05 (gear 2->3, cap 2->4, keywords on, Shadow autopilot): 8 submitted today (one GenAI role
# SUBMITTED TWICE before the fix).
# LOCAL COMMITS (reposync PR): 5a7fe26 ensure_resume drops stale Fact Bank ids (RESUME UPLOAD FAILED on retries);
#   f1563e4 open_only (default on): no Workday/iCIMS/SmartRecruiters/JazzHR in scout/harvest/scan/queue (queue
#   2,244 -> 820); 90b00b2 claim_job (one claim per URL across appliers, no double submits) + Shadow agrees to
#   "I affirm" attestations (user: Shadow decides attestations on autopilot). All hot-copied; REBUILD the applier +
#   pipeline + scout images before the next start or new containers lack them.
# Ashby: REGEN_ASHBY_PER_PASS=5 this run (START line still says 1: pass 5 if the user wants it). Cooldown cleared once
#   on the user's call at 22:47; a captcha re-armed it at 22:57 (until 11-16 22:57). Clearing = user's call.
# Shadow: level 1 (test 15/20 for L2, precision 1.0, coverage 0.13). L3 needs test_n 40 + 30 live answers: more of the
#   user's own answers (/shadow training ground), never lower thresholds. 61 Shadow answers saved (answers.json
#   bak-20261115). Parked for the user: experience claims (4 jobs), a degree date, tenure, an employment
#   record, a side business, a quiz, wording, arbitration (several).
# User declined path: Claude does not create Workday accounts / store passwords.
# NEXT: rebuild images, START, gear 2/3, ask keywords, cap level. Supply = Ashby (cooldown-bound) + new GH/Lever.

# Handoff: 11-14 ~20:50 STOP POINT (80% of the 5-hour window). Stack STOPPED cleanly: gear N, inbox+claimed 0, cap 0,
# Role Keywords off, Shadow calls 5, `compose stop`, 0 containers. Run 19:10-20:45 (gear 3, cap 150, keywords on,
# Shadow autopilot): 0 submitted, 81 truthful JD skips, 2 parked, 4 errors. SUPPLY-BOUND: queue = Workday 1,277 (Reach,
# yours) + Ashby 673 (1/pass) + ~300 already tried; supply refill (newgrad/feed/boards) added little.
# SHIPPED + PUSHED (main e8c81e4, wiki ec61594, Render live, CI green):
#   Test drive (/test-drive): resume-driven ATS matching (engine/try_it.py + apps/web/lib/tryit.ts, rules via
#   scripts/try_rules.py): lane/years/level from the resume, profile gate, JD keywords scored on 36 fetched JDs;
#   an engineer's and a PM's resume now get different top 10s. Dyno hero, tach (fixed: one centre), stations,
#   match rings, disclaimer, sample resume. Front page: big "Test drive the engine" button (crankcase zoom +
#   direct-load fallback); phones scroll the front page. Next 16.4.0 -> 16.4.6 (build refused 16.4.0).
#   engine fleet KeyError fixed (governor.json skipped). Privacy scan: "figma" counts as a tool name.
# NEXT: START -> gear 2/3 -> ask Role Keywords -> cap level. Volume needs Workday sign-ins (Reach) or more open-ATS
#   supply; Ashby stays 1/pass. GitHub reports 3 Dependabot alerts on main (2 critical): look at them.

# Handoff: 11-13 ~23:30 STOP POINT (user asked). Stack STOPPED cleanly: gear N, inbox+claimed 0, cap 0, Role Keywords
# off, Shadow calls 5, `compose stop`, 0 containers, events end on a full line. 20 submitted today (536 -> ~556 all time).
# Images are current with every commit through 88379fb (pipeline/api/web-alive recreated; appliers recreate on start).
# NEXT: START -> gear 2/3 -> ask Role Keywords -> cap level. ALIVE: the 10-min DevTools CPU check in a tab the user
#   keeps visible, then the user's v2.0 ship call (remove NEXT_PUBLIC_ALIVE, retire the old home) before Track B.
#   Parked for the user: Judi Health non-compete, Veeam side business, Latitude human-check quiz, captchas.

# Handoff: 11-13 ~23:25 RUNNING (user: run until 80% of the Claude 5-hour window, then clean stop; keep building +
# applying). 17 submitted today. Since 22:50 (all local commits -> reposync PR):
#   8a970a7 GET /api/replay?since= + Replay uses it; events.read() lock (API threads doubled counts: 30 shown for 15).
#   (next) selector: 3 parks on one question = yours (Shadow's answers.json writes made dead-end parks re-run every pass).
#   0083d57 POST /api/try + /docs paste box. ALIVE checks: V9 wires PASS (14.9 s / 7.9 s), title PASS (60 ms).
#   Images rebuilt; pipeline + api + web-alive recreated (settings kept). Appliers pick up the new image as the
#   governor replaces them. Track A done except the 10-min DevTools CPU check (user's tab) and the v2.0 ship call.
# Supply note: queue = Workday 1,305 (yours) + Ashby 647 (1/pass) + jobgether Lever (captcha-walled); Greenhouse
#   fillable ~17 paced by 3/company/day. Volume is supply-bound, not speed-bound.

# Handoff: 11-13 ~22:50 RUNNING (user: "start the engine, keywords, Shadow autopilot, cap raised, apply as much as
# possible; update the revamp side by side"). Stack UP since 22:12: gear 3, cap 4 (150/day), Role Keywords ON, Shadow
# autopilot, MCP write on. Governor holds 1-3 appliers on memory (VM ~2-4.6 GB free; web-alive builds briefly shed one).
# Supply: newgrad + feed 3 + boards harvest/recheck run at start (64 dead boards back). Pass 1: 9 of 24 submitted
# (rest = truthful skips, Lever/Ashby captchas, parks); 15 submitted today at 22:45.
# CLEAN STOP when asked: gear N -> wait inbox+claimed 0 -> cap 0, keywords off, shadow calls 5 -> compose stop.
# DONE this session (all local commits -> reposync PR):
#   80e96a8 + d1e4713 ALIVE Phase 1b: beads on Write/Apply coils, portrait circuit < 600 px, dead piston code gone,
#     cap gauge re-reads /api/control/cap (local +1 drifted to 12 vs 6), trail docked under the flywheel.
#   f65d80e governor records a govern event only on a real change (free-MB numbers masked; it wrote one every 15 s).
#     Hot-copied into deploy-supervisor-1 + restarted; rebuild the applier image at a quiet moment.
#   7396a15 Phase 5 part 2: /docs (Use REGEN / Build on REGEN) + Garage > Docs; FIXED every drawer collapsing
#     (.alive-home > * { position: relative } beat .al-room-back { position: fixed }).
#   67fbe87 Phase 6: tab title "REGEN · N sent · M yours" + flywheel favicon.  479d252 Phase 4: "While you were
#     away" replay on /api/narration (36 s for 500 events at 1x; skip works).
#   Volume: domains.json exclude += lab tech/lead/operations (HP "Lab Tech Lead" was submitted; bak-20261113c).
#     answers.json: "How active are you in your job search?" -> Actively looking (shadow).
# NEXT: ALIVE open checks (V9 wires, 10-min CPU, title-within-2-s), GET /api/replay?since= at the next quiet applier-
#   image rebuild, then a v2.0 ship review with the user. Parked for the user: Judi Health non-compete, Veeam side
#   business, Latitude human-check quiz, 84.51 LGB wording, Lever/Ashby captchas.

# Handoff: 11-13 14:25 STOP POINT (user: everything off by 14:30). Stack STOPPED cleanly: gear N, inbox+claimed 0,
# cap 0, Role Keywords off, Shadow calls 5, `compose stop`, ledger ends on a full line. 6 submitted today.
# DONE since 14:10: Gearbox page (web :3000) has a Governor panel (ceiling/running/queue/target, memory/CPU/timeouts/
#   daily-cap gauges, reasons); /api/control/gearbox carries the snapshot; proxy dataset + lib/proxy.ts demo it.
#   Unpushed history rewritten (backup/pre-scrub-20261113) so no private employer name reaches GitHub; the old
#   flagged gauge-element blobs already on public main are pre-existing (CI --ci checks tree + new commits only).
# NEXT (user asked, not done): read README + wiki thoroughly and fix stale content (governor, titles, Airtable,
#   test count 378+), push bot/sync (force, rewritten) -> CI -> fast-forward main (`git push origin main`, POSIX
#   python shim on PATH), Render auto-deploys main: check https://regen-engine.onrender.com/gearbox. Then delete the
#   backup branch.

# Handoff: 11-13 ~14:10 RUNNING. START done; gear 3 -> 2 (7 appliers held the VM at 6.7/7.6 GB, a Page.goto
# timeout), cap 4 (150/day), Role Keywords ON, Shadow autopilot, MCP write on. Sources: boards harvest (+~170),
# recheck (10 back), scout (+373 boards), feed 51, newgrad 30 (Airtable fix 8573970: `urlWithParams =` layout).
# GOVERNOR (engine/governor.py): the supervisor re-judges the fleet ceiling EVERY pass from VM memory (measured
#   applier size, 2 GB reserve), CPU load (hold >70%, shed >95%), page/browser timeout share (last 30 min), the
#   daily cap, ramping +1 per 120 s and shedding -1 per 90 s (drain handshake). Gear = allowed range, supply = useful,
#   governor = safe. Snapshot: workspace/fleet/governor.json, `engine governor`; `supervisor` govern events on change.
#   Bench scenario scale_up_to_backlog now expects 1 create per pass. Pipeline container still on the pre-governor
#   image (recreate at a quiet moment; the Airtable fix was docker-cp'd into it).
# Volume: domains.json (bak-20261113): + associate/junior/graduate, UI/UX/graphics/growth/search/API/distributed/
#   storage/observability/web3/evals/platform/payments/data-infra engineers; quality/test titles software-only
#   (bare Quality/Test Engineer, supplier/shift QA, hardware systems test, client/customer support out).

# Handoff: 11-12 ~20:00 STOP POINT (user asked). Stack STOPPED cleanly: gear N, inbox+claimed 0, cap 0, Role Keywords
# off, Shadow calls 5, `compose stop`, volumes kept; events end on a full line, no tmp. All images built with cfdc07a.
# Run 18:40-20:00 (gear 3, cap 150, keywords on, keywords_ab now OFF, Shadow autopilot): 44 submitted. Confirmation
# mails go to a Gmail label by the user's own filter (not the inbox): check there, not the inbox.
# DONE: resume vocabulary noise fix + awards/publications + JD-relevant page fill (8bd4750); forward-deployed solutions
#   title (e2d01c2); rejection reason + level-aware selection (0de82a8); sponsorship NOW-only answers from the derived
#   preset + regression test (db27c54, 31728cc); text proofs, no screenshots, proof_file() accepts .txt for old .png
#   paths (2520be3, e00f11e); proof/ 450 MB -> 2.3 MB (non-submission screenshots deleted, submission ones converted to
#   .txt); inbox catches AI-led / video interview invites and short punctuated employer names (cfdc07a).
#   Volume: Fact Bank contact + teaching dates, domains.json widened then tightened (bak-20261112), unsure 3 / 0.3.
# NEXT: START -> gear 2/3 -> ask keywords on/off -> backfill reasons for old rejections via IMAP -> ALIVE Phase 1b.

# Handoff: 11-12 ~00:10 STOP POINT (80% of the Claude 5-hour limit). Stack STOPPED cleanly: gear N, inbox + claimed 0,
# cap 0, Role Keywords off, Shadow calls 5, `compose stop`, volumes kept. 6 submitted 11-11. Scout added +70 boards.
# ALIVE: plan proofread as one system (565e148); Phase 1b started: drivetrain parts open their rooms (65919be).
# NEXT: START -> gear 2 -> (A/B on: keywords decided per posting) -> CLEANUP pass (memory cleanup-every-session: dead
# piston code Cylinder/Chip/ghost layout, old proofs/resumes/logs/.bak files, Gmail clutter; confirm each new
# category) -> rest of Phase 1b (beads on coils, trail under flywheel, mobile circuit, V9 on wires, CPU check).

# Handoff: 11-11 ~23:58. Stack UP: gear 2, cap level 2 (50/day, user), Shadow AUTOPILOT + Role Keywords ON (user;
# the keywords A/B is still on and decides per posting). New container `scout` (engine/discovery/scout.py, every 3 h:
# GitHub job lists, public job APIs, new employer names probed; `engine scout --report`); round 1 = +70 boards.
# Shadow fix 89fd49d (abstains on form helper text); bad answers.json entry removed (bak-20261111).
# ALIVE (web-alive :3001 ONLY; web :3000 untouched): Phase 2 seat/captions a9bb909, Phase 3 trail+proof a3b696f,
# Phase 5 part 1 rooms b8341a1, scroll fix + pulse strip 6c676b3, ELECTRIC DRIVETRAIN 83a61b3 (user rejected the
# piston radial; picked concept A). NEXT SESSION FIRST: full proofread of docs/ALIVE_PLAN.md as one integrated system
# (§0 north star, §0a drivetrain), re-map Phases 3-6 + Track B onto the circuit, then continue. CLEAN STOP also: cap 0,
# keywords off, shadow calls 5.
# Supply note: queue is mostly Workday (yours) + Ashby (cooldown after a bot check); fillable = Greenhouse/Rippling.

# Handoff: 11-10 ~22:30 STOP POINT (user, near 80% of the Claude 5-hour limit). Stack STOPPED cleanly: gear N,
# inbox + claimed 0, Role Keywords off, cap level 0, Shadow calls 5, `compose stop`, volumes kept; events end on a full
# line. The Role Keywords A/B (keywords_ab) stays ON across runs by design. 7 verified submissions today.
# UI SPLIT (3e61434): `web` (:3000) is back on the released v1.x home (NEXT_PUBLIC_ALIVE=0); the ALIVE revamp runs in
#   its own `web-alive` container on http://127.0.0.1:3001 (regen-web-alive:local, ALIVE=1). API CORS allows both;
#   supervisor DECLARED has web-alive. All images are built with today's commits.
# START: the START command below brings up web-alive too; then `docker port deploy-api-1`, gear 2, and (A/B on) tell
#   the user the per-run Role Keywords question is decided per posting by the A/B.
# NEXT: ALIVE Phase 1's open check (10 min live flow + DevTools CPU < 15%, in a tab the user keeps visible: the
#   app's Browser pane hides when Claude's turn ends), then Phase 2 (Shadow co-driver). Build revamp work into
#   web-alive only: `compose build web-alive` + `up -d --no-deps --force-recreate web-alive`.
# Local commits since the last push: 6cd1ab6..3e61434 + this handoff -> reposync PR.

# 11-10 ~21:35: ALIVE PHASE 1 BUILT (5683029): the living engine home at http://127.0.0.1:3000/ (NEXT_PUBLIC_ALIVE=1 in
#   bank.compose.yml; set "0" + rebuild web to roll back). V9 pass (cold 18 s / warm 4 s), 375 px pass, reduced
#   motion rules loaded. Open: the 10-min live-flow/CPU check row in docs/bench/alive.md; then Phase 2 (Shadow
#   co-driver). Gotcha: CSS class names are global; the old home's .crank/.piston animate anything with those names.
# 11-10 ~21:10: ALIVE PHASE 0 DONE (5328097): typed events + Signal SSE + /api/signals, emitters (apply_start, shadow
#   abstain + conf, problem lights), engine/live/replay.py (`engine replay`), apps/web/lib/spine.ts folded in
#   useEngine().alive, scripts/bench_alive.py (V6/V7/V8/S1 pass; docs/bench/alive.md row). All containers on the new
#   image. NEXT: ALIVE Phase 1 (the living engine home), docs/ALIVE_PLAN.md §5.
# Handoff: 11-10. Stack UP (gear 2, Role Keywords ON and cap level 2 = 50/day, both by the user's choice for this run).
# §3 skip_unsure built (targeting.unsure() called from batch.build(); thresholds unsure_min_terms 5 / unsure_min_share
#   0.4 in profile/targeting.json). §3 A/B built: keywords_ab (targeting.json, off) -> URL hash picks the arm, logged as
#   ab_arm; `engine report ab` hides rates until 150 per arm. CLEAN STOP also runs `engine cap 0`.
# REVAMP READINESS (11-10): §5a API routes built + tested (61663ec): /control/keywords|cap|targeting, /report/rate|
#   funnel|ab, POST /outreach/sent (only public POST /try left, for Phase 5). openapi.json (56 paths) + api.d.ts
#   regenerated, `npm run typecheck` clean, 348 tests pass. All images rebuilt; api, pipeline and appliers recreated.
#   ~21:00 the user switched keywords_ab ON: NEXT_STEPS §9 is ALL TICKED -> next session starts ALIVE Phase 0
#   (docs/ALIVE_PLAN.md §5). The A/B stays on across runs (a clean stop does NOT turn it off; the per-run keywords
#   question no longer decides while it is on). `engine report ab` shows only counts until 150 per arm.

# CAP SWITCH (user 11-09): `python -m engine cap [0|1|2|3|4|up|down]` = 15 / 25 / 50 / 100 / 150 per day, stored as
# cap_level in profile/targeting.json and read live. Every start begins at level 0; a clean stop runs `engine cap 0`.
# Handoff: 11-09 ~22:40 STOP POINT. Stack STOPPED cleanly at ~75% of the Claude 5-hour limit (gear N, inbox +
# claimed 0, Role Keywords OFF, Shadow back to `calls`, `compose stop`, volumes kept; events end on a full line, no
# tmp files). Images ALREADY rebuilt with c7c2a36: the next START runs the targeting cap.
# §3 DECIDED by the user ("use the defaults"): engine/targeting.py + profile/targeting.json (file optional; defaults
#   daily_cap 15, tier_first on, skip_unsure on, keywords_ab off, ab_per_arm 150). select() stops at the cap
#   (submitted + in flight) and orders tier1 / sponsors first, then freshest. REGEN_MAX_PER_DAY stays the runner backstop.
#   STILL TO BUILD: skip_unsure in the fit gate; Role Keywords A/B by URL hash (log the arm in the resume event, then
#   keywords_ab on; read only after 150 per arm). Expect ~15 submits/day now: that is the decision, not a fault.
# Then the leftovers: §4 referral list proposal, §2 unlabeled-reply recall, §5 weekly Shadow precision in wiki Metrics.
# Local, not pushed: regen-engine 9c02261, 5b960ed, 1765547, c7c2a36 + this (reposync PR); wiki ba32158.

# Handoff: 11-09 ~21:55. Stack is UP (started ~21:33 after `compose build`), gear 2, Role Keywords ON and Shadow
# AUTOPILOT for this run (both by the user's choice; the §5 never-answer list still parks work authorization,
# sponsorship, attestation, criminal history and salary questions for the user). Images rebuilt with 9c02261;
# supervisor/pipeline/applier recreated on it. CLEAN STOP: gear N, wait for inbox + claimed 0, `engine keywords off`,
# `engine shadow calls 5` (the default), `compose stop`, verify, write this block.
# Done tonight: §4 (9c02261): daily run writes `outreach 7`; `engine outreach sent <company> [role]` logs a note the
#   user sent (event outreach_sent); `report funnel` splits outreach sent / drafted / none. 13 drafts in
#   workspace/outreach/drafts.json (3 tier 1, 9 tier 2, 1 startup), nothing sent.
#   §6 (5b960ed): `python -m engine try resume.pdf|.txt` (engine/try_it.py): 2 s on a clean python:3.12-slim; README
#   tip; wiki Running ba32158 committed locally, NOT pushed.
# Left before ALIVE: §3 (USER DECIDES: daily cap, tier1/sponsors first then freshest, skip unsure fits, Role Keywords
#   A/B by URL hash), §4 referral list proposal, §2 unlabeled-reply recall, §5 weekly Shadow precision in wiki Metrics.
# Rate: 446 verified, 1 OA, 0 interviews (0.2 per 100). Tests 337 pass.

# Handoff: 11-09 ~16:50 STOP POINT. Stack STOPPED cleanly at ~77% of the Claude 5-hour limit (gear N, inbox +
# claimed 0, Role Keywords switched OFF, `compose stop`, volumes kept; events end on a full line). Shadow mode = calls.
# Image regen-applier:local is NOT rebuilt with 93a13d9/58600ff: run `docker compose -f deploy/bank.compose.yml build`
# before START, or the containers lack `engine keywords`, `report rate/funnel` and the §5 never-answer list.
# The user wants ALL NEXT_STEPS §9 items done so v2.0 ALIVE can start; still open, in this order:
#  §4 outreach: add `outreach 7` to the daily run (supervisor already runs HN outreach daily) + a way for the user to
#     mark a note SENT (event `outreach_sent`), and show "applied + outreach" in `report funnel`.
#  §3 targeting: USER DECIDES. Evidence: 443 verified, 1 OA, 0 interviews (0.2 per 100); no split differs. Propose a
#     daily cap (10-15), tier1/sponsors first then freshest, skip unsure fits, and the Role Keywords on/off experiment
#     by URL hash (state the per-arm sample size up front). Settings go in presets/config, not code.
#  §6 quick start: `python -m engine try resume.pdf` (no DB, no applying): read resume, scan sample boards, fit gate,
#     top 10 roles with reasons; stdlib + one optional dep; time it on a clean machine, write it in wiki Running.
#  Small leftovers: §2 recall on unlabeled replies (IMAP pass); §5 weekly Shadow precision row in wiki Metrics.
# Run 11-09 16:02-16:48 (gear 3, Role Keywords ON by the user's choice): 479 submitted total (+20 this run).

# Handoff: 11-09 ~16:30. Stack is UP (started 16:02), gear 3 at the user's request ("apply as much as possible"),
# Role Keywords ON for this run (user's choice). Shut down cleanly at 80% of the Claude 5-hour limit.
# NEXT SESSION, in this order:
# (0) Read docs/NEXT_STEPS.md FIRST (its "Progress" block says where we are: §1 done, next is §2).
# (1) START command below, `docker port deploy-api-1`, shift to gear 2 (3 if the user asks), `fleet`.
# (2) ASK THE USER: "Role Keywords on or off for this run?" then
#     `MSYS_NO_PATHCONV=1 docker exec -u 10001 deploy-pipeline-1 python -m engine keywords on|off`. Never on unasked.
# (3) `python -m engine report rate` (the interview rate), outreach drafts + Needs you, then the next NEXT_STEPS item.
# CLEAN STOP: gear N, wait for inbox + claimed 0, `engine keywords off`, `engine cap 0`, `compose stop`, verify, write this file.
# v2.0 ALIVE stays ON HOLD until NEXT_STEPS §9 is all ticked. The user wants the next steps finished first.

## Done 11-09
- NEXT_STEPS §1.1 (38af39a): Role Keywords off by default; per-run switch `engine keywords on|off`
  (workspace/keywords.json, read live by every container; REGEN_JD_KEYWORDS=0/1 wins); build() prints the line only
  while on; guard tests tests/test_truth_claims.py. README "Never bluffs" row carries a one-clause note.
- NEXT_STEPS §1.2 (a1df575): `engine report rate` (engine/feedback/funnel.py: wilson(), verified(), outcomes(),
  rate()). First reading: 426 verified, 5 OAs, 0 interviews = 1.2 per 100 (95% interval 0.5 to 2.7). README stats row
  + wiki Metrics show it. Wiki Metrics edit is committed locally in ../regen-engine.wiki, NOT pushed (ask the user).
- Tests 310 pass. Image rebuilt with a1df575; the running pipeline still runs the older image (Role Keywords on by
  default there, the same as the switch being on). The next `up -d` recreates the containers on the new image.
- Mail since 11-07: 14 rejections, 4 confirmations, no OA / interview. 9 outreach drafts ready (2 tier 1, 7 tier 2)
  in workspace/outreach/drafts.json: nothing sent, the user sends.
- Bot PR 31 is merged. Local commits f4a4359 and earlier + today's two -> reposync PR.

## Done 11-09 (later)
- §2 report (`engine report funnel`). Hand-check found the "5 OAs" were ONE employer's mail tied to 6 roles; fixed:
  1 OA in 443 = 0.2 per 100, no split stands out. README + wiki corrected. The resume event now logs ats / posted / keywords_on. Tests 312 pass.

## Next
- §2 remainder: the labeler hand-check (see NEXT_STEPS Progress). Then §3: show the user the tier evidence.
- (done) §2: `engine report funnel` on top of funnel.py: sent -> any reply -> OA -> interview -> offer, split by lane, ATS,
  employer tier, hours from posting to submit, Role Keywords on/off (resume event `jd_keywords`), answered_by,
  outreach; Wilson interval on every rate, "not significant" said plainly. Then the labeler hand-check (30 random
  labeled mails + every unlabeled reply of the last 30 days) with precision / recall in wiki Metrics.
- `engine learn` "By ats" table groups by URL substring and puts almost everything under one ATS: use the job's
  `ats` field in the funnel instead.
- Shadow is still in `autopilot` in the volume; §5 (decided: default `calls`) is not done yet.

# Handoff: 11-07 ~23:45. Stack is STOPPED cleanly (gear N, inbox + claimed 0, `compose stop`, volumes kept).
# Verified after stop: no temp files, events.jsonl ends on a full line, queue/gear/answers/presets JSON whole.
# NEXT SESSION, in this order (changed 11-07 by the user; follow strictly):
# (0) Read docs/NEXT_STEPS.md FIRST. It overrides this order until its §9 exit criteria are all met.
# (1) START command below, `docker port deploy-api-1`, shift to gear 2, `fleet_status`
# (a "Gmail tab" warning right after start is a race; IMAP codes run in the supervisor). Close bot PR 31 if empty.
# (2) NEXT_STEPS session routine: funnel numbers since last session, outreach drafts + Needs you, then ONE item
# from the lowest unfinished section. First item: §1.1, user chose (a): flag default off + guard test. Then §5 (decided:
# default `calls`, autopilot kept on demand, brain kept). See NEXT_STEPS "Decisions". Never delete features.
# v2.0 ALIVE (docs/ALIVE_PLAN.md) is ON HOLD; do not start Phase 0. Stop cleanly at 80% of the 5-hour limit.

## Prep for docs/NEXT_STEPS.md (read 11-07, so the next session starts without re-reading code)
- §1.1 Role Keywords: engine/tailoring/keywords.py (flag `REGEN_JD_KEYWORDS`, default **on**, line 73); printed in
  engine/tailoring/resume.py:168 from `spec["jd_keywords"]`. `validate()` (resume.py:112) checks skill_text, roles,
  facts, fact_pick, projects, skills, **not jd_keywords** -> the README "Never bluffs" row (README.md:31) is untrue
  today. Ask the user (a) default off or (b) reword README + wiki Tailoring / Truthfulness-and-Safety + CODING_STANDARDS
  §1.1; recommend (a). Guard test: validate() covers every PDF text block, or README wording matches the flag default.
- §1.2: README stats row is README.md:40 ("applications sent with proof"); wiki page Metrics.md.
- §2 funnel: `report` is an inline function in engine/__main__.py (cmd at line 171); `feedback` = engine/feedback/
  rejections.py; inbox/learn = engine/feedback/inbox.py; outcome events in engine/feedback/events.py. No Wilson helper
  in engine/ yet (fit-gate learner has the "not significant" wording to reuse). Outcome data stays out of git.
- §4: `outreach` = engine/outreach.py (MCP tool `outreach_drafts`). §5: engine/shadow.py MODES line 24, mode is
  `autopilot` now; never-answer list lives in shadow_brain.py:379 (+ override.blocked): extend + test in
  tests/test_shadow_brain.py. Mode change needs the user's yes.
- §7 sizes: runner.py 1,886 lines; 98 `except Exception` in engine/. §8 needs user decisions (HANDOFF location,
  CHANGELOG trim, old author email in history: tell, never rewrite).

## Done 11-07 night
- Restarted after the Docker shutdown; reposync recreated; gear 2; supervisor scaled 1 -> 3 appliers on demand.
- Run 22:42-23:42: 1 submitted, 13 NEEDS YOU (11 answered_by shadow, parked again), 27 skipped (fit gate).
  Supply-limited: later passes found nothing selectable. Pass 1: parked: a lending employer (location / familiarity), a robotics role
  (robotics "2+ yrs controls", honest no), one human verification (yours).
- v2.0 ALIVE plan written (docs/ALIVE_PLAN.md + wiki Revamp-v2); README cut to essentials pointing at the wiki.

# Handoff: 11-07 ~14:10. Stack is STOPPED. Docker Desktop was paused, then shut down, which SIGKILLed every container
# (exit 137; postgres exited cleanly). Checked afterwards: claimed 0, inbox 0, no temp files, every JSON whole, the
# event log ends on a complete line. gear.json set to N in the volume (backup gear.json.bak-20261107).
# Next start: the START command below, then `docker port deploy-api-1`, then shift to gear 2. Recreate reposync too
# (`compose up -d --no-deps --force-recreate reposync`): it ran the old feed check, which blocked the public feed on
# the words "remote" and "engine" (both now common words, commit below).
# Local commits 5f54c38 (feed airbag "remote") + 8e31ab7 (Shadow brain) -> reposync PR. Wiki 62983f0 pushed.

## Done 11-07
- Shadow brain (engine/shadow_brain.py): five strategies (bank, memory, TF-IDF neighbour, engine, yes/no), confidence
  = raw x per-(strategy, question type) Beta reliability, shape check, noisy-OR voting, abstains below tau. Trained and
  tested on the user's own answers (fixed 80/20 split, leave-one-out tuning, wrong costs 3x); hourly retrain in the
  answers tick; live feedback per strategy. First runs: test precision 0.60 -> 0.80, coverage 0.26, 0 violations.
- Ownership ladder L0-L5 + "nested agents" and the agent graph (engine/agents.py); actions run only when earned;
  supervisor takes Shadow's applier balance at L3. Shadow is at L1 (L2 needs 20 held-out at 0.90; has 19 at 0.80).
- Mode `autopilot` (set 11-07 at the user's request): inline answers, parked jobs picked up at once, no calls.
- /shadow: vision map, agent graph, how Shadow decides, training ground; front-page popup shows level + test score.
- Shutdown rule is now 80% of the Claude 5-hour limit (user, 11-07).
- Run 11:20-13:15: 1 submitted, 14 NEEDS YOU (mostly last night's Shadow retries parking again -> yours by rule),
  54 skipped (fit gate: 5+ yrs, citizenship, C#). Supply-limited: 0 of ~2,040 queued selectable, Ashby cooling down.

## Next
- Title filter let "Maintenance Tech Lead" through as backend (reach list only): tighten.
- Engine yes/no policy matched the user's own answers only ~35% ("N years of X"): consider bank-first for those.
- Parked for the user: employer-familiarity questions (one streaming employer, 6 roles; one lending employer), a
  distributed-systems self-rating, a robotics role's "2+ years" questions (tried 6x since 11-03), a CST/EST residence
  question (honest No from the home-city preset), one human verification.

# Handoff: 11-06 ~23:45. Stack is STOPPED cleanly (gear N, inbox + claimed drained, `compose stop`, volumes kept).
# On start: shift to gear 2. Shadow mode is "calls" (ring 5 min). main = pushed (Shadow commits 2a93985..892b121).

## Done 11-06
- Shadow (engine/shadow.py, wiki/Shadow): a parked job rings call 1, call 2, then Shadow retries it as the user.
  Shadow recommends at call 1, remembers (profile/shadow_memory.json + answer bank), learns from the ledger every
  5 min; your answers win. answered_by on every application; supervisor heartbeat `shadow`. /shadow page.
- The gate treats Shadow as the user (answers.save by="shadow"; legal answers job-scoped; EEO decline-only).
- Answer fixes: hereby certify, permanent address, start quarter/year, how-heard nearest option, gapped salary
  bands, HTML-escaped Greenhouse pay ranges. Front page: Desk/Shadow popups show live figures (no placeholder dot).
- Run 20:20-23:40: 11 submitted (7 + 3 engine + 1 Shadow), 28 jobs picked up by Shadow; most Shadow retries parked
  again on questions it could not settle truthfully, or hit Lever CAPTCHAs.

## Next
- Look at the Shadow retries that parked again (answered_by shadow, NEEDS YOU): which questions, and whether presets
  or Fact Bank entries would settle them truthfully.
- Desk: ~8 Lever CAPTCHA jobs from tonight (6 employers) are filled and wait for the user's click. Shadow never touches CAPTCHAs (hard rule).

# Handoff: 11-06 ~00:30. Stack is STOPPED cleanly (gear N, inbox + claimed drained, `compose stop`, volumes kept).
# On start: shift to gear 2. Local commits on main -> reposync PR.

## Done 11-05
- Resume builder (763a7ec, d7ba762): dense one page filled from a ranked reserve of Fact Bank bullets; 2-line summary;
  every JD keyword the page lacks goes on a "Role Keywords" line (keywords.py, uncapped, JD spelling kept).
- Fact Bank "variants": 91 one-line wordings of 42 facts, each leading with a different angle; tailor ranks them per
  JD, resume.fit prints the first that fits one line. role_prefix adds the teaching role. Backup fact_bank.json.bak-20261105.
- Feedback loop: resume.qa gate (pages, fill, wrapped bullets, duplicates); selftest.py hourly over recent JDs
  (batch holds if most fail; 7/8 pass at the start); learn.py weights wordings by OA/interview vs rejection outcomes.
- Title filter: software, AI and CS-related hardware only (no sales/solutions/support/analyst); domains.json in the
  volume (.bak-20261105); answer retries go through the filter too (cc74d85).
- 16 bank answers from presets (answers.json.bak-20261105). Run 21:00-00:30: 26 submitted, 76 NEEDS YOU, 76 skipped.

## Next
- Pending user: employer-familiarity questions (5 roles at one streaming employer), a past-employer confidentiality
  affirmation, a new-grad "<1 year experience" question, a distributed-systems rating, a W2 hourly rate, a human
  verification question, a motor/controls experience question; desk hCaptcha tick; one Ashby bot-check.
- Filler gaps: required cover-letter FILE upload; resume upload failed on two employers' forms.
- The appliers were not recreated on the newest image (only the pipeline/answers were): fine, tailoring runs in the pipeline.

# Handoff: 11-03 ~22:05. Stack is STOPPED (user: shut it down now): gear N, 4 batches were still claimed (supervisor
# requeues them on start), `compose stop`, volumes kept. On start: shift to gear 2. Local commits on main -> reposync PR.

## Done 11-03
- Tests 272 pass; all images rebuilt; /desk verified: the desk embeds and connects with no password prompt after
  the CSP fix (frame-src now allows the noVNC origin, next.config.mjs).
- Reposync was blocked by the privacy scan: handoff text named the user's city and employers. Scrubbed and squashed
  into the unpushed handoff commit. Rule: handoffs never name employers or the city (the scan also flags substrings,
  e.g. a CSS property containing a denylisted company name).
- 8 bank answers drafted from presets (answers.json.bak-20261103); 20 parked jobs requeued via answer_queue._retry
  (run with -e PYTHONPATH=/app -w /data/workspace). The local regen-engine MCP has writes OFF: edit answers.json
  in the volume instead.
- A "real V8" front engine was built and REJECTED by the user (pistons not joined to rods, cylinders overlapping,
  untidy). It was removed (commit dropped, never pushed); the earlier radial engine is live again.

## Next (front engine, the user's words: "the earlier version was good")
- Keep the earlier engine (apps/web/app/page.tsx, radial). Only fix: Desk and Gearbox must be clearly separate.
  Cause: 8 cylinders on a circle put cylinder 5 (Desk) at 90 deg, straight down, on the gearbox at GBX (600, 696).
  Smallest fix: rotate the ring by half a step (ang(i) = -90 + 22.5 + i*45) so no cylinder points straight down,
  or move the gearbox off the bottom axis; then check the Desk label and the Gearbox label do not touch (screenshot).
- Only if the user asks again for a V8: their picture is 4 cylinders on the left and 4 on the right, each bank in a
  straight row (left-right-left-right firing), pistons visibly joined to their rods, no cylinder overlapping another.
- Desk: the 9-10 YC fills listed on /desk are stale (the desk holds 1 tab); re-request them before telling the user to
  tick hCaptcha. Human checks waiting: ~189 (Ashby clicks, Lever CAPTCHAs). Deemed-export questions need the user.
- The user wants a warning near 90% of the 5-hour limit (get_usage); this session stopped at ~88%.

# Handoff: 11-02 ~22:40. Stack is STOPPED mid-batch (gear N, not drained; volumes kept). Local commits -> reposync PR.

## Done 11-02
- Started at gear 3, REGEN_MAX_PER_DAY=250 / REGEN_MAX=250 (6 appliers). Run 22:11-22:40: 0 submitted, 15 NEEDS YOU,
  27 skipped, 1 failed. Stopped early: the user's Claude session limit, not the machine.
- 9 parked questions answered from presets (relocation Yes, Master's / Computer Science, home city, no accommodation,
  essential functions Yes); backup answers.json.bak-20261102. Retry batch answers_20261102_221144 (16 jobs).
- Mail since 11-01: 8 confirmations, 10 rejections, no OA / interview.
- Commit 2ed8d6e: /desk page (apps/web/app/desk/page.tsx): the desk noVNC inline via the password-carrying
  /api/reach/desk `open` link (the user never types the VNC password; the password itself stays, it keeps other web
  pages off ws://127.0.0.1:6080), plus every hCaptcha / Lever CAPTCHA / Ashby human-click job with Open posting /
  Mark submitted / Skip. New POST /api/human/mark (records SUBMITTED / SKIPPED "by you"). Status text points to
  http://127.0.0.1:3000/desk. Front page: 8 cylinders, V8 firing order.
- CAPTCHA bypass was asked for and declined: human checks stay the user's (now on /desk).

## Next
- NOT BUILT OR TESTED: run tests, `compose build`, recreate api + web (appliers + pipeline when claimed is 0), open
  /desk in the browser: iframe connects, Mark submitted removes the row, the front-page engine renders 8 cylinders.
- On start: shift to gear 2 (gear 3 if the user asks). 5 claimed + 4 inbox run batches were left: check the
  supervisor requeues the claimed ones.
- The desk lost its 9 YC fills (names on /desk): re-request them (runner.ensure_resume + workday.request; run from
  /data/workspace, paths are relative).
- Pending user: 7 employer-specific questions (product familiarity, travel, AI opinion, ratings, a transcript upload,
  attention checks); see /needs.

# Handoff: 11-01 ~22:45. Stack is DOWN (gear N, drained, compose stop, volumes kept). Local commits on main -> reposync PR.

## Done 11-01
- Gmail review -> lessons: OPT/CPT sponsorship rejection wording (inbox), "does not engage in sponsorship" JDs (fit
  gate), bilingual / implementation-specialist / technical-consultant / sales-engineer titles are non-engineering.
  Two no-sponsor employers added to the volume's domains.json (names stay out of the repo).
- YC "US citizen/visa only" roles are dropped at discovery (33 of 40 queued YC roles); portal "Will sponsor" and
  venture-portal jobs get priority boosts.
- Filler: YC pages load on domcontentloaded (networkidle hung the desk), numeric/decimal range buckets (years, GPA),
  "(XX)" abbreviations match bare options. 10+ bank answers (backup answers.json.bak-20261101).
- Run 21:20-22:40: 7 submitted. Stuck: 19 parked questions, 19 JD-gated, 6 desk hCaptcha, 5 Lever CAPTCHAs.

## Next
- On start: shift to gear 2. The desk lost its filled YC tabs on stop (Drillbit, Legion Health, GhostEye, Evidence,
  Reframe): re-request them (`engine batch <name> <id>` then workday.request), then tell the user to tick hCaptcha.
- Never recreate the desk while it holds filled tabs.
- Throughput: parked questions are the bottleneck; ask the user for the repeating ones early in the session.
- Pending user: Sezzle transcript upload; Plaid AI opinion; Telnyx distributed-systems rating; PlayStation W2 rate.

# Handoff: 10-30 ~23:45. Stack is DOWN (gear N, drained, compose stop, volumes kept). main = 4a05818 pushed.

## Done 10-30
- `engine vc`: venture portals (YC pages + yc-oss hiring list, Getro/Consider fund boards, Next.js server-action
  portals from profile/vc_portals.json) -> leads -> employer ATS; careers-page crawl for unresolved startups.
  In the pipeline sources step (hourly self-throttle). YC Work-at-a-Startup-only roles: workspace/yc_waas.md (user).
- Cover note per batch job (compose.cover_note) fills optional cover letters / "why" boxes from Fact Bank facts.

## Next
- On start: shift to gear 2. The desk lost its two filled YC tabs on recreate: re-request Axiom + Drillbit
  (workday.request from batches/yc_test.json and manual/yc_dry.json). YC jobs reach the desk 2 a pass; the user
  ticks hCaptcha + Submit at http://127.0.0.1:6080.
- Watch whether notes change outcomes (feedback.md); consider more fund portals in profile/vc_portals.json.
- yc probe: ~1.3k YC companies left, 120 per run.

# Handoff: 10-19 ~23:00. Stack is DOWN (stopped cleanly, 0 claimed, volumes kept). main = fc2a489, everything merged.

## START (if down)
`cd regen-engine && REGEN_MCP_WRITE=1 REGEN_DAYS=30 REGEN_MAX_PER_DAY=150 REGEN_TABS=4 REGEN_ASHBY_PER_PASS=1 REGEN_LOOP_MIN=3 REGEN_SOURCES_EVERY=3 REGEN_MAX=150 docker compose -f deploy/bank.compose.yml up -d --scale applier=1`
Speed is now the gearbox: http://127.0.0.1:3000/gearbox or `docker exec -u 10001 deploy-pipeline-1 python -m engine gear 3`.
After a new compose service, recreate the supervisor FIRST: an old supervisor stops undeclared services (it killed
`feedback` once with exit 137).

## Done 10-19
- `feedback` container: IMAP every 30 min -> outcomes -> rejected vs other JDs -> `workspace/feedback.md` +
  `workspace/learned_gate.json`. Phrases block only when significant after a Bonferroni correction; first pass read 48
  new outcomes, 42 rejected JDs, 0 blocking (15 boilerplate phrases stay proposed). Three OA mails (one employer's
  assessment request) raised SOS, saved to sos_outbox.md (SMTP not configured in the container).
- Gearbox: gears N/1-4 set the applier range + scan interval; clutch couples learned phrases to the fit gate.
  Web `/gearbox` (animated constant-mesh box, shifter, clutch, rules table) + gearbox part on the home engine.
- Mis-submit found in today's report: an automotive "trim design release" role passed via "release engineer"
  titles -> automotive design words are non-software titles now (test added).

- MCP at every level: 43 tools; discovery tools add boards / feeds / leads straight to the discover stage. Bank MCP
  writes ON (`REGEN_MCP_WRITE=1` in the start command). Claude Code: both servers registered at local scope on the
  workspace root (regen-engine folder itself is not trusted yet; its .mcp.json stays pending until you trust it).

## Next
- Ashby cooldown (bot flag 10-19 22:05) ends ~10-20 22:05: Ashby jobs wait until then.
0. Use the discovery MCP each session: `discovery_sources`, then `feed_add` / `companies_probe` / `leads_add`.
1. Let reposync open the PR for this commit; fast-forward main after CI (user OK).
2. The public proxy dataset has no /api/control/gearbox: the page falls back to built-in demo numbers; add it to
   scripts/proxy_dataset.py when the site is next rebuilt.
3. Older items below still apply (Workday desk Apply button, state dropdown, public feed airbag word).

# Handoff: 10-18 ~22:00. v1.0.0 RELEASED. Stack is DOWN (stopped cleanly, volumes kept).

## START
`cd regen-engine && REGEN_DAYS=30 REGEN_MAX_PER_DAY=150 REGEN_TABS=4 REGEN_ASHBY_PER_PASS=1 REGEN_LOOP_MIN=3 REGEN_SOURCES_EVERY=3 REGEN_MAX=150 docker compose -f deploy/bank.compose.yml up -d --scale applier=1`
Health: `docker exec deploy-supervisor-1 python -m engine fleet`; control room http://127.0.0.1:3000/control now shows
each stage live (from heartbeats). Draft override ON (re-armed 21:29 so parked jobs retried on the fixed filler).
Ashby cooldown ended ~22:39 10-18: 1/pass. Gate every commit: `git add -A`, then `python scripts/privacy_scan.py`
and CHECK ITS EXIT CODE (piping it into `tail` hid a leak once; caught before push). Company names never in the repo.
Push main by fast-forward with a POSIX-path python shim on PATH (a `C:/...` PATH entry breaks on the colon).

## Done 10-18 evening
- **v1.0.0 published** (tag at ba1b229, main fast-forwarded, PR #18 merged by the push, Render 200).
- Local commits after the release (reposync pushes them to a new PR on start): dedupe of "<X> Careers page" vs "<X>"
  (two roles were each submitted twice today), employer/title "(or most recent)" rules, sponsorship sentence
  options + a negation bug ("do not require" read as "require"), Accept ticks acknowledge boxes, fit gate
  "does not offer support or sponsorship" / "should not apply if you require sponsorship".
- Live everywhere: per-stage pipeline beats, control room stage details, applier cards include /needs retries,
  supervisor `liveness()` watchdog restarts silent containers, fleet shows one row per singleton service, scans
  record `discovered` (Discover station read 0 since the Docker loop).
- Filler: graduate-degree buckets, open-ended salary buckets, "willing to relocate" sentences, "If yes" follow-ups
  blank, title-only citizenship/clearance gate.
- Applications today: see `engine report`; 6 by 20:45, more after the 21:29 retry (monitor logged more submits).

## Next (in order)
1. Start the stack; let reposync open the PR for the post-release commits; fast-forward main after CI (user OK).
2. Supply is the limit: "select 0 of 748" at 21:00 = Workday (~330, sign-ins) + Ashby (cooldown) + parked.
   After the cooldown, Ashby gives ~1 per 3-min pass.
3. Workday desk: after sign-in the filler stopped on the job page ("no Next or Submit button on step 1"): it must
   click Apply / "Apply Manually" first. Fix in engine/apply/workday.py, test on a tenant that sponsors.
4. Public feed airbag blocked one push (a word that is both a company and a database name). Decide mask vs allow-list.
5. A Greenhouse "state/region" dropdown didn't take "California" (option text unknown; read the proof).

## Needs the user
- Workday: create tenant accounts yourself (Claude cannot create accounts or type passwords), sign in in the desk,
  then "Fill it in the desk". Seven Workday postings (one automaker tenant + one more) say no sponsorship: skipped, don't sign in for them.
- Lever CAPTCHA forms (filled, finish by hand): e.g. the Charlotte associate programmer role.

# Handoff: 10-18 ~01:00. Stack is DOWN (stopped cleanly, 0 claimed, volumes kept). Goal next: RELEASE v1.0.0, then use it.

## START
`cd regen-engine && REGEN_DAYS=30 REGEN_MAX_PER_DAY=150 REGEN_TABS=4 REGEN_ASHBY_PER_PASS=1 REGEN_LOOP_MIN=3 REGEN_SOURCES_EVERY=3 REGEN_MAX=150 docker compose -f deploy/bank.compose.yml up -d --scale applier=1`
Health: `docker exec deploy-supervisor-1 python -m engine fleet`. The draft override is ON (`engine draft status`).
Ashby cooldown ends ~10-18 22:39; keep 1/pass after. Gate every commit: `git add -A` FIRST, then `python scripts/privacy_scan.py`.

## Release checklist (do first, in order)
1. Start the stack so reposync pushes the 2 local commits (dbe457e, 87e400c) + this handoff to PR #18 (bot/sync).
2. Wait for PR #18 CI (privacy gate + tests) on the new head. Locally: `py -3.14 -m pytest -q` (215 expected) and
   `py -3.14 scripts/privacy_scan.py --history`.
3. Re-check for release: README numbers (tests, boards, submitted), CHANGELOG [1.0.0] covers everything since 0.16.3
   (incl. override, background presets, mechanical blocker, harvest feeds, gone postings, IMAP NOOP), SECURITY.md port
   table, profile.example/presets.json has every preset key the runner reads, `engine --help` lists `draft`.
4. Merge by FAST-FORWARD only (never GitHub's merge button: it stamps the personal email): `git push origin main`
   once the branch CI is green; user approves this step.
5. Publish the draft release v1.0.0 (already created, target main): update its notes with the override + 10-18 items,
   then `gh release edit v1.0.0 --draft=false` (user approves).
6. Render auto-deploys main; check https://regen-engine.onrender.com loads. Then stop feature work: use the engine.

## Done 10-17 / 10-18
- v1.0.0 review fixes (see CHANGELOG [1.0.0]): Host checks, desk VNC password, relay origin, live view, memory-stack
  ports, supervisor never retires the last applier, captchas never retried blind, Ashby never resubmitted.
- Human draft override (`engine draft on|off|status`): user's standing approval; agreements accepted, export /
  US-person from presets, open text drafted. Never: unknown facts, human checks, EEO beyond decline.
- Background presets (user 10-18, "never ask these"): criminal_record No, active_immigration_case No,
  covid_vaccinated Yes, adverse_credit No, government No.
- Supply: 30-day window, +~250 boards (HN 12 months + 7 lists), build/release + ML lead titles, closed postings pruned,
  mechanical / manufacturing roles blocked in the fit gate.
- 22 submitted this session (201 total).

## Needs the user
- Workday sign-ins in the desk (/reach, ~320 jobs). Human checks + Lever captcha forms (filled, finish by hand).
- Deemed-export questions: override answers "affects me: Yes" from citizenship; self-certification lists still parked.

# Handoff: 10-17 night (v1.0.0 release review). Stack is UP.

## START
`cd regen-engine && REGEN_DAYS=30 REGEN_MAX_PER_DAY=150 REGEN_TABS=4 REGEN_ASHBY_PER_PASS=1 REGEN_LOOP_MIN=3 REGEN_SOURCES_EVERY=3 REGEN_MAX=150 docker compose -f deploy/bank.compose.yml up -d --scale applier=1`
Don't recreate appliers by hand while the supervisor runs unless they are idle (claimed 0): it races the drain handshake.

## Done 10-17
- v1.0.0 review: API/relay/live-view Host checks, desk VNC password per start, memory-stack ports on 127.0.0.1,
  supervisor never retires the last applier, captchas never retried blind, answer-rule fixes (see CHANGELOG 1.0.0).
- PR #18 (reposync) carries the commits; draft GitHub release v1.0.0 exists (publish after main has the commits).
- 5 submitted today, all 5 confirmed by email (company names stay out of the repo).
- Ashby cooldown started 10-17 22:39 (a captcha was resubmitted; fixed). Ends ~10-18 22:39. Keep 1/pass.

## Supply (why throughput is low)
Of ~730 queued: 317 Workday (need your sign-ins in the desk, /reach), ~270 Ashby (1/pass, cooling now), 77 parked
on your answers (/needs), 50 JazzHR/SmartRecruiters (desk). Discovery window widened to 30 days, sources every 3 passes.

# Handoff: 10-15 late night (~23:15). Stack is DOWN (stopped cleanly; volumes kept). main = this commit.

## START
`cd regen-engine && REGEN_DAYS=7 REGEN_MAX_PER_DAY=150 REGEN_TABS=4 REGEN_ASHBY_PER_PASS=1 REGEN_LOOP_MIN=3 REGEN_SOURCES_EVERY=10 docker compose -f deploy/bank.compose.yml up -d --scale applier=1`
then `docker exec deploy-supervisor-1 python -m engine fleet`; inbox: `docker exec -u 10001 -e HOME=/home/regen deploy-supervisor-1 python -m engine inbox --imap 2`.
UI: http://127.0.0.1:3000/needs (answers), /reach (Workday sign-ins), /control. If `curl 127.0.0.1:8787/api/health` fails, check
`docker ps` shows `127.0.0.1:8787->8787/tcp` for deploy-api-1; if not: `docker compose -f deploy/bank.compose.yml up -d --no-deps --force-recreate api`.

## Done 10-15
- Stale image fixed (Rippling/JazzHR code was not in the running image). Harvest: +161 Rippling, +187 JazzHR boards.
- **Rippling promoted to auto-apply** (ats.FILLED + APPLY_SUPPORTED) after dry runs on 2 real postings filled every field.
  Submit check no longer reads a wrapper `[class*=error]` (the page heading) as an error while the form is submitting:
  2 Rippling applications were logged FAILED mid-submit; confirm from the inbox before any resubmit.
- **Throughput**: discovery window was fixed at 1 day -> `REGEN_DAYS` (now 7). One pass went from 0-1 selected to 20
  selected / 14 dispatched; supervisor scaled to 5 appliers. Pipeline scan list now includes rippling + jazzhr.
- **/needs answers**: your own legal / sponsorship answers were refused (422). Now accepted and kept on THAT job only
  (`answers/job_extra.json` -> the retry batch's `extra`), never in answers.json; EEO / demographic stays decline-only.
  "Apply now" (`/api/control/retry`) 403 in the bank -> returns "already queued" (the answers container retries).
  Answered jobs whose old batch file was cleaned are rebuilt from the ledger (url + resume), so they retry too.
- Tried an automatic "re-check parked jobs" pass: its dry run produced wrong answers (arbitration "No", degree year
  "Master's"), so it was NOT shipped. Parked jobs stay on /needs.

## Do first (in order)
1. **New job-board drivers (user request 10-15): Glassdoor, Indeed, Monster, ZipRecruiter.** Discovery first: pull
   their postings, resolve each to the employer's own ATS link where one exists (then the normal filler applies), else
   list on the reach page with a tailored resume. Their own "easy apply" flows need the user's signed-in account and
   have bot checks: per PLAN.md guardrails these run in ASSIST mode in the desk (user signed in, engine fills, user
   solves any check and clicks submit); never automate captchas or log in with the user's password.
2. Rippling jobs still did not reach queue.json after a 7-day pass (scan date filter / first-seen dates / --hot):
   find why. Some Ashby forms (one employer, 10 jobs): "Missing entry for required field: Location" - fix the places box.
3. Supervisor replaced the api container without its port/network once (probe "Name or service not known" loop):
   make the probe restart via compose config, not a bare container.
4. Ashby 1/pass (215 selectable Ashby jobs wait); raise to 2 only after a clean day.

## Needs the user
- /needs: re-enter answers that were refused before the fix (arbitration, authorization, sponsorship questions).
- Workday sign-ins on /reach (273 Workday jobs). Deemed-export Yes/No for the storage employer still pending.

# Handoff: 10-15 ~00:45 (after v0.14). Stack is DOWN (stopped cleanly, 0 claimed; volumes kept). main = this commit.

## START
`cd regen-engine && REGEN_MAX_PER_DAY=150 REGEN_TABS=4 REGEN_ASHBY_PER_PASS=1 REGEN_LOOP_MIN=3 REGEN_SOURCES_EVERY=10 docker compose -f deploy/bank.compose.yml up -d --scale applier=1`
then `docker exec deploy-supervisor-1 python -m engine fleet`; inbox: `docker exec -u 10001 -e HOME=/home/regen deploy-supervisor-1 python -m engine inbox --imap 2`.
Pushing: this machine has no host Python, so the pre-push privacy hook needs the docker `python` shim (see 10-15 session) or a host Python.

## Do first (in order)
1. **Rippling filler (engine/apply/runner.py fill_rippling)**: dry run on a real US posting filled every field except
   (a) required checkbox groups ("Which coding languages...": use skill_options from the Fact Bank, flag required
   ones as missing), (b) "experience with GitHub and Git?" answered No (Git is not in the Fact Bank vocabulary:
   ask the user / add Git to the Fact Bank, don't guess), (c) submit_rippling must check the Apply button is enabled.
   Then move "rippling" from REACH to OPEN_ATS + APPLY_SUPPORTED in engine/discovery/ats.py (161 boards, no account,
   no captcha seen). Until then Rippling jobs land on the reach list.
2. Harvest the new boards: `docker exec deploy-pipeline-1 python -m engine boards harvest` (rippling + jazzhr
   adapters are new; JazzHR has a required reCAPTCHA -> desk only, like SmartRecruiters).
3. Ashby cooldown ends ~22:40 10-15; pipeline now runs REGEN_ASHBY_PER_PASS=1.
4. User: sign in to Workday employers via /reach "Workday sign-ins" -> watch the first real desk fill.

## Done since the 10-14 handoff
- Desk: Workday sign-in list + Open in desk; SmartRecruiters fill in the desk (bot check is the user's); internal /
  contractor Workday sites hidden. Public feed airbag false alarm fixed (values only; names in titles masked).
- Answers: residence time zone, held US/Canadian citizenship, sex = EEO decline. Age-18 fix + resume check live.
- Discovery adapters: rippling (JSON, first-seen dates), jazzhr (HTML, real dates). Source research: Oracle Cloud
  132 boards (account, like Workday), JazzHR 187, Rippling 161; Recruitee/Breezy too small to matter.

# Handoff: 10-14 night session (v0.14 guardrails, evals, desk), written ~23:45 10-14. Stack is UP.

## START HERE
1. Stack running? `docker ps --format '{{.Names}} {{.Status}}' | grep deploy` -> 12 containers incl. `desk`. If not:
   `cd regen-engine && REGEN_MAX_PER_DAY=150 REGEN_TABS=4 REGEN_ASHBY_PER_PASS=2 REGEN_LOOP_MIN=3 REGEN_SOURCES_EVERY=10 docker compose -f deploy/bank.compose.yml up -d --scale applier=1`
2. Health: `docker exec deploy-supervisor-1 python -m engine fleet` (desk role should say `ready`). Pages: /control,
   /reach (Fill it in the desk), **/evals** (new), desk = http://127.0.0.1:6080/vnc.html?autoconnect=1&resize=scale.
3. Inbox at start: `docker exec -u 10001 -e HOME=/home/regen deploy-supervisor-1 python -m engine inbox --imap 2`.
4. Same git rule: commit locally (noreply email), reposync opens the PR. Local commits this session:
   a783e43 guardrails, 87df584 evals + desk + age fix + resume check, 6e13353 desk on real Workday + pages, + handoff.

## Done 10-14
- Supervisor guardrails: bounded creates (allowlist applier/eval, HARD_MAX 12, cpu/mem/pids caps, no privileged /
  CapAdd / Docker socket), enforce() every minute (stop undeclared, live-bound unlimited appliers, 12 h TTL for
  supervisor-made appliers). Live: all appliers bounded, ~225 pids used while applying.
- Eval containers: B8 supervisor (7/7), B9 API p95 (~340-580 ms), B10 bus (~1.2-1.7 s). Triggers: reposync commit,
  6 h schedule, `supervise --eval`. Verified live: manual + commit evals ran, rc 0, reaped, history at /evals.
- **Bug fixed: "Are you at least 18 years of age/old?" was answered No** (years-of-experience rule). 11 forms, 3
  SUBMITTED with "No": one health-tech SWE I (10-11, since rejected) and two roles at one crypto exchange (10-13).
  User confirmed (10-14) they are 26. Fix deployed + regression test.
- Resume-attached check before every submit on every ATS (was Greenhouse only): `RESUME UPLOAD FAILED`, not submitted.
- Workday desk + filler: verified on a real tenant up to the sign-in step (stops: "sign in to <tenant> in the desk").
  Past sign-in the wizard steps are only verified on the local look-alike: **first real fill needs watching**.
- Supply sweep: boards 5,094 -> ~5,105, +22 queue jobs (queue 531), reach list 179 (workday 172).

## Next (in order)
1. **User signs in to Workday employers**: /reach -> "Workday sign-ins" -> "Open in desk" (list sorted by job count). SmartRecruiters jobs
   fill in the desk too (bot check is the user's to solve; never automated). Then press "Fill it in the desk" on /reach; watch the first one
   and fix selectors for My Information / My Experience / Application Questions / Voluntary Disclosures from what the
   real DOM shows (proof screenshot + `application` event detail). 172 Workday jobs are waiting on this.
2. SmartRecruiters: done in the desk (stops before Submit). Next: verify the real Easy apply form once the user solves a check.
3. New open-ATS adapters (public job JSON + account-free apply form): Recruitee (`{co}.recruitee.com/api/offers`),
   Breezy (`{co}.breezy.hr/json`), Pinpoint (`{co}.pinpointhq.com/postings.json`), BambooHR (`{co}.bamboohr.com/careers/list`),
   Rippling ATS, Teamtailor. Discovery first (reach rows), filler per ATS once a look-alike test exists.
4. Ashby queue (271) is the bottleneck at 2/pass; no new cooldown seen today. Consider 3/pass only after a clean day.
5. Wiki pages still open: Ledger, Data bus, Repo sync, Answer queue, MCP, Supervisor (guardrails), Evals, Desk.

## Needs the user
- Tell the crypto exchange (2 roles) the 18+ answer was a form-filler error, if you want: the submitted answer was "No".
- Sign in to Workday tenants in the desk (your accounts; the engine never types passwords).
- The storage-hardware employer deemed-export Yes/No still pending; GitHub "Keep my email private" still off; 3 Gmail drafts to delete.

# Handoff: 10-13 session (v0.13 "Reach"), written ~00:15 10-14. Stack is DOWN (volumes kept).

## START HERE (engine + Claude)
1. Start (same throttle as the end of 10-13):
   `cd regen-engine && REGEN_MAX_PER_DAY=150 REGEN_TABS=4 REGEN_ASHBY_PER_PASS=2 REGEN_LOOP_MIN=3 REGEN_SOURCES_EVERY=10 docker compose -f deploy/bank.compose.yml up -d --scale applier=1`
   (the supervisor scales appliers 1..7; first pass is a full ~5,100-board scan, ~4 min; later passes are hot boards).
2. Health: `docker exec deploy-supervisor-1 python -m engine fleet`; UI http://127.0.0.1:3000/control (Containers,
   Reach list, Benchmarks cards) and **http://127.0.0.1:3000/reach** (the user's Workday/iCIMS fill page).
3. Run manual engine commands **as the engine user** in the pipeline container:
   `MSYS_NO_PATHCONV=1 docker exec deploy-pipeline-1 python -m engine <cmd>`. The supervisor runs as root (Docker
   socket): anything run there writes root-owned bank files and the pipeline then fails with EACCES. IMAP commands
   need the supervisor's .env: `docker exec -u 10001 -e HOME=/home/regen deploy-supervisor-1 python -m engine inbox --imap 3`.
4. Git: `main` on GitHub = local `main` (fast-forwarded 10-14 after CI). Keep merging by fast-forward (`git push
   origin main` once CI on the branch is green): a merge in GitHub's UI stamps the user's personal Gmail as committer
   (it happened again on PR #11: 10e9b99 and its parents). Commit email must stay the noreply one.
5. Code is baked into the image: after a change `docker compose -f deploy/bank.compose.yml build` (pipeline/appliers/
   supervisor share regen-applier:local) then `up -d --no-deps --force-recreate <services>` while appliers are idle
   (fleet: claimed 0, no `state=applying`).

## Done 10-13 (CHANGELOG [Unreleased] v0.13)
- Discovery: SmartRecruiters / Workday / iCIMS adapters (+2.5k boards; 5,094 total), reach list (`engine reach`,
  pipeline runs it every pass), LinkedIn alert mail over IMAP (supervisor, hourly), newgrad + GitHub feeds every 10th pass.
- `/reach` page: posting link, resume preview + download (`/api/resume/<f>?download=1`), fill kit (`/api/reach/kit`,
  presets + Fact Bank), per-job salary (posted range midpoint), mark submitted/skipped/undo (`/api/reach/mark`,
  `reach_mark` + `application` events; undo = status RESET). Narrow write switch REGEN_API_REACH=1 in the bank.
  Verified in the browser: PDF 200, download is an attachment, copy works (execCommand fallback), skip + undo reach the ledger.
- Supervisor: container inventory (`workspace/containers.json`, /control), benchmarks every 6 h (`engine bench --save`),
  daily jobs and alerts run as uid 10001.
- Inbox: decoded bodies from All Mail (about 30 rejections had been stored as confirmations), new rejection wordings,
  conditional "if not selected" stays a confirmation, latest-per-msg_id + `void` retractions (events.read and the
  Postgres `outcomes` view), own sent mail / newsletters ignored, company matched on sender+subject first.
- Fit gate from the 39-rejection review (memory `rejection-learnings`): years-in-field, sales-track blocker,
  NOT_ENGINEERING titles, region-duplicate role keys. B7: catch 9.1% -> 18.2%, cost 1.1% -> 2.2%.
- Forms: Greenhouse Employment block (Fact Bank current role), Ashby region-only location + radio groups outside
  field entries + "If other" boxes; arbitration at one crypto exchange (user-approved for that employer only) -> 2 submitted.
- Numbers: 165 submitted to date (96 with proof still on disk), 11 verified on 10-13, 38 rejections, 1 OA (a game company, old).

## Next (in order)
1. Throughput is supply-bound, not speed-bound: each pass finds 2-3 jobs that pass every gate; the queue is ~75%
   Ashby (1-2 per pass to avoid its bot check). Watch for an Ashby flag at 2/pass (`workspace/ashby_cooldown`); one
   "no confirmation seen (captcha?)" appeared right after raising it. If more show up, set REGEN_ASHBY_PER_PASS=1.
2. Workday / iCIMS **form filler** (the reach list has 84 jobs waiting on the user). Needs the user's candidate
   account per tenant: design it as "user signs in once in the applier's browser profile, engine fills".
3. Lead roles: 3 of 3 rejected (user chose to allow them; report the number again, don't gate without asking).
4. HANDOFF item from 10-12 still open: supervisor guardrails (cpu/mem limits per created container, inventory
   allowlist), evaluation container, wiki pages (Ledger, Data bus, Repo sync, Answer queue, MCP, Supervisor, Reach).
5. Inbox: run `inbox --imap 2` at session start (as uid 10001, see START 3) and review new rejections against their JD.

## Needs the user
- **A storage-hardware employer** (5 roles): "Does the deemed export rule affect your employment?" Yes/No. Claude recommended **Yes**
  (a non-US national is who the rule covers); the user's first reply ("Indian citizen so I'm good") read it the other way.
- **Reach list**: 84 Workday/SmartRecruiters jobs with resumes at /reach (user submits, then clicks "I submitted it").
- Gmail drafts from outreach (nothing sent); the 10-12 list of three to delete still stands.
- GitHub setting "Keep my email addresses private" (+ block pushes that expose it) is still not on: merges in the
  GitHub UI keep stamping the personal address.

# Handoff: 10-12 night session (~00:15 10-13). Stack is DOWN (volumes kept).

## START HERE
1. Start: `cd regen-engine && REGEN_MAX_PER_DAY=150 REGEN_TABS=4 docker compose -f deploy/bank.compose.yml up -d --scale applier=1`
   (services: postgres, ledger, api, web, mcp, answers, reposync, relay, pipeline, supervisor, applier; supervisor scales 1..7).
2. Health: `docker exec deploy-supervisor-1 python -m engine fleet` (services api/web/mcp/ledger/postgres/answers/reposync in its beat).
3. Look: control room http://127.0.0.1:3000/control · API + live DB browser http://127.0.0.1:8787/ (/db) · relay http://127.0.0.1:8799/
   · MCP http://127.0.0.1:8790/mcp (`.mcp.json` entry `regen-bank`) · public https://regen-engine.onrender.com
4. **Git workflow changed: commit locally, do NOT push main.** The reposync container (every 15 min) runs privacy scan + tests on
   local `main`, pushes `bot/sync`, opens/updates the PR (PR #11 open, Auto-fix on). User merges. Feed -> gh-pages automatically.
   Token: git-ignored `.gh_token` (fine-grained, Contents + PRs RW, verified). Postgres password: git-ignored `.pg_password`.
5. Local commits not yet on GitHub at shutdown are pushed to bot/sync by the last reposync pass (check PR #11).

## Done 10-12 (all in CHANGELOG [Unreleased])
Postgres ledger (views per kind, NOTIFY bus, ~1 s to browser, no web proxy); MCP oversight (fleet/kill/clear/audit/quarantine/scale)
+ in-bank HTTP MCP with ledger, answer-queue and reposync tools; kill switch per step; stricter leak guard (resume PDFs, outreach
drafts); retention (proof 90 d, logs 14 d, codes 1 d) hourly in supervisor; company_slug/role_key; daily HN + outreach (20 new/day,
dedupe); hot-board scans; drain handshake (fixed applier killed mid-batch); service probes/restarts; web container; reposync;
answer queue + `answers` container (fixed: /needs answers never reached containers); API home page (request tracker + DB browser,
filters, CSV/JSON); relay status page; Fact Bank crash + memory graph deep-layer fixes; error boundary; ERROR jobs retried once.

## Next (user's list, in order)
1. Verify MCP HTTP end to end with a real client (initialize + tools/list against 127.0.0.1:8790/mcp; GET returns 406 = alive).
2. Supervisor strict guardrails: every created container bounded (cpu/mem limits, labels, max count per service, TTL), tracked
   in an inventory, refuse anything outside the allowlist of services; audit + tests.
3. Evaluation container: benchmarks (B1-B7 + new: fit-gate precision, ATS read-back, code latency, supervisor decisions/drain
   correctness, bus latency, API p95) on a schedule/when commits land; autoscaled 0..N by the supervisor; results in Postgres + page.
4. README + wiki pages for all of the above (Ledger, Data bus, Repo sync, Answer queue, MCP levels, Supervisor).
5. SmartRecruiters adapter; Gmail cleanup (needs the user's OK on the exact search).

## Tell the user
- 33 Gmail drafts (nothing sent); delete Duets (malformed address), Furtim Modus (agency), "Early-stage Startup" (personal gmail).
- 6 verified 10-12 (stack was off until 22:00). Old proofs older than 3 days were already deleted by the previous policy.
- Ledger `ts` digits are local wall-clock (stored as UTC instants); the explorer shows them as local.

# Handoff: v0.12 on main (2026-10-11 ~00:05)

## START HERE (10-12 morning): 5-minute checklist
1. Read this block + memory `regen-docker-bank`. Main = latest `git log -1` (all 10-11 work pushed).
2. Stack up? `docker ps --format '{{.Names}} {{.Status}}' | grep deploy` -> api, pipeline, relay, supervisor, applier-N.
   If not: `cd regen-engine && REGEN_MAX_PER_DAY=150 REGEN_TABS=4 docker compose -f deploy/bank.compose.yml up -d --scale applier=2`
   (the supervisor scales 1..7 by itself). Recreate, never restart, after a reboot (`--force-recreate`).
3. Health: `docker exec deploy-supervisor-1 python -m engine fleet` and `docker logs --tail 20 deploy-supervisor-1`.
   Expect "IMAP code watcher on" (codes are automatic now; no Gmail tab, no Claude needed).
   If the log says KILL: read the reason, inspect `workspace/quarantine/` (in the regen-workspace volume), then
   `docker exec deploy-supervisor-1 python -m engine supervise --clear`.
4. Numbers: `docker compose -f deploy/bank.compose.yml run --rm --no-deps --entrypoint python pipeline -m engine report 2026-10-12`
   (10-11 ended with 24+ verified).
5. Ashby: 250 queued jobs; the bot-check cooldown ends ~06:27 10-12; 1 Ashby job per pass (REGEN_ASHBY_PER_PASS).
   Watch for a new cooldown (`workspace/ashby_cooldown`); raise to 2 per pass only if none trips by noon.
6. Fresh supply each morning (in the pipeline container): `python -m engine hn 2`, `python -m engine boards harvest`,
   `python -m engine scan 7 --ats greenhouse,ashby,lever`, `python -m engine newgrad 7`, `python -m engine feed 7 --queue`.

### Tell the user first thing
- 32 cold-email drafts are in Gmail Drafts (nothing sent). Delete before sending: Duets (address looks malformed),
  Furtim Modus (agency), "Early-stage Startup" (personal gmail). User sends the rest themselves.
- /needs still holds legal-only questions (arbitration, export control, criminal history, citizenship without a
  preset, "do you have offers", credit history). 37 answers Claude drafted on 10-11 are in profile/answers.json with
  a `source` per entry; the user can review them on /needs or /facts.

### Build next (user's 10-11 asks, in priority order)
1. **Postgres ledger**: add a `postgres` service (named volume, 127.0.0.1 only, password from .env), point
   `apps/api/store.py` at it, migrate `events.jsonl` into labeled/normalized tables (applications, answers, codes,
   outcomes, supervisor audit, fleet heartbeats); keep events.jsonl as the append-only source of truth.
2. **MCP oversight** (engine/connectors/mcp_server.py): tools `fleet_status`, `kill(reason)`, `clear_kill`,
   `audit_log(n)`, `quarantine_list`, `scale(min,max)` so Claude can watch and stop processing at any step.
3. **Kill switch per step**: pipeline (scan/tailor/dispatch) and runner (before each submit) check `KILL` too, not
   only the supervisor and workers (`batches/STOP`).
4. **Guard stricter**: also scan resumes/proof text and outgoing outreach bodies before Gmail APPEND; block any
   draft containing presets-only data (address, phone, visa status) the user did not approve for outreach.
5. **Data hygiene**: retention policy (logs 14 d, proof 90 d, codes 1 d) in engine/clean.py run by the supervisor;
   label every event with `kind` + schema version; normalize company names (one slug function everywhere).
6. **More platforms**: SmartRecruiters adapter (public postings API, apply without account); daily `hn` + `outreach hn
   --gmail` inside the supervisor (dedupe contacts already drafted); "most active boards" ranking (postings/week
   from scan) to scan hot boards every pass and cold ones daily.
7. Gmail cleanup (user asked 3x): move code mail >1 day and job alerts >3 days to Trash via IMAP (COPY to
   [Gmail]/Trash), never empty Trash. Needs the user's OK for the exact search before running.

### Gotchas learned 10-11
- Git Bash heredocs turn `\b` into a backspace byte: write patches with the Write tool, then
  `grep -cP "[\x00-\x08]" file` must print 0.
- Privacy pre-push hook blocks company names, personal status words and example emails in code/docs: use
  placeholders ("<Co>", "a code bounced").
- Gmail threads code emails; IMAP reads single messages (use IMAP, not the Atom feed).
- `requeue.py` and the supervisor dedupe by role (company + title) and skip in-flight jobs: never requeue old
  batches by hand without them.

## 10-11 ~22:55 update: the supervisor runs the fleet
- `deploy/bank.compose.yml` now has `supervisor` (only service with the Docker socket, reads ../.env):
  autoscale 1..7 appliers (one per 3 jobs; clones a running applier to add, removes idle ones), requeues lost
  claims, prunes dangling images, audits every action (`supervisor` events), IMAP codes (app password in .env:
  REGEN_SMTP_USER / REGEN_SMTP_APP_PASSWORD; verified delivering), leak guard + kill switch (secret in a new
  log/outreach/ledger byte -> STOP + KILL, containers stopped, file to workspace/quarantine/). Clear after review:
  `docker exec deploy-supervisor-1 python -m engine supervise --clear`.
- Start everything: `REGEN_MAX_PER_DAY=150 REGEN_TABS=4 docker compose -f deploy/bank.compose.yml up -d --scale applier=2`
  (the supervisor grows it). Health: `python -m engine fleet` or `curl 127.0.0.1:8787/api/control/fleet`.
- 24+ verified on 10-11. Answers: 37 drafted into profile/answers.json (source per entry); right-to-work proof from
  presets; legal retry only when a preset answers. Ashby (250 jobs) cools down until ~06:27 10-12.
- Sources: HN "Who is hiring" (`python -m engine hn 3`): +71 boards, 160 published contacts. Outreach:
  `python -m engine outreach hn 60 --gmail` saved 32 drafts to Gmail Drafts (nothing sent). Flag to user: Duets
  (address looks malformed), Furtim Modus (agency), "Early-stage Startup" (personal gmail).
- NEXT (user asked 10-11, not started): Postgres for the ledger (apps/api/store.py supports it; add a `postgres`
  service + migrate events, labeled/normalized tables), MCP tools for Claude oversight (fleet, kill, clear, audit
  log), memory/data cleanup policy, SmartRecruiters adapter (public API, no account), run `hn` + outreach in the
  supervisor once a day.

## 10-11 ~21:45 update (v0.12.1 "Fleet", see CHANGELOG)
- Health first: `python -m engine fleet` (or `curl 127.0.0.1:8787/api/control/fleet`, or the Fleet panel in /control).
  The stack now has an `api` service; pipeline/appliers/relay heartbeat into `workspace/fleet/`.
- Codes are THE bottleneck (B5: 16.3/h with live codes vs 0.75/h without). The user's pasted relay tab froze twice
  and the fleet showed "Gmail tab silent". Fallback that works: Claude reads the Atom feed in its own Chrome tab
  (read-only JS) and POSTs `[{company, code, iso}]` to `127.0.0.1:8799/codes` with curl, driven by a Monitor on
  `codes_waiting`. Hands-free fix needs the user: a Gmail app password in `.env` (`engine codes --watch`), or Chrome's
  Memory Saver exception for mail.google.com.
- Lost claims after a container dies: `scripts/requeue.py --stale` (run in the pipeline container, see its docstring).
- v0.12 list left: Gmail cleanup (do it when no form waits on a code: the full Gmail UI froze tabs), SmartRecruiters
  source (needs an apply adapter to add volume), B5 by worker count.

## 10-11 ~20:25 update
- Stack restarted (it had been killed ~20 h earlier); now recreated with `--force-recreate` on a rebuilt image.
  Restarted (not recreated) appliers had no X server: stale `/tmp/.X99-lock`. The entrypoint now removes it.
- Landed (cf39afd): select() dedupes by company+title and seeds with submitted roles (a role went out twice; two roles were
  3x in one batch); a required form question saying "requires US citizenship" skips the job; B2 rules (own-city
  "based in", transitioning service member, contractor on behalf of, "legally eligible for employment").
- 3 verified on 10-11 at 20:24. Codes relay tab: Claude's paste into Gmail was blocked by the permission
  classifier; the user pastes `engine/discovery/gmail_relay.js` into the Atom-feed tab themselves.
- Next form gaps seen: "How did you hear about <co>?" select, multi-select locations / travel % / most recent
  education, "AI tools" single choice, onsite-city requirement.

## Start of next session (in order)
1. Read this file + memory (`regen-docker-bank`, `v1-direction`, `rejection-learnings`).
2. Stack should still be running: `docker ps` (deploy-pipeline-1, deploy-applier-1..5, deploy-relay-1). If not:
   `REGEN_MAX_PER_DAY=150 REGEN_TABS=4 REGEN_PARTS=5 docker compose -f deploy/bank.compose.yml up -d --scale applier=5`
3. Codes: Chrome tab on https://mail.google.com/mail/u/0/feed/atom/ with `engine/discovery/gmail_relay.js` pasted.
4. Numbers: `docker compose -f deploy/bank.compose.yml run --rm --no-deps --entrypoint python pipeline -m engine report <date>`.
   At handoff: **118 verified total, 46 on 2026-10-10** (best day), 2 so far on 10-11.
5. Benchmarks: `python scripts/bench_system.py` (needs the bank ledger copied to workspace/ or run in a container).

## Priority queue
1. Keep the stack applying; watch `docker logs deploy-pipeline-1 | grep report`.
2. B2 missing answers (67.5% of non-legal questions answerable): add rules for "currently based in <city>"
   (city-match), "transitioning service member" (preset No), "performing work on behalf of X as a contractor" (No),
   "legally eligible for employment in the US" (Yes). Re-run B2.
3. Gmail cleanup (user asked twice): move code emails >1 day and job-alert mail >3 days to Trash. Gmail's UI freezes
   tabs; try the basic-HTML view or a fresh foreground tab with a small batch. Never empty Trash.
4. Benchmarks B5 (submissions/hour by N), B6 (code latency), B7 (fit-gate precision).
5. Supervisor view in /control (container health + inbox/claimed/done counts), SmartRecruiters, Workday/iCIMS.

## Needs the user
- Local copies: `profile/` and `workspace/` are still on disk (stale; the bank is live). Backups verified at
  `../regen-backups/regen-profile-20261011.tgz` (12 entries) and `regen-workspace-20261011.tgz` (170 MB, has events.jsonl).
  Claude does not hard-delete user data: delete them yourself if you want them gone (keep `profile.example/`).
- /needs: legal / EEO / export / arbitration questions.
- Ashby cooldown started ~23:25 10-10; parked Ashby jobs return automatically after 24 h.

## v0.12 state (10-10 ~23:55): everything runs in Docker FROM THE BANK
- Stack: `deploy/bank.compose.yml` (named volumes regen-profile + regen-workspace; pipeline, applier x5, relay).
  Host `workspace/` and `profile/` are a STALE copy now: run reports in a container, e.g.
  `docker compose -f deploy/bank.compose.yml run --rm --no-deps --entrypoint python pipeline -m engine report <date>`.
  Git Bash: prefix `MSYS_NO_PATHCONV=1` on `docker run` with container paths.
- Codes: Chrome tab on https://mail.google.com/mail/u/0/feed/atom/ with gmail_relay.js pasted (posts to the relay
  container). Re-paste if the tab reloads.
- 10-10 total: 35 verified (+ a payments-company SWE submitted after midnight in the bank). 105 verified to date.
- User asked to delete local copies of profile/workspace: Claude does not hard-delete user data; the user deletes them
  after backing up the volumes (commands in bank.compose.yml header).

## (earlier) v0.12 state (10-10 ~23:40)
- Start: `REGEN_MAX_PER_DAY=150 REGEN_TABS=4 REGEN_PARTS=5 docker compose -f deploy/appliers.compose.yml up -d --build --scale applier=5`
  (pipeline + 5 appliers). Stop after current batch: `touch workspace/batches/STOP`; or `docker compose ... down`.
- Codes: `python -m engine relay` on the host + paste `engine/discovery/gmail_relay.js` into a signed-in Gmail tab
  (re-paste after the tab reloads). Check `workspace/logs/relay_*.log`.
- Ashby cooldown started ~23:25 10-10 (5 parallel workers tripped it); parked "not opened" Ashby jobs auto-return
  after 24 h; now max 1 Ashby per pass.
- Next: Gmail cleanup (move code emails >1 day and job-alert mail to Trash; user asked 10-10, never empty Trash),
  per-container supervisor view in /control (container health from `docker ps` + done/claimed counts), frontend
  pages for scale-out, SmartRecruiters source, outreach drafts into Gmail.

## Landed 10-10 evening (~22:10 to ~22:40)
- Inbox: "after careful consideration, we have decided" = rejection (a marketing-SaaS reject was read as a confirmation).
- Needs-you: 79 answers drafted from presets + Fact Bank (user: "draft them, don't ask"); 35 jobs requeued
  (`batches/requeue_2238.json`). Left for the user: legal/EEO/export/arbitration, captcha, Ashby human click.
- Forms: "Do you possess N years of experience in X" answered from the Fact Bank (No when N > years); STATUS_Q's
  `age` matched "language", which sent every programming-language question to the human queue (fixed).
- Tailor: coverage fill adds up to 2 Fact Bank skills lines for JD terms the page missed (median was 88% of the
  candidate's JD terms on the page; ATS read-back median 90).
- Sources: `newgrad 5` (+40 resolved) and `feed 7 --queue` (SimplifyJobs ATS rows) merged into queue.json.
- Title gate: Salesforce admin/consultant/analyst allowed (user: 5 certs). Fact Bank: Ruby, NoSQL added (user-stated).
- Outreach: 15 drafts in `workspace/outreach/drafts.md` (Gmail compose links; user adds recipient and sends).

## Priority queue (top = next). Keep this list current every time something lands.
1. **Keep the loop applying** + deliver codes fast (codes are the #1 cause of lost submissions; 11 of 10-10's
   submissions went through only because codes were delivered within a minute).
2. **Needs-you backlog**: /needs page is live (group by question, answer once, retry). Ask the user to spend 5 minutes
   there; `pipeline.answerable_now` re-queues jobs automatically when their questions become answerable.
3. **Outreach**: recruiter / founder cold-email drafts (FAANG, MANGO, AI labs, hiring YC founders) from Fact Bank only,
   saved as Gmail drafts; the user sends. LinkedIn connection invites only after the user approves a list. Add an
   MCP tool `outreach_draft` and a /outreach page.
4. **Docker appliers**: compose file with N applier services (one engine per container, shared workspace volume, own
   browser profile). Then the cloud plan below.
5. **Sources**: SmartRecruiters public postings API; Workday/iCIMS assist list (user's accounts); Ashby reopens after
   `workspace/ashby_cooldown` + 24 h (a few per hour; it bot-flags bursts).
6. **Frontend**: assist list page (Lever captcha + Ashby filled forms, one click to open), outreach page, network graph
   (LinkedIn connections, read-only), shared-element morphs between /applications and /job.
7. **Docs/v1**: CHANGELOG v0.10/v0.11 entries, wiki Security + Data-model + Benchmarks pages, docstring sweep per
   docs/CODING_STANDARDS.md, then tag v1.0 = "REGEN as an MCP connector/plugin" (user's release definition).

## Cloud plan (user, 10-10; not started)
The local machine becomes only the **knowledge source** (Fact Bank, presets, resumes, inbox access through the user's
AI client); everything else runs in containers: appliers (Docker, one engine per container), the API, and the event
store (Postgres; `apps/api/store.py` already supports it). Render serves the frontend and reads state from the cloud
API instead of the gh-pages feed. Open questions for the user: where containers run (Render background workers vs a
VM), how the Fact Bank syncs (encrypted, user-held key), and Gmail codes in the cloud (IMAP app password).

## Frontend = Render (10-10)
`https://regen-engine.onrender.com` (Render Blueprint, auto-deploys `main`, public mode). The gh-pages branch only
serves `replay.json` (the anonymized feed) and redirects to Render; publish with `python -m engine site 7 --push`
after a session. Repo homepage points to Render. Local-only pages show a "runs on your machine" panel in public mode.
Screenshots for the README: `python scripts/screenshots.py http://localhost:3000` (hides narration, names, logs).

## Landed this session (10-10, ~23:30 to ~01:00)
- 81 verified total (12 this session, 11 after midnight via live code delivery).
- Title gate: non-software disciplines; defense JD blocker; slug-insensitive company exclusions.
- Forms: signature date, OPT/STEM/reserves from presets, home address, current employee/contractor, 5 days in person,
  "<metro> area", one-word acknowledgments.
- Selector: priority score + JD-match ordering, history (captcha-walled ATS, user-only blockers), one retry for code
  timeouts, NEEDS YOU -> RETRY when answerable; scans merge into the queue; `--loop` first-applicant mode.
- Trust gate (ATS host allowlist + scam red flags; inbox scam detection).
- MCP v0.10 tools (run_start/stop, control_state, filters, factbank, trust_check, priority_explain,
  needs_by_question, answer_save, inbox_record).
- Web: /control, /applications (resume PDF + answers + facts + proof), /needs, /facts, shared nav everywhere, graph
  focus links, v0.11 design layer (neural-field backdrop, ViewTransition morphs, scroll-driven reveals).
- API write flag can live in `.env` (`REGEN_API_WRITE=1`); `.claude/launch.json` is local (git-ignored).
- Gmail: 12 label filters (Jobs/...). Wiki: Zero-Cost-and-MCP, Trust-Gate, Job-Priority, Control-Room; README
  rewritten for v0.10/v0.11 with new screenshots; docs/CODING_STANDARDS.md.
- Presets drafted by Claude on 10-10 (tell the user): `us_military_reserve: No`, `on_opt: Yes`, `stem_degree: Yes`;
  `profile/priority.json` tier lists (FAANG/MANGO/AI labs/big sponsors) are Claude's draft too.

## Needs the user
- Gmail app password in `.env` would make codes hands-free (`python -m engine codes --watch`).
- /needs: answer the non-legal questions; arbitration (a game company), assessment link request; Lever captcha jobs
  and Ashby filled forms.

## Earlier

## State
- `main` = `v0.9` = 43a22e4 (fast-forward merges only; never merge on GitHub: it stamps a personal email).
- 28 verified submissions on 10-09 (`python -m engine report 2026-10-09`). All appliers stopped, no job waiting.
- Daily safety cap: default `REGEN_MAX_PER_DAY=25`; the user approved 40 for 10-09 (pass it per run, it is not in code).
- Ashby bot-check pause ends about **2026-10-09 23:22** (`workspace/ashby_cooldown` + 24 h). After that, Ashby leads
  (an AI lab and others) can go out again, a few per hour. queue.json was rescanned without Ashby: run a scan + `newgrad`
  + `alerts` again first so the Ashby leads are back in the queue.

## Resume here (in order)
1. Fix the title gate: "Transportation Engineering Leader" (a civil-engineering role) passed as software and was
   submitted. Require software context for "engineering leader/lead" titles (`engine/discovery/filters.py`,
   `profile/domains.json`), add a test, note it in the rejection log.
2. Run: `REGEN_MAX_PER_DAY=40 REGEN_SKIP_ATS=workable python -m engine run --days 2 --max 40 --appliers 3 --tabs 3`
   (launch with the Bash tool's run_in_background; a plain `&` in a finished shell got reaped once).
3. Codes: in the Gmail tab define `window.regenCodes` (reads every code in each thread, see the 10-09 session) or use
   `engine/discovery/gmail_codes.js`, then `python -m engine codes '<json>'`. Hands-free if the user adds a Gmail app
   password to `.env`: `python -m engine codes --watch`.
4. Big tech: `python -m engine bigtech 3` lists Amazon + NVIDIA roles with tailored resumes in
   `workspace/bigtech.md` (43 on 10-09). Those portals need the user's own account: the user submits.
   Not covered yet: Apple (search API returned nothing with the tried payload), Netflix (endpoint 404), Google and
   Meta (no public JSON API found). The AI lab in that group is on Ashby (normal pipeline).
5. Form gaps still seen: some Greenhouse "How did you hear" selects (one large API company), "Stay connected" SMS
   blocks (a life-sciences SaaS), an "ever employed by us" select left empty, Workable fill timeouts.
6. Docs: README was rewritten (Why REGEN, By the numbers, How it works) and the wiki now has 20 cross-linked pages
   (Home hub, Architecture, Discovery, Fit gate, Tailoring, Apply engine, Email codes, Outcomes and learning, Platform,
   Configuration, Metrics, Roadmap, sidebar and footer). Keep it current: when a subsystem changes, update its page,
   the Metrics table (from `engine report`) and the CHANGELOG in the same commit. Publish with the wiki clone:
   copy `docs/wiki/*` into a clone of `regen-engine.wiki.git`, commit, push. Next pages to add: per-ATS adapter
   pages, a data-model page with full event schemas, a Security page (threat model, privacy gate internals) and a
   Benchmarks page with charts.

## Environment gotchas
- Python: `%LOCALAPPDATA%\Programs\Python\Python314\python.exe` (the WindowsApps alias fails, including in
  the pre-push privacy hook: prepend that folder to PATH before `git push`).
- Git Bash heredocs turn `\b` into a backspace byte: write edit scripts with the Write tool; the control-char test catches it.
- Workable is bot-walling (pages time out / no confirmation). Lever shows hCaptcha on most jobs (left for the user).
- Gmail tabs freeze after long scripts: open a fresh tab.

## Needs the user
- Arbitration agreements (a game company: 2 roles). Online-assessment link request (same company).
- Self-certifications the engine won't make: "meet all basic qualifications", skill-specific years, export control,
  deferred compensation, legal-right-to-work proof wording.
- Lever hCaptcha jobs (forms filled, resumes ready): `python -m engine status`.
- Big-tech portal applications from `workspace/bigtech.md`.

## Earlier (2026-10-08)

- Branch `v0.9` (pushed, not merged). New this session:
  - **JD-first resume composer** (`engine/tailoring/compose.py`): headline = role + the 3 skill items the posting mentions
    most; summary = lane opener + best-matching user-written sentences (one voice); skills lines reordered JD-first;
    per-lane projects title; **ATS read-back** (pypdf text extraction, % of JD terms readable) logged per resume.
  - Fact Bank +14 facts, 3 projects, 6 skill lines from the user's own Zoox Embedded + Google SRE resumes; new
    `embedded` and `sre` lanes; embedded/firmware titles now allowed, CNC/machinist excluded.
  - Fit gate: JDs are HTML-unescaped first (hid "no sponsorship" etc.); grad window catches "degree by 2027".
  - Fixes: airbag `flag()` crashed (`kind` passed twice); referral-name rule (and not "preferred"); contractor,
    certifications, "closest location", "based in <city>", "learn about this opportunity", background-check wording.
  - **Engine room** (Next.js): `/room` (5 live rooms, SSE), `/room/[stage]` (live log, doors to linked rooms),
    `/job?u=` (full timeline: facts, coverage, ATS %, Q&A, proof). API: `/api/stations`, `/api/job`.
- Wave 2 apply (`run_20261008_2335`) may still be running; check `python -m engine report`.
- Codes: open a FRESH Gmail tab per lookup (old tabs freeze), read rows, `python -m engine codes '<json>'`.


## Next
1. Merge v0.9 (fast-forward), CHANGELOG entry, wiki page for the composer.
2. Gmail labels; dropdown/radio fill failures (SMS opt-in and onsite selects answered but left NEEDS YOU).
3. Engine room: animated flow between rooms on each event, resume preview per job.

## Older plan
## v0.9: tracked work, in order
1. **Ashby jobs after the bot-check pause** (ends about 2026-10-08 22:27): 14 queued Ashby jobs (alert-resolved and
   GitHub-feed), a few per hour.
2. **Gmail labels for every platform** (user request): `Jobs/Alerts/{LinkedIn ✅, Indeed, Glassdoor, ZipRecruiter,
   Monster, Ladders, Handshake}`, `Jobs/Codes`, `Jobs/Applications`, `Jobs/Rejections`, `Jobs/Interviews`. Driving
   Gmail's UI click by click stalls the tab; the faster routes are Gmail filters (auto-label new mail, need the
   user's OK because they are standing rules) or IMAP with an app password the user creates (labels via X-GM-LABELS).
3. **Inbox cleanup** (user request): move to Trash only the message types the user names. Never empty Trash.
4. **Form gaps still seen**: single-choice "which best describes your project", "how did you hear" selects without a
   careers option, acknowledgment checkboxes with long labels, "rate your proficiency" scales, EEO selects on some
   Greenhouse skins, resume upload on company-hosted Greenhouse pages.
5. **In-process overlap**: Playwright's async API, so browser round trips themselves overlap (today each applier is
   ~95% busy; parallel processes are what scale).
6. **Engine room**: GPU live view (instanced board field, glowing pipeline, 3D lane tree, render-on-demand).
7. **Retrieval memory**: pgvector over facts and job descriptions; MCP tools for discovery and tailoring.
8. **Workday / iCIMS adapters** (most unresolved leads are there; the user creates the account).

## Presets set on the user's instructions (2026-10-07)
Citizenship, street address, onsite, salary policy (posted-range midpoint, else `market_salary` 140000, an estimate
the user may change), and three drafted on "draft and move on": open to travel, plans to work remotely (No),
willing to do a background check. All are listed inside `profile/presets.json`.

## Stop 2026-12-09 ~23:37 (clean stop at 76% of the 5-hour limit, user asked)

- State: gear N, cap level 0, Role Keywords off, `docker compose -f deploy/bank.compose.yml stop` (0 containers).
- Run 21:49-23:36: 48 submitted (ashby 25, greenhouse 23; shadow 24, engine 22, user 2); verified 824 -> 872.
  Final today: NEEDS YOU 37, FAILED 25, SKIPPED 146, ERROR 6, FLAGGED 1. Inbox: 0 interview/OA/offer.
- Pushed: e230042 (OA-first boost, profile/priority.json "oa"), 17fb4b0 (English Yes, job alerts No, "if you
  answered" blank, cord USER ONLY = abstain). Image regen-applier:local rebuilt with both.
- Data (profile volume): presets referred=No; one on-call answer set to Yes by the user; 7 broad Shadow patterns
  anchored (backup answers.json.bak-broad-20261209); one free-text experience answer made job-scoped.
- Options capture committed by its own session as 6e2ee7e (local, not pushed); image not rebuilt with it yet.
- NEXT: docs/NEXT_STEPS.md "12-09 queue" first (options capture, then Shadow aids more), then ignite.

## Stop 2026-12-10 ~20:05 (clean stop at 81% of the 5-hour limit)

- State: gear N, cap level 0, Role Keywords off, `docker compose -f deploy/bank.compose.yml stop` (0 containers).
- Run: 13 submitted (greenhouse 6, ashby 7; shadow 9, engine 3, user 1); verified 872 -> 885. Final today: NEEDS YOU 20,
  FAILED 16, SKIPPED 35, ERROR 3, FLAGGED 1. Host had ~1 GB free: governor held 1 applier all run.
- Commits (local, NOT pushed; image regen-applier:local rebuilt with all): deemed-export preset, fcfaad3 + 942ee79
  + 7386fa7 inbox matching/classifier/de-dup + `outcomes retag`, bb5be9a knockout guards (long-term sponsorship, age
  "or older"), b85679b company spread (1/company/pass, 3/company/7d), 31f1c35 Shadow tau cap 0.6 / wrong cost 1.5.
- Data (profile volume): deemed-export answer No; knockout saved-answer fixes (backup answers.json.bak-20261210);
  "desired salary" saved answer removed (posted-range midpoint wins). 76 outcome rows re-matched off "Engine".
- New crew: regen-spreader + skill regen-spread; skills updated (supply: resolve real URLs; all US states, CA first;
  answers: 12-10 less-cautious policy); Captain brief: "Initiative and command (user 12-10)".
- NEXT 1: the 8 export-answer resubmit batches (batches/done/answers_*export*.json) reached done/ with NO application
  event: find why the applier skipped them (claim_job / role_key seen?) and resubmit with deemed-export = No.
- NEXT 2: supply is the constraint (queue starved twice; most known GH/Lever/Ashby names already watched): Scout/Spreader
  with real-URL lookup; user has ~427 CAPTCHA/human-click jobs in the desk queue.
- User to-dos: one platform-familiarity answer (5 jobs); check 21 flagged outcome rows (offers / interviews / scam / OA
  that read like acks); one export-answer job to resubmit by hand (company list in the private run report).

## 12-12 clean stop (~22:05 PT, user asked, usage ~78%)
- 21 submitted today (verified 919 -> 940). Gear N, cap 0, keywords off, stack stopped.
- New: salesforce / fde / qa resume lanes (profile volume); Workday on by default (accounts ["workday"]); auto-drop of
  human-only blockers to workspace/dropped_urls.txt; Workday filler finds fields by input id; How-did-you-hear neutral order;
  unverified vault accounts open their old activation mail once and retry. All pushed (main 0030ac4).
- Image NOT rebuilt: the running containers had files copied in. Rebuild before the next start (compose build) or the fixes vanish.
- Next: rebuild image; confirm Workday desk submissions (RingCentral, tp, bah, micron) with the activation + id fixes;
  starve guard still alerts while the desk works (select() 0): count desk throughput; requeue should honor exclude_companies.

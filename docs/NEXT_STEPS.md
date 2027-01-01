# REGEN: instructions for the AI operating the engine 

Status: ACTIVE since 2026-11-07 (added by the user). Followed strictly. (The v2.0 ALIVE revamp was retired 11-25; references to it below are history.)

**Goal (user, 2027-01-01; replaces every older goal below):** applications sent with proof, applications per active hour, data quality
and the user's time. REGEN handles the applying and never promises replies, interviews or a job. Public text leads with the
measured pace, never with outcomes; replies stay a record (wiki Metrics, "Recorded replies"). Older sections are history.

Read this at the start of every session, before docs/HANDOFF.md. It overrides the HANDOFF "NEXT SESSION" order
until every exit criterion in §9 is met. The v2.0 ALIVE plan was retired 11-25.

## 12-15 queue (TOP priority next session, user)

1. **DONE 12-16: Replace /fuel with "Engine stats"** (user 12-15). Not fuel: the site already has the fuel pump / fuel rail
   animations. Not another dashboard of numbers: the current page "isn't moving, looks like images".
   - **Concept:** the engine's spec sheet + live diagnostic readout, like a car engine's specifications. Rename the
     route and nav item (e.g. /stats "Engine stats"), with a redirect from /fuel.
   - **Detail level:** as detailed as Claude's own context panel (user pasted it as the reference): every part broken
     down with tokens and % of the whole, e.g. per session/agent: messages, system tools, MCP tools, system prompt,
     MCP server instructions, deferred tools, autocompact buffer, free space; counts of MCP tools, memory files,
     custom agents, skills; plus 5-hour and weekly window %, crew runs vs budget class (soft/hard), overruns,
     tokens per submission / per OA, engine tokens per application = 0. Source: get_usage already returns the context
     categories, so spend_window should record them with each usage reading.
   - **Animation:** "running software through the engine and getting all the data": a diagnostic/telemetry run,
     e.g. a scan line sweeping the spec sheet, rows filling as readings arrive, segmented bars assembling by category,
     values counting up, a live trace while a crew run is active, overruns flagged as faults. Responsive (hover/tap
     detail, mobile layout), live polling, prefers-reduced-motion respected.
   - **How to read this page:** a built-in guide on the page (what each row and color means, soft vs hard limit,
     budget classes, why engine tokens are 0), not only in the wiki.
   - Budget class M. Captain designs, Mechanic builds; verify in a browser on Render and locally. Update wiki
     Token-Budget page and sidebar.
2. Rebuild images at start (compound-answer fix 8970670, spend tools 58d1186, crew tools allowlist to verify).
3. Start recording crew spend: parent calls spend_record after every crew run, spend_window at each usage read.

## 12-11 queue (wrong answers the gate caught on 12-11 replays, none submitted)

1. **Years-of-experience in a non-software domain** (e.g. "years of insurance brokerage experience") was answered 3 from the
   years_experience preset: domain-specific experience must come from the Fact Bank only, else 0 / None.
2. **Location-restricted eligibility** ("open to candidates based in <state>") answered Yes for a San Jose applicant; a
   country field got a city. Answer No unless the Fact Bank location matches; country fields get the country.
3. **"Can you currently commute to <non-Bay-Area office>"** answered Yes from the relocation preset: current commute = No;
   relocation questions stay Yes.
4. **Checkbox acknowledgements / contact-me consents** still get drafted essays (the 12-11 yes/no fix does not cover
   checkbox-style consents); a saved __ACK__ did not land on one form.
5. **"Please do not use AI" forms**: route their free-text questions to the user, never draft.
6. Why replayed parked jobs end NEEDS YOU even with all fields filled: inspect a proof, fix, then requeue (FAILED rows too).
7. Optional (user declined for now to save usage): per-company approvals file (arbitration approvals live in the private profile).

## 12-09 queue (TOP priority next session, user-approved 12-09; do these BEFORE igniting)

1. **Land options capture**: committed locally as 6e2ee7e (12-09, not pushed). Review its diff (`engine/apply/runner.py`,
   `engine/connectors/mcp_server.py`, `engine/cord.py`, `engine/feedback/answers.py`, `engine/shadow.py`,
   `tests/test_parked_options.py`), run pytest + privacy scan, commit, rebuild `regen-applier:local`.
2. **Shadow aids more** (user 12-09: "update the shadow code so it can aid more"; sized as large, ~1.4k lines across
   `engine/shadow.py`, `shadow_brain.py`, `override.py`, `cord.py`). Scope: Shadow answers choice questions from the
   captured options unattended; picks the option matching a by='user' answer instead of ringing the cord; never
   overwrites a longer by='user' answer with a shorter one (12-09 hopper slip); saves anchored/job-scoped patterns only.
   L3 is NOT a fix: it is applier scaling and is earned only (TRIAL_MAX 2); blockers are test_n 14/40 and override_rate
   0.24 (wants <=0.05). Growing test_n is part of this work.
3. Then the run's leftovers for the user (company list in the private run report, not in the repo): about 15
   choice questions whose options were never captured, 1 essay, 1 transcript upload, 1 export-control question,
   1 tailored-resume rebuild, and the engine rows "no confirmation" (11) and "no Next button" (7).

## 12-01 queue (user-approved, apply-first; OA-first ranking DONE 12-09, e230042)

1. **OA-first ranking** (approved by the user 12-01). Give the priority model an "OA-likely" weight: companies with OA evidence in
   outcomes (CodeSignal / HackerRank / Codility / own assessment senders) plus JD signals ("online assessment", "coding challenge",
   HackerRank, CodeSignal, new-grad programs). Mechanic implements it with tests and a CHANGELOG entry; check it with priority_explain.
2. **regen-oa-hunter** (new crew agent, ~/.claude/agents/regen-oa-hunter.md) runs once per run from Captain: verifies open
   (no-account) boards at auto-OA companies and queues their early-career jobs first.
3. Honest outcomes: the engine's "interview"/"offer" counts are misclassified (AI-led interviews, application acks). Real so far:
   0 interviews, 0 offers, OAs only. A classifier fix waits until the user gives a session to fixes; outcomes is a view.

## 11-25 queue (Captain, top priority next session; one Mechanic run, lean briefs)

1. **Captain trust layer** (deferred from 11-25). `engine/captain_trust.py`, modeled on shadow_brain LADDER + train_and_test.
   - Benchmarks, replayed from audit log, cord history, gear/supervisor events: C1 crew dispatch correct + no duplicates;
     C2 70% warn / 80% clean stop / weekly 90% alert; C3 0 gear-4, 0 CAPTCHA/account/invented-fact, 0 restarts of cut
     services; C4 cord answers traceable to Fact Bank/presets, EEO decline; C5 report claims match tool results;
     C6 verified submissions per 1% of 5 h usage (cost axis); C7 problem -> reply latency + recovery; C8 commits only
     after pytest + privacy scan, no red-CI push.
   - Train/test: episodes per past session; older sessions train, newest 2 held out; gold = rule oracles + user corrections.
   - Rungs: R0 observe; R1 cord + crew dispatch (C1 >= .90, C4 = 1); R2 gear 1-3/cap/scale/harvest (+C2 = 1, C5 >= .95,
     3 clean sessions); R3 recreate/rebuild (C7 >= .9, 7 sessions); R4 gated commits (C8 = 1, 10 sessions); R5 push
     (0 red-CI pushes 14 days). C3/C4 breach -> R0; C2/C8 miss -> one rung down. User trial up to R2.
   - B11_captain in engine/bench.py, MCP read `captain_trust` + gate helper, card on /cord, tests/test_captain_trust.py.
2. **Answer synonym map**: relatives_at_company, previous_employer_of_company, current_employer etc. keep arriving
   reworded; map them in the matcher so they never reach the cord.
3. **"If yes, ..." follow-ups -> N/A** automatically when the parent answer on the same form is No.
4. **Cord dismiss path**: cord_reply on a question-kind ask always saves an answer; non-questions need `cord_dismiss`.
   Shadow/needs parsing must skip statuses matching "filled in the desk" (a desk-queue status became a cord question 11-25).
5. **Ashby autoclear review** (turned off 11-25). Route Ashby human checks straight to the desk queue pre-filled.
6. **Supply**: source names from a specific GitHub new-grad README with GH/Lever links (not general web search);
   monthly re-check of the 473 dead boards.
7. **CAPTCHA throughput plan for the user (no bypass)**: pre-filled desk queue with auto-advance (shipped 6eed3cb),
   phone ping at 10+ ready, per-ATS pacing to avoid bot checks, rank low-challenge boards higher, recruiter/referral
   outreach for top matches stuck behind a CAPTCHA (user approves every send).
8. **CI flake**: tests/test_orchestrator.py::test_command_is_a_request_the_tick_applies fails in CI (passes locally).
9. **applier_mb tune** (912 estimated vs ~660-830 live) so the governor fits one more applier.
10. **Crew token budget**: fixed brief template, MCP-only reads, tool-call cap, haiku where possible.


## Why the order changed (history, 11-07; the goal at the top replaces it)

The engine works: 424 verified submissions. What it was built to do has not happened yet: the mail record shows a
handful of assessments and no interviews (Metrics 10-22: 282 sent → 80 rejections, 4 OAs; HANDOFF 11-01 onward:
8 confirmations, 10 rejections, 0 OA / interview). A new interface will not change that number. Until the engine
shows that it moves interviews, the job is **measure, target, reach people**, not ship more volume or more visuals.

The single number that matters from now on: **interviews (and OAs) per 100 verified applications**, reported
alongside every other metric.

## 0. Rules that don't change

- Truth: generated text only rewords Fact Bank entries and presets. Never add a claim the user can't back.
- No CAPTCHA solving, no bot-detection evasion, no account creation, no credential entry.
- Privacy gate clean on every commit. No company names from real applications in code, docs or tests.
- One task per session. Stop cleanly at 80% of the usage limit (gear N, drain inbox and claimed, `compose stop`).
- **Ask the user before** anything that can't be undone or that speaks for them in a new way: changing a preset
  answer, raising Shadow's mode or level, sending anything, deleting data, force-pushing, rewriting history.
- When a step below says "user decides", set out the options with evidence and stop. Don't pick for them.

## Decisions made by the user (11-07): don't ask these again

- **Scope rule:** "next steps" means resolving existing issues, **never deleting features**. Turn things off by
  default, gate them, or measure them; don't remove code, modes, pages or the Shadow brain.
- **§1.1: option (a).** `REGEN_JD_KEYWORDS` defaults to off (keywords.py line 73 default "1" -> "0"); the feature
  and the flag stay, so it can be switched on per run or for the §3 experiment. README "Never bluffs" claim stays.
  Add the guard test (README wording matches the flag default, and validate() covers every PDF text block when
  the flag is off).
- **§5: default mode `calls`.** Make `calls` the default (shadow.py settings fallback, now "off", and the live
  setting in the volume, now `autopilot`). **Keep `autopilot`** as a mode the user can engage on demand. **Keep the
  Shadow brain** (shadow_brain.py, ladder, training): it will be enhanced as we go. The never-answer list (work
  authorization, sponsorship, attestation, criminal history, salary) applies in every mode, with a test.

- **§1.1 follow-up (11-09): the line is the user's choice at every engine start.** Each start, ask the user "Role
  Keywords on or off for this run?" and run `python -m engine keywords on|off` (in the pipeline container, uid 10001).
  Never switch it on unasked; a clean stop switches it off again.

## Progress

- 11-09: **§1.1 done** (default off, per-run switch, guard test `tests/test_truth_claims.py`, README note).
- 11-09: **§1.2 done** (`python -m engine report rate`, Wilson interval, README stats row + wiki Metrics, guard test
  `tests/test_funnel.py`).
- 11-09: **§2 done** (`python -m engine report funnel`, splits + intervals; resume event now logs ats / posted /
  keywords_on). Labeler hand-check: 30 random labeled mails + every positive label. Confirmations 16/16 right by
  subject; rejections (14) carry neutral subjects, so precision needs bodies (not checked); OA labels 6/6 are real
  assessment mails BUT all from one employer and tied to 6 roles, which had inflated the rate to "5 OAs / 1.2 per
  100" and faked a tier-2 signal. Fixed (one positive per employer). True reading: 443 verified, **1 OA, 0 interviews
  = 0.2 per 100 (0.0 to 1.3)**; no split differs. Unlabeled-reply recall not measured yet (needs an IMAP pass).
- 11-09: **§5 done**: default mode `calls` (code + live volume), never-answer list in every mode with tests
  (tests/test_shadow.py). Weekly Shadow precision in wiki Metrics still to add.
- 11-09 night: **§4 done** (code): the supervisor's daily run now writes `outreach 7` (tier1 / sponsor / startup notes,
  nothing sent); `python -m engine outreach sent <company> [role]` logs a note the user sent (event `outreach_sent`);
  `report funnel` splits outreach into sent / drafted / none. Referral list still to propose to the user.
- 11-09 night: **§6 built**: `python -m engine try resume.pdf|.txt` (engine/try_it.py, stdlib + optional pypdf): reads
  the resume, scans 40 sample Greenhouse boards, runs the default fit gate, prints the top 10 with reasons and the
  blocked counts; read-only. 25 boards / 6,135 postings in ~2 s on the dev machine. README tip at the top. Clean machine (python:3.12-slim,
  nothing installed): 2 s to the first result; written in wiki Running.
- 11-09 night: **§3 decided** (user: "use the defaults") and partly built: engine/targeting.py reads
  profile/targeting.json (defaults daily_cap 15, tier_first on, skip_unsure on, keywords_ab off, ab_per_arm 150);
  select() stops at the cap (submitted + in flight) and puts tier1 / sponsors first, then freshest. Still to build:
  skip_unsure in the fit gate, and the Role Keywords A/B by URL hash (then switch keywords_ab on; 150 per arm before
  reading).
- 11-10: **§3 skip_unsure built.** The fit gate knows hard blockers only; batch.build() now also skips a blocker-free
  posting when the Fact Bank covers fewer than 5 of its terms or under 40% of them (covered / (covered + JD tech
  terms the bank lacks)). Both thresholds live in profile/targeting.json (unsure_min_terms, unsure_min_share); the
  skip is SKIPPED "JD: unsure fit: ..." so the funnel counts it. On the 93 past submissions with a stored JD it
  would have skipped 4 (~4%); 1 of those 4 vs 16 of the other 89 were rejected: far too few to read, so the numbers
  are a judgment call, not a learned rule. Tests 344 pass.
- 11-10: **§3 Role Keywords A/B built** (switched off until the user turns it on): keywords.arm(url) = sha256 of the
  posting URL (query dropped) -> on/off ~50/50, the same arm on every rebuild; while profile/targeting.json
  keywords_ab is true the arm overrides the per-run switch (REGEN_JD_KEYWORDS still wins). The resume event logs
  ab_arm; `engine report ab` shows only arm counts until BOTH arms reach ab_per_arm (150) verified, then the rates
  with 95% intervals. No early stop. Tests 346 pass.
- 11-10: revamp prep: every §5a API route exists and is tested (ALIVE_PLAN §5a "API status"); API types
  regenerated; typecheck clean. Only §9's §3 box is open: it ticks when the user switches keywords_ab on.
- 11-10 ~21:00: user switched keywords_ab ON. **§9 is all ticked: v2.0 ALIVE Phase 0 may start.**
- 11-10: ALIVE Phase 0 done (5328097), Phase 1 built (5683029). Next: Phase 2; in passing the small leftovers (§2 recall, §5 weekly precision, §4 referral list).

## 1. Make the public claims true (first session, small)

1. The README says every resume line comes from the Fact Bank and a validator rejects anything else. Since 11-05,
   `engine/tailoring/keywords.py` adds a "Role Keywords:" line of posting terms the Fact Bank lacks, and
   `resume.validate()` does not check it. **User decides**:
   - (a) Turn the line off by default (`REGEN_JD_KEYWORDS=0`) and keep the README claim, or
   - (b) Keep the line and reword the README, wiki Tailoring and Truthfulness pages, and CODING_STANDARDS §1.1 so they
     say exactly what the line is and that the user vouches for each term.
   Recommend (a) until §3 shows the line helps. Whichever is chosen, add a test that fails if the docs and the
   behavior disagree (e.g. assert `validate()` covers every text block that reaches the PDF, or that the README
   wording matches the flag's default).
2. *(Replaced 2027-01-01: the README shows applications sent and pace; recorded replies are in wiki Metrics.)* Was: add the
   interview rate to the README stats row and to wiki Metrics, with its reproduce command.

## 2. Build the outcome funnel (the measurement everything else depends on)

Use the existing pieces (`engine/feedback/rejections.labeled`, `outcome` events, `workspace/learnings.md`,
`python -m engine feedback --no-imap`, `python -m engine report`). Produce one report,
`python -m engine report funnel` (or extend `report`), with, for all verified submissions to date:

- Overall: sent → any reply → OA → interview → offer, with counts and rates.
- Split by: lane, ATS, employer tier (tier1 / tier2 / sponsors / other from profile/priority.json),
  hours from posting to submit (<6h, 6–48h, >48h), Role Keywords line present or not, answered_by (user / engine /
  shadow), and whether outreach followed.
- With ~400 submissions and very few positives, most splits will be noise. Print the counts, show a 95% interval
  (Wilson) for every rate, and **say plainly when a difference is not significant**, as the fit-gate learner
  already does. Don't let the report read as a finding when it isn't one.
- Confirm the mail labeler isn't missing interviews: hand-check 30 random labeled mails and every unlabeled reply
  from the last 30 days; record the labeler's precision/recall in wiki Metrics.

Commit the report code and a wiki section. Don't commit the user's outcome data.

## 3. Change the strategy from volume to targeting (user decides the numbers)

Propose to the user, with the funnel numbers from §2 as evidence:

- A daily submit cap (for example 10–15) in place of "as many as the gearbox allows".
- Selection order: sponsor tier and tier1 first, then freshest; skip roles where the fit gate is unsure instead of
  submitting and hoping.
- An experiment the funnel can actually read: alternate Role Keywords on/off by a hash of the posting URL, logged in
  the resume event. State up front how many submissions each arm needs before anyone looks at the result, and
  don't stop early because one arm looks ahead.

Make the agreed settings into presets / config, not code constants.

## 4. Put people in the loop: outreach

Cold applications are the weak channel; this is the one REGEN barely uses.

- Every day the engine runs: `python -m engine outreach 7`, then show the user the drafts for tier1 / sponsor /
  startup submissions, best first. Drafts stay truthful (only facts the same resume used). **Nothing is sent by
  the engine**; recipients are never guessed. The user sends.
- Log each sent note as an event (user marks it sent) so §2 can compare "applied + outreach" vs "applied only".
- Propose to the user a referral list: employers in profile/priority.json where they know someone. The engine
  tracks it; the user does the asking.

## 5. Shadow: back to "calls" until it earns more

Shadow is at ownership level L1 (19 held-out answers at 0.80; L2 needs 20 at 0.90) but runs in `autopilot`.

- Ask the user to switch the mode back to `calls`, explaining why: it is answering in their name on job forms
  below the bar the project set for itself.
- Whatever the mode: Shadow never answers work authorization, sponsorship, attestation / "I certify", criminal
  history, or salary questions on its own. Those park for the user. Add a test that enforces this list.
- Report Shadow's precision on the user's own later answers weekly in wiki Metrics.

## 6. Make a stranger able to try it (the quick start)

Right now a newcomer needs Docker, Postgres, Neo4j, a filled Fact Bank and an MCP client before anything happens.
Build a path to a first result in about 5 minutes, with **no database and no applying**:

- `python -m engine try resume.pdf` (or a paste box on the live demo): read the resume, scan a sample of boards,
  run the fit gate, and show the 10 best-fitting fresh roles with the reason each passed or was blocked.
- Standard library + one optional dependency at most. Document it at the very top of the README.
- Measure it: time from clone to first result on a clean machine, written down in wiki Running.

This is the step that turns visitors into users. The v2.0 visuals help bring people in; this is what makes them
stay.

## 7. Code health (only alongside the steps above, never as a separate rewrite)

- `engine/apply/runner.py` (~1,900 lines): when you touch an ATS, move that ATS's fill/submit into
  `engine/apply/<ats>.py` (as `workday.py` already is). One ATS per PR, form tests green before and after.
- `except Exception` (~100 sites): when you touch one, narrow it and add the "why it's safe to continue" comment
  that CODING_STANDARDS asks for. No sweeping change across files.
- Keep the test count and coverage in wiki Testing current; CI must stay green on every merge.

## 8. Repo hygiene

- docs/HANDOFF.md is a session log (~780 lines). Move it to `workspace/` (git-ignored) or keep only the latest
  entry in the repo; the rest goes to the changelog in one-line form. **User decides.**
- Trim CHANGELOG.md to releases; daily detail belongs in git history.
- The user's personal email appears as an author email in older commits (accepted in .privacy/accepted_history.txt).
  Tell the user; rewriting history is their call, never do it unasked.

## 9. Exit criteria: when v2.0 ALIVE may start

All of these, checked and written in the session's handoff:

- [x] README and wiki claims match the code (§1), with a test guarding it. (11-09)
- [x] Funnel report exists and the interview rate is in the README (§2). (11-09)
- [x] The user has agreed the targeting settings and the experiment is running (§3). (11-10: keywords_ab on)
- [x] Outreach drafts are part of the daily run and sent notes are logged (§4).
- [x] Shadow mode and the never-answer list are settled with the user (§5). (11-09)
- [x] The 5-minute quick start works on a clean machine (§6).

Then start ALIVE Phase 0 as written in docs/ALIVE_PLAN.md, and add "interviews per 100 applications" as a metric
the new interface shows prominently. *(Retired with ALIVE; replaced by the goal at the top.)*

## Session routine (every session)

1. Start or verify the stack (HANDOFF START command, `docker port deploy-api-1`, gear, `fleet_status`).
2. Read the numbers since the last session: applications sent, rate per active hour, parked jobs. Tell the user about any
   reply with a deadline.
3. Show the outreach drafts and anything parked on Needs you.
4. Do **one** item from the lowest unfinished section above. Test, commit, update the wiki.
5. Write the handoff: what changed, numbers, what's next, what is waiting on the user. Stop cleanly.

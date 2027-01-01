# Changelog

Every change to the engine, newest first. Each entry says **what** changed, **why**, and **how to verify** it,
so a reviewer can check the work without reading the whole diff.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow the README roadmap.

## [Unreleased] - 2027-01-01 - REGEN is selective, not a mass applier

- README, wiki Home, FAQ, Metrics and the web front page lead with what REGEN turns down: 6,000 of the 8,188 postings it read to 2026-12-31, with a median of one application per employer. Why: a headline of volume and pace read as mass applying. Totals and pace stay, lower down.
- `docs/assets/selective.svg` replaces `pace.svg`.
- `.privacy/accepted_history.txt`: accepts merge commit ccfd7f6 (PR 39), made by GitHub with the account's public email. The owner approved it.
- Verify: `python -m pytest tests/test_funnel.py tests/test_truth_claims.py -q`.

## [Unreleased] - 2027-01-01 - New positioning: the applying is done, your time is back

- README rewritten; wiki, NEXT_STEPS, PLAN, FRONTEND and the web front page now lead with applications sent, pace per active hour and the user's time. Why: REGEN controls the applying, not what an employer does next, so it no longer leads with interviews, assessments or being first in the queue.
- Wiki Metrics: new totals to 2026-12-31 (1,439 sent with proof, 15.1 per active hour in December, best day 90), what each term means, and the model results with their errors. Recorded replies stay there as a record.
- `docs/assets/pace.svg`: applications sent by week, from totals only.
- `tests/test_funnel.py`: the README guard now checks the new promise. It used to require the interview rate beside "applications sent"; now it requires the reproduce command, the date and the sentence that no reply is promised.
- Verify: `python -m pytest tests/test_funnel.py tests/test_truth_claims.py -q`.

## [Unreleased] - 2027-01-01 - Anti-scam notices are not scams

- `engine/discovery/trust.py`: a fee phrase is excused when its own clause says the employer does not charge it, or when it is a vehicle registration fee. A "but", "only", "you" or a dollar amount in between, or any other fee request in the posting, still flags it. Why: "will never charge a candidate a registration fee" was read as pay to apply; the rule had blocked 50 postings, 24 of them for no other reason.
- Verify: `python -m pytest tests/test_pay_to_apply_0101.py -q`.
- Checked: of the 12 blocked postings with saved text, the old rule flags 11 and the new one none. The text of the other 38 was not saved, so they were not checked.

## [Unreleased] - 2027-01-01 - Workday 429s are retried; Monster alerts are read

- `engine/discovery/ats.py`: Workday descriptions are read one at a time with a gap (`REGEN_WORKDAY_READ_GAP_S`, 3 s), and after a 429 nothing more is sent for a while (`REGEN_WORKDAY_READ_REST_S`, 900 s). Why: up to 8 were read at once, Workday refused them, and the refused jobs were marked skipped for good.
- `engine/discovery/reach.py`, `engine/tailoring/batch.py`: a job that could not be read is retried after 1 h, 6 h and 24 h; the reason shows from the third try and the next one is final. A read put off by the rest is not counted as a try. `reach.recover()` makes rows skipped the old way retryable (safe to repeat); it did so for 570 rows.
- `engine/apply/workday.py`: the desk takes a retry you answered first, then the freshest posting, then an employer with a verified sign-in (it went by file name). The desk line is capped at 40 (`REGEN_DESK_CAP`).
- `engine/apply/workday.py`: a long required question now gets the second fill pass (the error text is cut at 80 characters), and a social profile box takes only a real URL, never "Yes".
- `engine/discovery/alerts.py`: Monster alert emails are read (title, company and location).
- Verify: `python -m pytest tests/test_reach_429_0101.py tests/test_workday_refill_0101.py tests/test_vc.py tests/test_alerts_senders_1211.py -q`.
- Tested: the full suite ran 1,092 tests, 1,091 passed and 1 failed and was fixed; that file and the new tests were re-run (25 passed). The full suite was not re-run after the fix.
- Unproven: no recovered row had been read when this was written, so nothing is claimed about jobs or applications gained.

## [Unreleased] - 2026-12-31 - Accuracy questions are never guessed

- `engine/discovery/ats.py`: Greenhouse gets at most 8 requests a second from its own few threads; a 429 pauses and slows them, and the board is asked again. Why: a full scan was refused part-way and the refused boards looked empty. Verify: `python -m pytest tests/test_greenhouse_pace_1231.py`.
- `engine/discovery/ats.py`: Rippling gets at most 4 requests a second. Workable boards take turns, longest unread first, and a scan stops asking Workable at its first refusal. Why: 40 Rippling and 341 Workable boards were refused in one scan; Workable answers about 65, then blocks for minutes, so waiting does not help. Verify: `python -m pytest tests/test_workable_turns_1231.py`.
- `engine/discovery/scan.py`: the scan line says how many boards could not be read.
- `engine/apply/runner.py`: a yes/no question about the truth or accuracy of the application parks unless you have a saved answer. Why: the "Have you ..." rule answers No when nothing backs a claim, so one form said the information was not accurate. Verify: `python -m pytest tests/test_truth_questions_1231.py`.

## [Unreleased] - 2026-12-29 - Yes/no questions after a statement, late fields, the sign-in note

- `engine/apply/runner.py`: "located in <place>? If not, willing to relocate?" follows the relocation preset; a yes/no question after a statement is never drafted from the resume (no answer: it parks); "type in the 9th word" is a human check; Greenhouse fields drawn after an earlier answer are filled; an Ashby question redrawn while being answered is found again; a graduation date picker takes the preset `graduation_date` only. Why: a wrong No, resume text in two forms, a race box left empty, a sponsorship question that always parked.
- `engine/apply/runner.py`: a number-only box gets a phone number as 10 digits and an amount without "$" or commas; anything else is left for you. Why: "+1 ..." was refused and the form parked.
- `engine/apply/runner.py`: "bound by any agreements with another employer that might restrict ..." gets your non-compete answer. Why: "agree" inside "agreement" made it an acknowledgment, which ticks Yes.
- `engine/apply/workday.py`: a date Workday shows but rejects as empty is typed again as key presses. The desk waits out its gap before it takes a request. Why: a restart during the gap lost the job.
- `engine/discovery/filters.py`: more countries and regions (Africa, Middle East, Latin America ...) count as outside the US. Why: "... (Algeria) (Remote)" was queued as US remote.
- `engine/pipeline.py`, `engine/requeue.py`: `workspace/company_caps_30d.json` can give one company its own 30-day limit. Why: a recruiter lists jobs at many employers, so 5 is too tight there.
- `engine/apply/runner.py`: "Your Resume/CV", "Your Name" and "State or Province" are recognised, and an upload box is never answered with drafted text. Why: such forms parked on boxes that were already filled.
- `engine/apply/drafts.py`: a "Street" box is never drafted.
- `engine/feedback/answers.py`: the desk's "[sign-in screen: ...]" note is not part of the question; a one-word question's answer stays with its job. Why: such saved answers never matched the form again.
- Verify: `python -m pytest tests/test_form_bugs_1229.py`.

## [Unreleased] - 2026-12-28 - Relocation need, follow-up boxes, code mail for dashed employer names

- `engine/apply/runner.py`: "I will need relocation" follows the job's location (Yes outside the Bay Area, No in it or remote, yours when unknown); a bare "Please specify" is never drafted from the resume; "From where do you intend to work?" takes the home city. Why: a wrong No and resume text in follow-up boxes. Verify: `python -m pytest tests/test_form_fixes_1228.py`.
- `engine/safety.py`: "authorized ... and do not require current or future sponsorship" and "without employer-sponsored visa support" are the long-term question (No) for both the answer and the airbag. Why: a right No was stopped and a wrong Yes got through.
- `engine/apply/codes.py`: the code mail's company matches any leading " - " part of the job name. Why: an employer name containing " - " never got its code. Verify: same test file.

## [Unreleased] - 2026-12-26 - Any employer, Field of Study, open to relocating

- `engine/safety.py`, `tests/test_any_employer_1226.py`: "authorized to work for any employer in the US" is Yes on a time-limited work permit (the user's decision); wordings that say permanent, unrestricted or indefinite stay No. Why: the check before submit blocked the Yes. Verify: `python -m pytest tests/test_any_employer_1226.py`.
- `engine/apply/workday.py`, `tests/test_field_of_study_1226.py`: Field of Study takes the listed name of the same field ("Computer and Information Science" for "Computer Science"), never a neighbouring field. Why: schools without the short name stopped every form there. Verify: `python -m pytest tests/test_field_of_study_1226.py`.
- `engine/apply/runner.py`, `tests/test_relocation_open_1226.py`: "If you are not located in that area, are you open to relocation?" is about the move, so it takes the relocation preset. Why: the area rule answered No over the preset and any saved answer. Verify: `python -m pytest tests/test_relocation_open_1226.py`.

## [Unreleased] - 2026-12-25 - Workday source list and disability boxes

- `engine/apply/workday.py`, `tests/test_workday_choices_1225.py`: "How Did You Hear About Us?" finds its row again after scrolling, waits up to 6 s for the choice to show, and removes a choice that is not the one meant. It waits up to 12 s for the list to open, scrolls through all of it before choosing, never types a search there, and logs an error instead of hiding it. Why: the list redraws while it scrolls and a search takes its nearest match, so forms got another board and stopped. Verify: `python -m pytest tests/test_workday_choices_1225.py`.
- `engine/apply/workday.py`: a source group with no neutral choice leads back to the next group (company website), and a Degree list of short names ("M. Sc.", "BTech") takes the option that is the same degree; BS stands in for a B.Tech. the list lacks (the user's choice). Why: aampower, kiongroup and broadridge stopped there. Verify: same tests.
- `engine/apply/runner.py`: questions about an existing I-140 or an H-1B max-out date take the presets, not the sponsorship Yes; `engine/apply/workday.py`: a dropdown that shows no choices is opened once more. Why: one form would have claimed an approved I-140; msk and aampower stopped on empty dropdowns. Verify: same tests.
- `engine/apply/workday.py`: "I do not want to answer" is no longer reported as a question when another box of its group is ticked. Why: it stopped finished disability pages. Verify: same tests.

## [Unreleased] - 2026-12-25 - Permanent work rights, years for a named tool or industry

- `engine/safety.py`, `tests/test_named_years_1225.py`: "without sponsorship (a US citizen or Permanent Resident)" takes the `unrestricted_work_authorization` preset, and the check before submit stops a Yes. Why: one form got a false Yes. A list that also names OPT, an EAD or "otherwise authorized" is unchanged.
- `engine/apply/runner.py`: years for a named tool or industry the Fact Bank does not show are 0, even when a broad "years of experience" answer is saved. Why: the broad answer hid the existing check, so forms got 3 years of WebRTC, Django or C#. Verify: `python -m pytest tests/test_named_years_1225.py`.

## [Unreleased] - 2026-12-25 - Nationality

- `engine/apply/runner.py`, `tests/test_nationality_1225.py`: a field that is only "Nationality" takes the `citizenship_country` preset. Why: a form received a resume paragraph there. Verify: `python -m pytest tests/test_nationality_1225.py`.

## [Unreleased] - 2026-12-25 - Relocation to a named place, container memory

- `engine/apply/runner.py`, `tests/test_relocation_1225.py`: "Would you require relocation to <city>?" is Yes for a place away from home and No for the home metro or state. Questions about relocation assistance keep their preset. Why: the assistance rule answered No for Irvine. Verify: `python -m pytest tests/test_relocation_1225.py`.
- `deploy/bank.compose.yml`: `answers` 256 -> 384 MB, `mcp` 512 -> 768 MB. Why: they sat at 252 and 509 MB. Verify: `docker stats --no-stream`.

## [Unreleased] - 2026-12-24 - Education questions

- `engine/apply/runner.py`, `tests/test_education_1224.py`: "Are you currently pursuing a degree?" takes the `currently_enrolled` preset, and "highest level of education" stays a level when its instructions mention a graduation date. "Pursuing or completed" is left to a saved answer or a person. Why: the first got the degree name and the second got a date. Verify: `python -m pytest tests/test_education_1224.py`.

## [Unreleased] - 2026-12-24 - Up to 5 applications per company in 30 days

- `engine/pipeline.py`, `tests/test_knockout_1210.py`: the per-company limit goes from 3 to 5 per 30 days (still 1 per pass). Why: the user's choice; most usable jobs outside Workday were held by the limit. Verify: `python -m pytest tests/test_knockout_1210.py`.

## [Unreleased] - 2026-12-24 - Unrestricted work authorization

- `engine/safety.py`, `engine/apply/runner.py`, `tests/test_unrestricted_1224.py`: every wording that asks for unrestricted or permanent work rights takes the `unrestricted_work_authorization` preset, and the check before submit stops an answer that disagrees with it. Why: "unrestricted work authorization" fell through to the general "authorized to work" rule and got a Yes. Verify: `python -m pytest tests/test_unrestricted_1224.py`.

## [Unreleased] - 2026-12-24 - Pronouns from presets

- `engine/apply/self_id.py`, `engine/apply/runner.py`, `tests/test_pronouns_1224.py`: a pronouns question takes the user's own answer from the `self_pronouns` preset. Without the preset, without an exact option ("He/They" is not "he/him"), or mixed with another topic, it is still declined. Why: a form with a required pronouns list parked. Verify: `python -m pytest tests/test_pronouns_1224.py`.

## [Unreleased] - 2026-12-22 - Sponsorship lists that name the visa

- `engine/safety.py`, `tests/test_visa_choice_1222.py`: "H1B" or "OPT" picked for "will you require sponsorship" agrees with a Yes preset. Why: the check stopped two Notion jobs whose list has no Yes. Verify: `python -m pytest tests/test_visa_choice_1222.py`.

## [Unreleased] - 2026-12-22 - README and wiki brought up to date

- `README.md` and wiki (Tailoring, Shadow, Apply engine, Testing, Metrics, Evidence, Home): current counts from `report rate`, the approved-lines resume, the own-words rule, Workday form fixes. Why: the counts were from 12-13, and "2 OAs per 100" counted OA mails that no verified application matched. Verify: `python -m engine report rate`.

## [Unreleased] - 2026-12-22 - Resumes: no weak matches, four projects told fully

- `engine/tailoring/{tailor,resume,compose}.py`, `docs/RESUME_RULES.md`, `tests/test_resume_focus_1222.py`: specialist lines print only when the posting is about them, 4 projects and 9 bullets per job at most, measured results win ties, and a headline phrase needs its leading word in the posting. Why: the user's review (semiconductor and POS lines on a newsroom AI resume, 7 projects). Verify: `python -m pytest tests/test_resume_focus_1222.py`.

## [Unreleased] - 2026-12-22 - "DO NOT use AI" questions take the user's own text

- `engine/apply/runner.py`, `engine/feedback/answers.py`, `tests/test_own_words_1222.py`: an answer the user typed for that one job is entered word for word; Shadow and the crew are refused, and nothing is reused on other jobs. Why: the block also stopped the user's own answer. Verify: `python -m pytest tests/test_own_words_1222.py`.

## [Unreleased] - 2026-12-22 - Resumes built from approved lines, ATS gate on every PDF

- `engine/tailoring/{resume,tailor,compose,keywords,ats_gate}.py`, `fonts/LiberationSerif-*`, `docs/RESUME_RULES.md`: approved full-width lines from the Fact Bank, headline terms backed by a printed line, posting-led ranking and bold, serif face, page filled to the margin, ATS gate, and a known-tools list for Role Keywords. Why: the user's review found junk keywords, headline tools with no evidence below, short lines and a gap at the bottom. Verify: `python -m pytest tests/test_one_line_bullets.py tests/test_truth_claims.py`, then `python -m engine.tailoring.selftest`.
- `engine/apply/runner.py`, `tests/test_ai_used_1222.py`: "Did you use AI for this application?" is never answered by the engine; the form waits for the user. Why: the yes/no autofill guessed "No".

## [Unreleased] - 2026-12-17 - desk2 reports its own heartbeat

- `engine/apply/workday.py`, `deploy/bank.compose.yml`, `engine/agents.py`, `tests/test_desk2_beat_1217.py`: the desk beats under `REGEN_DESK_ROLE` (default `desk`); desk2 sets it to `desk2`. Why: both desks beat as `desk`, and `fleet()` keeps one row per non-applier role, so desk2 never showed in fleet_status (user 12-17). Verify: `python -m pytest -q tests/test_desk2_beat_1217.py`; fleet_status lists a `desk2` member.

## [Unreleased] - 2026-12-17 - Autodrop: timeouts and missing resumes after one retry

- `engine/autodrop.py`, `engine/pipeline.py`, `tests/test_autodrop_dead_1217.py`: a park whose blocker is a Playwright timeout (`Timeout Nms exceeded` on click/fill/check/goto) or a missing resume file (`[Errno 2] ... out/Resume`) now gets one normal retry (`latest_status` reads the first one as RETRY, never on Ashby) and is auto-dropped to `dropped_urls.txt` when it fails again, instead of sitting in the parked pile. Real questions and FLAG airbags never match. Why: user 12-17, 60 such parks were dropped by hand. Verify: `python -m pytest -q tests/test_autodrop_dead_1217.py`.

## [Unreleased] - 2026-12-16 - Engine stats page (replaces /fuel)

- `apps/web/app/stats/page.tsx`, `apps/web/app/stats.css`, `nav.tsx`, `next.config.mjs` (`/fuel` -> `/stats`), `engine/spend.py`, `engine/connectors/mcp_server.py` (`spend_window` takes `context`), `scripts/proxy_dataset.py`, `public/proxy/spend.json`, `tests/test_spend_1215.py`, `docs/wiki/Token-Budget.md`: "Engine stats" replaces the Fuel gauge: limits, per-part context breakdown with tokens and % of the whole (segmented bar + table, counts of MCP tools/skills/agents/memory files), per submission/OA, engine tokens 0, crew runs vs class with overruns flagged as faults, crew table, in-page "How to read this page", and a diagnostic-run animation (scan line, rows filling, bars assembling, counters, live trace; reduced-motion respected). `spend_window` stores the get_usage context categories (numbers and short names only, old rows still valid); `/api/spend` returns `context`, `context_trace` and per-agent `overruns`. Why: user 12-15, "isn't moving, looks like images". Verify: `python -m pytest -q tests/test_spend_1215.py`, `cd apps/web && npx tsc --noEmit && npm run build`, open `/stats`, `/fuel` redirects. Not done: the parent must pass `context` to `spend_window` at each usage read (NEXT_STEPS 12-15 item 3).

## [Unreleased] - 2026-12-15 - Fuel gauge (Claude token spend page)

- `engine/spend.py`, `GET /api/spend`, MCP `spend_record` / `spend_window`, `apps/web/app/fuel/page.tsx`, `scripts/proxy_dataset.py` (`public/proxy/spend.json`, synthetic), `docs/wiki/Token-Budget.md`: a "Fuel gauge" page after "Fuel rail": 5-hour / weekly / cycle tanks with dry-at from the burn rate, tokens per submission and OA, engine tokens (0), a budget-vs-actual bar per crew run (over-budget rows red), crew leaderboard, overrun log; the Fuel rail page links to it. Why: user 12-15, see where Claude tokens go against the class budgets. Counts only (agent, model, class, tokens), never prompt text; recorded by the parent agent, not the measured agent. Verify: `python -m pytest -q tests/test_spend_1215.py`, `cd apps/web && npx tsc --noEmit`, open `/fuel`. Not done: Postgres view for the ledger copy (data is JSONL under `workspace/spend/`), per-agent `yield` is empty on live data.

## [Unreleased] - 2026-12-15 - Token budget policy, compound skill answers

- `docs/TOKEN_BUDGET.md`: every task (main, Captain, crew) gets a token budget with a soft and a hard limit by budget class (XS/S/M/L), metered by the parent agent from `subagent_tokens`, with a global quota guard at 70%/80% of the 5-hour window and a glossary of the terms. Why: user 12-15, keep Claude usage on applying. Verify: read the doc; the same rule is the first section of every REGEN skill and crew agent.
- `engine/apply/runner.py` (8970670): "X and Y" experience questions answer Yes only if every named tech is in the Fact Bank ("or" keeps any-match). Why: Fashion Nova "AWS and GCP" got Yes with no GCP on file. Verify: `python -m pytest -q tests/test_compound_skills.py`.

## [Unreleased] - 2026-12-14 - Answer fixes from today's submissions

- `engine/apply/runner.py`, `engine/safety.py`, `engine/apply/drafts.py`: (1) authorization questions worded "for any employer / without restriction / indefinite basis / do not offer sponsorship / without current or future sponsorship" take the sponsorship-aware answer (No on OPT) and the airbag FLAGs a Yes; (2) "how many years" limited to a field or industry the Fact Bank does not show (Information Security Engineering, fintech/exchange SRE, insurance brokerage) answers 0, not total years; (3) a license-list box answers None, a self-rating answers the most positive option, and neither (nor a list field) is ever drafted from a resume summary; an experience question needs a third of its topics in one fact (or an adjacent one: hallucinations -> evaluation/guardrails); (4) "able to meet all job requirements ... with or without reasonable accommodations" answers Yes (presets onsite). Verify: `python -m pytest -q tests/test_answers_1214.py`.

## [Unreleased] - 2026-12-14 - OA-sender priority from real outcomes, `requeue --drop-human`

- `engine/discovery/priority.py`: the OA factor now also covers companies whose past applications brought an OA (outcome events kind `oa`) and the names in `workspace/oa_companies.txt` (regen-oa-hunter's list), besides the `oa` regex and `oa` lead tag. Weight is `oa_weight` in `profile/priority.json` (default 4, 0 = off; was a fixed 6). It only reorders inside a freshness band; cap, spread and fit gates run after. Verify: `priority_explain` shows `oa` in the parts; `pytest tests/test_priority_oa.py`.
- `engine/requeue.py`: `engine requeue --drop-human [--apply]` lists (dry by default) or closes parked NEEDS YOU jobs only a human can clear (CAPTCHA, Workday sign-in or account-create failed, video/voice recording, references with nothing on file, label-less field, email-verify/SSO) into `dropped_urls.txt`, one `supervisor` audit event (`drop_human`, with reason) each. Jobs that need a Fact Bank answer and the FLAG airbag are never touched. Verify: `pytest tests/test_requeue.py`.

## [Unreleased] - 2026-12-13 - Requeue pins, verification-mail race, free-text matching, two desks, docs refresh

- `engine requeue` (714835b): an answered job is pinned to its parked URL, so the replay hits the same posting. Dead parks (role already submitted under another posting, title filtered, refused by the batch builder) are dropped to `workspace/dropped_urls.txt` instead of lingering.
- `engine/apply/verify_mail.py` (81be6d5): every poll checks the newest mail, each message is fetched once, and a new Workday account waits 180 s for its verification mail (the race that made fresh accounts report "no mail").
- `engine/apply/drafts.py`, `runner.py` (49690cd): "built" matches whole words (a "what is the company building" question is a why question); incident, root-cause and debug questions are the persist kind; an unrecognised question gets plain facts; "what type of sponsorship, by when?" is answered from presets (status plus future H-1B need) instead of a bare "Yes".
- Two desks (user 12-13: split the desk in half): `desk` (noVNC, 1g) and `desk2` (background Workday filler, 1g, own profile volume `regen-desk2`) share `workspace/desk/inbox`; each request is claimed by an atomic rename, so no job is filled twice. `REGEN_DESK_PER_PASS` default 2 -> 8: the single desk sat idle while ~330 Workday jobs waited. The supervisor declares `desk2`.
- Docs: README status block, counts (946 verified, 17 OAs, 463 rejections, 8,654 boards, 609 tests) and crew row; wiki Home, Crew (Spreader), Apply-Engine (Workday desk, vault, auto-drop, requeue, free-text), Roadmap, FAQ and Technical-Reference; the retired ALIVE roadmap row and the stale "you create the Workday account" notes are removed.
- Why: parked jobs were replaying against the wrong URL or never leaving the park list; Workday accounts were created but the code mail was missed; two essays and a sponsorship-type question got the wrong answers.
- Verify: `python -m pytest -q tests/test_freetext_match_1213.py tests/test_requeue*.py`; `python -m engine requeue --dry-run`; `git grep -i "web-alive" -- README.md` is empty.

## [Unreleased] - 2026-12-10 - Knockout answers, outcome matching, employer spread, Shadow less cautious

- `engine alerts --imap` reads Indeed, Glassdoor, ZipRecruiter, Handshake and Jobright alert mail as well as LinkedIn (12-11): sender picked by exact From domain, the gmail_alerts.js layouts ported to Python (`message_rows`), new Jobright parser (title, company, location, link); same read-only mailbox, seen-set, US filter, dedupe and resolve-to-ATS step; the supervisor's hourly run covers all senders. Verify: `python -m pytest tests/test_alerts_senders_1211.py`.
- Ashby filler (12-11): Ashby's new markup renders checkbox groups ("select all that apply", acknowledgements) and value-select comboboxes ("How did you hear", "state of residence") as a bare `<fieldset class="_fieldEntry_...">`, so `ashby_fields` never visited them and ~35 parked jobs failed "Missing entry for required field". Now visited; comboboxes open their list first (`ashby_open_list`) instead of typing into a filtered list (careers page -> "<Co> careers page", else "Other"; state -> "CA" / "California (CA)"); a place search retries the city alone; a lone "I Acknowledge" box is ticked even when the notice mentions age (Snowflake); "select the location you intend to work from" answers the home place. Facts unchanged. Verify: `python -m pytest tests/test_ashby_fieldsets_1211.py`.
- Truthfulness fixes (12-11): `FOREIGN_WORK_Q` answers work eligibility in a named non-US country "No" before saved answers and rules (musixmatch "eligible to work in Italy?" got the US "Yes"); a "(yes or no)" question is never drafted into an essay (prowork.ai); Italian and other non-US cities added to `NON_US` so "Bologna or Remote" is no longer queued. Verify: `python -m pytest tests/test_wrong_answers_1211.py`.
- `engine shadow fields <job>|--all [--json]` (`engine/shadow_fields.py`): every blocking field of a parked job with label, type, options, required flag and whether the filler's matcher (`runner.answer_for` + job extras) already answers it; unanswered ones marked, so Shadow's aide answers a whole job in one pass. `engine requeue` now handles `-h/--help` and rejects unknown flags with a usage line instead of running. Verify: `python -m pytest tests/test_shadow_fields.py`.
- `engine requeue [--dry-run]` (`engine/requeue.py`): parked jobs whose blocking questions all have saved answers go back to the apply queue now (same matcher as the filler, batch via `answer_queue._retry`); skips human/account/airbag rows, queued or submitted jobs and the spread caps; logs a `requeue` event per job; idempotent. Verify: `python -m pytest tests/test_requeue.py`.
- Why: rejections traced to knockout answers (an export-control question answered Yes, "18 years or older" read as
  experience, "without sponsorship, now or in the future" answered from a broad saved Yes); rejection mail filed to the
  wrong company; applications bunched on a few employers; Shadow abstained on most parked questions.
- `engine/override.py`: a `deemed_export_license_needed` preset decides "does the deemed export rule affect you".
- `engine/apply/runner.py`: `LONG_TERM_Q` guard (any word order, "...or EAD") runs before saved answers; the age
  question also matches "18 years or older".
- `engine/feedback/inbox.py`: company-name fallback, explicit kind kept, closed-role / other-applicants phrasing counts
  as rejection, company+job de-dup, `outcomes retag`; one-word company names match whole words only.
- `engine/pipeline.py`: `REGEN_CO_PASS` (1) per company per pass, `REGEN_CO_WEEK` (3) per company in 7 days.
- `engine/shadow_brain.py`: confidence bar capped at `REGEN_SHADOW_TAU_MAX` (0.6), wrong-answer cost 1.5 (was 3).
- Docs: stale rate caps, gear-4 example and the retired v2.0 revamp page removed from README and wiki.
- Verify: `python -m pytest -q tests/test_knockout_1210.py tests/test_override.py tests/test_inbox_fallback.py tests/test_outcomes_1210.py tests/test_shadow*.py`

## [Unreleased] - 2026-12-09 - Parked choice questions keep their options

- Why: about 25 jobs parked on select/radio/checkbox questions whose option lists were never kept, so Shadow and
  Claude could not answer them and the user had to answer them in chat.
- `engine/apply/runner.py`: new `note_field_options()` records a required choice field's options when it is left
  unanswered (on-page select/radio/checkbox/button texts, or a peek into a closed dropdown: open, read, Escape;
  nothing is picked). Called from the Ashby, Lever, Greenhouse and Rippling fillers; YC's two radios note Yes/No;
  Workable and Workday already noted theirs. Options are kept at 12 x 80 chars (`answers.clip_options`).
  Proof text keeps 4,000 chars (was 1,500, which cut A-D option lists).
- `needs_by_question`: options are looked up spacing/case-insensitively (`answers.options_for`), 12 x 80 at most.
- `engine/shadow.py`: Shadow's cord ask for a choice question lists its options (`A) .. | B) ..`) in the text and
  in `context.options`; `engine/cord.py` keeps ask text up to 1,600 chars (was 600).
- Verify: `python -m pytest -q tests/test_parked_options.py` (includes a real-browser check of the option reader).

## [Unreleased] - 2026-12-09 - OA-first queue priority

- `engine/discovery/priority.py`: jobs at companies that send an automated online assessment get `oa` +6 in
  `score()`, so they lead their freshness band (bands stay strict). Companies come from the new `oa` regex in
  `profile/priority.json` (private: companies with a verified auto-OA plus OA-hunter candidates) or a lead tagged `oa: true`.
- `profile.example/priority.json` documents the `oa` key; `tests/test_priority_oa.py` covers it.

## [Unreleased] - 2026-12-06 - Resume: the user's layout, strict one-line bullets, packed page, ATS-clean text
Why: the user asked that engine resumes be ATS-proof and look like their own hand-made resumes (an SDE, a QA and a full-stack GenAI one):
small type, packed, no white space, keywords in bold, every bullet on exactly one
line, more content and skills. Extracted text from the old PDFs had U+007F for every bullet (built-in Helvetica writes "•" as
0x7F) and the word "LinkedIn" instead of the URL; the hand-made docx resumes' letter-spaced name and headings extract as
"S U M M A R Y". (An interim Jake's Resume layout, c5cabad, is replaced by this one.)
What: rules in docs/RESUME_RULES.md, enforced by engine/tailoring/resume.py: fit() raises instead of returning a resume that is
not one page, has a wrapped bullet (each bullet's real line count after layout) or fails the ATS read-back (qa.ats: no control /
replacement / private-use characters, SUMMARY / EXPERIENCE / TECHNICAL SKILLS / EDUCATION read whole, contact fields as text).
A fact prints only in a one-line wording (none -> left off, page refills); the picker takes the first JD-ranked wording filling
>= 90% of the line, else the fullest. Growth order: JD bullets, projects, more Fact Bank skill groups, other bullets. Layout:
Carlito (SIL OFL, engine/tailoring/fonts/, Vera fallback) embedded with a Unicode map, 8.0-9.4 pt, 0.25"/0.39" margins, ruled caps
headings, "Company — Title, City" + italic date right, bullets with bold keywords, technical skills as one justified block, awards
and papers one bullet each, education last; no letter spacing. Page fill now read from ReportLab's layout cursor (pypdf misread
wrapped-line positions). Fact Bank (profile/, local): one-line variants for 52 facts and shorter one-line project bullets, same
claims only. Rules registry gains a "Resume rules" group; regen-tailor, regen-captain and the regen-resume skill cite the rules.
No skill twice (hard: qa.skill_repeats read back from the PDF; the JD-spelled copy wins). JD alignment: every bank skills group
leads with the posting's terms and fill-added groups come best JD match first (tailor._skills_more); jd_spelling now prints the
JD's alias whenever the JD uses it ("Kubernetes (K8s)", "Go (Golang)"), even beside our spelling; the Role Keywords line is a
justified block that is never cut.
Verify: `python -m pytest -q tests` (tests/test_one_line_bullets.py); `python -m engine.tailoring.selftest 8` (gate now 0 wrapped).
Selftest 8/8 with JD-term ATS 100 on every sample, Role Keywords on and off (was 0/6; the two samples at 88 and 75 were missing
golang / k8s / large language models, the JD's spellings of skills the page had).

## [Unreleased] - 2026-12-06 - ATS account vault: the desk makes and uses Workday accounts (user approval)
Why: Workday puts every application behind a per-employer candidate account and the desk always stopped at "NEEDS YOU: sign in".
The user approved the engine making accounts with their one email and a strong password, stored in Postgres, and applying to those
jobs (reverses the 11-15 open_only rule for the ATSs they name).
What: engine/vault.py (Postgres table `ats_accounts`: host, ats, email, password_enc, status created/verified/failed/needs_user,
created_at, last_used, note; one random 24-char password per tenant, Fernet-encrypted with REGEN_VAULT_KEY from ../.env, which the
desk container gets and `python -m engine vault keygen` creates; no password in logs, events, proofs, API or MCP; new MCP tool
`vault_status` returns host/email/status only). engine/apply/workday.py account_step: sign in when the host is in the vault, else Create
Account (password stored BEFORE submit, account-terms box ticked), verify the email with the link from Gmail over IMAP
(engine/apply/verify_mail.py, tenant-host links only), then fill as before; a CAPTCHA, wrong password, lock or pre-existing account
parks the job as NEEDS YOU and marks the host needs_user (never an automatic password reset). Gate: profile/targeting.json
`"accounts": ["workday"]` (default empty) lets those ATSs into scan / queue / reach while the others stay out under open_only
(targeting.gated_ats); the pipeline sends listed Workday jobs to the desk, 2 per pass, one per company per day
(reach.queue_for_desk). Desk container: env_file ../.env, Postgres secret; Dockerfile adds cryptography.
Verify: tests/test_vault_accounts.py (17: crypto round trip, no password in an error status, gate lets workday in and keeps icims out,
create vs sign-in); `docker exec -u 10001 deploy-desk-1 python -m engine vault check` prints "key ok".

## [Unreleased] - 2026-12-04 · host RAM reserve is configurable; docs and public pages brought up to date
Why: the governor kept a fixed 1500 MB of host RAM free, so a second applier never fitted on a 16 GB Windows machine that is
allowed to page; and the README, wiki and control room still described the 11-13 numbers and had no page for the crew.
What: deploy/bank.compose.yml passes `REGEN_HOST_RESERVE_MB` (default 1500; the engine already read it in engine/governor.py) to
the supervisor; this run uses 300. README stats row and prose now match the 12-04 ledger (780 verified, 8,179 boards, 12 OAs; interviews
and offers counted as zero because the classifier misfiles acknowledgements) and add the crew and 70/80% session-limit rows; new wiki page
Crew (orchestrator agents, Claude crew and skills, run setup, cord, stop rule); Ignition, Gearbox and Configuration pages note the
`/regen-start` door and the reserve variable; the control room's MCP part said 35 tools (it is 43).
Verify: `grep REGEN_HOST_RESERVE_MB deploy/bank.compose.yml engine/governor.py`; the wiki sidebar lists Crew; the Render page /cord and
home show 43 tools after the deploy.

## [Unreleased] - 2026-11-30 · wrong submitted answers: built-it claims, open "which" questions, place answers
Why: five answers went out wrong on live forms today: "Have you personally built a multi-step AI agent / implemented a
RAG pipeline?" -> No (both are in the Fact Bank), "Which office ...?" -> Yes, "Are you able to work onsite in the
<company> location ... or relocate?" -> the saved city, and "Is there any other context about your sponsorship?" -> Yes.
What: experience_answer also reads "Have/did you (personally) built/implemented/designed/... X?" (BUILT_Q), plus an
AI-agent / tool-calling concept; open which/what/where questions never take a bare Yes/No rule or autofill; a short
saved pattern whose answer is a place never fills a yes/no question; "any other context/information" follow-ups -> No.
Verify: tests/test_wrong_answers_1130.py (5); full suite 484 passed.

## [Unreleased] - 2026-11-30 - Ashby place search: spell out your state
Why: Ashby's Location typeahead lists "City, California, United States"; the saved answer "City, CA, United States" matched
no option, so the box stayed empty and the job parked (Netic "Location"). Live read-only probe 11-30 confirmed the option text.
What: runner.spell_state() spells out only your own state abbreviation (Fact Bank/presets) and the combobox branch of set_field
retries the option match with it. Abridge's "Where in the United States..." and Netic's domain select are no longer on the live
forms (reworded to "Which state do you currently reside in?", which already matched), so they are not reproducible.
Verify: tests/test_ashby_place.py.

## [Unreleased] - 2026-11-30 · "Select a country" failures get one retry
Why: 8 Greenhouse jobs were final-FAILED "Select a country" (10-08..11-13). Live probe 11-30 (two live forms, embed and
job-boards forms): the phone-country react-select takes "United States +1" with the current filler (control shows +1,
no required input left), so the filler is not broken now; the failures were transient (covered/slow widget) and a FAILED
is final, so they sat parked. 4 of the 8 postings are closed (redirected to the board home).
What: engine/pipeline.py RETRYABLE gains "Select a country" (first failure only, never Ashby).
Verify: tests/test_country_retry.py.

## [Unreleased] - 2026-11-30 · regen-engine MCP follows the stack after a cold start
Why: scripts/mcp_stdio.py chose its backend once at launch. A Claude session opened before the stack was up stayed
on the stale local folders all session (engine_status: 74 verified vs 688 in the bank).
What: the wrapper is now a line proxy. While on the local fallback it re-checks deploy-pipeline-1 (at most every
15 s, only when a request arrives); once it is up it starts the container server, replays the initialize handshake
(replies swallowed) and forwards from then on.
Verify: open a session with the stack down, start the stack, call engine_status: verified matches the bank.

## [Unreleased] - 2026-11-29 · pre-gate, fast select loop, Greenhouse option matching, CV uploads
Why: the 11-28 engine review found 49% of picked jobs dropped by the JD gate AFTER taking an Ashby slot, ~4-5 min of
board scan before every select, and every Greenhouse fill parking on a select whose saved answer didn't match.
- **Skill-years, conduct and fixed-list location answers** (`apply/runner.py`, 11-29 run): "How many years with
  <tool>?" answers your years only when the Fact Bank backs the tool, else 0 (was 3 for Power BI); "a minimum two (2)
  years" goes to the yes/no rule; "involuntarily terminated / asked to resign" answers No instead of a drafted
  paragraph; Greenhouse location selects that are fixed lists ("US - California", "USA (other than New York)") are
  picked from the list (`region_option`) before the places search; "authorized to work" maps to "...for any
  employer". Verify: `pytest tests/test_v08.py -k skill_years`.
- **Truthfulness gate on force-draft** (`apply/drafts.py`): force-draft no longer fills Twitter/Scholar/languages/
  location/accommodation/event boxes it has no fact for. **Degree rule** (`apply/runner.py`): "Master's with a focus
  on X" and "anything else about work authorization" are no longer auto-Yes. Verify: `pytest tests/test_v08.py`.
- **Supervisor boot grace** (`supervisor.py`): warning lights wait 3 min after start, so a booting api / stale
  answers beat no longer rings the cord on every start.
- **Pre-gate at discovery** (`engine/gatecache.py`, `pipeline.py`, `tailoring/batch.py`): the JD fetch + fit gate runs
  when a job is found and the verdict is cached; select() spends Ashby slots only on pre-passed jobs. Same gate, same
  verdicts, just earlier. Live: first pass gated 40 (26 pass / 14 skip).
- **Select loop decoupled from the scan** (`pipeline.py`, `discovery/scan.py`): select/dispatch from the queue every
  ~1 min, hot boards every 3 min, full scan every ~12 min.
- **cord_reply** (`cord.py`) no longer saves "no truthful answer" style replies as reusable answers (one had been
  saved under the bare pattern "cv").
- **CV uploads** (`runner.py`): a file field labelled "CV" / "Curriculum Vitae" gets the tailored resume (Ashby + GH).
- **Greenhouse selects** (`runner.py`): leading Yes/No of a sentence answer picks the Yes/No option; "Decline to answer"
  maps to "I don't wish to answer" / "Prefer not to say"; the chosen value is verified (`stuck`) and re-picked once;
  employer not in the list -> "Other" + the employer name (not a paragraph) in "If 'Other'"; a single job-email
  consent checkbox with a non-boolean answer is ticked, other lone checkboxes left alone.
- Not done (next): graduation-window options ("I've already graduated") for a past year; option lists stored on
  NEEDS YOU rows for non-Yes/No questions (CPI Charlotte drive-radius).
- Verify: `python -m pytest -q` (472 passed; tests/test_changes_1128.py, tests/test_select_matching.py).

## [Unreleased] - 2026-11-28 · form-filler gaps (places autocomplete, option wording)
- **Greenhouse Location boxes:** a remote places search returns nothing for "<City>, <ST>, United States" (Optiver,
  Dropbox, Atto parked on "Current Location"). `set_gh` now types the city, waits up to ~4 s for suggestions and picks
  via `location_option`: the home city with the home state, else "City, United States", else the state itself; never
  another city or country. No fit -> stays parked.
- **Option wording:** `DECLINE` knows "I don't wish to answer", "Decline to self-identify", "rather not say";
  `ACK` knows certify/attest/affirm/verify/declare; a degree year ("2022") matches exact, "2022 or earlier",
  "before/after N" and ranges, never another year (DV Trading). The LGB question is an EEO decline (84.51), and the
  "when did you complete ... bachelor's" wording is answered from the Fact Bank (Brattle).
- Verify: `pytest tests/test_forms_1128.py`.

## [Unreleased] - 2026-11-28 · saved answers re-open their parked jobs
- **Retry mailbox:** answers saved straight to the bank (MCP `answer_save`, cord replies: Shadow / the clerk) only
  wrote `batches/requeue.json`, which nothing in the Docker bank reads; 75 answered jobs sat parked. `answers.save`
  now also drops the job in `answers/retry/`; the answers container's next drain folds them into its one retry batch.
- **Retry skips walled ATSs:** `answer_queue._retry` never re-opens a captcha-walled ATS or Ashby while it cools down.
- **3rd stop not final when answered:** `latest_status` pinned a job as NEEDS YOU after 3 stops on one question even when
  the bank answered it later; now a 3rd stop re-opens once if the bank changed after it and answers every question.
  The 4th stop is final.
- **Prune keeps walled-ATS jobs** (9d8735b): the 3-day captcha wall dropped fresh Ashby finds every pass.
- Verify: `pytest tests/test_answer_retry.py`; after an `answer_save`, `answers/retry/` empties and a
  `batches/inbox/answers_*.json` appears.

## [Unreleased] - 2026-11-27 · efficiency pass (Captain's audit)
- **Event cache capped:** every process kept all 72k events in memory, 68% of them `discovered` (mcp at 376/384 MB).
  `events.read()` and the API store keep only the newest `REGEN_DISCOVERED_KEEP` (2000) of them; the file is complete.
  mcp limit 384m -> 512m.
- **Scan back-off:** after 2 passes that select nothing, the pipeline scans every `REGEN_IDLE_LOOP_MIN` (10) min instead
  of 3; one pass that selects anything resets it. ~1,600 boards per pass were fetched for 0 selected.
- **Dead boards stay dead:** `save_boards` merges the dead list from disk (harvest / scout / probe saved stale copies
  over a scan's marks, ~300 dead boards refetched per pass); only `boards recheck` replaces it.
- **Host memory hold:** the governor reads an optional fresh `fleet/host.json` (Windows free MB) and stops growing below
  `REGEN_HOST_RESERVE_MB` (1500); it never sheds on that signal. Docker's VM cannot see the host (Windows had 1.0 GB free).
- Scout default round 3 h -> 1 h. Queue pruned of a staffing intermediary (now in exclude_companies) and duplicates.
- Verify: `pytest tests/test_efficiency_1127.py`; pipeline log shows "backing off"; dead count grows across passes.

## [Unreleased] - 2026-11-27 · full parked-question text everywhere, Shadow refresh
- **Workday / desk forms keep the full question (300 chars) and its options**, like the main runner since 11-25 (was cut at
  90 chars, no options), so Shadow and the clerk can answer them truthfully. Compact on purpose: 300 chars, 12 options x 60.
- **`engine shadow refresh [n]`** (default 25): re-runs, as Shadow, parked jobs whose question was saved at the old 90-char
  cut, so the runner records the full text + options. Bounded per call; CAPTCHA / email-code / upload steps skipped.
- Verify: `pytest tests/test_needs_by_question.py`; after the refreshed jobs run, `needs_by_question` shows full text.

## [Unreleased] - 2026-11-25 · web-alive retired, reposync opt-in, cord and Ashby fixes
- **web-alive / ALIVE revamp retired (user decision, 11-25).** Removed the `web-alive` compose service (:3001), `apps/web/app/alive/`,
  `lib/spine.ts`, `scripts/spine_check.mjs`, `scripts/bench_alive.py`, `docs/ALIVE_PLAN.md`, `docs/bench/alive.md`, the
  `engine replay` command (`engine/live/replay.py`), `GET /api/replay` and the `NEXT_PUBLIC_ALIVE` switch; the home page
  renders the engine home only and the ALIVE-only CSS is gone. Kept: the typed live-event contract and `/api/signals` (the
  backend still emits them; `tests/test_replay.py` became `tests/test_live_contract.py` without the replay cases), the
  `/docs` page and `/api/try`. `DECLARED` in `engine/supervisor.py` no longer lists `web-alive`. Why: one fewer idle
  container (~75 MB) and a smaller surface. Verify: `pytest`, `npm --prefix apps/web run typecheck && npm --prefix apps/web run build`.
- **reposync is opt-in.** Compose profile `sync`: a plain `up` does not start it; run `docker compose -f deploy/bank.compose.yml
  --profile sync up -d reposync` for a sync (public feed -> gh-pages, checked commits -> bot/sync PR, eval-on-commit triggers).
  The supervisor no longer watches, probes or restarts it (still in `DECLARED`). Why: idle at ~400 MB with a 1 GB limit, memory
  the governor needs for appliers.
- **Pipeline no longer waits for the slowest batch.** `_wait` returned only when EVERY part of a pass was in `done/`, so one slow
  claimed batch idled the other appliers for 20+ min and the governor shed them. It now returns once at most one dispatched part
  is still unclaimed and no more batches are claimed than there are live appliers (a batch whose applier died keeps it waiting;
  the 3 h timeout stays). Overlapping passes cannot double-dispatch: `select()` skips every job still in `inbox/` or `claimed/`.
  Test: `tests/test_pipeline_wait.py`.
- **Ashby cooldown path.** The runner read and wrote a relative `./ashby_cooldown` (its cwd, lost on recreate, invisible to the
  supervisor); every reader and writer now uses `engine.config.ASHBY_COOLDOWN` in the shared workspace. Test:
  `tests/test_ashby_autoclear.py`.
- **Cord permissions and ids.** Cord dir/files are handed to uid 10001 (and opened to 0777/0666) whenever the root supervisor
  writes them, so `cord_reply` cannot hit a root-owned file again; ask ids gain a short suffix so two asks in one millisecond no
  longer collide. Tests: `tests/test_cord.py`.
- **needs_by_question** returns the full question (the runner cut labels at 90 characters; now 300), the form's options, and
  `skip_human_only` (default on) drops CAPTCHA / human-click / user-only entries. Tests: `tests/test_needs_by_question.py`.

## [Unreleased] - 2026-11-24 · Ignition, Claude cord, one-off resumes
- **Ignition** (`engine/ignite.py`, `scripts/ignite.sh`, MCP `ignite`): starting the engine starts the agents. One
  command brings the stack up, then sets gear (<= 3; 4 refused), Role Keywords, daily cap level, Shadow mode, and
  resumes every orchestrator agent. Why: the user wants to call one agent that knows the whole start sequence.
  Verify: `sh scripts/ignite.sh` prints the gear, keywords, cap, Shadow mode and agent list.
- **Claude cord** (`engine/cord.py`, MCP `cord_asks` / `cord_reply`, `engine cord list|reply|watch`): agents ask the
  operator's Claude session, Claude answers back. Shadow posts each question it abstains on (with the job), the
  supervisor each new fleet problem, the orchestrator each dead-lettered task; one open ask per key. A reply to a
  question is saved through the answer bank as Shadow (same truth policy) so the job retries. `cord watch` runs under
  the Claude session's Monitor, so an ask wakes the chat. Verify: `pytest tests/test_cord.py`.
- **One-off resume** (`engine/tailoring/quick.py`, `engine resume <jd|-> --title T --company C`): the batch builder's
  route -> tailor -> one-page PDF -> QA gate -> ATS read-back for a pasted JD, Fact Bank only; missing JD terms are
  reported, never added. Why: no more hand-drafted resumes.
- **Control room: Claude cord page** (`/cord`, front-page ignition switch, dock link): the ignition switches (gear,
  Role Keywords, daily cap, Shadow, agents resumed, last ignition) with a key to turn, the open asks (from, kind, job,
  text, age) and Claude's recent replies, refreshed every 5 s. GET `/api/control/cord` reads `engine/cord.py` and
  `ignite.status()`; POST `/api/control/ignite` drops `workspace/ignite/request.json` and the supervisor's next tick
  runs `engine ignite` as the engine user (the API container never writes engine state). Replies stay MCP-only
  (`cord_reply`), so the answer policy lives in one place. Every ignition writes `workspace/ignite/last.json`. The
  public demo serves a synthetic cord (fictional companies) and turns the key in the tab. Verify:
  `pytest tests/test_cord.py`, `npm --prefix apps/web run typecheck`, `/cord` at 375 px has no horizontal scroll.

## [Unreleased] - 2026-11-23 · Fuel rail: one orchestrator for every background agent
- **Agent orchestrator** (`engine/orchestrator.py`): the supervisor ticks it every 15 s and is its only writer.
  Agents are registered with a schedule (every N h or daily after an hour, with "after" chains), a timeout, retries,
  a daily budget and the Shadow ladder level they need. Each run is a task: queued -> leased -> done, or retried with
  exponential backoff and dead-lettered as failed after its last attempt. Child-process agents run as the engine user
  with a lease; a supervisor restart requeues orphaned leases. Tasks are deduped by key while open; Shadow's plan
  actions (retry a parked job, requeue a lost batch) become tasks with a 30-minute cooldown and are dropped when they
  leave the plan. The supervisor's `daily()` HN + outreach run and `agents.act()` in Shadow's loop now go through it
  (`REGEN_ORCH=0` restores the old paths). New agents: learn (6 h), report rate (12 h), boards recheck (daily 03:00).
- **Why**: background work was scattered across the supervisor loop, Shadow's loop and threads, with no retries,
  budgets or single view of what ran. One dispatcher makes every agent visible, bounded and audited (`orch_*` events).
- **Operator requests** (`python -m engine orch run|pause|resume <agent>`, POST `/api/control/orchestrator`): written
  as request files the next tick applies, so state.json keeps a single writer. GET `/api/control/orchestrator` and the
  MCP tool `orchestrator_status` read it.
- **Fuel rail page** (`/orchestrator`, default theme, new concept and motion): the supervisor is the pump (one stroke
  per real tick), agents are injectors on the rail (spray while leased, valve shut with the reason while held), queued
  tasks wait as droplets in the pump chamber, failed ones drip into the sump. Pick an injector to fire it once, pause
  or resume it. Front page and dock link it; the public demo acts it out on a synthetic state.
- **Shadow trial grant** (`engine/shadow_brain.py`, `python -m engine shadow trial 2|off`): the user can put Shadow on
  level 2 before it is earned, to test it live. The thresholds are unchanged, the ladder shows "on trial" next to the
  earned level, a trial never goes past level 2, and one truthfulness violation ends it.
- Verify: `pytest tests/test_orchestrator.py tests/test_shadow_brain.py`; `python -m engine orch`; open
  http://127.0.0.1:3000/orchestrator, pick Learn, Fire once now: a task appears and finishes within ~30 s.

## [Unreleased] - 2026-11-19 · Test drive: the pipeline is the page; bad input is refused
- **Fit gate: spoken languages** (`engine/tailoring/tailor.py` `missing_language`): a "Spanish speaking" customer-facing
  role was submitted on 11-19. A JD that requires fluency in a language the user doesn't speak is now a blocker
  ("language: spanish"); "a plus" / "preferred" / "nice to have" in the same sentence is not. Languages come from
  presets `spoken_languages` (default English). Test: `test_fit_spoken_language`.
- **Pipeline board** (`apps/web/app/pipeline-board.tsx` + `pipeline-board.css`, replaces `pipeline-run.tsx`): one
  connected component for the whole run: a rail of 11 stages (6 read steps, Discover / Fit gate / Rank on live
  boards, Apply / Inbox shown as real-run-only) joined by a live wire, and a panel with any stage's FULL output.
  No more "+300 more": every token, normalization, role line, phrase, family score, gate reason and ranked role,
  with a filter box, kind filters with counts, scrolling lists, click-to-expand scores and roles. The board
  follows the run until a stage is clicked ("Follow live" hands control back). Used by /test-drive and /pipeline.
- **Test drive page**: the dyno, the tachometer, the gauge cluster and the six-station cards are gone; the hero is
  new copy with the resume box beside it, and the pipeline board is the main section.
- **Input screen** (`apps/web/lib/screen-input.ts`): profanity, slurs and threats (masked spellings too), sensitive
  data (SSN, card numbers by Luhn, passwords, API/private keys, bank numbers) and non-resumes (too short, gibberish,
  no titles/roles/dates) are refused with a red "Not accepted" message before any step runs, and again by
  POST /api/public/try (422), so the API can't be called around it. Whole-word matching keeps Scunthorpe, assess,
  Dickens and postal PINs safe. Nothing matched is logged.
- Verify: /test-drive → type a swear word → red refusal; "Use a sample" → 11 stages land, Tokenize shows all tokens,
  Rank shows 10 roles; `curl -X POST /api/public/try -d '{"text":"..."}'` with profanity → 422.

## [Unreleased] - 2026-11-18 · Resume classifier: any resume, a live pipeline page, a benchmark
- **The bug**: an Account Executive's resume read as "software" (the employer was "Veloce Cloud Software", there was
  no sales lane, and "software" was the default when nothing matched), so the Test drive showed engineering jobs.
- **Resume classifier** (`engine/resume_nlp.py`, ported line for line to `apps/web/lib/resume-nlp.ts`): tokenize
  (Unicode fold, tech tokens kept whole) → normalize (abbreviation expansion, stopwords, one fixed stemmer) → structure
  (sections; on a role line only the title counts, never the employer; dates-only lines are not roles; newest role
  weighs most) → longest-first phrase features over 25 role families → TF-IDF-style specificity scores blended 70/30
  with nearest-centroid cosine → label, secondary labels (hybrid), confidence, evidence. Too little evidence →
  "unclassified" (no silent software default). Posting titles use the same taxonomy (`classify_title`) with a
  domain-word back-off: 96% of 7,250 live titles get a family (was 71% after the first pass). The Test drive's fit
  gate and lane score now use it; the old regex lanes are gone.
- **Benchmark** (`scripts/resume_bench.py` → `apps/web/lib/resume-bench.json`): held-out set `tests/resume_bench.py`
  (63 resumes, 26 classes, written apart from the 30-resume tuning set `tests/resume_corpus.py`): accuracy, per-class
  and macro/weighted precision, recall and F1, the confusion matrix, and robustness under 7 mutations. Result: 100%,
  macro F1 1.000, every mutation 100%. The resumes are synthetic: this shows the method holds on these formats and
  traps, not a real-world error rate.
- **Pipeline page** (`/pipeline`): paste a resume or pick a sample, press Run, and watch each step's real output
  appear in order (tokens, normalization with stopwords / abbreviations / stems, sections and role titles, phrase
  features by family, score bars, the label), then the explanation of every step and the benchmark (tiles,
  robustness, per-class table, confusion matrix, caveats). "Search live jobs with this resume" hands the text to the
  Test drive, which now plays the same steps live ("Reading your resume, live") while it searches.
- Also: Ashby yes/no buttons render upper-case now ("YES"/"NO"); the filler matches them case-insensitively (every
  Ashby yes/no question used to park). Privacy scan: "blend" and "generalist" are common words, not companies.
- **Verify**: `pytest tests/test_resume_nlp.py` (corpus, traps, benchmark thresholds, stale JSON, node parity on 130
  inputs); `python scripts/resume_bench.py`; `python -m engine try resume.txt` prints the pipeline summary; open
  `/pipeline`, run the Account Executive sample: sales, high confidence.

## 2026-11-14 · Test drive: resume-driven ATS matching, its own page
- **Resume decides the roles** (`engine/try_it.py`, ported line for line to `apps/web/lib/tryit.ts`): the quick start
  used to rank by title words against a fixed software-only filter, so an engineer's and a product manager's resumes
  got the same 10 roles (and "manager" blocked every PM role). Now it reads the resume like a recruiter (role lane:
  software, AI/ML, data, DevOps, security, product, design, program, solutions; years; senior/student), filters by
  that profile (level rules, specialty words like iOS or FPGA the resume must show, US, 30 days), fetches the job
  description of the best 36 and scores each like an ATS: the JD's keywords (keywords.TECH + product/design/analytics
  terms) the resume has, with the benefits/EEO boilerplate cut, the years the JD asks vs. the resume shows, freshness.
  Reasons list matched and missing keywords. **Verify**: `pytest tests/test_try_it.py` (two resumes, two different
  top lists); `python -m engine try` on an engineer's and a PM's resume.
- **Test drive page** (`/test-drive`): the engine on a dyno (radial engine, belt, postings dropping at the gate, gold
  ones reaching "your 10"; idles, revs while running), tach + gauges, the six stations lit in run order, match rings
  with matched/missing chips, why the rest were filtered, links to every part, a one-line illustration-only
  disclaimer, a sample resume. The front page has a big "Test drive the engine" button that zooms into the crankcase
  and opens it; phones scroll the front page so the engine keeps its size.

## [Unreleased] - 2026-11-14 · Try it on the front page and the live demo
- **Intake** (front page `/`, `/docs`, `apps/web/app/try-box.tsx`): the README's "Try it in a minute" as a paste box
  styled like the engine (flywheel that spins up while scanning, read/scan/gate/rank stations, roles arriving like
  cylinders; reduced-motion safe). The hero stays one full screen with a pill that scrolls to it.
  **Why**: the quick start only existed as a CLI line; the demo's paste box was hidden in public mode (no Python API).
- **`POST /api/public/try`** (`apps/web/app/api/public/try/route.ts`, `apps/web/lib/tryit.ts`): a Node port of
  `engine try` that runs inside the Next.js server, so it works on Render. Rules come from `lib/try-rules.json`, written
  by `scripts/try_rules.py` from the Python source; boards stay only in `boards.example.txt`. Nothing stored, one try per
  client per 30 s, board fetch cached 10 min. **Verify**: `pytest tests/test_try_rules.py`; CLI and web give the same
  top 10 for the same text.
- **Next.js 16.4.0 -> 16.4.6**: `next build` refused 16.4.0 for a known vulnerability, which would fail the Render deploy.

## [Unreleased] - 2026-11-13 · Supervisor governor, governor panel, wider sources, text proofs, truthful sponsorship
- **Governor** (`engine/governor.py`, `engine/supervisor.py`): the supervisor re-judges the applier ceiling on every
  15 s pass from VM memory (measured applier size, 2 GB reserve), CPU load (hold above 70%, drain one above 95%),
  the share of page/browser timeouts in the last 30 min (drain one at 25%) and the daily cap (down to the gear
  minimum). It adds one applier per 120 s (a new one is ~20 MB until Chromium grows to ~700 MB) and drains one per
  90 s through the existing drain handshake. The gear is now only the allowed range. Snapshot in
  `workspace/fleet/governor.json`, `python -m engine governor`, a `supervisor` event when the ceiling or reasons change.
  **Why**: on 11-13 gear 3 grew to 7 appliers and 6.7 of 7.6 GB because the headroom check ran only at creation;
  page loads timed out. **Verify**: `pytest tests/test_governor.py` (ramp, cooldowns, memory, CPU, timeouts, cap,
  bounds); bench scenario `scale_up_to_backlog` now expects one create per pass.
- **Governor panel** (web :3000 `/gearbox`, `apps/api/control.py`): `/api/control/gearbox` carries the snapshot; the
  page shows ceiling / running / queue / target, memory, CPU, timeout and daily-cap gauges and the reasons. The public
  demo serves a synthetic snapshot (`scripts/proxy_dataset.py`, `lib/proxy.ts`). Verify: open /gearbox.
- **Sources**: Airtable reader accepts `urlWithParams =` (newgrad-jobs.com views returned nothing after a page change;
  1,411 rows again). Scout container (every 3 h: GitHub job lists, public job APIs, new employer names). ~7,100 live
  boards on 11-13.
- **Proof is text** (`engine/apply/runner.py`, `proof_file()`): URL + page text instead of screenshots; the API and
  report accept a `.txt` sibling of an old `.png` path. proof/ went from 450 MB to 2.3 MB.
- **Sponsorship** (`engine/override.py`, derived preset): questions about sponsorship NOW answer No on OPT, questions
  about now-or-future answer Yes; a regression test keeps the two wordings apart.
- **Resume** (8bd4750): real tech vocabulary only (generic words no longer inflate coverage), awards and publications
  printed, the page filled with JD-relevant bullets first. **Learning** (0de82a8): rejections keep a reason and a
  snippet; entry/unlevelled titles are selected before II/lead (measured 48-50% vs 30-34% rejected).
- **Inbox**: AI-led and video interview invites count as interviews; short punctuated employer names match their
  squashed form. **Known bug (open)**: "Thank you for applying" mail can still be filed as an interview and a job
  alert as an offer; on 11-13 `report rate` printed 0.8 per 100 where the hand-checked figure is 0.4.
- **ALIVE** (web-alive :3001 only): Phases 2, 3, 5 (part 1), electric drivetrain hero, Phase 1b doors; plan
  proofread as one system (`docs/ALIVE_PLAN.md`).

## [Unreleased] - 2026-11-09 · Role Keywords: off by default, the user's choice at each start (NEXT_STEPS §1.1)
- **What** (`engine/tailoring/keywords.py`, `resume.py`): the "Role Keywords" resume line is off unless the user
  switches it on for a run: `python -m engine keywords on|off` (stored in `workspace/keywords.json`, read live by every
  container; `REGEN_JD_KEYWORDS=1/0` still wins). `resume.build()` prints the line only while the switch is on, so a
  saved spec cannot bring it back. Each switch is a `keywords` event. Nothing was removed.
- **Why**: the line lists posting terms that are not Fact Bank entries and `validate()` cannot check them, so the
  README's "every resume line comes from your Fact Bank" was untrue with the line on by default.
- **Verify**: `pytest tests/test_truth_claims.py` (README wording matches the default; no posting term reaches the page
  when off; the feature works when on; `build()` reads only spec keys something vouches for; `validate()` rejects each
  bank-backed key when it points outside the bank).

- **Funnel** (NEXT_STEPS §2, `python -m engine report funnel`): sent -> reply -> OA -> interview -> offer over all
  verified applications, split by lane, ATS, employer tier, posting age, Role Keywords, answered_by and outreach, a
  Wilson interval on every rate; a group is marked only when its interval clears the rest, and the report says how
  many groups were compared. Values the ledger lacks print as "not recorded", never guessed. The resume event now
  logs `ats`, `posted` and `keywords_on`, so the posting-age and keywords splits fill from 11-09 on.
  Verify: `pytest tests/test_funnel.py`.
- **Shadow back to `calls` by default; never-answer list in every mode** (NEXT_STEPS §5, user decision 11-07;
  `engine/shadow.py` DEFAULT_MODE, `engine/override.py` SHADOW_NEVER). Work authorization, sponsorship / visa type,
  attestation ("I certify"), criminal history and salary park for the user whatever the mode; preset rules still
  answer them with the user's own preset values. `autopilot` and the Shadow brain are kept. Two older tests that
  expected Shadow to accept "I certify" and give the visa type were changed to the new rule. Verify:
  `pytest tests/test_shadow.py tests/test_override.py`.
- **Fix, same day: positives counted once per employer** (`funnel.outcomes`). The mail matcher ties an employer's mail
  to every role applied to there; one employer's assessment request was tied to 6 roles and read as "5 OAs", which
  also made the tier-2 split look significant. A positive now credits one role (a verified one when there is one).
  Corrected reading: 443 verified, 1 OA, 0 interviews = 0.2 per 100 (0.0 to 1.3); no split stands out. README and
  wiki corrected. Found by the NEXT_STEPS §2 labeler hand-check.
- **Interview rate** (NEXT_STEPS §1.2; `engine/feedback/funnel.py`): `python -m engine report rate` prints interviews
  and OAs per 100 verified applications with a 95% Wilson interval, and says when the data cannot tell rates apart.
  The README stats row and wiki Metrics now show it beside "applications sent" (1.2 per 100 on 11-09: 5 OAs, no
  interview). `report` shares the same `verified()` rule. Verify: `pytest tests/test_funnel.py`.

## [Unreleased] - 2026-11-07 · v2.0 "ALIVE" planned; README trimmed to the essentials
- **Plan** (`docs/ALIVE_PLAN.md`, wiki [Revamp-v2](https://github.com/sameernagar-hub/regen-engine/wiki/Revamp-v2)):
  the control room becomes the running engine. Each part maps to a real container, each motion to a typed event,
  Shadow gets a drive selector and on-screen handover, and 15 pages become 4 rooms plus `/docs`. Seven phases, each
  with a fixed file list, acceptance checks, benchmarks V1-V10 and a security checklist. No code changed yet.
- **README**: minimal (what it does, numbers, quick start, guardrails). Detail lives in the wiki, and the v2.0 plan is
  linked at the top. Why: the README had grown into a second wiki.
- Verify: README links resolve; the wiki sidebar and Roadmap list "v2.0 revamp".
- **CI green again** (`scripts/privacy_scan.py`, `.privacy/denylist.json`): CI failed since 11-06 because the private-term
  fingerprint list was built before "engine"/"remote" became common words. Regenerated, and the local pre-push scan now
  also runs CI's fingerprint check, so a stale list blocks the push locally instead of failing CI after it.
  Verify: restore an old denylist and run the scan; it reports "stale denylist fingerprint".

## [Unreleased] - 2026-11-06 · Shadow: two calls, then your AI delegate picks up
- **Policy** (`engine/override.py`): Shadow is the user's AI delegate; the gates treat Shadow and the user as the same
  person. `answers.save(..., by="shadow"|"user")` accepts legal / sponsorship answers on that one job (as the /needs
  page does for the user); EEO stays decline-only for both. MCP `answer_save` saves as Shadow by default. Shadow never
  invents a fact or experience and never touches a CAPTCHA.
- **Two-call handoff** (`engine/shadow.py`): a parked job (NEEDS YOU, last 48 h, not a human check) rings call 1, then
  call 2 after `ring_min` (default 5), then Shadow picks it up: the job is retried with `shadow: true`, and the runner
  answers it as the user. You pick up by answering on /needs or with `POST /api/shadow/pickup`. Modes: `calls`,
  `always` (the old `draft on`), `off`. The tick runs every 30 s in the answers container; at most 15 pickups per tick.
  CLI: `python -m engine shadow calls|always|off [ring_min]` (`draft` still works).
- **Supervisor knows who answered**: every application event carries `answered_by` (you / shadow / engine);
  `shadow.oversight()` (last 24 h by source) is on the supervisor heartbeat and `supervise --status`.
- **/shadow page**: an ignition sequence (parked piston, two spark-plug calls, the Shadow cylinder firing), the live
  switchboard with countdown gauges and Pick up / Let Shadow take it, who cleared the forms (24 h bars), and the
  policy. A row on desktop, a column on phones; animations respect reduced motion. The public site acts it out with
  made-up companies.
- **Answer fixes found tonight**: "I hereby certify" is an agreement; "permanent address" is an address; "which
  quarter / year can you begin" comes from the start-date preset; a "how did you hear" list without our wording picks
  the nearest true source (careers site, job board, else Other); a salary figure on the edge of gapped bands
  ("121,000-140,000 / 141,000-...") lands in the lower band; HTML-escaped Greenhouse pay ranges are read.
- **Shadow recommends, remembers, learns**: at call 1 Shadow records what it would answer for each open question
  (your earlier answer, else its memory, else the engine's draft as Shadow; nothing on file -> no answer, never an
  invented one) and the line shows "Shadow recommends". After two unanswered calls those answers are saved (source
  shadow) and used. `profile/shadow_memory.json` keeps every question with its answer, who gave it (yours always
  wins; corrections are counted) and its record from the ledger every 5 min (submitted, parked again, rejected, moved
  forward); an answer used 3 times without a submit is marked weak. Retries go through the title filter.
- Verify: `python -m pytest tests/test_shadow.py` (14 tests); open http://127.0.0.1:3000/shadow.

## [Unreleased] - 2026-11-05 · Dense JD-shaped resumes, keyword line, QA gate and wording feedback loop
- **Full page, one line per bullet** (`resume.fit`): smaller justified type; the page fills from a ranked reserve of
  Fact Bank bullets and projects (`spec["_more"]`) until it is full, then uses the largest type that still fits. The
  summary is capped at 2 sentences. Every role in the bank gets a place (`role_prefix`).
- **Wordings per fact** (Fact Bank `variants`): several one-line rewordings of the same fact, each leading with a
  different angle. `tailor` ranks them by JD match; `resume.pick_text` prints the first that fits one line (width
  measured in points). `validate` checks every pick exists in the bank.
- **Role Keywords line** (`engine/tailoring/keywords.py`): every technical term in the JD that the page does not show
  yet, in the JD's own spelling, uncapped; recorded per job (`spec["jd_keywords"]`, resume event). `REGEN_JD_KEYWORDS=0`
  turns it off.
- **QA gate + self-test + learning**: `resume.qa` (pages, fill ratio, wrapped bullets, duplicates, picks) skips a broken
  resume; `selftest.py` tailors recent JDs hourly and holds the batch if most fail; `learn.py` weights wordings by
  OA/interview vs rejection outcomes (`workspace/variant_stats.json`), capped so the JD match always leads.
- **Titles**: software, AI and CS-related hardware only; sales, solutions, support and analyst roles are dropped in
  discovery and in answer retries. Verify: `pytest` (272 pass); `python -m engine.tailoring.selftest 8` (7/8 pass).

## [Unreleased] - 2026-10-30 (late) · YC direct apply through the desk
- **YC postings with their own apply dialog** are queued as `ats=yc` (`vc.yc_direct`): 43 of the 43 YC roles with
  no employer ATS had one. `runner.fill_yc` fills the dialog: name, email, LinkedIn, phone, city (it must pick a
  place suggestion), both work-authorization answers from presets, resume, cover note and custom questions.
- The dialog ends in a **visible hCaptcha checkbox**, and nothing is sent without it. The engine never ticks it, so
  yc jobs go to the desk (http://127.0.0.1:6080), and the user ticks the box and presses Submit in the filled tab.
  The status is NEEDS YOU, so a job is never filled twice. At most 2 yc jobs a pass (`REGEN_YC_PER_PASS`); the
  desk keeps 15 tabs. Verify: `pytest tests/test_vc.py` (268 pass).

## [Unreleased] - 2026-10-30 · Venture portals and cover notes
- **Venture-portal drivers** (`engine/discovery/vc.py`, `python -m engine vc [days] [--only next,yc,getro,consider] [--dry]`):
  YC job pages, Getro and Consider fund boards, and Next.js server-action portals (hosts in profile/vc_portals.json)
  are read as leads and resolved on the employer's own ATS. A lead that links straight to an ATS posting pins the
  company's board. For an unresolved startup, the crawler looks for the ATS behind its own site (`/careers`, `/jobs`,
  home page; at most 5 GETs, cached for a week). Each run also probes 120 hiring YC companies for boards. YC roles
  that only take Work-at-a-Startup applications go to workspace/yc_waas.md. The pipeline runs it with the other
  sources, at most once an hour. First run: about 60 jobs queued and 20 new boards.
- **Cover note per job** (`compose.cover_note`): the runner's `note` hook was never set, so the optional cover-letter
  box was empty on all 390 submissions. Each batch job now has a note built from the role, the company, the JD terms
  the resume already shows, and the resume's top two Fact Bank entries. It is logged on the `resume` event.
  Verify: `pytest tests/test_vc.py` (265 tests pass).

## [Unreleased] - 2026-10-28 · Oil change, employer application caps, more rejection wordings
- **Oil change** (`engine/oilchange.py`, `python -m engine oilchange [--status|--now|--dry]`, web `/oilchange`, an oil
  filter part on the home engine): the deep clean the hourly top-up does not reach, in five logged stages (drain
  workspace, filter old code / job-alert mail to Bin, flush Docker build cache and bloated idle appliers, refill the
  queue without stale or final jobs, check). Oil life 0-100; the supervisor changes it at 10 or below. Never touches
  profile/, events.jsonl, volumes, starred mail; All Mail is never expunged.
- **Employer application caps**: mail like "a maximum of five applications within any 30-day period" records a
  `company_limit` event (`inbox.application_limit`) and `pipeline.capped()` stops selecting that company until the
  window has room (an employer auto-closed applications over its cap on 10-27).
- **Rejections read as confirmations**: "not been selected", "sorry to inform", "automatically closed" (10-27) and
  "move forward ... with candidates whose experience ..." (10-28, subject "Update on your interview").
  Verify: `pytest tests/test_v12_oilchange.py` (258 tests pass); alert senders now live in profile/alert_senders.json.

## [Unreleased] - 2026-10-25 · Typed attestations and office-list questions
- **Typed attestation boxes are signed** (`runner.attest_text`): "I certify that the facts ... are true" with a text
  box (no option to tick) got the ack answer, typed nothing and parked the job (2 roles at one employer on 10-25).
  Now such a box gets your legal name from presets; ack boxes with options are unchanged.
- **Office-list questions pick the posting's city** (`runner.office_option`): "office-first culture ... the
  specified location/s" with a checkbox list (or dropdown) of office cities got the onsite "Yes" and matched nothing. The Greenhouse
  filler now reads the posting's `.job__location` and, when the label is about offices and that city is an option
  (whole-word), picks it. Anything else still goes to you.
  Verify: `pytest tests/test_v1_answers.py -k "attestation or office"` (247 tests pass).

## [Unreleased] - 2026-10-22 · Discover gets a panda, and the site gets easter eggs
- **Docs current** (README, wiki Home / Metrics / Discovery / Control room / Technical reference): 282 submitted
  (ledger, 10-22), ~5,900 live boards plus six big-tech portals, 245 tests, outcomes 271 confirmations / 80 rejections /
  4 assessments, 14 proposed learned rules (none significant yet), the Discover room and its panda.
- **Easter eggs** (`app/eggs.tsx` + `eggs.css`, mounted once in the layout; the site never announces them). Nothing
  runs per frame: one keydown listener and one hover timer; each effect builds its DOM on trigger and removes it.
  - Konami code: the page revs (shake) and gold sparks burst; a note says the real engine stays in cruise.
  - Type `panda` outside a text field: a panda peeks up from the bottom edge and waves.
  - Type `hired`: paper resumes rain down ("Not yet. Keep the engine running.").
  - Hold the cursor on the dock's gear for 3 s: it overheats, spins red-hot, "Gear 2 is the house rule."
  - The browser console greets whoever opens it (ASCII panda, link to the repo, two hints).
  - Panda: boop the nose to make it scrunch; five boops in 3 s and it sneezes the orbs away (they spring back).
    Untouched for 40 s it naps (head droops, eyes shut, snoring mouth, floating z's) and startles awake on the cursor.
    Witch hat Oct 24 - Nov 1, Santa hat Dec 15 - 31 (`?hat=witch|santa` forces one).
  Reduced motion: the notes still appear; the shake, sparks, paper, sneeze and nap do not.
  Verify: `/room/listen?hat=witch`, then the triggers above.
- **Discover station: the panda** (`room/discover-panda.tsx`, replaces the two eyes): the eyes felt slow and the orbs
  were crowded with text. Now a panda (fur-edged head, slanted eye patches, ears, muzzle, shoulders, paws) sits in the
  hall of orbs, and the orbs carry no text. Hover (or tap) an orb: it swells, pings and glows, the panda turns to it
  with dilated pupils, a smile, blush, perked ears and the orb's colour in its eyes, and a card names the company, ATS
  and role. Cursor close to the face: happy squint; a fast flick: startled, mouth open. Idle: it reads one orb after
  another and blinks (sometimes twice).
  Why it is faster: the face is driven from one requestAnimationFrame loop that writes SVG attributes through refs
  (time-based easing, per-eye aim, head parallax), so React re-renders only when the data or the hovered orb
  changes; one halo replaces 46 blurred glows; the loop sleeps off screen and in hidden tabs.
  Verify: `/room/listen`, hover orbs; with the panda hidden vs shown the page held the same frame rate (53 vs 52 fps
  in the dev build). Reduced motion: no wander, no blink, the gaze snaps.

## [Unreleased] - 2026-10-21 · big-tech portals, more role families, downshifts take effect, smaller proofs
- **Big tech: 6 portals** (`engine/discovery/bigtech.py`): Google (the results page embeds its jobs as JSON in
  `AF_initDataCallback ds:1`), Apple (CSRF token + search API; the body needs `format` or it returns 0 rows),
  Microsoft (Eightfold `pcsx/search`; the apply/v2 list answers 403, and bursts get 429, so 5 s spacing and a clean
  stop on 429) and Netflix (Eightfold apply/v2) join Amazon and NVIDIA. Every site gets the same 12 searches, new grad /
  university / early career / entry level included. The pipeline runs it on sources passes, at most once an hour
  (`REGEN_BIGTECH_EVERY_MIN`); `--force` runs now. First run: 66 new roles with tailored resumes.
- **Discover station: the eyes** (`room/discover-eyes.tsx`, `GET /api/control/discover`): two eyes in a hall of
  glass orbs, one orb per company with the newest postings in the queue and six gold orbs for the big-tech portals.
  Idle, each eye wanders to a different orb (gaze ray, "scanning <ats>"), and they blink; the cursor makes both eyes
  follow and lights every orb within reach with its company, ATS and a role. Reduced motion: no wander, no blink.
- **Big tech lives in Discover** (`/room/listen#bigtech`, `GET /api/control/bigtech`): portals covered, roles per
  company, a new-grad tab, each role's posting link and resume PDF. `/bigtech` redirects there; the public site
  serves demo rows (real portals, links to each portal's public search, fictional resumes) and says so.
- **More role families** (profile filters, user's choice 10-21): data science and analytics, research / applied
  engineer, customer-facing technical (support, implementation, solutions / sales engineer), QA / test / software
  systems engineer. Wireless, RF, SoC and data-center titles are excluded; senior and defense rules unchanged.
  Verify: `test_bigtech_google_and_eightfold_offline`.
- **Proof screenshots ~70% smaller** (`engine/clean.py` `shrink()`): full-page RGB PNGs averaged ~470 KB (418 MB for
  888). Each is re-encoded in place as a 64-color palette PNG with the same name, so the event log's `proof` path
  still verifies. The filler shrinks every new shot right after taking it; the hourly clean catches the rest
  (palette files are skipped). Proofs never leave the workspace volume; the public site uses synthetic SVGs.
  Verify: `test_shrink_keeps_name_and_skips_done`.
- **Bug: a downshift never shed appliers while work was waiting.** `scale()` drained an extra applier only after it
  sat idle (`watching`) for 180 s; going from gear 4 to gear 2 with 5 batches in the inbox meant no applier ever
  idled, and 9 kept the Docker VM at ~900% CPU / 6.5 of 7.6 GB. Fix (`engine/supervisor.py`): above the gear's max,
  extras get a drain marker at once; the worker finishes its batch, then stops claiming (same handshake, nothing cut
  mid-form). The idle grace still applies to scale-down when demand falls. Verify: `test_scale_drains_above_cap_while_busy`.
- **Resource guard** (`headroom()`): before creating an applier the supervisor reads the VM's `/proc/meminfo` and
  `/proc/loadavg` and refuses (audited as `refuse`) when fewer than `REGEN_MIN_FREE_MB` (2048) would stay free after
  one more applier (~800 MB) or the 1-min load per CPU is above `REGEN_MAX_LOAD` (0.7). Running work is never touched.
  Verify: `test_headroom_refuses_a_busy_machine`; live, gear 2 settled at 3 appliers, ~260% CPU, 5.4 GB free.

## [Unreleased] - 2026-10-20 · rules in the Fact Bank, a faster frontend, inbox attribution, filler rules
- **Bug: page titles spun in circles** after the rules view shipped. CSS keyframe names are global and the rules
  view defined `spin`, `stroke` and `spark`, which replaced the title gradient's `spin` (the heading rotated) and the
  home engine's piston / spark keyframes; `engine.css` styles for `.fuel-line`, `.piston`, `.spark`, `.bore` also
  bled into the rules SVG. Fix: keyframes are `rules-*`, SVG classes are `rl-*`. Also: the two `flow` keyframes
  (different offsets) are `wire-flow` / `fuel-flow` with offsets that are whole dash periods, so dashes no longer jump
  at each loop; a duplicate `rise` keyframe is gone.
- **API: incremental reads + memo** (`apps/api/store.py`, `main.py`): the log is append-only, so rows stay in memory
  and each call fetches only rows past the last id (one long-lived Postgres connection) or byte offset (jsonl);
  `fold()`, `/api/human` and narration are memoized per log version `(generation, last id)`. Measured on the bank
  (warm): `/api/human` 1,060 -> 8 ms, `/api/reach/signins` 720 -> 12 ms, `/api/narration` 360 -> 9 ms,
  `/api/snapshot` 270 -> 10 ms.
- **Conditional GETs**: an ETag middleware (body hash) answers unchanged polls with a bodiless 304; the 1.4 MB
  applications list costs 0 bytes when nothing changed. CORS headers still wrap the 304 (middleware order).
- **Web client** (`lib/types.ts`, `lib/stream.ts`): `get()` returns the same object for an unchanged body (React skips
  the re-render) and shares one request per path; `poll()` skips hidden tabs and refreshes when shown (11 pollers
  moved to it); one shared EventSource per tab (the backdrop, home engine and room each held one of the browser's ~6
  connections per host). Backdrop at 30 fps with squared distances; graph panning moves the viewBox without a React
  render per mouse move; the applications table renders 200 rows at a time; O(n^2) grouping on /needs removed; the
  home narrator idles in hidden tabs.
- **Discovery MCP fix**: `probe_companies`, `add_boards`, `add_feed`, `add_leads` crashed after doing their work
  (`record("source", kind=...)` passed `kind` twice); the field is `what` now.
- **Rules: the other half of the fuel** (`engine/rules.py`, `GET /api/rules`, `apps/web/app/facts/rules.tsx`,
  `rules.css`): the Fact Bank page now lists every rule that drives the engine (title filter, fit gate, learned
  phrases, form answers, airbags and limits, draft override) and animates them. Each group is a tank whose fuel line
  feeds the cylinder of the stage it runs in (discover, select, fill, submit); pulses on a line scale with that group's
  firings in the event log (log scale, 1-5 in flight), a picked tank lights its cylinder and lists its rules with a
  filter, a source chip and a firing bar. Why: facts say what a resume may claim, rules say what the engine may do;
  both were invisible in the UI. The catalog is read from the modules that run the rules (runner RULES via its AST,
  tailor BLOCKERS, filters, safety, learned_gate.json, override), so it cannot drift; answer sources are named
  (`preset work_auth_status`, `decline`, `you decide`) and values never leave the bank. Cost: replays the last 400
  applications' answer labels through RULES, O(L x R), cached for 60 s. Reduced motion: no pulses, pistons still.
  Public site: `/api/rules` added to `scripts/proxy_dataset.py`. Verify: `pytest tests/test_feedback.py -k catalog`,
  open `/facts#rules`.
- **Inbox attribution** (`engine/feedback/inbox.py` `match_company`): mail sent from an employer's own domain (not an
  ATS or mail relay) is matched on sender + subject only. Why: a rejection from an employer the engine never applied to
  was credited to another company named in its body, adding a false rejected JD to the feedback set. Verify:
  `pytest tests/test_feedback.py -k employer_sender`.
- **Filler rules** (`engine/apply/runner.py` RULES): undergraduate degree year (`undergrad_year()` from the Fact Bank), "clearance level" -> None when the preset says no clearance, "state/region in which you reside"; "explain your current visa type and status" -> `work_auth_status`
  (ahead of the broad sponsor rule), securities / FINRA licenses -> `securities_license` preset or No, recruitment
  marketing opt-ins -> No. Why: each parked a job on 10-20 although the answer is on file. Verify:
  `pytest tests/test_forms.py -k marketing`.

## 2026-10-19 · feedback loop + gearbox
- **Rejection feedback container** (`engine/feedback/rejections.py`, compose service `feedback`,
  `python -m engine feedback [--watch m] [--no-imap] [--off "<phrase>"]`): every 30 min it reads the inbox over IMAP
  (read-only), records outcomes, then compares the job descriptions of rejected applications with the rest. Requirement
  sentences become 2-3 word phrases; a phrase is a candidate with 4+ rejected JDs, 1.5x the baseline rejection rate, no
  OA / interview / offer where it appears, and no overlap with the Fact Bank (the gate learns what you lack, not what
  the market dislikes). It **blocks** (fit gate: `learned: <phrase>`) only when the binomial tail times the number of
  phrases tested is below 0.05; the rest are `proposed`, reported and watched. Why: the first pass over 42 rejections
  promoted 15 boilerplate phrases ("problem solving", "apply even if"); with the correction all 15 stay proposed.
  Report: `workspace/feedback.md`; rules: `workspace/learned_gate.json`. Verify: `tests/test_feedback.py`.
- **Gearbox** (`engine/gearbox.py`, `python -m engine gear N|1|2|3|4 [--clutch on|off]`, `/api/control/gearbox`,
  web `/gearbox`): one control for how hard the engine runs. A gear sets the applier range (the supervisor's
  `limits()`) and the scan interval (the pipeline loop, applied within a minute); N idles the engine. The clutch
  couples the learned rejection phrases to the fit gate. Safety limits are not gears (daily cap, Ashby 1 per pass,
  HARD_MAX). The page is an animated constant-mesh gearbox driven by the crankshaft, with a sliding selector collar,
  an H-pattern shifter and the feedback chain returning through the clutch; the home engine gained the gearbox part.
- **MCP at every level** (user, 10-19: "everything could be controlled by AI"): 43 tools. New: discovery
  (`discovery_sources`, `boards_add`, `feed_add`, `companies_probe`, `leads_add`, `harvest_now`; module
  `engine/discovery/sources.py`, added feeds in `workspace/sources.json`, every add an audited `source` event), fit gate
  (`fit_check`, `feedback_rule_off`), gearbox (`gearbox_status`, `gear_shift`, `feedback_rules`). An AI client finds new
  places jobs are posted and feeds them to the discover stage; the fit gate, trust gate and caps still decide. The bank
  MCP runs with `REGEN_MCP_WRITE=1` (127.0.0.1 only). Web `/mcp` ("the cord": both sockets live, tools per engine level,
  write badges) via `/api/control/mcp`; the home engine gained the MCP plug. First use: one new job-list feed, +71 boards.
- **Rules**: "phonetic spelling / pronunciation of your name" answers the name as written (the pronoun decline matched
  "pronounce" and parked a job).

## [1.0.0] - 2026-10-17 · first public release
- **Human draft override** (`engine/override.py`, `python -m engine draft on|off|status`; user, 10-17: "when I say
  draft, then draft"). While on, the engine answers instead of parking: agreements and arbitration accepted (the
  user's consent, logged), export-control / U.S.-person / sanctioned-country questions from the citizenship presets,
  pronouns declined, addresses from presets, open text force-drafted from the Fact Bank; every such answer is
  recorded on the job as `user override`, and parked jobs get one more try. Never, even when on: facts not on file
  (criminal record, vaccination, products used, immigration case...), human checks, EEO beyond a decline;
  `engine draft status` lists those. Verify: `tests/test_override.py`.
  First override pass: 62 selected (was 0-4), 8 of 48 submitted. Fixed from what it showed: the override never
  force-drafts a yes/no question (they go to the Fact Bank yes/no logic); "an understanding / knowledge /
  familiarity of X" counts like "experience with X"; "Do you live in one of the following states: ..." answers from
  your state preset; "Bachelor's ... plus N years" says No when N exceeds your years (it got "Master's").

- **Background facts from presets** (user, 10-18: "do not ask such questions"): criminal record, active immigration
  case, COVID vaccination and adverse credit are preset keys (`criminal_record`, `active_immigration_case`,
  `covid_vaccinated`, `adverse_credit`) with rules in the runner; parked jobs on them retry. An unset preset still asks.

- **Control room shows the loop live** (`apps/api/control.py`, 10-18): the four stage boxes only tracked a run started
  from the page, so the pipeline container's own loop always read "idle" while it applied. Stages now follow the
  pipeline heartbeat (scanning -> discovery stages processing; waiting for appliers -> apply processing); a stale
  heartbeat shows nothing. Applier cards now include the retries of /needs answers (`answers_*.log`), which were
  hidden. Verify: `tests/test_live_status.py`; `/api/control/state` -> `run.steps` while the stack runs.
- **Live everywhere, supervisor on top** (user, 10-18: "every container and process shows running and updates
  constantly"). The pipeline beats each step with its stage (boards, new-grad, feeds, gate + tailoring, appliers), the
  control room shows which step works and what it is doing, and apply stays live between passes while appliers fill
  forms. New supervisor watchdog `liveness()` (every minute): a container that is up but whose process stopped beating
  (pipeline 30 min, applier 5 min, relay 5 min, answers 10 min, reposync 40 min) is restarted, at most once per 10 min,
  audited. Scans now record `discovered` for each newly queued job (the Discover station read 0 today: since the
  Docker loop, only the old watch / alert paths logged discoveries). Verify: `tests/test_live_status.py`.
- **Same employer under a page title** (`engine/names.py`): "ZETA Careers page" and "Zeta" are two boards of one
  employer; both listed the same two roles and each was submitted twice on 10-18. `company_slug` now drops a trailing
  "Careers page / Jobs / Hiring ..." so selection, caps and in-flight dedupe see one company.
- **Employer / title "(or most recent)"** and sponsorship sentences (`engine/apply/runner.py`, 10-18): "Who is your
  current (or most recent) employer / title?" dodged the rules and got drafted paragraphs (forms parked, none
  submitted). Sentence options for work authorization now follow the sponsorship preset for a plain Yes/No, and
  "I do not require sponsorship" is no longer read as "require" (it could pick the wrong sentence for a Yes).
  "Accept" ticks a lone "Acknowledge/Confirm" box.
- **"No sponsorship" wordings** (`engine/tailoring/tailor.py`, 10-18): "does not offer support or sponsorship" and
  "you should not apply if you will require ... sponsorship" passed the fit gate; 7 cached Workday postings carried
  them (reach list only, none submitted; listed ones recorded as skipped).
- **Option wording** (`engine/apply/runner.py pick_option`, 10-18 first release pass): right answers that missed
  the options were left blank. A master's picks "Graduate Degree"; a salary picks open-ended buckets ("Over $75,000",
  "Under $65,000"); relocation "yes" picks "I am willing to relocate to <city>" (presets: you relocate).
  "If yes / If so" follow-ups stay blank (an optional "If yes, provide your LDAP" got a drafted paragraph after a No).
- **Fit gate reads the title too** for citizenship / clearance ("Full Stack Developer [U.S. Citizenship Required,
  Public Trust ...]" reached a batch because the JD body did not repeat it).

Release review of every file. Fixes for what it found:
- **DNS rebinding on the API** (`apps/api/main.py`): CORS does not stop a page that re-points its own name at
  127.0.0.1; it could read every endpoint (Fact Bank, applications) and, in the bank, write answers.
  `TrustedHostMiddleware` now allows only `127.0.0.1`, `localhost` and the bank's `api` name (`REGEN_API_HOSTS`).
  Verify: `curl -H "Host: evil.example" 127.0.0.1:8787/api/health` -> 400; `tests/test_v1_security.py`.
- **Desk without a password** (`deploy/bank.compose.yml`): noVNC ran `-nopw`, and WebSockets skip CORS, so any web page
  could drive the desk browser where the user is signed in to employer portals. Each start now makes an 8-character
  random VNC password, stores it owner-only in the bank (`workspace/.desk_pass`), and `/api/reach/*` hands the control
  room a link that carries it. Verify: the RFB handshake offers security type 2 (VNC auth) only.
- **Code relay origin** (`engine/apply/code_relay.py`): any page could POST codes. Browser posts must come from
  `https://mail.google.com`; curl / IMAP (no Origin) still work; Host header checked. Verify: `tests/test_v1_security.py`.
- **Live view (7777) Host check** (`engine/live/server.py`), same rebinding hole as the API on the event feed.
- **Memory stack ports** (`deploy/docker-compose.yml`): Neo4j 7474/7687 and pgvector 5432 were published on every
  interface (your network); now 127.0.0.1 only like the rest.
- **Desk crash loop after a recreate**: the old container's Chromium `Singleton*` lock on the profile volume made the
  new desk exit 21 forever. The entrypoint clears it (one desk per volume). Verify: recreate the desk, it stays up.
- **Greenhouse resume upload** (`engine/apply/runner.py fill_gh`): two of the first ten forms of 10-17 stopped at
  RESUME UPLOAD FAILED; the proof shows Greenhouse's own `Cannot read properties of undefined (reading 'uploadFile')`.
  Retries now go 1) set the input, 2) the Attach button's file chooser, 3) reload then set the input.
- **Wrong answers on three real forms** (parked on other questions, so not submitted; `engine/apply/runner.py` RULES):
  "the country you are legally registered to work in" had no rule and got a drafted paragraph -> your country;
  "Describe your experience with X. Include ... years of experience" got the bare years number -> the years rule skips
  describe / explain / include prompts; "experience using AI coding agents (... GitHub Copilot)" got the GitHub URL ->
  link rules skip labels that ask about experience. Verify: `tests/test_v1_answers.py`.
- **Ashby "Location" that asks for a country** (8 forms parked on "Missing entry for required field: Location"): the
  field's description says "Country you're currently residing in" and its list holds countries only, but the city
  rule typed "San Jose, California". The description is now read; a country prompt gets your country. Verified on a
  live posting's DOM (read-only) and in `tests/fixtures/forms/ashby_country.html`.
- **"Are you wanting to work in person?"** parked: the onsite rule knew only "in-person"; now both spellings (your onsite preset).
- **A captcha was retried blind, and Ashby flagged it as spam** (seen live 10-17 22:32/22:39): Ashby showed a
  reCAPTCHA image grid after Submit; the engine logged "no confirmation seen (captcha?)", which is retryable, so it
  submitted the same form again 7 minutes later and Ashby answered "flagged as possible spam" (24 h cooldown). Now a
  visible challenge (reCAPTCHA grid, hCaptcha, Turnstile) during an Ashby or Greenhouse submit is `FAILED: CAPTCHA`
  for you to finish (never retried), an Ashby challenge starts the cooldown at once, and an Ashby "no confirmation
  seen" is never retried. Verify: `tests/fixtures/forms/ashby_captcha.html`, `tests/test_v1_answers.py`.
- **Closed postings were re-selected every pass** (`engine/tailoring/batch.py`): a 404 / job no longer on the board
  printed "posting is gone" but recorded nothing, so the same jobs took selection slots and fetches forever. They
  are now `SKIPPED` ("JD: posting is gone") and pruned; a network error still gets another pass.
- **More boards**: 7 more public job lists in `HARVEST_FEEDS` (probed 200 OK) and HN "Who is hiring" over 12 months
  (`engine hn 12`): Greenhouse 1,187 -> 1,233, Ashby 822 -> 928, Lever 381 -> 412, Rippling 164 -> 173.
- **Discovery window 30 days** in the handoff start command (was 7): one pass went from 5 to 28 selected jobs.
- **"Please do not use AI"** questions got a Fact Bank draft. The employer asked for the candidate's own words, so
  these now go to you (`NO_AI_Q`).
- **Supervisor could scale to zero appliers and never recover** (`engine/supervisor.py scale()`): a compose recreate
  racing the drain handshake left a drain on the last applier; it was retired, and new appliers are cloned from a
  running one, so none could be created again while a batch sat in the inbox (seen live 10-17 22:24). An applier is
  now retired only while `lo` other appliers are up (live heartbeat, not draining); otherwise its drain is cancelled
  and audited as `keep`. Verify: `tests/test_v1_security.py::test_scale_never_retires_the_last_applier`.
- **Dead heartbeats pile up** (~300 files in `workspace/fleet/`, one per recreated container): `engine clean`
  drops heartbeat files older than a day.
- **SECURITY.md** described a stack with one published port and one API write; it now lists every 127.0.0.1 port,
  who may write to it, and the root-run supervisor's limits.
- **Versions**: engine 1.0.0 (was 0.3.0 in pyproject), API 1.0.0 (was 0.8.0), web 1.0.0 (was 0.7.0); old
  `[Unreleased]` changelog entries numbered. README / wiki numbers refreshed from the ledger (191 submitted,
  5,471 boards on nine ATSs, 211 tests).

## [0.16.3] - 2026-10-16 · demo resumes + README screenshots
- **Resumes render on the public site**: demo resumes are one-page HTML pages (PDFs never enter the repo), `/proxy/*`
  allows same-origin framing (the site-wide `frame-ancestors 'none'` blocked it). Verify: Applications, pick a row.
- **Front page pitch** (0.16.2): headline, measured proof strip, demo note; two columns on desktop.
- **README screenshots** retaken from the live site: engine front page (hero), Control with a demo run, Needs you,
  Applications with the resume open, Live, Fact Bank.

## [0.16.0] - 2026-10-16 · "Front door": engine navigation + public proxy dataset
- **Engine front page** (`apps/web/app/page.tsx`, `engine.css`): a radial engine replaces the top tab bar; each
  part (cylinders, crankcase, fuel tank, ignition harness) opens a view, lights up with its live number on hover and
  zooms in on click. The old live view moved to `/live`; inner pages use a dock (`nav.tsx`). Why: the user asked for
  the engine itself to be the way in. Verify: open `/`, hover "Needs you", click it.
- **Proxy dataset** (`scripts/proxy_dataset.py` -> `apps/web/public/proxy/`, `apps/web/lib/proxy.ts`): the real API
  over a synthetic workspace + profile, snapshotted per route; public mode serves it and simulates writes in the tab.
  `LocalOnly` gates removed: Control, Applications, Needs you, Reach, Outreach and Fact Bank now work on Render.
  Why: the hosted site could not reach the Docker engine. Verify: `NEXT_PUBLIC_REGEN_MODE=public npm run dev`,
  answer a question on `/needs`; `python scripts/privacy_scan.py` stays clean.

## [0.15.0] - 2026-10-15 · supply + answers
- **Rippling auto-apply**: `ats.FILLED` + `APPLY_SUPPORTED`; pipeline scans rippling + jazzhr. Why: 161 boards, no
  account, no captcha seen; dry runs on two real postings filled every field. Verify: `tests/test_v015.py`.
- **Submit check**: Rippling submit ignores `[class*=error]` wrappers and the disabled/submitting state (two good
  submits were logged FAILED). Verify: proof screenshot shows the greyed form + spinner.
- **Discovery window** `REGEN_DAYS` (compose; was fixed at 1 day): one pass went from 0-1 to 20 selected jobs.
- **/needs**: the user's own legal / sponsorship answers are accepted and kept on that job only
  (`answers/job_extra.json` -> retry batch `extra`); EEO stays refused. "Apply now" works in the bank. Answered jobs
  whose batch file was cleaned are rebuilt from the ledger. Salary midpoint no longer skipped for jobs with extras.
  Verify: `tests/test_api.py::test_typed_legal_answer_stays_on_its_job`.

## [0.14.0] - 2026-10-14 · supervisor guardrails
The supervisor is the only container with the Docker socket, so whatever it creates runs with root-equivalent
reach on the host. Until now a cloned applier copied whatever limits its source had (none, if a container was ever
started without them), and nothing noticed a container in the project that compose never declared.

### Added
- **Bounded creates** (`engine/supervisor.py` `bound()`): every container the supervisor creates must be an
  allowlisted service (`SCALABLE` = applier), under `HARD_MAX` (12), never privileged, never with `CapAdd`, never with
  the Docker socket mounted, and gets CPU / memory / pids at or below the caps (`REGEN_APPLIER_CPUS` 1.5,
  `REGEN_APPLIER_MEM_MB` 2048, `REGEN_APPLIER_PIDS` 1024; missing or 0 = the cap). Labeled `regen.managed-by=supervisor`
  + `regen.created`. A refusal is audited (`supervisor` event, action `refuse`) once per pass.
- **Enforcement every minute** (`enforce()`): a running container of this compose project whose service is not in
  `DECLARED` is stopped and audited; a running applier without limits (or above the caps) gets them live via
  `docker update` (audited `bound`); a supervisor-made applier older than `REGEN_APPLIER_TTL_H` (12 h) is drained
  (audited `expire`) and an expiry drain is never cancelled by new work: a fresh applier is created instead.
- `containers.json` rows carry `managed` and `declared`.

- **Eval containers** (`evals()`, `engine/bench.py` B8-B10): benchmarks no longer run inside the supervisor. It
  creates one-shot `eval` containers (from the api container's config: image, bank volumes, Postgres secret, network;
  no ports, no write switches; 1 CPU / 1 GiB / 256 pids) when reposync pushed a commit not yet evaluated, when the
  last run is older than REGEN_BENCH_HOURS, or on `supervise --eval`; at most REGEN_MAX_EVALS (2), one launch per
  pass, the same trigger at most every 30 min; finished ones are reaped and audited with their exit code. New:
  **B8 supervisor** (7 decision scenarios on a faked Docker API: scale to backlog, drain before stop, never stop
  mid-form, stop after drain ack, refuse unsafe creates, caps, stop undeclared), **B9 api** (p50/p95 per endpoint),
  **B10 bus** (events.jsonl line -> Postgres row latency). Each run saves a summary and records an `eval` event, so
  the history is in Postgres; `GET /api/control/evals` returns it plus the running eval containers.
- **Workday filler + the desk** (`engine/apply/workday.py`, `desk` service): a headed Chromium with a persistent
  profile (volume regen-desk) served through noVNC at http://127.0.0.1:6080 (this machine only). The user signs in
  to a Workday tenant there once; `POST /api/reach/fill` (or `engine desk --fill URL`) queues a reach job, the desk
  walks Apply -> Apply Manually -> every wizard step by data-automation-id, fills from presets + Fact Bank, uploads
  the tailored resume, and stops at Review (submit is the user's click unless REGEN_WORKDAY_SUBMIT=1 and nothing was
  missing). A sign-in wall, a missing answer or a validation error goes to the user with the tab left open; a
  password field is never typed into. `GET /api/reach/desk` = desk heartbeat + latest result per URL.

- **SmartRecruiters in the desk** (`walk_sr`): the Easy apply form sits behind a DataDome bot check (an unattended
  browser gets "An error occurred"), so SmartRecruiters is filled only in the desk, where the user is present: a
  bot check goes to the user ("solve it, then press Fill again"), the engine never tries to get around it, fills
  from presets + Fact Bank, uploads the resume and stops before Submit. Verified live 10-14 up to the bot check.
- **Workday sign-in list** (`GET /api/reach/signins`, `POST /api/reach/open`, /reach "Workday sign-ins"): employers
  by open reach jobs (one account per tenant host); "Open in desk" opens that employer's site in the desk and
  presses Sign In. Only hosts on the list are accepted. Verified live: the Salesforce sign-in dialog opened.
- Workday sites for employees / contractors (internal, contractor, restricted, private posting, conversion) are no
  longer listed (7 rows hidden).

### Fixed
- Desk text pass now covers `type=email`, `tel` and `url` inputs.
- **Age question answered "No"** (`answer_for`): "Are you at least 18 years of age / old?" matched the years-of-
  experience rule (18 > preset years -> No) before the over_18 preset. 11 forms got "No", 3 of them were
  submitted (one was later rejected). The age wording now skips that rule; regression test for four wordings.
- **Resume must be attached before any submit** (`resume_in`): only the Greenhouse filler checked the upload; now
  every ATS stops with `RESUME UPLOAD FAILED` (not submitted) unless the page shows a file in an input, the file
  name, or the ATS's "Replace" / "uploaded" marker. The Workday filler refuses Review without an upload.

### Verify
- `pytest tests/test_v014b.py` (B8, B9 skip, history, eval triggers / reaping / max, Workday walk on a local
  look-alike: fill + stop at Review, submit when allowed, sign-in wall; age wordings; resume check).
- `pytest tests/test_v014.py` (DECLARED matches deploy/bank.compose.yml, caps, refusals, enforce, expiry drain).
- Live 10-14: after the rebuild the supervisor logged `bound deploy-applier-N {'pidslimit': 1024}` for all 6
  appliers; `docker inspect` shows 1.5 CPU / 2 GiB / 1024 pids; an applying applier uses ~225 pids.

## [0.13.0] - 2026-10-13 · "Reach"
Most new-grad leads that never resolved pointed at Workday, iCIMS or SmartRecruiters boards, and the engine could not
see those ATSs at all. The fleet's containers were only visible through heartbeats, and the B5-B7 benchmarks only
ran when someone typed the command.

### Added
- **Three new discovery adapters** (`engine/discovery/ats.py`): `smartrecruiters` (public Posting API, US only, 100
  per page), `workday` (the public `cxs` search JSON the careers page calls itself, 20 per POST, stops at the first
  page with postings older than 7 days) and `icims` (portal search HTML, since iCIMS has no public JSON). iCIMS lists
  no posted date, so `posted` is the first time the engine saw the job: the first fetch of a board marks every open
  job as old, so it doesn't flood the queue. JDs come from the posting API, the cxs detail call, and the job page's
  JSON-LD. `ATS = OPEN_ATS + REACH`, and `SLUGGABLE` keeps newgrad from guessing slugs for Workday/iCIMS tokens.
- **Harvest** finds these boards in the public lists and in the local `leads.json` / `alert_leads.json` (no network
  calls). First run: 1,952 Workday, 295 SmartRecruiters and 278 iCIMS boards.
- **Reach list** (`engine/discovery/reach.py`, `python -m engine reach [max]`): Workday and iCIMS put the form
  behind a candidate account, so the engine does everything up to the click. That covers the title filter, fit gate,
  trust gate and tailored resume (`batch.build`). Each job becomes one row in `workspace/reach.json` + `reach.md`.
  The pipeline runs it after every scan (`REGEN_REACH_PER_PASS`, default 12, newest first), and `select()` leaves
  these ATSs out of apply batches. First run: 7 of 12 listed, 5 gated (years, stack, no sponsorship).
- **Supervisor container view**: `supervisor.inventory()` polls the Docker API (state, uptime, CPU %, memory/limit
  from one stats sample each, 8 threads) once a minute, off the 15 s loop. It writes `workspace/containers.json`, and
  `GET /api/control/containers` and the fleet status return it. The API never gets the socket. /control has new
  **Containers**, **Reach list** and **Benchmarks** cards.
- **Benchmarks in the bank**: `scripts/bench_system.py` moved to `engine/bench.py` (`python -m engine bench
  --save`; the script is now a thin wrapper) because the images don't ship `scripts/`. The supervisor runs it in a
  subprocess 5 min after start and every `REGEN_BENCH_HOURS` (6). It has to be a subprocess because B3 swaps the
  worker dirs. Results go to `workspace/bench/<stamp>.json` + `latest.json`, served by `GET /api/control/bench`.

### Fixed (10-13 rejection review)
- **Inbox classifier missed 30 rejections.** It read the first 1,500 raw MIME bytes from INBOX only, so the deciding
  sentence ("unfortunately", "will not be moving forward") was usually base64/quoted-printable or filtered out of the
  inbox. Now: decoded text/plain (or stripped HTML) from All Mail via a Gmail search, more rejection wordings, and
  "if you are not selected..." stays a confirmation. A re-read can correct a message (latest per msg_id wins; a
  `void` outcome retracts) in `events.read` and the Postgres `outcomes` view. Own sent mail and newsletters are never
  outcomes; company is matched on sender + subject before the body.
- **Fit gate, from 39 engine rejections:** "N+ years in <field>" counts as a years requirement (a 7-year lead role
  got through); a "sales track" blocker (years of pre-sales / solutions engineering / customer success); admin,
  consulting and sensor-integration titles are not engineering roles; one role posted per region is one role
  (`role_key` drops region suffixes: three regional copies got three rejections). B7 on the bank: catch rate 9.1% ->
  18.2% of rejections with a stored JD, at a cost of 2.2% of not-rejected submissions (was 1.1%).
- **Discovery:** LinkedIn alert mail over IMAP (`alerts --imap`, hourly in the supervisor as the engine user).
  Ashby forms: region-only location search, radio groups outside field entries, "If other" boxes never drafted.
  Greenhouse: the Employment block is filled from the Fact Bank's current role.

### Verify
- `python -m pytest -q` (157 passing; `tests/test_v013.py` fakes every HTTP call: harvest patterns, Workday paging
  stop, iCIMS first-seen dates, SmartRecruiters mapping, reach pick/write, CPU/mem math, inventory staleness, bench
  save, the three API routes). Live: `docker exec deploy-supervisor-1 python -m engine reach 12`, then open
  http://127.0.0.1:3000/control.

## [0.12.2] - 2026-10-12 · "Ledger"
The ledger lived only in events.jsonl: every question about it (submissions per day, answers by source, supervisor
actions) meant a script. Now the bank stack keeps a labeled Postgres copy next to it.

### Added
- **`postgres` + `ledger` services** in `deploy/bank.compose.yml` (named volume `regen-db`, 127.0.0.1:5433 only).
  The password is a Docker secret from the git-ignored `.pg_password` file, never an env var, so the API does not
  see the Gmail app password in `.env`. `ledger` runs `python -m apps.api.migrate --loop 15`: only new whole lines
  after a byte offset, still idempotent by sha256, offset advanced only after the commit.
- **Labeled relations**: `events` gains a schema version column `v` (1 when absent); views `applications`
  (company, title, status, proof...), `answers`, `codes`, `outcomes`, `resumes`, `discoveries`, `supervisor_audit`;
  table `fleet_heartbeats` (latest heartbeat per container). events.jsonl stays the append-only source of truth and
  the `events` table still refuses UPDATE/DELETE.
- **MCP oversight** (`engine/connectors/mcp_server.py`): `fleet_status`, `kill(reason)`, `clear_kill`, `audit_log(n)`,
  `quarantine_list`, `scale(min, max)`. They run `python -m engine supervise --status|--kill|--clear|--audit|
  --quarantine|--scale` inside the supervisor container through `docker exec`, because the host's `workspace/` is a
  stale copy and the bank lives in volumes. `kill` is always allowed (stopping is safe); `clear_kill` and `scale`
  need `REGEN_MCP_WRITE=1`. `scale` writes `workspace/fleet_limits.json` (hard cap 12, `0 0` parks the fleet), which
  the supervisor re-reads every pass. `python -m engine fleet --json` prints the same status.
  Verify: `docker exec deploy-supervisor-1 python -m engine supervise --status`; `pytest -k control_verbs`.

- **Kill switch per step**: `safety.killed()` reads `workspace/KILL`; `stop_requested()` honors it as well as `STOP`.
  The runner checks again right before each submit click (a filled form is left as `STOPPED`, nothing sent); the
  pipeline checks before scan, build and dispatch (`pipeline` event with `halted`), and its loop holds while killed.
  `supervise --clear` restarts the pipeline container that `kill()` stopped.
  Verify: `pytest -k kill_switch_reaches_every_step`.

- **Stricter leak guard** (`engine/guard.py`, shared rules): the supervisor scan now also covers resume specs
  (`specs/`) and the extracted text of each new or changed resume PDF (`out/`). Outreach drafts pass
  `guard.outreach_problems` before the Gmail APPEND: secrets, the preset phone, street address, salary numbers and
  work-authorization status words are blocked unless the key is in `presets["_outreach_allowed"]`; a blocked draft
  is not saved and leaves a `flag` event (`outreach_guard`) naming the rule, never the value. The 32 drafts saved on
  10-11 all pass. Proof screenshots are PNG only and are not text-scanned.
  Verify: `pytest -k "outreach_guard or guarded_drafts"`.

- **Data hygiene**: retention per the user's 10-11 policy (proof 90 d, logs 14 d, codes 1 d; resumes 3 d, JDs 14 d
  unchanged; each overridable with `REGEN_KEEP_<NAME>_DAYS`), run hourly by the supervisor instead of every
  pipeline pass. Every new event carries `"v": 1` (`events.SCHEMA_VERSION`). One company comparison everywhere
  (`engine/names.py`: `company_slug`, `role_key`): selection dedupe, per-company caps, blocked companies,
  in-flight jobs, requeue, the daily per-company rate airbag (was a prefix match: "Acme" counted "Acme Robotics")
  and email-code matching. Display names are unchanged.
  Verify: `pytest -k "slug or day_old"`.

- **Daily HN + outreach in the supervisor**: after 07:00 (`REGEN_DAILY_HOUR`) once a day, `hn 2` then
  `outreach hn 20 --gmail --new` (`REGEN_OUTREACH_PER_DAY`): Gmail drafts only for contacts that never got one
  (`outreach` events; the 10-11 drafts are backfilled once). Nothing is sent. Skipped while killed; audited as `daily`.
- **Hot boards**: every scan records postings-per-week per board (`workspace/board_activity.json`); the pipeline's
  short loop passes run `scan --hot` (boards that posted this week + any not fetched for 24 h).
  Verify: `pytest -k "daily or drafted or hot_boards"`.

- **`web` container** in the bank stack (`regen-web:local`, 127.0.0.1:3000): the control room no longer runs on
  the host. The supervisor probes `api` and `web` over HTTP and `ledger`/`postgres` by container state every
  minute, restarts one after 3 failed probes (audited `restart`), and reports them in its heartbeat; failures show
  as fleet problems.
- **Control room Fleet panel**: kill-switch banner, service health, ledger backend, applier limits, IMAP codes,
  only live members, and the supervisor's audit trail (`/api/control/fleet` now returns status + audit + ledger).

- **Data bus, no proxy**: the ledger's inserts fire `NOTIFY regen_events` (statement-level trigger); `/api/stream`
  LISTENs on it when the backend is Postgres, so a new event reaches the browser in ~1 s (ledger loop now 2 s)
  without polling. The web container no longer rewrites `/api` through itself: the browser calls the api container
  directly (`NEXT_PUBLIC_REGEN_API`, CORS limited to the web origin, CSP `connect-src`/`img-src`/`frame-src` name it;
  resumes carry `frame-ancestors` for the web origin).

- **`reposync` container** (`engine/reposync.py`): every 15 min rebuilds the anonymized feed from the bank and pushes
  gh-pages when it changed (Render stays live); local `main` commits not on GitHub are checked in a clean worktree
  (privacy scan with the real terms + full test suite) and pushed to `bot/sync` with a PR to main. Guardrails: push
  allowlist (gh-pages, bot/* only; main raises before git runs), force only as a lease on bot/*, no pushes while
  killed, diverged history reported not fixed, token only from the `gh_token` secret as a per-command header and
  scrubbed from every message. Heartbeats like every member; audited as `reposync` events.
  Verify: `pytest -k reposync`; `docker logs deploy-reposync-1`.

- **Answer queue + `answers` container** (`engine/feedback/answer_queue.py`): in the bank, `/needs` answers are
  validated by the API (legal/EEO/sensitive still refused) and queued in `workspace/answers/inbox/`; the `answers`
  container claims each one, saves it to profile/answers.json and drops one retry batch in `batches/inbox`, which the
  supervisor scales appliers for. Submitted jobs are skipped; held while KILL is on; `answer_queued/applied/refused/
  retry` events. The bank API gets an answers-only write switch (`REGEN_API_ANSWERS`), nothing else.
  Verify: `pytest -k answer_queue`.

- **Every local port explains itself**: `127.0.0.1:8787/` (and `/db`) is the API's own page: a request tracker
  (hits, errors, latency per route) and a live database browser over the Postgres ledger (every table/view with row
  counts, search, column filters, sort, auto-refresh on the data bus, CSV/JSON download; allowlisted relations,
  bound parameters only). `127.0.0.1:8799/` shows jobs waiting on a code (never code values), `/status` as JSON.
  The control room nav links "Data". Postgres (5433) speaks its own protocol, so its browser is the API page.

- **MCP at every level**: `mcp` container serves the MCP server over streamable HTTP at 127.0.0.1:8790/mcp
  (`.mcp.json` `regen-bank`; DNS-rebinding protection, localhost hosts only). Inside the bank the fleet verbs run
  in-process (kill writes the kill files every step honors); new tools `ledger_tables`, `ledger_rows`,
  `answer_queue_add` (needs REGEN_MCP_WRITE), `answer_queue_status`, `reposync_status`. The supervisor probes it.

### Fixed
- **Answers from /needs never reached the containers**: the bank API was read-only (and saw the browser as the
  Docker gateway, not 127.0.0.1), and `requeue()` wrote `batches/requeue.json`, which no container reads, after
  searching only top-level batch files (container batches live in inbox/claimed/done).
- **Fact Bank page blank**: one Fact Bank source was a plain line (facts added from chat) and `/facts` crashed on
  `added.length`; the API now returns every source as `{date, file, added}`.
- **Memory graph going deeper**: rings were a fixed list, so every layer past the 4th stacked on one circle; radius
  now grows with depth. Busy nodes (a Fact or ATS links 100+ applications) open their first 40 and report the rest,
  and the adjacency map is built in O(E) instead of copying a list per edge (a deep click froze the page ~1 s).
- `app/error.tsx`: a page that throws shows the error with a retry button and the nav, not a blank page.
- reposync's first live pass: one multi-ref fetch failed on the not-yet-existing bot branch and left `origin/main`
  stale (pushed commits looked local), and the feed push named `HEAD` of the main clone instead of the pages
  worktree (git rejected it as non-fast-forward). Fetches are per ref (main and gh-pages must succeed) and every push
  takes an explicit commit id (`HEAD` is refused by the guard).
- **Live narration never streamed**: clients open `/api/stream?after=999999999` for "only new events", but the
  server compared ids against that number literally, so only snapshots arrived. `after` is clamped to the newest id.
- A job whose page never renders its form (`ERROR`) is retried once, then treated as FAILED: one Ashby posting
  took the single Ashby slot of every pass.
- **The supervisor killed an applier mid-batch** (10-12 22:21): it chose an idle applier from a "watching"
  heartbeat, then `docker stop -t 20` gave the worker 20 s in which it claimed a fresh 3-job batch and died holding
  it. Retiring is now a handshake: `fleet/drain_<host>` -> the worker checks it before every claim and beats
  "draining" -> only then stop + delete. New work cancels pending drains before adding containers.
  Verify: `pytest -k drain`.
- A kill only reached workers between batches: `stop_requested()` looked at `workspace/STOP`, while `kill()` writes
  `KILL` and `batches/STOP`, so a running applier kept submitting until its batch ended.
- `engine fleet` no longer reports "Gmail tab is not posting codes" while the supervisor's IMAP watcher delivers
  codes (the supervisor heartbeat now carries `imap`).

- The `api` service reads Postgres (`/api/health` -> `"backend": "postgres"`).
  Verify: `docker exec deploy-postgres-1 psql -U regen -c "select date(ts), count(*) from applications where
  status='SUBMITTED' group by 1 order by 1 desc"`; `pytest tests/test_api.py -k "dsn or migrate"`.

## [0.12.1] - 2026-10-11 · "Fleet"
Completion, not supply, was the limit: one pass stopped 12 of 12 jobs on choice questions the engine could already
answer, and B5 showed the same 5 appliers drop from 16.3 to 0.75 submissions per active hour when the Gmail tab froze.

### Added
- **Fleet supervisor** (`engine/supervisor.py`): pipeline, appliers and relay write heartbeats to
  `workspace/fleet/`; `GET /api/control/fleet`, a Fleet panel in `/control` and `python -m engine fleet` show who is
  up, the batch queue, lost claims, codes waiting and whether the Gmail tab still posts. No Docker socket in containers.
  Verify: `curl 127.0.0.1:8787/api/control/fleet`; `pytest -k fleet`.
- **`api` service** in `deploy/bank.compose.yml` (127.0.0.1:8787, read-only): the control room reads the bank.
- **Benchmarks B5-B7** (`scripts/bench_system.py`): submissions per active hour, code latency (`code` events), fit
  gate vs rejections. Results in docs/wiki/Benchmarks.md.
- **`scripts/requeue.py`**: requeue open jobs after a fix; moves claims lost with a dead container to `batches/stale/`.

### Fixed
- Option matching (`runner.option_fallback`): "<Co> Career Site" for the careers-page answer, "Masters's Degree",
  travel-percent buckets, sponsorship and acknowledgment sentences, "commutable to our offices", "which best describes".
- One posting under several URLs went out up to 3 times; jobs already submitted or in a worker's batch are skipped.
- A required form question saying "this role requires US citizenship" now skips the job (the JD was silent).
- Arbitration clauses that only say "any disputes" mark the company as user-only.
- Restarted appliers had no X server (stale `/tmp/.X99-lock`); the entrypoint removes it.
- The relay unescapes `&amp;` in company names (a code for "A &amp; B" never matched "A & B").

## [0.12.0] - 2026-10-10 · "Scale-out"
Supply, not speed, was the limit: of 229 queued jobs only 17 were fillable. This release widens discovery, ranks fresh
jobs first, and adds container appliers so capacity is a number you set.

### Added
- **Container appliers** (`deploy/applier.Dockerfile`, `deploy/appliers.compose.yml`): one engine worker and one
  headed Chromium (on Xvfb) per container. `python -m engine worker` claims batches from `workspace/batches/inbox`
  with an atomic rename, so exactly one worker wins each batch, no broker needed. Scale with
  `docker compose -f deploy/appliers.compose.yml up -d --scale applier=N`.
  *Verify:* `test_worker_claims_each_batch_once`.
- **Hybrid dispatch:** `REGEN_DOCKER_PARTS=K` sends K batch parts to container workers while local appliers take the
  rest; one selector feeds both, so no job is applied twice. `REGEN_APPLIERS=docker` sends everything to containers.
- **Hands-free email codes without an app password:** `python -m engine relay` (loopback only) plus
  `engine/discovery/gmail_relay.js`. A signed-in Gmail tab reads the Atom feed every 20 s (one fetch, no UI, so no frozen tabs)
  and posts codes to the relay, which writes them only for waiting jobs.
- **Freshness bands:** jobs posted within the hour, then the day, then the week; older postings stay cold and are used only
  when hotter bands are empty. Picking k jobs uses a lazy heap: O(Q) heapify plus O(log Q) per pick, so there's no
  full sort. *Verify:* `test_select_prefers_fresh_band`.
- **Onsite preference:** onsite or hybrid roles rank above remote ones (+3 Bay Area, +2 elsewhere); remote roles are still applied to.
- **Queue prune:** jobs that can never be applied to (final status, skipped or captcha-walled ATS) leave the queue.
- **Resume coverage fill:** JD terms you have but the page doesn't show pull in up to two more of your own Fact Bank
  skills lines (median coverage was 88%; never invented wording).

- **System benchmarks** `scripts/bench_system.py`: B1 select (heap vs sort), B2 answer coverage over every question
  ever asked, B3 exactly-once claims under a race, B4 resume coverage. See wiki Benchmarks, Efficiency, Evidence.
- **MCP in every container** (`docker exec -i <container> python -m engine mcp`); **data bank** in named volumes.

### Fixed
- **Duplicate claims on Windows:** B3 found 233 claims for 200 batches with rename-only claims. Claims now use an
  exclusive lock file (O_CREAT|O_EXCL): 200/200 in 3 of 3 runs.
- `STATUS_Q` matched "age" inside "language": every programming-language question went to the human queue.
- "Do you possess N years of experience in X" is answered from the Fact Bank (No when N exceeds your years).
- Dropdowns that list the country as "US" now match "United States".
- An inbox snippet "after careful consideration, we have decided" is a rejection, not a confirmation.
- `.wait` files written in the Windows code page no longer crash the code matcher.

## [0.9.1] - 2026-10-09 · "Fewer stops"
Found while applying: each fix came from a form that stopped a real application. 24 verified submissions on 2026-10-09.

### Fixed
- **Sponsorship safety:** an H-1B history rule matched "require sponsorship (e.g., H-1B visa)" and answered No. It was
  caught before any submit (audit: no past submission ever answered a sponsorship question No); the rule now matches
  only "have you held H-1B / petition approved". *Verify:* `test_new_rules_2026_10_09`.
- **"N or more years of experience?"** is answered from your total years only when the question is generic; a
  skill-specific one ("2 years with AWS and Terraform") is never claimed from total years. *Verify:* `test_years_rule_is_generic_only`.
- **One oversized resume no longer stops the whole pipeline:** the composer drops the least relevant project and
  retries, and a resume that still won't fit skips just that job.
- **Email codes:** a three-minute margin for round-robin delay; one code per waiting job (oldest waiter first); a code
  a job already bounced is never sent to it again (two applications to one company can thread both codes together).
  *Verify:* `test_codes_one_per_job_and_skip_bounced`.
- SMS opt-in labels that mention email, "Have you worked at X?", "currently an X employee", "legally eligible to start",
  yes/no clauses inside a longer sentence, acknowledgement checkboxes that mention compensation, "(City, State)".

### Added
- `python -m engine codes --watch`: hands-free codes over read-only IMAP (needs a Gmail app password in `.env`).
- Salary dropdowns with range buckets: the computed salary picks the bucket that contains it.
- Derived answers: time-zone questions and "able to start within N days" from your presets.
- Presets (yours, git-ignored): work authorization status and its dropdown spellings, unrestricted authorization (No,
  time-limited), H-1B history, future opportunities.
- `REGEN_SKIP_ATS=workable` for the pipeline while an ATS is bot-walling; federal contractors excluded by default.

## [0.8.0] - 2026-10-07 · "Throughput, truthfully"
The goal for v0.8: at least 10 applications a day with less waiting, and no new loopholes. Every item lists how to check it.

### Added
- **Round-robin scheduler** (`engine/apply/scheduler.py`). An application spends most of its time waiting for the site
  (resume parsing, autocomplete, submit confirmation, email codes). Each job is now a generator in its own tab that
  `yield`s at every field (a checkpoint) and every wait. A job runs until its time quantum is used up (preempted, back of
  the ready queue) or it starts waiting (sleeps on a heap until its wake time), so the other tabs keep working.
  Pick O(1), preempt O(1), block/wake O(log S); only `REGEN_TABS` tabs are open (default 3).
  *Verify:* `python scripts/bench_scheduler.py 20 3` (seeded simulation from the real flows): 500 s → 244 s,
  144 → 295 jobs/h, browser busy 29% → 60% (x2.05); 40 jobs on 4 tabs: x2.50. `tests/test_v08.py::test_rr_*`.
- **Adaptive quantum per ATS.** EWMA mean and variance of each ATS's CPU bursts (West's one-pass update, O(1) memory);
  quantum = mean + 0.84 σ (80th percentile, the textbook RR rule), clamped to 2–20 s, persisted in
  `workspace/sched_stats.json`. *Verify:* `test_quantum_ewma_and_clamp`.
- **Company interleaving.** A batch is reordered round-robin over companies, so the per-company cap and Ashby's bot
  checks see spread-out traffic. *Verify:* `test_interleave_spreads_companies`.
- **Drafted answers instead of waiting** (`engine/apply/drafts.py`, user decision 2026-10-07). Open-ended questions
  ("Why us?", "Describe a time…", "What have you built?", "How do you use AI?") are answered with sentences built only
  from Fact Bank entries the job's tailored resume already chose ("Built X" → "At Acme, I built X"). No LLM, no network.
  Never drafted: sponsorship, authorization, arbitration, EEO, salary, sensitive data. Every draft is in the event log
  (`drafted`: question, answer, fact ids) and in `workspace/drafts_review.md`. *Verify:* `test_draft_*`.
- **Experience questions from the Fact Bank.** "Do you have experience with X?" is answered "Yes" only when X (or what it
  means, e.g. single-page apps → React) is in your skills; otherwise it goes to you, never a guessed "No".
  "Which of these have you used? Select all" ticks only the options your skills name.
- **Answer from the page** (v0.8 roadmap item). `POST /api/answers` saves an answer to `profile/answers.json` with its
  source, logs an `answer` event and re-queues the job (`batches/requeue.json`). Off unless `REGEN_API_WRITE=1`,
  localhost only, legal/EEO/sensitive questions refused. `GET /api/human` lists each job's unanswered questions;
  `GET /api/drafts` lists what was drafted. The live view's "waiting on you" panel has an answer box per question.
  *Verify:* `tests/test_api.py`.
- **Greenhouse codes for several jobs at once.** Each waiting job has `codes/<board>_<id>.wait`;
  `engine/discovery/gmail_codes.js` reads codes from Gmail rows and `python -m engine codes '<json>'` writes a code only
  to the job whose company the email names. *Verify:* `test_codes_only_go_to_the_named_company`.
- **Autofill policy: no manual stops** (user decision 2026-10-07: "no manual input, just draft and fill").
  Yes/no capability questions ("Have you shipped…", "Did you attend…") → Yes only when a Fact Bank entry backs it,
  otherwise No (it can understate you, it never claims something unproven); willingness questions → the presets'
  onsite/relocation stance; any non-sensitive text box → a Fact Bank draft, rotating facts within a job; single-choice
  questions → the option sharing the most skill terms with the drafted facts; "lived in the US N of the past M years" →
  computed from Fact Bank dates; date boxes for "start date" → the date your notice period lands on. Status questions
  (sponsorship, citizenship, sanctions, salary, EEO, criminal history, relatives, prior employment) are never defaulted.
  `REGEN_AUTOFILL=0` turns it off. *Verify:* `test_autofill_policy_*`, `test_us_years_*`, `test_best_by_overlap_*`.
- **Non-blocking field helpers.** `set_field` / `set_gh` are generators too, so dropdown searches and autocomplete waits
  yield to other tabs, and typing has no per-key delay. A run before this logged 949 s active of 957 s wall: the tabs
  were barely overlapping because the waits were inside these helpers.
- **Orchestration pipeline** `python -m engine run [--days --max --appliers --tabs --no-scan --dry]`
  (`engine/pipeline.py`): discover → select (never-tried jobs, ≤3 per company, interleaved) → build (JD fetches in
  parallel threads) → apply (the batch split across P applier processes, each with its own browser profile and T
  round-robin tabs) → report. Every stage logs a `pipeline` event.
- **MCP orchestration tools**: `pipeline_status` (live applier results, jobs waiting for a code, verified today),
  `pipeline_run` and `submit_codes` (both need `REGEN_MCP_WRITE=1`).
- **GitHub job lists into the queue**: `python -m engine feed 3 --queue` parses ATS, board and id from each
  SimplifyJobs posting URL and merges the Greenhouse / Ashby / Lever / Workable ones into `queue.json`.
- **Salary from the posting** (`engine/tailoring/salary.py`, user policy): the batch builder records each posting's pay
  range ("$135,000 to $164,000", "$135K-$164K"; hourly figures ignored) and salary questions get its midpoint as plain
  digits; with no range, the `market_salary` preset. *Verify:* `test_salary_*`.
- **Citizenship and address from presets** (user facts, 2026-10-07): "country of citizenship", "Are you a U.S. citizen?",
  "citizen or resident of any of the following countries: ..." (answered by checking the list against your
  citizenship and US residence), and "Address Line 1".
- **More alert sources**: `gmail_alerts.js` reads Monster ("Title" / "Company - City - ST" / "VIEW JOB" or "QUICK APPLY")
  and Ladders (two layouts) alerts. Jobot is skipped: it is a staffing agency and its alerts don't name the employer.
- **Gmail label** `Jobs/Alerts/LinkedIn` created and applied to existing LinkedIn alert mail (first of the per-platform
  labels; the rest are tracked for v0.9).
- **Multi-select skills dropdowns**: "Which X have you worked with?" picks only options your Fact Bank skills name.
- **Evidence tooling.** `scripts/bench_tailor.py` (old vs new tailoring: identical output, speed), `scripts/bench_scheduler.py`,
  headless Playwright tests of the real filler against local Greenhouse / Ashby / Lever look-alike forms
  (`tests/test_forms.py`), coverage in CI.

### Fixed (all seen on 2026-10-07)
- **Event log corruption.** The batch builder and the applier appended to `events.jsonl` at the same time; on Windows,
  append mode is "seek to end, then write", so two records were overwritten mid-line and every later job in the Ashby
  batch crashed with `Expecting value`. Writes now hold a cross-process lock (`msvcrt`/`fcntl`) and go out in one
  `os.write`; reads skip malformed lines. The two damaged records were rebuilt from `specs/`. *Verify:*
  `test_concurrent_writers_never_tear_lines` (3 processes × 200 lines of 3 KB, every line parses).
- **"Without sponsorship for the next 5 years?"** was matched by the plain "authorized without sponsorship" rule and
  would have been answered Yes. A long-term variant now answers from a value derived from your presets (needs
  sponsorship in future → No), and the airbag checks it. *Verify:* `test_long_term_sponsorship_is_not_the_today_question`.
- **Ashby required fields drawn by CSS.** One board's asterisks were CSS-only, so blank required fields reached submit.
  Required now also means a `required` class, `aria-required`, or `*` in `::after`/`::before`. Follow-up questions that
  appear after an answer are filled on a second pass, and an Ashby "Missing entry" triggers one more pass and resubmit.
  *Verify:* `test_ashby_late_required_question_goes_to_you`.
- **A backspace character inside a rule.** A shell heredoc had turned `\b` into `\x08` in the state rule, so it never
  matched. *Verify:* `test_state_rule_regex_is_clean` (no control characters in runner.py).
- **Dropdowns lost their value under round-robin.** After the field helpers began yielding, another tab could act while
  a dropdown menu was open and close it, leaving work-authorization, sponsorship and EEO selects on "Select...". The
  helpers now yield only before a field; inside a widget they use bounded sleeps. *Verify:* the 10-07 re-run filled
  those selects.
- **Phone country picker.** Options read "United States +1"; the check for a successful pick looked at the wrong
  element and the retry pressed ArrowDown, moving off United States. The check now reads the react-select control and
  the retry uses Enter. Verified on a live Greenhouse form (control shows "+1"), no submission.
- "What company are you currently employed at?" was answered "No" by the previous-employer rule; it now gets your
  current employer. Office-location lists pick a Bay Area office, else remote. Phone country picks "United States +1"
  explicitly (a form failed with "Select a country"). A drafted paragraph is never typed into a dropdown (one run stalled on it).

### Changed (performance; outputs identical)
- `tailor()` 74.3 → 24.3 ms per JD (x3.1), `fit()` 21.8 → 15.1 ms (x1.4) on 155 saved JDs, with identical output on
  all of them (`python scripts/bench_tailor.py <old tailor.py>`). Cached vocabulary and compiled patterns, a substring
  prefilter before each boundary regex, per-fact hit memo, positions instead of `list.index` in sort keys
  (O(k² log k) → O(k log k)), overlap groups as a dict (O(k)).
- `events.read()` is incremental (parses only new bytes), so the per-job rate cap and duplicate check are O(new lines)
  instead of re-reading the whole log; the knowledge graph uses the same reader and no longer scans every edge per
  application (O(A·E) → O(A + E)).

### Changed (CI)
- Branch protection no longer applies to admin pushes: `main` can be fast-forwarded right away (user request). CI
  still runs on every push and pull request, and the local pre-push privacy hook still blocks leaks.

### Removed
- **No scheduled runs.** The Windows task "REGEN public feed" and the daily Claude routine are disabled; the engine runs
  when you start it (user decision 2026-10-07).

## [0.7.1] - 2026-10-07 · "Live, readable, reachable"
### Added
- **Motion on the live view, all from real data:** recent events play as a paced stream (each sentence sends a light to its station), the public site loops the last week of real activity (labelled "replaying"), a twinkling field of one point per ~25 watched boards, light flowing along the pipeline, and the lane tree grows on load with beads that breathe.
- **Accessibility:** beads and graph nodes are keyboard buttons (Tab, Enter/Space, Escape closes panels and returns focus), visible focus rings, skip links to a screen-reader text version of the tree and graph, dialogs with labels, `prefers-reduced-motion` and `prefers-contrast` support.
- **Trace:** every public feed push is a `published` event; the 30-minute publisher logs to `workspace/logs/publish.log`.
### Changed
- `site/` is no longer tracked: the feed is published to `gh-pages`, and Render serves the Next.js app from `main` (https://regen-engine.onrender.com).

## [0.6.4] - 2026-10-06 · "Your inbox is a job board"
### Added
- **Email job alerts as a lead source** (`python -m engine alerts <file>`, `engine/discovery/alerts.py`). LinkedIn, Indeed, Glassdoor, ZipRecruiter and Handshake alert emails list roles but hide the employer's posting behind their own apply flows. Each listing now becomes a lead: domain filter, staffing/aggregator drop, already-applied check, then the newgrad resolver finds the company's own Greenhouse / Ashby / Lever / Workable board and matches the title there. Resolved jobs go to `queue.json` and their boards join the registry; unresolved ones are merged into `workspace/alert_leads.json` (never overwritten).
- **`engine/discovery/gmail_alerts.js`**: run in a signed-in Gmail tab. It reads alert emails through Gmail's own print view (same origin, no API key, nothing leaves the browser) and extracts only title / company / location per listing, with one parser per sender. No links, tracking ids or message bodies are kept.
- `newgrad.resolve(..., source=)` so every resolved job records where it was found.

### Added
- **Live public face.** `apps/web` has a public mode (`NEXT_PUBLIC_REGEN_MODE=public`): a Next.js route (`/api/public`, cached 30 s) proxies the anonymized feed, and the live view and memory graph animate new events as they arrive. Deployed by `render.yaml` as a Node web service on Render; it never sees personal data.
- **Public feed publisher.** `python -m engine site --push` builds the anonymized replay plus an anonymized graph (lanes, roles, ATS, outcome types with opaque ids; no companies, Fact Bank text or answers), runs the leak check, and pushes it to `gh-pages` through a git worktree. The pre-push privacy hook now resolves the main checkout, so worktree pushes are gated too.
- **Current libraries.** Next.js 16.4, React 19.3, TypeScript 5.9 (7.0 waits on openapi-typescript), FastAPI 0.142, uvicorn 0.54, Pydantic 2.13, psycopg 3.3, Postgres 18, Node 24 and Python 3.13 images, MCP SDK 2.x (`MCPServer`).
- **v0.7 platform, first cut** (`apps/`):
  - `apps/api`: FastAPI + Pydantic, read-only (Snapshot, Application, HumanItem, Outcome, Event, Narration). Endpoints: `/api/snapshot`, `/api/applications`, `/api/human`, `/api/outcomes`, `/api/events`, `/api/narration`, `/api/proof/{png}`, `/api/stream` (SSE). Source is Postgres (`REGEN_DATABASE_URL`) or `events.jsonl`.
  - `apps/api/migrate.py`: events.jsonl to an append-only Postgres table (trigger refuses UPDATE/DELETE; sha-deduped, so it's safe to re-run).
  - `apps/web`: Next.js 15 + TypeScript with types generated from the API's OpenAPI. The live view has a pipeline of five stations and a lane tree of proof-backed applications. Clicking a bead opens the proof screenshot, the Fact Bank ids the resume was built from, and every question with the answer given. Narrator plus "waiting on you".
  - `deploy/platform.compose.yml`: db + migrate + api + web, all on 127.0.0.1, workspace mounted read-only.
- Answer rules: 18+, time zone, "how soon can you start", "first learn about X as an employer", AI dev tools (only from the Fact Bank line about daily Cursor/Claude Code use). A test fails if any rule matches an arbitrary label: a trailing `|` once made a pattern match everything, and the test caught it before any form did.
- Public site: company names that are everyday words are checked only in name-shaped forms ("applied - role"), so "Applied to a company" no longer blocks the build.
- **Workable apply adapter** (`fill_workable` / `submit_workable`): resume, name/email/phone, address as city/region/country (the form's own hint), free-text and Yes/No (`role=radio`) questions by `aria-labelledby`; cookie banner declined. Cloudflare Turnstile is detected by its text and goes to the human queue.
- "Will you require work authorization of any kind?" is answered as the sponsorship question (it was matching "authorized to work").
- **Lever apply adapter** (`fill_lever` / `submit_lever`): resume upload, standard fields, custom questions (text, textarea, radio, checkbox, select), location autocomplete restricted to your state/US, EEO selects declined. A visible hCaptcha/reCAPTCHA is never solved: the job goes to the human queue with the form filled. First run: 3 Lever forms filled end to end; one stopped at a real image CAPTCHA.
- Answer rules: country, state/province, F-1 status (preset `f1_status`), "file a petition ... employment-based visa" (sponsorship), current/former employee, referred by, expected annual compensation, current company (preset `current_company`). Yes/No into a free-text box is allowed when *any* sentence of the label is a yes/no question.

### Fixed (seen on real forms)
- "How did you hear about this job? (LinkedIn, Indeed, referral...)" received the LinkedIn URL because the link rule matched first; the how-heard rule now comes first.
- Location autocomplete: "San Jose" alone resolved to San José, Costa Rica. Location questions now answer "City, State", and the Lever box only accepts a suggestion in your state or the US.
- Core-stack gate matched "rust" inside "trust" (zero trust, public trust); stacks now match as whole words.
- A job title naming a non-US city ("Team Lead - Lisbon, Portugal") listed as plain "Remote" is now filtered as non-US.

### Changed (from rejection analysis)
Three rejections in two days were read against their job descriptions. Two jobs required 4+ years against 3 years of experience; one also centered on a stack the candidate doesn't list. The fast turnaround (34-45 h) points to automated knockout screens.
- **Years gate uses your real number.** `fit()` now blocks any JD whose minimum years exceeds `years_experience` from the presets (it allowed up to 4 before).
- **Core-stack gate.** A JD that *requires* a language or stack (strong / proficiency / required / must) that the Fact Bank doesn't list (C#, Rust, Scala, Kotlin, Swift, Ruby, PHP, embedded, HDL) is skipped as `core stack: X`.
- **JD spelling on the resume.** When the JD names a skill you have with a different spelling (Postgres, RESTful, Golang, K8s, large language models...), the skills line shows `PostgreSQL (Postgres)`, so ATS keyword matching hits. `validate()` only accepts a changed skills line when stripping the alias table gives back the original line exactly, so nothing new can be added. Coverage counts these spellings.
- **No duplicate accomplishments.** Fact Bank `_overlaps` groups versions of the same accomplishment; tailoring picks at most one per group. One extra skills line (e.g. Salesforce, AI dev tools) is added when the JD clearly asks for it.

### Fixed
- **Education dates no longer get the availability answer.** Greenhouse education blocks label their fields "Start date month / year" and "End date month / year", and the "when can you start" rule matched them, so a degree's start year was filled with the availability preset. A number input rejected it and the job went to the human queue. These fields now come from the Fact Bank's highest degree (`runner.edu_dates`), checked before the availability rule. With no Fact Bank entry they go to the human queue.

- **Rejections with truncated snippets are now caught.** Inbox snippets often stop mid-sentence ("...high volume of applicants for this role and unfortunately"), so a rejection was logged as "other". New patterns: "move ahead with other", "unfortunately have decided", "weren't selected", "high volume of applicants ... unfortunately". Test: `test_rejection_with_truncated_snippet`.

- **"What city and state do you reside in?"** got only the state (the state rule matched first). A combined city + state rule now comes first. Test: `test_city_and_state_combined`.

### Why
An active job seeker's inbox gets well over 100 matched listings every few days, and they were going unused. First run: 146 listings -> 93 leads -> **30 resolved to the employer's ATS (32%, vs ~10% for newgrad-jobs)**.

### Verify
`python -m pytest -q` (new `test_alert_parse_and_leads`: badge/header rows dropped, staffing filtered, Bay Area normalized). Then `python -m engine alerts workspace/alerts/<date>.txt` prints each resolved job and a summary line, and writes an `alerts` event with the counts.

## [0.6.3] - 2026-10-06 · "Private by construction"
### Security / privacy
- **No personal defaults in code:** every eligibility and status answer (sponsorship, work authorization, clearance, relocation, onsite, degree, enrollment, start date, salary, location in US, relatives, non-compete…) now comes only from the git-ignored `profile/presets.json`. An unset preset or an unfilled `<placeholder>` goes to the human queue. A test forbids hardcoded Yes/No answers.
- **Public site:** skip reasons are published only as generic categories (eligibility requirements, seniority, graduation window), so nothing about anyone's citizenship or visa status can be inferred.
- **Privacy gate** (`scripts/privacy_scan.py`, `.github/workflows/ci.yml`): every PR and push to `main` must pass:
  - PII patterns, forbidden paths, noreply-only commit emails
  - keyed HMAC fingerprints of private terms (`.privacy/denylist.json` + the `PRIVACY_KEY` secret)
  - a public-site wording check

  Local mode adds a full git-history scan and a pre-push hook. `main` branch protection requires the gate and tests for everyone, admins included.
- **Scrubbed:** real company names in tests (now fictional: Acme, Globex, Initech, Hooli, Umbrella, Vandelay), docs and comments; personal wording in comments and the changelog.
- **Tests** use a fictional persona (`tests/fixtures/presets.json`, Jane Doe) via `REGEN_PRESETS`.
- Merges now use a noreply author identity; earlier server-side merge commits exposed a personal email in commit metadata, which was removed by resetting the public history.

### Added
- README rewrite (hero screenshot of the anonymized demo, badges, why-star, live demo, star history), `SECURITY.md`, `CONTRIBUTING.md`, PR template with a privacy checklist.
- Roadmap v0.7 **Platform:** Next.js + TypeScript live view, FastAPI + Pydantic API, Postgres.

## [0.6.2] - 2026-10-05 · "A tidy tree"
### Changed
- The live view's applications are now a **tree**, not floating dots. Stations sit on a straight, evenly spaced line (the pipeline is the trunk). From *applying*, a trunk rises and splits into one tidy stem per **resume lane** (full-stack, AI, data, backend, platform, earlier). Each bead on a stem is one application sent with proof, and each lane's name and count sit on top of its stem. A caption explains it and always fits on screen; hovering a bead names the application (the role only, on the public site).
- The snapshot carries each verified application's lane (from the `resume` event that built it).
- README: a "Deploy to Render" button replaces a public URL that wasn't live yet.

## [0.6.1] - 2026-10-05 · "A public face, a lighter engine"
### Added
- **Public site** (`python -m engine site` -> `site/`, deployed on Render via `render.yaml`, free static tier): the live view in demo mode, replaying the last 7 days of real activity **anonymized**. Role titles, stages, outcomes and skip reasons are kept. Company names, anything waiting on the candidate, answers, URLs, emails and files are removed. A one-line intro and a repo link are added for visitors. Identical lines collapse ("16 companies confirmed…").
- **Leak airbag:** the export refuses to write if any company name from the event log would appear on the public page.
- Embers are captioned ("each light: an application sent, with proof"); hovering one names the application in the local view and the role only in the public view.

### Changed
- **Lighter discovery:** boards are streamed through the filter as they arrive (`fetch_all(keep=..., keys=...)`), so a pass holds only fresh postings plus id strings instead of all ~110k posting objects. Measured peak Python memory for a full pass: 317 MB -> 260 MB; the remaining peak comes from parsing large boards concurrently. Worker pool 32 -> 24.
- Corrections supersede: the public replay shows only the latest, corrected record for a job. Two skips logged as "15+ yrs" by the old years parser were corrected to "5+ yrs" with appended `correction` events.

## [0.6.0] - 2026-10-05 · "The live engine"
### Added
- **Live view** (`engine/live/`, `python -m engine live`): one calm screen, not a dashboard. Work travels as light through five stations (listening, judging, writing, applying, hearing back). The engine narrates each real event in one plain sentence. Every verified application (confirmation screenshot on disk) becomes a permanent ember, and the verified count is the only number shown. "N things are waiting on you" lists what needs you **now**, from each job's latest status.
- Server: standard library only, read-only, bound to 127.0.0.1, Server-Sent Events, strict CSP. Page: one HTML file, Canvas 2D, no build step, no CDN, no tracking. Respects `prefers-reduced-motion` and light/dark.
- Docker `live` service in `deploy/watcher.compose.yml`: read-only workspace mount, published on 127.0.0.1 only, 128 MB.
- `docs/FRONTEND.md`: concept, anti-dashboard rules, frontend roadmap (60-second day replay, click-an-ember proof, lane "workers", phone access, anonymized public demo) and free-service research (Tailscale, Cloudflare Tunnel, self-hosted ntfy, GitHub Pages, Artifacts, InsForge, three.js/Rive).
- Narration is evidence-based: it never says "proof saved" unless the file exists, and never shows invented counts. *Verify:* `python -m pytest -q` (`test_live_narration_is_plain_and_evidence_based`).

## [0.5.1] - 2026-10-05
### Fixed
- Docker watcher was restarting at the 256 MB memory limit (a full poll holds about 110k postings). Limit raised to 1 GB; verified with a full poll (about 750 MB, 0 restarts). *Next:* stream boards through the filter instead of holding all postings, to bring this down.

## [0.4.0] - 2026-10-05 · "More sources, fewer stalls"

### Added
- **Multi-ATS discovery** (`engine/discovery/ats.py`, `scan.py`): one scanner for **Greenhouse, Ashby, Lever and Workable** public board APIs, normalized to a single job record (`ats, token, id, company, title, location, posted, url`). About 2,300 boards (110k postings) scan in about 45 s, up from 345 Greenhouse boards.
  *Verify:* `python -m engine scan 1` prints `scanned N boards, M postings`.
- **Board registry** `workspace/boards.json`, migrated automatically from the old `boards.txt`. `python -m engine boards harvest` grows it from the SimplifyJobs JSON lists and the READMEs of speedyapply, vanshb03, SimplifyJobs and ReaVNaiL. Boards that 404 are recorded under `dead`.
- **`watch` mode** (`engine/discovery/watch.py`): polls every board on an interval (default 10 min) and announces only postings that didn't exist on the previous poll, with minutes-since-publish. Writes `workspace/new.jsonl`, logs `discovered` events, and POSTs to `REGEN_WEBHOOK` (Slack, Discord, n8n, Zapier) if it's set. The first poll only seeds `seen.json`, so it never floods.
- **newgrad-jobs.com source** (`engine/discovery/newgrad.py`, `airtable.py`): reads the site's public Airtable views (SWE, AI/ML, Data Eng; about 150 new rows a day). Its links hide the employer's posting behind jobright.ai, so each row is resolved to the company's **own** Greenhouse/Ashby/Lever board by company slug and title match. Resolved boards join the registry, so later scans watch them directly. Unresolved rows go to `workspace/leads.json`.
- **JD fit gate** (`engine/tailoring/tailor.py: fit`): before a resume is built, the job description is checked for citizenship/ITAR, clearance/polygraph, "no sponsorship", grad windows you're outside of, and years required above your level. Blocked jobs are logged as `SKIPPED` with the reason and never re-queued. `--force` overrides.
- **Per-job tailoring, still Fact-Bank-only** (`tailor.tailor`): keeps the lane's shape (same roles, bullet counts and project count) but picks and orders bullets, projects and skill lines by how many of the job's technologies they mention. Candidates are only the bank's own facts for that role, and `validate()` still gates the result. Each build prints a coverage line ("resume covers 15/15 JD terms").
- **Transparency log:** every `resume` event records the exact fact ids, projects, skills and lane used, so every claim on every resume traces to a Fact Bank entry.
- **`inspect` command** (`engine/apply/inspect_form.py`): headless read of any Greenhouse or Ashby form. Lists each field, whether it's required, its options, and the answer the engine would give, or `UNKNOWN`. Use it to see which questions a job needs before applying.
- **Answer bank** `profile/answers.json` (optional): answers you approve once and that are reused on every form (`[{pattern, answer, source}]`). Checked after per-job `extra`, before the built-in rules.
- **Data lane** support: routing rule for data-engineering titles (lane lives in your private `profile/lanes.json`).
- **Tests** (`tests/`, `python -m pytest -q`): filters, harvesting, fit gate, Fact-Bank validation of tailored specs, answer rules and option matching. They run against `profile.example/` and a temp workspace, never your real data.

### Changed
- `batch` is ATS-agnostic (Greenhouse, Ashby, Lever, Workable job descriptions) and records `ats` and `lane` per job.
- Domain filter moved to `engine/discovery/filters.py` and is shared by every source. It adds a real US-location test (state codes, US cities, non-US country list), excluded employers (configurable, e.g. ITAR-restricted), and more excluded levels and titles (VP, architect, polygraph, mobile, 2027, research scientist...).
- `engine/discovery/greenhouse.py` is now a compatibility shim over the new modules (old imports keep working).
- `profile.example/domains.json` now mirrors the engine defaults. The old example silently weakened the filter.
- Greenhouse selects open once and choose from the full option list, and only fall back to typed search for long or async lists. EEO-heavy forms went from minutes per question to seconds.
- Ashby comboboxes (e.g. location autocomplete) choose the best matching option instead of requiring exact text.

### Fixed
- **Runner stalls:** every Playwright action now times out (15 s, 45 s for navigation) instead of hanging a whole batch. Each field is logged as it's filled.
- **Double-apply guard:** `apply` skips any job whose URL is already `SUBMITTED` in the event log, so re-running a batch is safe.
- **Wrong answer:** the disability question ("...limits one or more of your *major* life activities") was answered "Computer Science" by the field-of-study rule. EEO and demographic questions are now matched first, and `major` is word-bounded.
- **Wrong answer risk:** a Greenhouse select with no matching option used to click the first of up to 3 filtered options. Now only a single remaining option that contains the searched text is accepted. Otherwise the job goes to the human queue.
- **ACK matching:** "I have read and agree", "I understand", "Acknowledged"... are recognized, and negatives ("I do not agree", "Not now") are never picked.
- **Over-broad rules:** "source" no longer catches "Open source community"; "race" no longer catches "tracing"; "community" no longer catches unrelated questions.
- New provable answers: "based in the U.S.", "earliest start", "preferred location", "do you have a college degree", "currently enrolled", "highest level of education". `type=url` inputs (Ashby LinkedIn) are filled.
- Years-of-experience parser: "5 to 15+ years" means 5+ (it used to read 15+), and en-dash ranges ("4–7 years") parse correctly.
- Grad-window check no longer blocks "degree **by** June 2027", which a 2026 graduate already meets.

- **Wrong answer risk:** "Are you authorized to work in the US *without* sponsorship?" used to fall into the generic "sponsorship -> Yes" rule. It now has its own preset, `authorized_without_sponsorship`; when that's unset the job goes to the human queue.
- **Wrong answer risk:** free-text boxes never get a bare "Yes"/"No" unless the label is a yes/no question (an optional "What address will you work from? If you'd relocate…" box would have received "Yes"). Work-address questions now get your city and state.
- Dropdown matching ignores curly quotes and dashes (`Master’s` = `Master's`) and tries same-fact aliases (`California` -> `CA`, `Master's` -> `Master of Science`).
- More provable answers: "Legal Full Name", "based in or around the Bay Area" (derived from your preset city), "relatives that currently work at…", data-use consent ("Do you authorize X to use your information"). Street address is filled only if you add `address_line1` to presets.
- **newgrad resolver:** a board is cached only after a lead title actually matched there. A same-slug board from a different company (e.g. `ashby:pylon`) is no longer trusted, and misses are retried after 7 days instead of never.

- **False SUBMITTED (critical):** Greenhouse success detection matched the bare word "confirmation" anywhere on the page, so a form waiting at the email-code step was once logged as submitted. Now the code step is checked first, and success needs explicit thank-you/received wording or a `/confirmation` URL, plus the submit button gone. The one affected record was corrected with an appended `correction` event (the log stays append-only), and every other submission was re-verified against its proof.
- Dedupe (`apply` guard and discovery) uses each job's **latest** status, so a correction overrides an earlier event.
- Greenhouse **education block** (Degree / Discipline / School react-selects inside `.education--form`) is now scanned and filled. School names match Greenhouse's spelling variants ("…University-Fullerton").
- ACK recognizes "I will read…"; the select fast path opens menus that a click only focused.
- **Ashby bot check:** "flagged as possible spam" is reported as `BOT-CHECK` (apply manually with the prepared resume) and never worked around.

### Safety airbags + SOS + outcome loop
- **Airbags** (`engine/safety.py`): before any submit, the job is stopped, flagged (`workspace/flags.jsonl` + a `flag` event) and skipped if:
  - the form asks for sensitive data (SSN, bank/card, password, date of birth, license/passport numbers)
  - a field asks for payment or fees
  - the form is on an unexpected site
  - a legal answer (sponsorship / work authorization) disagrees with your presets
  - the daily cap (`REGEN_MAX_PER_DAY`, default 25) or 3 per company per day is reached

  **Kill switch:** create `workspace/STOP` and the runner halts before the next job.
- **SOS email** (`engine/notify.py`): stdlib SMTP from your own mailbox using an app password in `.env`; no third-party service. Without it, alerts go to `workspace/sos_outbox.md`. `python -m engine sos-test`.
- **Outcome loop** (`engine/feedback/inbox.py`): `inbox <msgs.json>` (operator-fetched) or `inbox --imap` (read-only IMAP) classifies recruiting email as confirmation, OA, interview, rejection, offer, action or **scam**, and links it to the exact application by company and role title. Each becomes an `outcome` event plus a line in `workspace/outcomes.md`. Interviews, OAs, offers and scams trigger an alert. Conditional wording ("if there's a fit we'll schedule an interview") is not mistaken for an invite.
- `learn`: reply / OA / interview / rejection counts by resume lane and ATS -> `workspace/learnings.md` (the signal for adapting lanes and sources).
- JD fit gate: `ITAR` is word-bounded (it had matched "mil-**itar**-y" and skipped an eligible job).
- "Are you currently, or have you previously, worked at X?" uses your `previous_employer_of_company` preset. Questions about working *with a partner/supplier* still go to you.

### Always-on + honest numbers
- **Docker watcher** (`Dockerfile`, `deploy/watcher.compose.yml`): `watch 10 --newgrad` runs in a small container with no browser, as an unprivileged user, on a read-only root filesystem, with all capabilities dropped, a 256 MB / 0.5 CPU limit, and `restart: unless-stopped`. `profile/` is mounted read-only and `workspace/` holds all state. *Verify:* `docker compose -f deploy/watcher.compose.yml logs -f`.
- `watch --newgrad` also pulls newgrad-jobs.com leads about once an hour (cached, so cheap).
- **`report` command:** counts only *verified* submissions, meaning each job's latest status is SUBMITTED and its confirmation screenshot exists on disk. No inflated totals.
- **Ashby cooldown:** after Ashby flags an automated submit, Ashby auto-submits pause for 24 h. Forms are still filled and screenshotted, and you click submit. This protects your standing with Ashby-hosted employers.

### Transparency
- Every `application` event now stores the full question -> answer list the filler used, so any submission can be audited after the fact.

### Policy (unchanged, now enforced in code)
- **Arbitration** agreements are never answered by default. They need a per-job `extra` (your approval for that company).
- Jobs on ATSs without an adapter (Lever, Workable) get a tailored resume and a `NEEDS YOU` entry. They're never pushed through the wrong filler.

## [0.3.0] - 2026-10-05
- Engine package, CLI (`scan / feed / batch / tailor / apply / status`), Greenhouse + Ashby apply, Fact Bank validator, event log, memory stack definition, architecture docs. First real run: 7 applications.

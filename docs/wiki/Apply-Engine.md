# Apply engine

**Thesis:** filling forms is an I/O-bound scheduling problem with a correctness core. The scheduling half keeps
every browser tab busy. The correctness half guarantees that each answer comes from a source the user approved, or
the job stops before submitting.

## Adapters (`engine/apply/runner.py`)

| ATS | Fill | Submit and confirm | Special cases |
|---|---|---|---|
| Greenhouse (hosted + embed) | text, react-select comboboxes, radios, checkboxes, file upload, EEO wrappers | "Thank you" page; **email security code** step | hidden phone-country list filtered out of dropdown options; per-job code files |
| Ashby | Yes/No buttons, CSS-only required markers, follow-up questions (second pass) | resubmit once on "Missing entry" | bot-check → 24 h cooldown for all Ashby jobs |
| Lever | location autocomplete limited to your state, EEO selects | confirmation text | hCaptcha → human queue |
| Workable | text, radios, uploads | confirmation text, 60 s wait | Cloudflare Turnstile → human queue; `REGEN_SKIP_ATS=workable` when it bot-walls |
| YC job pages (v1.2) | opens the "Apply to role" dialog: name, email, LinkedIn, phone, city (a place suggestion must be picked), both work-authorization radios from presets, resume, cover note, custom questions | the user's click in the desk | the dialog ends in a **visible hCaptcha checkbox**, never ticked by the engine: yc jobs are filled in the desk (noVNC :6080) and recorded NEEDS YOU; 2 a pass (`REGEN_YC_PER_PASS`) |

**Cover note (v1.2).** Every batch job carries a `note`. It names the role and the company, the JD terms the
resume already shows, and the resume's top two Fact Bank entries (`compose.cover_note`). The note fills optional
cover-letter boxes and "why this role" questions; before v1.2 those boxes were left empty on every submission.

Each adapter is a **generator**: it `yield`s at every field (a checkpoint) and at every wait (`yield <seconds>`), which
is what lets the scheduler interleave many forms.

## Workday, drops and requeue (12-11 to 12-22)
- **Workday desk** is on by default (`targeting.json` `accounts: ["workday"]`). The ATS account vault (Postgres `ats_accounts`, Fernet key) makes or signs in accounts; the filler finds fields by input id (label fallback on social-first tenants); the How-did-you-hear order is job board, company website, LinkedIn, other, never social media. An unverified vault account opens its old activation mail once and retries.
- **Verification mail** (`engine/apply/verify_mail.py`): every poll checks the newest mail, each message is fetched once, and a new account waits up to 180 s for it.
- **Read limits** (01-01): Workday descriptions are read one at a time, with a rest after a 429. A job that could not be read is retried after 1 h, 6 h and 24 h before the next failure is final.
- **Desk order** (01-01): a retry you answered first, then the freshest posting, then an employer with a verified sign-in; the line is capped at 40 (`REGEN_DESK_CAP`).
- **Two desks** (12-13): `desk` (noVNC :6080, the one you can sign in to) and `desk2` (background Workday filler) run at 1 GB each and share `workspace/desk/inbox`; a request is claimed by an atomic rename, so no job is filled twice. The pipeline sends up to 8 Workday jobs a pass (`REGEN_DESK_PER_PASS`), one per company a day.
- **Auto-drop** (`engine/autodrop.py`): a job whose latest state is a human-only blocker goes to `workspace/dropped_urls.txt` and is read as SKIPPED; the API and the desk hide it.
- **`engine requeue [--dry-run]`**: parked jobs whose questions all have saved answers go back to the queue, pinned to their parked URL. Dead parks (role already submitted under another posting, title filtered, refused by the builder) are dropped.
- **Workday forms** (12-22, tested on sample pages, not yet on a live form): a saved draft is continued instead of failing at step 1, work dates and date questions are filled from the matching role, the label-less Email box is found by id, and a question is read from its own label.
- **Dropped stays dropped** (12-22): `engine requeue` skips every posting on `workspace/dropped_urls.txt`.
- **Free-text answers** (12-13): "built" matches whole words, incident / root-cause / debug questions are the persist kind, an unrecognised question gets plain facts, and "what type of sponsorship, by when" is answered from presets (status + future H-1B need).

## The answer resolver

For every field label the resolver tries, in order:

1. **Per-job extras** (for example an approved arbitration acknowledgement for one employer).
2. **Your approved answer bank** (`profile/answers.json`).
3. **Ordered rules** (~90 regex → preset rules). Order is semantics: acknowledgements before salary, SMS opt-in before
   email, "(City, State)" before country, generic "N years" before skill questions.
4. **Derived answers** computed from facts: total years vs "N or more years" (generic questions only), years lived in
   the US, time zone match, "able to start within N days" from the notice period.
5. **Job note** for "why us / cover letter", written per job from Fact Bank entries.
6. **Drafted answer** for open questions (`drafts.py`): sentences built only from the facts the job's resume chose,
   logged with fact ids in the event and in `drafts_review.md`.
7. **Yes/no autofill policy**: willingness questions → your onsite/relocation stance. "Have you / do you have" →
   Yes only if a Fact Bank entry backs it, else No. **Status questions are never defaulted** (sponsorship,
   authorization, citizenship, export, arbitration, salary, EEO, criminal, government, relatives, prior employment).
8. Nothing → the field is left for you and the job ends `NEEDS YOU` with the exact labels.

Special tokens: `__DECLINE__` (EEO: pick the decline option), `__ACK__` (pick an affirmative acknowledgement, never
a negative one), `__SKILLS__` (multi-select: tick only options your skills name).

## Dropdown matching (`pick_option`)

Exact → prefix → contains → whole-word containment of a short option → sentence-form "No" ("I have never been
employed by…") → preferred-location fallback → **aliases** (same fact spelled differently: "United States of
America", "M.S.", visa-type spellings, careers-page synonyms) → **salary buckets** (a number picks the range that
contains it: `$80,000 – $100,000`, `120,000+`). If nothing matches, the field stays empty and the job goes to you.

## Scheduler (`engine/apply/scheduler.py`)

Preemptive round-robin over `REGEN_TABS` tabs. A job runs until its **time quantum** is used (back of the ready
queue) or it yields a wait (sleeps on a heap until its wake time). Quantum per ATS = EWMA mean + 0.84 σ of observed
CPU bursts (80th percentile), clamped 2–20 s and persisted. Pick O(1), preempt O(1), sleep/wake O(log S). Measured
×2.05 throughput over sequential on a seeded simulation, ×2.5 with 4 tabs. Batches are interleaved by company so
rate limits and bot checks see spread-out traffic.

## Airbags (`engine/safety.py`), before every submit

- Sensitive fields (SSN, bank, date of birth, driver's license, ...) → `FLAGGED`.
- Unexpected site or redirect → `FLAGGED`.
- Legal answers that drift from presets → `FLAGGED`.
- Rate caps: daily cap levels 15/25/50/100/150 (`engine cap 0-4`); 1 per company per pass and at most 5 per company in any 30 days (`REGEN_CO_PASS`, `REGEN_CO_WEEK`).
- Kill switch file stops everything.

## Proof

Every attempt ends with a text proof in `workspace/proof/` (the page URL and the first 1,500 characters of what the page says; screenshots until 11-12, when they had grown to 450 MB). A submission counts as **verified** only if the
latest status is `SUBMITTED` *and* the proof file exists (`engine report`).

Related: [Email codes](Email-Codes.md) · [Tailoring](Tailoring.md) · [Truthfulness and safety](Truthfulness-and-Safety.md) ·
[Algorithms](Algorithms.md) · [Configuration](Configuration.md)

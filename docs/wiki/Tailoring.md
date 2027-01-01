# Tailoring

**Thesis:** a tailored resume should change *selection and order*, never *content*. Every line on every resume
comes from a Fact Bank entry the user wrote and can defend in an interview. The composer decides which facts to use
and in what order. It can't invent a claim.

## Inputs

| File | Contents |
|---|---|
| `profile/fact_bank.json` | `facts` (id → sentence), `roles` (company, title, location, dates, fact ids), `projects`, `skills` lines, `education`, `_sources`, `_overlaps` |
| `profile/lanes.json` | resume **lanes** (backend, platform, fullstack, ai, data, embedded, sre, ...): headline, summary opener, ordered fact ids, projects, skills order; routing rules title/JD → lane |
| the JD | fetched per job, HTML-unescaped |

## Pipeline

```mermaid
flowchart LR
    JD[JD text] --> R[route → lane]
    R --> C[compose<br/>JD-first]
    FB[(Fact Bank)] --> C
    C --> V{validate<br/>every id ∈ Fact Bank}
    V -->|reject| X[error, no PDF]
    V --> F[fill one dense page<br/>ranked reserve · one line per bullet]
    F --> PDF[Resume_<co>_<id>.pdf]
    PDF --> ATS[ATS read-back<br/>pypdf text ∩ JD terms]
    ATS --> EV[(resume event:<br/>facts, projects, skills, coverage)]
```

### Routing
Lane rules are regexes over title, and then the JD, scoped per rule. The first match wins, then the default lane.
Lanes encode the user's real tracks; they are not personas.

### JD-first composer (`engine/tailoring/compose.py`)
- **Vocabulary:** the JD's terms ∩ the Fact Bank's skill vocabulary, counted by frequency and spelled as the JD
  spells them (for example "PostgreSQL" vs "Postgres").
- **Headline:** the role title + up to four skill items the posting mentions most. Each must be carried by an experience
  or project line on the same page, and a phrase needs its leading word in the posting (12-22).
- **Summary:** the lane opener + the best-matching sentences the user wrote, kept in one voice.
- **Skills lines:** reordered so the JD's terms come first; nothing is added that isn't in the Fact Bank.
- **Roles and projects:** fact ids ranked by JD-term overlap within each role; projects titled per lane.
- **Overlap groups:** facts that describe the same achievement in different words never appear twice.
- **Cover note (v1.2, `cover_note`):** "I'm applying for the <role> role at <company>: the posting's focus on <up to
  three named skills the resume shows> matches the work on my resume." It then gives the resume's two top-ranked
  facts, rewritten only grammatically, and a one-line close. Loose JD words ("review", "workflows") never appear; only
  Fact Bank skill items do. Measured before the change: over the last 300 resumes, the tailored resume showed 98% of
  the JD terms the Fact Bank has, and the ATS read-back scored 98%. So the note, not more keywords, was the gap.

### Validator (`resume.validate`)
Rejects any spec that references a fact, project or skill id that isn't in the Fact Bank. This check is the
guarantee that the composer can't fabricate.

### One full page, one line per bullet (`resume.fit`, 11-05)
The page fills from a ranked reserve of Fact Bank bullets and projects (`spec["_more"]`) until it is full, then uses
the largest type that still fits; the summary is capped at 2 sentences and every role in the bank gets a place.

- **Wordings per fact** (Fact Bank `variants`): several one-line rewordings of the same fact, each leading with a
  different angle (performance, reliability, AI, front end, data, hardware). `tailor` ranks them by JD match and
  `resume.pick_text` prints the first that fits on one line (width measured in points). The validator checks every
  pick exists in the bank.
- **Role Keywords line** (`engine/tailoring/keywords.py`): every technical term in the JD the page does not show yet,
  in the JD's own spelling. Since 12-22 only known tools print (`keywords.TOOLS`), as a labelled line of the skills list:
  these are the posting's words, not claims from the Fact Bank. `REGEN_JD_KEYWORDS=0` turns it off.
- **QA gate, self-test, learning**: `resume.qa` (pages, fill ratio, wrapped bullets, duplicates, picks) skips a broken
  resume; `selftest.py` tailors recent JDs hourly and holds the batch if most fail; `learn.py` weights wordings by
  OA/interview vs rejection outcomes, capped so the JD match always leads.
- **Titles**: set per user in `profile/domains.json` (which titles to keep and drop, and the years limit).

### Approved lines, focus and the ATS gate (12-22)
Optional Fact Bank keys turn on a stricter page: `summary_lines` (two lines per role type), `skill_lines` (one full-width
line per category), `project_lines` and `edu_lines`. The engine picks and orders these lines; it never writes one.

- **Focus** (`tailor.SPECIALIST`): specialist work (hardware, one CRM, bookkeeping, voice...) prints only when the posting
  names the subject in its title or at least twice. One mention is usually company boilerplate.
- **Fewer, fuller**: at most 4 projects and 9 bullets per job (`resume.MAX_PROJECTS`, `MAX_BULLETS`). Projects with more
  detail rank higher, and a line with a measured result wins a tie. Leftover room opens the line spacing; it is not padded.
- **Look**: Liberation Serif 9 pt, embedded with a Unicode map; the posting's terms and the metrics are bold.
- **ATS gate** (`engine/tailoring/ats_gate.py`): one page, embedded fonts, the name alone on the first line, contact
  details, standard headings, one date format, no odd characters. One problem refuses the PDF.

Rules in full: [docs/RESUME_RULES.md](https://github.com/sameernagar-hub/regen-engine/blob/main/docs/RESUME_RULES.md).

### ATS read-back (`compose.ats_check`)
The PDF is parsed back with `pypdf` and the score is the share of the JD terms you have that a parser can actually
read. Live runs score **77–100%**, typically high 80s to 100 (12-22: all of the 20 latest postings at 90% or more). The score is logged per resume, and the engine room
shows it per job.

## Transparency

Each `resume` event records the lane, the role fact ids, projects, skills and coverage
(`on_resume`, `jd_terms_you_have`, `ats.score`). `/job?u=<url>` in the web app shows exactly which facts a given
application used.

## Cost

Routing O(R) regexes; composing O(F·T) for F facts and T JD terms; PDF build ~tens of ms; read-back one parse.
Tailoring was made ×3 faster in v0.8 (precompiled vocab, single pass), so it costs little next to a page load.

Related: [Fit gate](Fit-Gate.md) · [Apply engine](Apply-Engine.md) · [Truthfulness and safety](Truthfulness-and-Safety.md) ·
[Algorithms](Algorithms.md)

# Resume rules (strict)

Set by the user on 2026-12-06. Every resume the engine builds follows these, every time. `engine/tailoring/resume.py`
enforces them: `fit()` is the only way a resume is made (runner, batch, quick, bigtech, `engine resume`), and it raises
instead of returning a PDF that breaks a hard rule. Agents and skills that make resumes follow this file and never
hand-edit a PDF to get around it.

## Hard rules (fit() refuses the resume)

1. **One page.**
2. **Every bullet on exactly one line.** A fact prints only in a wording that fits one line at the page's type size;
   a fact with no such wording is left off and the page refills from the reserve. After layout, `build()` counts each
   bullet's real lines (`qa.wrapped` must be `[]`). Fix a long fact by adding a shorter one-line variant in
   `profile/fact_bank.json` `"variants"`, never by letting it wrap.
3. **ATS-clean text** (`qa.ats` must be `[]`): the PDF's extracted text has no control, replacement or private-use
   characters; the SUMMARY, EXPERIENCE, TECHNICAL SKILLS and EDUCATION headings read whole; every contact field
   (phone, email, GitHub, LinkedIn URL) is plain text.
4. **No skill twice** (`qa.skill_repeats` must be `[]`, read back from the PDF text): an item already shown in an
   earlier, more JD-relevant skills group is dropped from later ones (matched on its name before any "(...)"); if a
   later copy carries the JD's spelling ("Kubernetes (K8s)") it replaces the first one's text.
5. **Truth.** Every bullet, project and skill comes from the Fact Bank (`validate()`); a skills line is only reordered
   or cut from its end to fit one line (the Role Keywords bullet), never reworded or extended.

## Layout (the user's own hand-made resumes)

- One column, letter size, margins 0.25" top/bottom and 0.39" left/right, no header/footer, no images, no tables of
  text beyond the date column, no letter spacing.
- Liberation Serif (Times New Roman metrics, SIL OFL), embedded with a Unicode map, 9 pt (12-22, user: the Carlito page
  looked machine-made; Carlito stays as the fallback). Only the leading moves, until the text reaches the bottom margin.
- With approved lines in the Fact Bank (`skill_lines`, `summary_lines`, `project_lines`, `edu_lines`; all optional): a
  two-line summary per role type, one full-width skills line per category, coursework / leadership / awards lines. The
  engine picks and orders them for the posting; it never writes new ones.
- `engine/tailoring/ats_gate.py` runs the ats-resume-builder skill's ATS checks on every PDF; one problem refuses it.
- Headline: the role plus up to 4 terms, each carried by an experience or project line on the same page.
- Weak matches stay off (`tailor.SPECIALIST`): hardware, Salesforce, POS, bookkeeping, OS-teaching and voice lines print
  only when the posting names the subject in its title or at least twice. At most 9 bullets per job and 4 projects
  (`resume.MAX_BULLETS`, `MAX_PROJECTS`), projects with fuller entries first; the leading opens up instead of padding.
- Bullets read as result + action (12-22, recruiter guides); a line with a measured result wins a tie.
- Bold follows the posting's terms and the metrics. Bullets rank by technologies shared with the posting, then by its
  other words. Role Keywords prints known tools only (`keywords.TOOLS`), as a labelled line of the skills list.
- Centered bold name, contact line, bold headline; then SUMMARY, EXPERIENCE, PROJECTS, TECHNICAL SKILLS,
  EDUCATION & HONORS, each a bold caps heading over a rule.
- Entries: "**Company** — Title, Location" with the italic date at the right edge. Bullets "•" with bold JD keywords.
- Technical skills as one justified block, "**Group:** items; **Group:** items; ...", so every line runs edge to edge
  (the groups are 47-94% of a line each, so one group per bullet left white space). Awards and papers one bullet
  each, then the degrees.

## JD alignment (tailor.py + resume.py, every build)

- Bullets, bullet wordings, projects and skill groups are ranked by the JD's terms; every skills group leads with the
  posting's terms (`compose.order_skill_line`), including groups added to fill the page (`_skills_more`).
- The JD's own spelling is printed next to ours whenever the JD uses it: "Go (Golang)", "Kubernetes (K8s)",
  "LLMs (large language models)" (`resume.ALIASES`), even when the JD also uses ours.
- Headline names the role and the posting's top terms; the summary leads with what answers the JD.
- With Role Keywords on (`engine keywords on`), every remaining JD keyword prints, never cut.
- Target: `compose.ats_check` (JD terms found in the PDF text) = 100; the selftest gate is >= 90.

## Density (fit() works toward these)

- **Full page**: grow from the ranked reserve (JD-relevant bullets, then projects, then more Fact Bank skill groups,
  then the rest) until the page is full; selftest gate `fill >= 0.9`.
- **Full lines**: among the wordings that fit one line, take the first in JD order that fills at least 90% of it
  (`FULL_LINE`), else the fullest one.
- **Largest type that keeps all of the above**, nothing left off and no skills line cut, else the fill size.

## Checks

- `spec["_qa"]`: `pages`, `wrapped` (must be empty), `skipped`, `fill`, `ats` (must be empty), `skill_repeats` (must be empty).
- `python -m engine.tailoring.selftest` (gate: 1 page, fill >= 0.9, 0 wrapped, no duplicates, JD-term ATS >= 90).
- `tests/test_one_line_bullets.py`.

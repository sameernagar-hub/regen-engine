<div align="center">

# REGEN

**Be the first application they read, not the 400th.**

An open-source job engine that finds roles at the source, writes a resume that only claims what you can prove,
applies, and keeps a receipt for every submit. Your AI drives it. Zero model spend.

[![ci](https://github.com/sameernagar-hub/regen-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/sameernagar-hub/regen-engine/actions/workflows/ci.yml)
[![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![API keys](https://img.shields.io/badge/API%20keys-none-success)](https://github.com/sameernagar-hub/regen-engine/wiki/Zero-Cost-and-MCP)
[![MCP](https://img.shields.io/badge/MCP-43%20tools-8a63d2)](https://github.com/sameernagar-hub/regen-engine/wiki/MCP-Tools)

**[Live demo](https://regen-engine.onrender.com)** · **[Wiki](https://github.com/sameernagar-hub/regen-engine/wiki)** · [How it works](https://github.com/sameernagar-hub/regen-engine/wiki/How-it-works) · [Quick start](#quick-start)

<a href="https://regen-engine.onrender.com"><img src="docs/assets/engine-home.png" alt="The REGEN front page: an animated radial engine whose parts open the app" width="100%"></a>

</div>

> [!TIP]
> **Test drive it, nothing to set up:** paste your resume on the [live demo's Test drive](https://regen-engine.onrender.com/test-drive),
> or `git clone` this repo and run `python -m engine try resume.txt` (a PDF needs `pip install pypdf`). It works out
> the kind of role and level the resume shows, pulls every open posting from 40 public company boards, reads the job
> descriptions of the ones that fit and ranks them by ATS match (the JD's keywords your resume has, with what's
> missing). No database, no Docker, nothing applied, nothing saved. For illustration only: check each posting yourself.
>
> **How it reads a resume:** a small, transparent NLP pipeline ([`engine/resume_nlp.py`](engine/resume_nlp.py), ported
> line for line to [`apps/web/lib/resume-nlp.ts`](apps/web/lib/resume-nlp.ts)): tokenize → normalize (abbreviations,
> stopwords, stemming) → structure (sections, role lines: only the job title counts, never the employer) → longest-first
> phrase features over 25 role families → TF-IDF-style scores blended with nearest-centroid cosine → a label, any
> secondary labels, a confidence, and the evidence. Watch it run step by step on the
> [Resume pipeline page](https://regen-engine.onrender.com/pipeline). Held-out benchmark (63 resumes, 26 classes,
> written apart from the tuning set): accuracy 100%, macro F1 1.000, and the label holds under 7 mutations (case,
> one-line pastes, headers removed, misleading employer names…). The resumes are synthetic, so read that as "the
> method holds on these formats and traps", not as a real-world rate. `python scripts/resume_bench.py` reproduces it;
> details in the [wiki](https://github.com/sameernagar-hub/regen-engine/wiki/Resume-Classifier).

> [!NOTE]
> **Status 12-13.** One control room (`web`, http://127.0.0.1:3000); ignition (`/regen-start`), the Claude cord and the
> crew (Captain, Scout, Spreader, Shadow's aide, Clerk, Mechanic, Lookout, Tailor, Treasurer, OA Hunter, Scribe) are the
> operating model. Workday is on by default: the desk makes and uses Workday accounts (vault), fills fields by input id,
> and an unverified account opens its old activation mail once and retries. Jobs that only a human can finish
> (CAPTCHA, bot check) are dropped to `workspace/dropped_urls.txt` and never retried. `engine requeue` sends parked jobs
> whose questions now have saved answers back to the queue, pinned to their parked URL; parks that can never move
> (role already submitted under another posting, title filtered, refused by the builder) are dropped. Applications
> spread across employers (1 per company per pass, at most 3 per company in 7 days). `reposync` is **opt-in**
> (`--profile sync`).

## What it does

| | |
|---|---|
| **Gets there first** | Polls ~9,100 employer boards directly, minutes after a role goes live. [Discovery →](https://github.com/sameernagar-hub/regen-engine/wiki/Discovery) |
| **Never bluffs** | Every resume line comes from your Fact Bank; a validator rejects anything else. (One optional line of the posting's own keywords is off unless you switch it on for a run.) [Tailoring →](https://github.com/sameernagar-hub/regen-engine/wiki/Tailoring) |
| **Writes a page worth reading** | One full page per job: your approved lines, picked for the posting, results first, at most 4 projects and 9 bullets per job, weak matches left off. Every PDF is read back by an ATS check before it is sent. [Tailoring →](https://github.com/sameernagar-hub/regen-engine/wiki/Tailoring) |
| **Skips what you'd lose** | Reads the whole job description first: sponsorship, years, clearance, stack. [Fit gate →](https://github.com/sameernagar-hub/regen-engine/wiki/Fit-Gate) |
| **Never stalls** | Stuck on a question? Shadow, your AI delegate, answers as you, truthfully, or leaves it for you. [Shadow →](https://github.com/sameernagar-hub/regen-engine/wiki/Shadow) |
| **Proves it** | A submit counts only when the confirmation page is saved (its URL and text); the employer's "application received" email is the second check. [Evidence →](https://github.com/sameernagar-hub/regen-engine/wiki/Evidence) |
| **Learns from no** | Every rejection is read back and turned into the fit gate's next rule. [Feedback →](https://github.com/sameernagar-hub/regen-engine/wiki/Rejection-Feedback) |
| **Stays in control** | The supervisor's governor resizes the applier fleet every 15 s from memory, CPU, page timeouts and the daily cap, one applier at a time, so a run never outgrows the machine. [Gearbox →](https://github.com/sameernagar-hub/regen-engine/wiki/Gearbox) |
| **Works while you sleep** | One orchestrator runs every background agent (7 a.m. outreach drafts, HN boards, learning passes, Shadow's retries) with leases, retries, daily budgets and a dead letter, and nothing fires past Shadow's ladder. [Fuel rail →](https://github.com/sameernagar-hub/regen-engine/wiki/Fuel-rail) |
| **Works Workday** | Workday tenants are in the desk by default: account vault, create or sign in, fields found by input id, verification mail polled (newest mail every poll, 180 s wait). Human-only blockers are dropped, not parked. [Apply engine →](https://github.com/sameernagar-hub/regen-engine/wiki/Apply-Engine) |
| **Starts with one key** | Ignition (`sh scripts/ignite.sh`, or the MCP tool `ignite`) brings the stack up, puts it in gear (never above 3), sets Role Keywords, the daily cap and Shadow's mode, and wakes every background agent. [Ignition →](https://github.com/sameernagar-hub/regen-engine/wiki/Ignition) |
| **Asks your AI when stuck** | The Claude cord: when Shadow won't guess, a fleet problem appears or a task dead-letters, the agents ask your Claude chat (MCP `cord_asks` / `cord_reply`, `python -m engine cord watch`), and the answer goes back through the same truth policy. [Claude cord →](https://github.com/sameernagar-hub/regen-engine/wiki/Claude-cord) |
| **Has a crew** | A Claude crew (Captain, Scout, Spreader, Clerk, Shadow's aide, Mechanic, Scribe, Lookout, Tailor, Treasurer, OA Hunter; Ignition starts them) runs the engine through the MCP tools, each with a skill playbook, all reporting to Captain. [Crew →](https://github.com/sameernagar-hub/regen-engine/wiki/Crew) |
| **Stops itself** | At 70% of Claude's 5-hour limit it warns, at 80% it does the clean stop (gear N, drain, cap 0, keywords off, stack stopped, handoff written). [Crew →](https://github.com/sameernagar-hub/regen-engine/wiki/Crew) |
| **Costs nothing to think** | No model keys: Claude, Cursor or any MCP client operates it. [Zero cost →](https://github.com/sameernagar-hub/regen-engine/wiki/Zero-Cost-and-MCP) |

| 1,107 | 0.5 per 100 | 9,111 | 51 | 0 |
|:-:|:-:|:-:|:-:|:-:|
| applications sent with proof | reached an online assessment or interview: 0.5 per 100 (3 OAs, 2 interviews, 0 offers) | employer boards watched | MCP tools | model API keys |

From the engine's own ledger as of 2026-12-22 (1,107 verified applications; 373 rejections and 719 with no reply yet).
The second number is the one that matters, and it is low: 95% interval 0.2 to 1.1 per 100. `python -m engine report rate`
reproduces it. It counts only mail matched to a verified application, so it is lower than the "2 per 100" printed here
before, which divided every OA mail on record (20 today) by the applications. The 2 interviews are the engine's own label
and are not checked by hand: its mail classifier has filed AI-led screens and acknowledgements as interviews before.
[Metrics →](https://github.com/sameernagar-hub/regen-engine/wiki/Metrics)

## Quick start

```bash
git clone https://github.com/sameernagar-hub/regen-engine && cd regen-engine
cp -r profile.example profile        # your facts and answers, once (git-ignored)
docker compose -f deploy/bank.compose.yml run --rm seed
REGEN_MCP_WRITE=1 docker compose -f deploy/bank.compose.yml up -d
```

GitHub sync is off by default (it idled at ~400 MB): `docker compose -f deploy/bank.compose.yml --profile sync up -d reposync`
pushes the public feed and checked commits when you want them (`python -m engine site --push` also refreshes the feed by hand).

Already set up? In Claude Code, `/regen-start` (or `sh scripts/ignite.sh`) starts everything your way
(`--gear 3 --keywords on --cap 4 --shadow autopilot`; gear 3 = up to 7 appliers, scan every 3 min; cap 4 = 150 a day;
never gear 4). The supervisor keeps `REGEN_HOST_RESERVE_MB` (default 1500) of host RAM free; lower it for a run on a
machine that is allowed to page.
One resume for one job: `python -m engine resume jd.txt --title "Software Engineer" --company Acme` (Fact Bank only,
QA and ATS checked; missing JD terms are reported, never added).

Control room: http://127.0.0.1:3000 (`/cord` for ignition and the Claude cord) · MCP: `http://127.0.0.1:8790/mcp` · Step by step: [Running the engine](https://github.com/sameernagar-hub/regen-engine/wiki/Running)

## Guardrails

Never invents a fact, always declines EEO questions, never touches a CAPTCHA, never answers "did you use AI?" or a
"do not use AI" question for you (only text you typed for that one job goes in), and keeps your data on your machine.
[Truthfulness and safety →](https://github.com/sameernagar-hub/regen-engine/wiki/Truthfulness-and-Safety)

---

**Everything else lives in the [wiki](https://github.com/sameernagar-hub/regen-engine/wiki)**:
[Architecture](https://github.com/sameernagar-hub/regen-engine/wiki/Architecture) · [MCP tools](https://github.com/sameernagar-hub/regen-engine/wiki/MCP-Tools) · [Technical reference](https://github.com/sameernagar-hub/regen-engine/wiki/Technical-Reference) · [Roadmap](https://github.com/sameernagar-hub/regen-engine/wiki/Roadmap) · [FAQ](https://github.com/sameernagar-hub/regen-engine/wiki/FAQ) · [Changelog](CHANGELOG.md) · MIT licensed

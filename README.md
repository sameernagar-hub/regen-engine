<div align="center">

# REGEN

**Careful job applications, sent while you do something else.**

[![ci](https://github.com/sameernagar-hub/regen-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/sameernagar-hub/regen-engine/actions/workflows/ci.yml)
[![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![API keys](https://img.shields.io/badge/API%20keys-none-success)](https://github.com/sameernagar-hub/regen-engine/wiki/Zero-Cost-and-MCP)
[![MCP](https://img.shields.io/badge/MCP-51%20tools-8a63d2)](https://github.com/sameernagar-hub/regen-engine/wiki/MCP-Tools)

**[Live demo](https://regen-engine.onrender.com)** · [Quick start](#quick-start) · [How it works](#how-it-works) · [The data](#what-the-data-says) · [Wiki](https://github.com/sameernagar-hub/regen-engine/wiki)

</div>

Applying for jobs is a second job. You come home from work or class, open a form, and type the same history you typed
yesterday. Then you do it again. The evening is gone, and the list of openings is longer than when you started.

REGEN takes over that part. You write down your facts and answers once. It finds openings on company job boards, skips
the ones that do not fit, builds a one-page resume for each of the rest, fills in the form, sends it and saves the
confirmation page. You study, work or build in the meantime, and look in when it has a question for you.

**It is not a mass applier.** REGEN reads the whole job description before it decides, and most of the time the answer
is no. It turned down 6,000 of the 8,188 postings it read: sponsorship or clearance rules, more years than you have, or
too few of your skills. Each application it does send gets its own resume, and most employers hear from you once.

<img src="docs/assets/selective.svg" alt="Of 8,188 job postings read to December 31, 2026, REGEN turned down 6,000 and sent 1,439 applications with proof. More than half of the employers received one application." width="100%">

| Measured from one user's runs, to 2026-12-31 | |
|---|---|
| Postings read and turned down | **6,000 of 8,188** (73%) |
| Applications per employer | **1** for 451 of 740 employers, which is also the median |
| Applications sent with proof | 1,439 on 71 days, each with its own resume |
| Sent without the user typing an answer for that form | 952 of 1,001 where the log says who answered |
| Pace while it runs | 11.5 per active hour overall, 15.1 in December |
| Model API keys needed | 0 |

An active hour is time when the engine was logging work; gaps of more than 15 minutes are left out. Your hands-on time
was not measured. As an estimate only: at 10 minutes per form, an assumption you can swap for your own, 1,439 forms
would be about 240 hours of typing. `python -m engine report rate` prints the verified total for your own runs, and
[Metrics](https://github.com/sameernagar-hub/regen-engine/wiki/Metrics) gives the source of every number here.

**REGEN handles the applying. What an employer does next is outside its control, so it does not promise replies or interviews.**

## Try it without installing anything

<a href="https://regen-engine.onrender.com"><img src="docs/assets/engine-home.png" alt="The REGEN front page: a radial engine where each part opens a page of the app" width="100%"></a>

Paste a resume into the [Test drive](https://regen-engine.onrender.com/test-drive). It works out the kind of role and
level the resume shows, reads open postings from 40 public company boards and ranks the ones that fit. Nothing is
applied to and nothing is saved.

To do the same on your machine, clone the repo and run `python -m engine try resume.txt` (a PDF needs
`pip install pypdf`). No Docker or database is needed.

## How it works

```mermaid
flowchart LR
    A[Find<br/>company job boards] --> B[Check<br/>can you apply?]
    B --> C[Write<br/>one-page resume]
    C --> D[Apply<br/>fill in and send]
    D --> E[Prove<br/>save the confirmation]
    D -->|unknown question| F[You or Shadow]
    F --> D
```

| Step | What happens |
|---|---|
| **Find** | Reads about 10,200 employer boards directly, plus job-alert emails and public lists. [Discovery](https://github.com/sameernagar-hub/regen-engine/wiki/Discovery) |
| **Check** | Reads the whole job description first: sponsorship, years of experience, clearance, skills. A job that rules you out is skipped, with the reason logged. [Fit gate](https://github.com/sameernagar-hub/regen-engine/wiki/Fit-Gate) |
| **Write** | Every resume line comes from your Fact Bank; a validator rejects anything else. (One optional line of the posting's own keywords is off unless you switch it on for a run.) An ATS check reads each PDF back before it is sent. [Tailoring](https://github.com/sameernagar-hub/regen-engine/wiki/Tailoring) |
| **Apply** | Several browsers fill in forms in parallel. A governor adds or removes them as memory, CPU and page timeouts change. [Apply engine](https://github.com/sameernagar-hub/regen-engine/wiki/Apply-Engine) · [Gearbox](https://github.com/sameernagar-hub/regen-engine/wiki/Gearbox) |
| **Ask** | If a question has no saved answer, Shadow, your AI delegate, answers from your facts or leaves it for you. [Shadow](https://github.com/sameernagar-hub/regen-engine/wiki/Shadow) |
| **Prove** | An application counts only when the confirmation page is saved. The answers and the confirmation text stay on file. [Evidence](https://github.com/sameernagar-hub/regen-engine/wiki/Evidence) |
| **Keep records** | Sorts replies from your inbox and links each one to its application. [Outcomes](https://github.com/sameernagar-hub/regen-engine/wiki/Outcomes-and-Learning) |

## What it will not do

- Invent a fact, a skill or a year of experience.
- Solve or get around a CAPTCHA or bot check. Those jobs are left for you or dropped.
- Guess your legal answers. Work authorization and similar answers come only from what you saved.
- Answer demographic questions, unless you saved your own answer.
- Answer "did you use AI?" for you. Only text you typed for that one job goes in.
- Apply to everything. A job that does not fit is skipped and the reason is logged.
- Flood an employer. The default limits are one application per company in each pass and five in any 30 days.
- Upload your profile to a REGEN server. There isn't one: your data stays on your machine, apart from what each application sends to the employer.

## Quick start

You need Docker and git.

```bash
git clone https://github.com/sameernagar-hub/regen-engine && cd regen-engine
cp -r profile.example profile        # your facts and answers, once (git-ignored)
docker compose -f deploy/bank.compose.yml run --rm seed
REGEN_MCP_WRITE=1 docker compose -f deploy/bank.compose.yml up -d
```

Fill in `profile/` before the `seed` step. Then open the control room at http://127.0.0.1:3000, or connect an AI
client to `http://127.0.0.1:8790/mcp`. [Running the engine](https://github.com/sameernagar-hub/regen-engine/wiki/Running) goes step by step.

- **Start a run:** `/regen-start` in Claude Code, or `sh scripts/ignite.sh` (`--gear 3 --keywords on --cap 4 --shadow autopilot`).
  Gear 3 runs up to 7 appliers, and cap 4 allows 150 applications a day.
  [Ignition](https://github.com/sameernagar-hub/regen-engine/wiki/Ignition)
- **Make one resume:** `python -m engine resume jd.txt --title "Software Engineer" --company Acme`. Keywords you lack are
  listed, never added.
- **Small machine:** the supervisor keeps `REGEN_HOST_RESERVE_MB` (default 1500) of memory free.
- **GitHub sync** is off by default: `docker compose -f deploy/bank.compose.yml --profile sync up -d reposync`.

## What the data says

REGEN logs every step, so its own runs can be modelled. These results cover October 5 to December 31, 2026. Each model
was scored on later data it had not been trained on.

| Question | Model | Result | How far to trust it |
|---|---|---|---|
| Will an opened form get sent? | Logistic regression, 2,172 forms, tested on the newest 543 | **AUC 0.80**; Brier score 0.183, against 0.262 for always guessing the average | Useful. Most of the signal is which platform the form is on. |
| How many will go out on the next run day? | Linear regression on 4 signals, tested on 25 run days | Off by **13.5 applications** on average, against 16.1 for the plain average | A modest gain. Days vary a lot. |
| How fast will the next session be? | Linear regression on 5 signals, tested on 45 sessions | Off by **6.6 per hour** on average, against 7.9 for the recent median | Weak. It explains about 7% of the variation (leave-one-out R² 0.07). |

Both regressions were the best of the few models tried on the same test days, which flatters them a little.

The platform matters most. Of the forms REGEN opened, it sent 90% on Greenhouse (1,118 opened), 67% on Ashby (668), 7% on
Workday (270) and none on Lever (61). These rates count every form marked sent, including 42 left out of the 1,439
because their proof is missing or their status changed later.

## Architecture

Python engine, FastAPI, Postgres and a Next.js control room, all in Docker. A pipeline container finds and prepares jobs,
applier containers claim batches and fill in forms, and a supervisor sizes the fleet. Every step goes to one append-only event log.
An AI client can operate all of it through 51 MCP tools, and an optional
[Claude crew](https://github.com/sameernagar-hub/regen-engine/wiki/Crew) runs it for you.
[Architecture](https://github.com/sameernagar-hub/regen-engine/wiki/Architecture) · [MCP tools](https://github.com/sameernagar-hub/regen-engine/wiki/MCP-Tools) · [Technical reference](https://github.com/sameernagar-hub/regen-engine/wiki/Technical-Reference)

## Limits

- The numbers come from one person's search for early-career software jobs in the US, on one Windows machine. Yours will differ.
- It is not fully hands-off. Some questions, sign-ins and CAPTCHAs need you, and setting up your facts takes time.
- Workday is slow and often fails. Lever forms have not gone through so far.
- The engine makes no model calls, but a Claude crew uses your own Claude plan. In the last measured run, 33 applications
  used 55% of a 5-hour Pro limit, including everything else Claude did in that time.
- Sites change their forms, and some employers do not want automated applications. Check the terms that apply to you.

---

[Wiki](https://github.com/sameernagar-hub/regen-engine/wiki) · [Roadmap](https://github.com/sameernagar-hub/regen-engine/wiki/Roadmap) · [FAQ](https://github.com/sameernagar-hub/regen-engine/wiki/FAQ) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · MIT licensed

# Metrics

Every published number, where it comes from and how to reproduce it. Numbers that can't be reproduced aren't
published.

| Metric | Value | Source |
|---|---|---|
| **Postings turned down** | **6,000 of 8,188** read to 2026-12-31 (73%): 2,581 for sponsorship, citizenship, clearance or defense; 2,548 for years or seniority; 1,282 for a weak skill match; 150 had closed (one posting can have several reasons) | last `application` status per URL is `SKIPPED`, any submit wins; reasons from `detail` |
| **Applications per employer** | median **1**; 451 of 740 employers received one; the most to one employer is 27, over three months and partly before the 30-day limit | every application marked sent (1,478), grouped by employer name |
| **Applications sent with proof** | **1,439** to 2026-12-31, on 71 days, to 734 employer names | `python -m engine report rate` prints the total for all time; filter `application` events by date for a past one |
| **Applications per active hour** | **11.5** overall (1,439 in 124.7 h); 9.8 in November (337 in 34.3 h); **15.1 in December** (746 in 49.4 h) | trend report, hours per day |
| Pace by session | last 30 sessions (11-27 to 12-31): 14.0 per hour together, median 12.5, from 0 to 35.5 | trend report, pace section |
| Best day | 90 (2026-12-28) | `python -m engine report 2026-12-28` |
| Sent without the user typing an answer for that form | 952 of 1,001 logged since 2026-11-06 (551 saved answers and rules, 401 Shadow); 49 carried an answer from the user | `answered_by` on `application` events |
| From found to sent | 15,318 postings found, 8,199 checked, 2,172 forms opened, 1,481 marked sent | trend report, pipeline section |
| Sent, by platform | of forms opened: Greenhouse 90% (1,118), Ashby 67% (668), Workday 7% (270), Lever 0% (61), other 13% (55) | trend report, send odds section |
| Claude usage per application | 8 measured runs: 403 points of 5-hour limits for 137 applications (2.9 each); the last run 55 for 33 (1.7 each) | trend report, usage readings |
| Replies recorded | see [Recorded replies](#recorded-replies) | `python -m engine report rate` |

**What the words mean**

- *Sent with proof*: see [What a "verified application" means](#what-a-verified-application-means). The trend report marks 1,481
  as sent because it also counts 42 without a proof file on disk or whose latest status changed. The smaller number is the one we publish.
- *Active hour*: time between one engine event and the next, leaving out gaps of more than 15 minutes. It is engine time,
  not your time. The overall rate is slightly low: it includes October hours whose first applications have no proof file.
- *Typing an answer*: a form that both you and Shadow answered counts as Shadow, and a CAPTCHA you clicked is not counted. So this is
  not a measure of hands-on time, which has not been measured.
- *Claude usage*: everything Claude did between two readings of the limit, not only REGEN. No cost in dollars was measured.
- *Trend report*: the maintainer's private report, built from the event log. It holds employer names, so only its totals are published.
  `python -m engine bench` (B5) prints verified applications per active hour from your own log.

## Models (data from 2026-10-05 to 2026-12-31)

Plain linear and logistic regression, scored on later data they were not trained on.

| Model | Tested on | Error | Compared with | Reading |
|---|---|---|---|---|
| Will an opened form be sent? Logistic regression on platform, title, time and history | newest 543 of 2,172 forms | AUC 0.80, Brier 0.183 | Brier 0.262 for the average rate | Useful. Refitted week by week, it beat the average in 10 of 11 weeks. |
| Applications on the next run day. Linear regression on 4 signals | 25 run days | mean miss 13.5 | 16.1 for the all-time average | A modest gain. |
| Range for the next run day, meant to hold 8 days in 10 | 51 replayed days | held 75% | 80% intended | Slightly too narrow. |
| Forecasts written down before the day | 7 run days | 6 inside the range | 80% intended | Too few to judge. |
| Pace of the next session. Linear regression on 5 signals | 45 sessions | mean miss 6.6 per hour | 7.9 for the median of the last 30 | Weak: leave-one-out R² 0.07. |
| Straight line through applications per run day | 73 run days, in sample | R² 0.13 | | Weak: a rise, with a lot of day-to-day spread. |

For each regression, the best of the few models tried on the same test days was kept, so its error is a little flattering.

**Estimate, not a measurement:** at an assumed 10 minutes to fill in one form by hand, 1,439 forms are about 240 hours.

## Other measurements

| Metric | Value | Reproduce |
|---|---|---|
| Boards polled | 10,210 read by a full scan (2027-01-01), on nine ATSs; 'hot' passes read up to 5,000 | `workspace/boards.json`; a full scan prints the count |
| Fresh postings per hot scan | ~14,300 of ~157,000 postings (fresh window), ~1,000 after the title gate | `python -m engine scan 1` output |
| ATS read-back | 77–100% of matched JD terms | `resume` events → `coverage.ats.score` |
| Scheduler throughput | ×2.05 (3 tabs), ×2.5 (4 tabs) vs sequential | `python scripts/bench_scheduler.py 20 3` (seeded) |
| Tailoring speed | ×3 vs v0.7 | `python scripts/bench_tailor.py` |
| Tests | 1,092 (2027-01-01) | `python -m pytest -q` |
| Learned fit-gate rules | 0 active, 14 proposed (10-22): 952 phrases tested on 170 JDs, none significant after Bonferroni | `python -m engine feedback --no-imap` |
| MCP tools | 51 | `/api/control/mcp`, [MCP tools](MCP-Tools) |
| Lead resolution | alerts 45 relevant → 6 at source; newgrad 215 → 34 | `engine alerts`, `engine newgrad` output |
| Big-tech roles ready | 6 portals; 66 new roles on the first 6-portal run (10-21) | `python -m engine bigtech 3` |

## Recorded replies

REGEN files the replies it finds in your mail. They are a record, not a result it can promise: what an employer does next
is outside its control. On 2026-12-22, 1,107 verified applications had 373 rejections, 3 online assessments, no confirmed interview
and no offer on record; 719 had no reply yet. The labels can be wrong (AI-led screens and acknowledgements have been filed as
interviews), and a positive counts once per employer. `python -m engine report rate` prints the current record, and
`python -m engine report funnel` splits it by lane, platform and more.

### Mail labeler hand-check (2026-11-09)

30 random labeled mails plus every positive label, read by subject. Confirmations: 16 of 16 right. Rejections: 14,
subjects are neutral ("an update on your application"), so their precision needs the bodies and was not checked.
Assessment labels: 6 of 6 are real assessment mails, but job attribution was 1 of 6 (fixed above). Recall on replies
the labeler left unlabeled was not measured yet.

## What a "verified application" means

The company's confirmation page was reached and saved (a full-page screenshot until 11-12, its URL and page text since), *and* the event log's latest status
for that URL is `SUBMITTED`. Form-filled-but-unsubmitted, CAPTCHA-blocked or unconfirmed attempts are not counted.

## Funnel on a strong day (2026-10-09)

Unique jobs touched: 113 → skipped by the fit gate 39 → needs you (legal, CAPTCHA, self-certification) 24 → failed
or errored on site 21 → flagged by airbags 1 → **submitted 28**.

Related: [Testing and evidence](Testing.md) · [Outcomes and learning](Outcomes-and-Learning.md)

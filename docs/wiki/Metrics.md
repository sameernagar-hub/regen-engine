# Metrics

Every published number, where it comes from and how to reproduce it. Numbers that can't be reproduced aren't
published.

| Metric | Value | Reproduce |
|---|---|---|
| **Interviews and OAs per 100 verified applications** | **0.3 per 100** (2026-12-22): 1,107 verified, 3 OAs, 0 confirmed interviews, 0 offers; 95% interval 0.1 to 0.8. Earlier: 0.4 per 100 on 2026-11-13, hand-checked | `python -m engine report rate` |
| Applications verified | 1,107 to date (2026-12-22) | `python -m engine report rate` |
| Applications submitted | 542 to date (2026-11-13) | ledger: latest status `SUBMITTED` per posting; `python -m engine report` lists those whose proof is still on disk (proofs are pruned after 90 days) |
| Best day | 49 (2026-10-10) | `python -m engine report 2026-10-10` |
| Boards polled | ~7,100 live (7,575 listed, 438 of them dead; 2026-11-13); 'hot' passes rescan ~3,460 every 5 min in gear 2 | `workspace/boards.json`; a full scan prints the count |
| Fresh postings per hot scan | ~14,300 of ~157,000 postings (fresh window), ~1,000 after the title gate | `python -m engine scan 1` output |
| ATS read-back | 77–100% of matched JD terms | `resume` events → `coverage.ats.score` |
| Scheduler throughput | ×2.05 (3 tabs), ×2.5 (4 tabs) vs sequential | `python scripts/bench_scheduler.py 20 3` (seeded) |
| Tailoring speed | ×3 vs v0.7 | `python scripts/bench_tailor.py` |
| Tests | 245 passing | `python -m pytest -q` |
| Outcomes read from mail | 271 confirmations, 80 rejections, 4 assessments, 1 scam flagged (10-22) | `outcome` events; `workspace/feedback.md` |
| Learned fit-gate rules | 0 active, 14 proposed (10-22): 952 phrases tested on 170 JDs, none significant after Bonferroni | `python -m engine feedback --no-imap` |
| MCP tools | 43 (13 write) | `/api/control/mcp`, [MCP tools](MCP-Tools) |
| Lead resolution | alerts 45 relevant → 6 at source; newgrad 215 → 34 | `engine alerts`, `engine newgrad` output |
| Big-tech roles ready | 6 portals; 66 new roles on the first 6-portal run (10-21) | `python -m engine bigtech 3` |

## Funnel (2026-11-09)

`python -m engine report funnel` (code: `engine/feedback/funnel.py`). Over 443 verified applications: 150 replied
(33.9%), **1 OA, 0 interviews, 0 offers**. Every rate carries a 95% Wilson interval; a group is marked only when its
interval clears the interval of all other applications. No split stands out: lane, ATS, tier and the rest are
counts, not findings. Posting age and the Role Keywords switch are logged from 11-09 on.

**Correction (same day).** The first reading said "5 OAs, 1.2 per 100, all from tier-2 employers". A hand-check of the
mail labels showed the mail matcher had tied one employer's assessment request to all 6 roles applied to there. A
positive now counts once per employer.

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

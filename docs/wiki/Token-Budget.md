# Token budget

Every task that Claude runs for REGEN (the main session, the Captain or a crew agent), whatever its size, gets a token budget with a soft limit and a hard limit before it starts. The engine itself makes no LLM calls, so all token spend is Claude-side. Source of truth: [docs/TOKEN_BUDGET.md](https://github.com/sameernagar-hub/regen-engine/blob/main/docs/TOKEN_BUDGET.md).

## Glossary

| Term | Meaning |
|---|---|
| Token budget | Maximum tokens a task may consume, stated in its brief. |
| Soft limit | Warning threshold: on breach, complete the current step, start nothing new, report (graceful wind-down). |
| Hard limit | Enforced cap: on breach, terminate immediately and report remaining work. |
| Budget class | Size category of a task (XS / S / M / L) that fixes its soft and hard limits. |
| Rolling usage window | Claude's 5-hour usage limit; consumption is measured in percentage points (pp) of it. |
| Fixed overhead | Tokens an agent spends before doing work (system prompt + tool schemas), ~60-70k per crew agent. Excluded from the budget. |
| Parent agent | The agent that launched a task (main session or Captain); it measures and enforces the budget. |
| Global quota guard | Account-level thresholds on the rolling window (70% / 80%) that override any task budget. |
| Budget overrun | A task that exceeded its hard limit; logged and corrected in the next brief. |
| Cost attribution | Recording which agent / task consumed which tokens. |

## Budget classes

| Class | Examples | Soft limit (tokens / pp) | Hard limit (tokens / pp) |
|---|---|---|---|
| XS | cord reply, status read | 10k / 0.5 pp | 20k / 1 pp |
| S | single crew check, log read, Treasurer budget | 50k / 1.5 pp | 100k / 3 pp |
| M | code fix + tests + local commit | 150k / 4 pp | 250k / 6 pp |
| L | release, multi-crew Captain cycle | 400k / 8 pp | 600k / 12 pp |

Token counts exclude fixed overhead. Whichever limit (tokens or pp) is breached first applies.
Image rebuilds cost Docker time, not tokens: budget the agent by its own work.

## Enforcement

- **Measurement:** the parent agent reads `subagent_tokens` from the Agent result and compares it with the hard limit.
  A task cannot measure itself: `get_usage` is account-wide and reports whole percentages.
- **Global quota guard:** above 70% of the rolling window, XS tasks only; at 80%, clean stop (regen-start skill).
- **Overrun handling:** the parent logs the overrun and assigns a tighter brief or a cheaper model next time.
- **Priority:** consumption goes to applying first ("apply over fixing"); a fix runs only if it fits the budget.
- The engine makes no LLM calls (tailoring and keywords are rule tables): its token cost per application is zero.
  All token consumption is Claude-side (main session + crew).

## Brief template

```
BUDGET (class <XS|S|M|L>): soft limit <N>k tokens or +<x> pp of the 5-hour window (~<now+x>%),
hard limit <M>k tokens or +<y> pp (~<now+y>%), excluding fixed overhead. Soft: complete the current step,
start nothing new, report done + remaining. Hard: terminate immediately, report remaining work.
```

## Cost-reduction levers (Treasurer, 12-15)

- Defer image rebuilds to the next start when host memory is low (~8 pp saved).
- Skip Scout unless the queue is under 150. (Lookout still runs once every run: user rule 12-14.)
- Prefer `engine_status` over `fleet_status` for routine reads (~5k tokens per read).

## Fuel gauge page

The control room page `/fuel` ("Fuel gauge", after "Fuel rail" in the nav) shows Claude's own fuel: tanks for the 5-hour %, the weekly % and tokens this cycle (amber from 70%, red from 80%, "dry at ~HH:MM" from the burn rate), tokens per submission and per OA, engine tokens per application (always 0: the engine makes no LLM calls), overruns today, one budget-vs-actual bar per crew run (soft and hard ticks), a crew leaderboard and the overrun log.
- Data: `GET /api/spend` (`engine/spend.py`, files `workspace/spend/runs.jsonl` and `window.jsonl`). Counts only: agent, model, class, tokens, tools, duration, 5-hour % at start and end. Never prompt text.
- Written by the PARENT agent (main or Captain), never by the agent being measured: MCP `spend_record(agent, model, cls, tokens, tools, dur_s, h5_start, h5_end, cycle)` after each run, from `subagent_tokens` (soft/hard come from the class table, `overrun` is null, "soft" or "hard"), and `spend_window(h5_pct, week_pct, h5_resets)` after each `get_usage` reading (two readings give the burn rate in pp/h). Both need `REGEN_MCP_WRITE=1`.
- Public site: `public/proxy/spend.json` is synthetic (banner "sample fuel log, live Claude usage is only on your machine"); with nothing recorded the tanks are grey ("no spend recorded yet").

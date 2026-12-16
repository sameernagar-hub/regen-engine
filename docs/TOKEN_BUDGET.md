# Token budget policy (user rule, 2026-12-15)

Every task (main session, Captain or crew agent), regardless of size, is assigned a **token budget** with a
**soft limit** and a **hard limit** before it starts. Budget classes come from the table below (set by the Treasurer,
regen-treasurer / `/regen-budget`); the task brief states the budget.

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

---
name: regen-quit
description: Shut the REGEN job engine off cleanly in one go (neutral gear, drain, cap 0, keywords off, stop the Docker stack, stop the cord watcher and host memory feed, handoff block, stop-point memory, run report). Use when the user says "stop the engine", "shut it off", "quit REGEN", "clean stop", or invokes /regen-quit. Also the procedure for the automatic stop at 80% of the 5-hour usage window. Arg optional: "fast" skips the 75 s drain.
---

# REGEN clean stop

Run from the regen-engine repo root. Budget class S (main does it, no crew). Read
`mcp__ccd_session_mgmt__get_usage` first: note 5-hour and weekly % for the Budget section.

## Steps (in order, no questions)

1. Totals before the stop: `MSYS_NO_PATHCONV=1 docker exec deploy-pipeline-1 python -m engine status | head -3` (tracked SUBMITTED).
2. Neutral + resets, one command:
   ```
   for c in "gear N" "cap 0" "keywords off"; do MSYS_NO_PATHCONV=1 docker exec deploy-pipeline-1 python -m engine $c | tail -1; done
   ```
3. Drain: `sleep 75` so appliers finish the job in hand (skip with "fast").
4. Stop the stack: `docker compose -f deploy/bank.compose.yml stop`. Run-only env (host reserve, Ashby per pass) resets by itself:
   it is never written to compose; the next start uses defaults unless the user asks again.
5. Stop background tasks with TaskStop: the cord watcher Monitor and the host memory feed loop (find their ids in the
   conversation; skip any already ended). Stop the Captain or crew agents still running.
6. Count today's work: `docker cp deploy-pipeline-1:/data/workspace/events.jsonl <scratchpad>/events.jsonl` (works on a
   stopped container), then per job URL keep the last non-dry `application` event of today: counts by final status,
   SUBMITTED by ATS (myworkday/ashby/greenhouse/lever/other) and by `answered_by`, the submitted list, today's outcome events.
7. Handoff: prepend a `# Handoff: <date> CLEAN STOP <time> (<reason>)` block to docs/HANDOFF.md (same shape as the last
   one: run settings, submitted by ATS/answered_by, final statuses, commits shipped + whether in the image, crew tokens,
   open items, next). Commit with the Co-Authored-By trailer and push (pre-push privacy gate must pass).
8. Memory: rewrite `memory/next-session-publish.md` (stop point) and its MEMORY.md line.
9. Run report in chat (regen-start skill, "Run report", 7 sections: headline, submitted list, inbox, pipeline health,
   what changed, next + user to-dos with dates, budget with crew subagent_tokens per agent and class, overruns, tokens per
   submission; engine token cost per application is 0). Keep numbers honest; say what was not counted.

Never: gear 4, `docker compose down -v` (deletes the data volumes), deleting answers or the queue.

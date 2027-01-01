# Control room (web)

The web app (`apps/web`, Next.js 16 + React 19.3) is the engine's front face. It reads the same append-only log as
the CLI through the REST API (`apps/api`, FastAPI), and its few writes are guarded: `REGEN_API_WRITE=1` on your
machine **and** a request from localhost.

| Page | What you see | Data |
|---|---|---|
| `/control` | pipeline strip (the running stage glows), run settings (days, max, appliers, tabs, cap, rescan interval, sources, ATSs, dry run), Start / Stop, queue by ATS, live applier cards (each tab's job and state, latest answers), run log, editable title/company filters | `GET /api/control/state` every 2 s, `POST /api/control/run`, `/stop`, `GET/POST /api/control/filters` |
| `/applications` | every application with status filters and search; select one to see the **resume PDF that was sent**, every question with the answer given, Fact Bank ids used, proof (URL + confirmation text) | `GET /api/applications`, `GET /api/resume/{file}`, `GET /api/proof/{file}` |
| `/facts` | the Fact Bank as a radial map (you → roles → facts, sized by use, colored by lane), every fact with usage bars, skills, sources; **Rules**: every rule that drives the engine (title filter, fit gate, learned phrases, form answers, airbags and limits, draft override) as tanks feeding a four-cylinder engine, pulses = firings from the event log, a filterable list per group | `GET /api/factbank`, `GET /api/rules` |
| `/room`, `/room/[stage]`, `/job` | each stage as a room with its live log; one job's full timeline; Discover shows the panda and its orbs (see [Discovery](Discovery)) and the big-tech roles | `/api/stations`, `/api/job`, `/api/control/discover`, `/api/control/bigtech` |
| `/graph` | the knowledge graph, layer by layer | `/api/graph` |
| `/desk` | every job waiting on a human check, next to the desk browser itself (noVNC inline, no password prompt); Mark submitted / Skip | `/api/human`, `/api/reach/desk`, `POST /api/human/mark` |
| `/shadow` | [Shadow](Shadow): the ignition sequence, the switchboard of ringing calls with countdowns and "Shadow recommends", who cleared the forms (24 h), Shadow's memory, the mode | `GET/POST /api/shadow`, `POST /api/shadow/pickup` |

## Gearbox and MCP pages (v1.1)

- `/gearbox`: the animated constant-mesh gearbox (H-pattern shifter, clutch, live speed, learned-rule table) and, since 11-13, the **Governor** panel: the supervisor's applier ceiling with memory, CPU, page-timeout and daily-cap gauges and the reasons it is holding. See [Gearbox](Gearbox).
- `/mcp`: the cord from your AI client to the engine, both MCP sockets live, every tool on its engine part. See [MCP tools](MCP-Tools).
- The home engine gained both parts: the gearbox under the crankcase and the MCP plug wired into it.
- `/orchestrator` (11-23): the **Fuel rail**. The supervisor is the pump (one stroke per real tick), every background agent is an injector that sprays while its task holds the lease, shows a shut valve and the reason while held, and failed tasks drip into the sump. Pick an injector to fire it once, pause or resume it. The home engine has its own fuel rail part on the right. See [Fuel rail](Fuel-rail).

Hidden fun: the site has a few easter eggs. They are not announced in the UI; maintainers will find the list in the
CHANGELOG (2026-10-22).

## Design system (v0.11)
- **Living backdrop**: a canvas field whose points belong to the five stages; every real engine event (SSE) pulses
  it in that stage's color. Paused when the tab is hidden; a still frame under reduced motion.
- **Page morphs**: React `ViewTransition` wraps every page; the title, brand and the nav underline carry
  view-transition names, so navigation morphs instead of cutting.
- **Aurora type** (`@property --spin` conic gradient), **glass surfaces** with gradient hairlines,
  **scroll-driven reveals** (`animation-timeline: view()`), a scroll-progress hairline, container-query bento grids.
- Accessibility: keyboard paths, visible focus, `prefers-reduced-motion` and `prefers-contrast` fallbacks.

## Run it
```bash
REGEN_API_WRITE=1 python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8787
npm --prefix apps/web run dev     # http://127.0.0.1:3000/control
```

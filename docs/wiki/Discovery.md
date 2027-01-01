# Discovery

**Thesis:** a role exists first on the employer's applicant tracking system (ATS). Aggregators re-publish it hours to
days later. Discovery therefore polls the ATS directly and treats every other source as a *lead* that has to be
resolved back to the employer's own posting before anything is applied to.

## Sources

| Source | Mechanism | Calls | Code |
|---|---|---|---|
| Greenhouse | `boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true` | 1 GET / board | `ats.py`, `scan.py` |
| Ashby | public posting API per board | 1 / board | `ats.py` |
| Lever | `api.lever.co/v0/postings/{company}?mode=json` | 1 / board | `ats.py` |
| Workable | public widget API | 1 / board | `ats.py` |
| Job-alert emails | `gmail_alerts.js` runs inside your signed-in Gmail tab, reads LinkedIn, Indeed, Glassdoor, ZipRecruiter, Handshake, Monster and Ladders alerts through Gmail's print view; extracts title, company, location only | 0 external | `gmail_alerts.js`, `alerts.py` |
| newgrad-jobs.com | the public Airtable views behind the site (SWE, AI/ML, data) → leads | few GETs | `newgrad.py`, `airtable.py` (11-13: reads `urlWithParams =` as well as `:` after an Airtable page change; 1,411 SWE rows) |
| SimplifyJobs | `listings.json` (community new-grad list) | 1 GET | `simplify.py` (`engine feed`) |
| Reach ATSs (v0.13) | SmartRecruiters Posting API (100/page), Workday `cxs` search (20/POST, stops at week-old postings), iCIMS search HTML (first-seen dates) | 1-8 per board | `ats.py`, `reach.py` |
| Big-tech careers APIs | six portals: JSON search APIs (full JD inline), Workday `cxs`, an embedded-JSON results page, Eightfold `pcsx` / apply v2 (search + 1 GET per kept job) | ~8 + kept | `bigtech.py` |
| Venture portals (v1.2) | YC job pages (Inertia JSON) + the yc-oss list of hiring YC companies; Getro fund boards (public search API); Consider fund boards (search API behind the page's CSRF token); Next.js server-action fund portals (hosts in `profile/vc_portals.json`) | ~40 + 1 per lead | `vc.py` (`engine vc`) |

## Venture portals (v1.2)

Startups backed by the big funds post on their fund's job portal before they reach the GitHub lists. `engine vc`
reads each portal as leads (company, title, link), gates them on title / location / level, and resolves them on the
employer's own ATS:

1. A link that is already an ATS posting pins the company's board, so the title match is exact.
2. Otherwise the usual slug guesses (Greenhouse, Ashby, Lever, Workable, SmartRecruiters).
3. Still unresolved: the startup's own site (`/careers`, `/jobs`, home page) is read for the ATS behind it (at most 5
   GETs a company, cached for a week either way).
4. A YC posting with no employer ATS but the page's own apply dialog is queued as `ats=yc` (see
   [Apply engine](Apply-Engine)); the rest are listed in `workspace/yc_waas.md`.

Each run also probes 120 not-yet-probed hiring YC companies for boards (`workspace/vc_state.json`). The pipeline runs
`vc` with the other sources, at most once an hour. First run: about 60 jobs queued, about 20 new boards, and 43 YC
direct-apply roles.

## Sources an AI adds (v1.1)

`engine/discovery/sources.py`, reached over MCP ([MCP tools](MCP-Tools)): `boards_add` (any ATS job or board URL),
`feed_add` (a job-list README / JSON: harvested now and on every `engine harvest`, kept in `workspace/sources.json`),
`companies_probe` (names -> guessed board tokens on the sluggable ATSs), `leads_add` (company + title, matched on the
employer's own board and queued), `harvest_now`, `discovery_sources`. Max 50 per call; each add is a `source` event.

## Board registry

`workspace/boards.json` holds the boards on nine ATSs; a full scan reads ~10,200 of them (2027-01-01) and skips the ones marked dead. The `scout` container (every 3 h) adds boards from new GitHub job lists, public job APIs and newly probed employer names; on 11-13 one round added 373. `engine boards harvest` grows it from public GitHub
job lists; boards that 404 are marked dead and skipped (`engine boards recheck` retries them). A full scan runs the
boards in parallel threads, so wall time is roughly the slowest board rather than the sum. A full scan returns ~3,400
fresh postings before filtering.

## Lead resolution

A lead is `(company, title, location)` with no ATS link (alert emails, newgrad pages). Resolution:

1. Normalize the company name (drop Inc/LLC, punctuation) and look it up in the board registry, then try likely slugs.
2. Fetch that board once (cached per run) and match the title by normalized token overlap.
3. Only a match on the employer's own board becomes a queue entry; everything else stays in `alert_leads.json` /
   `leads.json` for the user, with the reason.

Staffing agencies and aggregators are dropped (they don't name the employer). Results: one day's alert emails
gave 90 listings → 45 relevant → 6 resolved to an ATS job; a newgrad pull gave 215 leads → 34 resolved.

## Domain filter

`engine/discovery/filters.py` + `profile/domains.json`:

- **include_titles / exclude_titles**: target roles in, seniority and off-domain titles out (senior, staff, principal,
  manager, clearance, PhD, CNC, ...). Broad words only count with a software context. 11-13: more software variations
  (associate / junior / graduate engineer; UI/UX, graphics, growth, search, API, distributed systems, storage,
  observability, web3, evals, ML/AI/data platform, payments, identity, streaming, data infrastructure engineers), and
  quality / test titles are software-only (SDET, software test / QA / QA automation / software quality engineer;
  plain "Quality Engineer", "Test Engineer", supplier and shift QA, hardware systems test and support QA are out).
- **exclude_companies**: employers you can't or won't apply to (defense primes, federal contractors that require
  clearance or citizenship).
- **US-only location logic**, including "Remote" roles whose title names a non-US city.
- **Already applied**: `workspace/ids.txt` and the event log dedupe by posting id and URL.

## Watcher

`engine watch <min> [--newgrad]` polls on an interval and announces only brand-new postings, with minutes since they
went live, optionally to a webhook (`REGEN_WEBHOOK`). It ships as a small Docker service
(`deploy/watcher.compose.yml`). By the user's decision the engine never schedules itself: runs start when the user
says so.

## Big tech

The largest employers run their own portals behind a candidate account. REGEN doesn't create accounts or sign in, so
`engine bigtech` does everything up to the submit: it polls the public search APIs, applies the same domain filter
and fit gate, builds the tailored resume and writes `workspace/bigtech.md` (link, posted date, lane, ATS score,
resume path). Re-runs only fetch new postings (`bigtech_seen.json`). Six portals since 10-21 (two search APIs, an
embedded-JSON results page, a CSRF-token search API and two Eightfold sites); every portal gets the same 12 searches,
new grad and early career included, at most once an hour on sources passes (`REGEN_BIGTECH_EVERY_MIN`). The first
six-portal run passed 66 new roles. The roles show in the Discover room (`/room/listen#bigtech`) with posting links
and resume PDFs.

## The Discover room

`/room/listen` (and the engine room's front page) draws discovery as a panda in a field of glass orbs: one orb per
company with the newest postings in the queue, six gold orbs for the big-tech portals (`GET /api/control/discover`).
The orbs carry no text; hovering or tapping one makes it glow and opens a card with the company, ATS and role while
the panda turns to look at it. The face runs from one `requestAnimationFrame` loop that writes SVG attributes through
refs, so React re-renders only when the data or the hovered orb changes, and the loop sleeps off screen.

## Complexity

Scan: O(B) requests for B boards, parallel. Filter: O(P) postings with precompiled regexes. Lead resolution:
O(L) leads, with one cached board fetch per company. Dedupe: O(1) set lookups.

Related: [Fit gate](Fit-Gate.md) · [Architecture](Architecture.md) · [Configuration](Configuration.md) ·
[Running the engine](Running.md)

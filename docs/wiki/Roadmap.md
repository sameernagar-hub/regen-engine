# Roadmap

Ordered by expected impact on verified applications per hour, then by reach.

| Next | Why it matters | Notes |
|---|---|---|
| Shadow to L2 (job agents) | Shadow retries its own parked jobs without a supervisor | needs 20+ held-out answers at >= 90% precision: [Shadow vision map](Shadow#vision-map-from-answering-to-owning-the-engine) |
| Shadow nested agents | sub-agents per applier and job, sub-sub-agents per question, owned by Shadow | after L5 holds 30 clean days |
| Missing answers from benchmark B2 | 67.5% of non-legal questions answerable; each gap is a `NEEDS YOU` | `scripts/bench_system.py` lists them |
| Supervisor view of the containers | see each worker's health and batch in /control | v0.12 runs pipeline + N appliers + relay |
| Benchmarks B5 to B7 | submissions/hour by N, code latency, fit-gate precision | [Benchmarks](Benchmarks) |
| Async Playwright inside each applier | each applier is ~95% busy on sync waits; async overlaps browser round trips in one process | scale-out today is containers (v0.12) |
| iCIMS form filler | Workday is filled (vault accounts, desk, on by default since 12-12); iCIMS is discovery + reach list only | the engine fills Workday; iCIMS is yours |
| Big-tech coverage: Apple, Netflix, Google, Meta | the user wants top-tier employers | public search endpoints to be found; submit stays yours |
| Retrieval memory (pgvector) | pick facts by meaning, not only by term overlap | facts and JDs as vectors; MCP tools |
| Bandit over strategy | learn which lane, source and timing get forms sent in less time | reward = verified applications per active hour |
| Engine room GPU view | readable at a glance, still uncluttered | instanced board field, glowing pipeline, 3D lane tree |
| Learned rules that block | the feedback loop needs more rejections before a phrase is significant | keep the significance test; never lower it to get rules |
| One-command setup | anyone can run it | docs site, stable APIs |

Related: [Decisions](Decisions.md) · [Architecture](Architecture.md) · [Metrics](Metrics.md)

## Done recently
- v1.1: rejection feedback container (Bonferroni-gated rules), gearbox (gears + clutch), MCP at every level (43
  tools, discovery sources an AI can add), `/gearbox` and `/mcp` pages, short README.
- v1.0: public release after a security review of every local service.
- v0.12: Docker execution room and data bank, atomic-claim workers, freshness bands, onsite priority, code relay
  (hands-free codes without an app password), queue prune, disk hygiene, system benchmarks.
- v0.10 / v0.11: title gate for non-software disciplines, control room, trust gate, first-applicant loop, priority.

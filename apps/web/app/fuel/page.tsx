"use client";
// Fuel gauge (12-15): Claude's own fuel, not the engine's. The engine makes no LLM calls; what burns the 5-hour and
// weekly limits is the crew (main, Captain, subagents). Three tanks (5-hour %, weekly %, tokens this cycle), cost per
// submission / OA, then every crew run against its budget class, a crew leaderboard and the overrun log.
// Counts only (agent, model, class, tokens): never prompt text. Source: GET /api/spend (engine/spend.py).
import { useEffect, useState } from "react";
import { Nav } from "../nav";
import { get, poll } from "@/lib/types";

type Run = { t: string; agent: string; model: string; class: string; tokens: number; soft: number; hard: number; tools: number;
  dur_s: number; overrun: string | null; h5_start: number | null; h5_end: number | null; cycle: number | null };
type Spend = {
  ts: number; synthetic: boolean;
  window: { h5_pct: number | null; week_pct: number | null; h5_resets: string | null; burn_pp_per_h: number | null; dry_at: string | null; guard: { warn: number; stop: number } };
  per: { submissions_today: number; oas_today: number; tokens_today: number; engine_tokens: number; tokens_per_submission?: number | null; tokens_per_oa?: number | null };
  runs: Run[]; crew: { agent: string; runs_7d: number; avg_tokens: number; yield: Record<string, number> }[];
};

const k = (n?: number | null) => n == null ? "·" : n >= 1000 ? `${Math.round(n / 100) / 10}k` : String(n);
const hhmm = (iso?: string | null) => iso ? new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : null;
const dur = (s: number) => s >= 90 ? `${Math.round(s / 60)} min` : `${s} s`;

function Tank({ title, pct, sub, warn, stop, text }: { title: string; pct: number | null; sub: string; warn: number; stop: number; text?: string }) {
  const empty = pct == null;
  const v = empty ? 0 : Math.max(0, Math.min(100, pct!));
  const tone = empty ? "grey" : v >= stop ? "alarm" : v >= warn ? "amber" : "ok";
  const h = 96 * v / 100;
  return (
    <figure className={`fuel-tank ${tone}`}>
      <svg viewBox="0 0 100 130" role="img" aria-label={empty ? `${title}: no reading` : `${title}: ${v}%`}>
        <rect className="fr-tank" x={6} y={10} width={88} height={96} rx={10} />
        <rect className="fr-level" x={10} y={106 - h} width={80} height={h} rx={6} />
        <line className="fuel-tick" x1={6} x2={94} y1={106 - 0.7 * 96} y2={106 - 0.7 * 96} />
        <line className="fuel-tick stop" x1={6} x2={94} y1={106 - 0.8 * 96} y2={106 - 0.8 * 96} />
        <text x={50} y={64} textAnchor="middle" className="fuel-pct">{empty ? "·" : text ?? `${v}%`}</text>
      </svg>
      <figcaption><b>{title}</b><span>{sub}</span></figcaption>
    </figure>
  );
}

export default function Fuel() {
  const [s, setS] = useState<Spend | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    const load = () => get<Spend>("/api/spend").then((d) => { setS(d); setErr(""); }).catch((e) => setErr(String(e.message || e)));
    load();
    return poll(load, 20000);
  }, []);
  const w = s?.window, g = w?.guard ?? { warn: 70, stop: 80 };
  const empty = !!s && !s.runs.length && w?.h5_pct == null;
  // dry_at: from the API; else from the burn rate and the current reading
  const dry = w?.dry_at ?? (w?.h5_pct != null && w.burn_pp_per_h ? new Date(Date.now() + (100 - w.h5_pct) / w.burn_pp_per_h * 3600e3).toISOString() : null);
  const over = (s?.runs ?? []).filter((r) => r.overrun);
  const today = new Date().toLocaleDateString("en-CA");
  const overToday = over.filter((r) => r.t.slice(0, 10) === today || s?.synthetic).length;
  return (
    <main className="page fuel">
      <Nav />
      <header className="hero">
        <h1>Fuel gauge</h1>
        <p>Claude&apos;s own fuel, not the engine&apos;s. Applying costs the engine no tokens; the crew that steers it does.
          The tanks are the 5-hour and weekly limits and what this cycle has burned. Amber from {g.warn}% means only small tasks,
          red from {g.stop}% means a clean stop.</p>
      </header>
      {err && <p className="note" role="alert">{err}</p>}
      {s?.synthetic && <p className="note" role="status">sample fuel log, live Claude usage is only on your machine</p>}
      {empty && <p className="note" role="status">no spend recorded yet: spend_record starts filling this</p>}

      <section className="fuel-tanks">
        <Tank title="5-hour limit" pct={w?.h5_pct ?? null} warn={g.warn} stop={g.stop}
              sub={dry ? `dry at ~${hhmm(dry)}${w?.burn_pp_per_h ? ` (${w.burn_pp_per_h} pp/h)` : ""}` : "no burn rate yet"} />
        <Tank title="Weekly limit" pct={w?.week_pct ?? null} warn={g.warn} stop={g.stop} sub="all models" />
        <Tank title="Tokens this cycle" pct={s ? Math.min(100, s.per.tokens_today / 10000) : null} warn={g.warn} stop={g.stop}
              text={s ? k(s.per.tokens_today) : undefined} sub="today, 1M = full tank" />
      </section>

      <section className="fuel-cards">
        <div className="card"><h2>{k(s?.per.tokens_per_submission)}</h2><p>tokens per submission</p></div>
        <div className="card"><h2>{k(s?.per.tokens_per_oa)}</h2><p>tokens per OA</p></div>
        <div className="card"><h2>{s?.per.engine_tokens ?? 0}</h2><p>engine tokens per application: the engine makes no LLM calls</p></div>
        <div className={`card ${overToday ? "fuel-bad" : ""}`}><h2>{overToday}</h2><p>overruns today</p></div>
      </section>

      <section className="card">
        <h2>Crew runs, budget vs actual</h2>
        {!s?.runs.length ? <p className="dim">No runs recorded.</p> : (
          <ul className="fuel-runs">
            {s.runs.map((r, i) => {
              const max = r.hard * 1.25, pct = Math.min(100, r.tokens / max * 100);
              return (
                <li key={i} className={r.overrun ? "fr-drop over" : ""}>
                  <div className="fuel-run-head"><b>{r.agent}</b> <span className="dim">{r.model} · class {r.class} · {r.tools} tools · {dur(r.dur_s)}
                    {r.h5_start != null && r.h5_end != null ? ` · 5h ${r.h5_start}% to ${r.h5_end}%` : ""}</span></div>
                  <div className="fuel-bar" title={`${r.tokens} tokens; soft ${r.soft}, hard ${r.hard}`}>
                    <i className={r.overrun ?? ""} style={{ width: `${pct}%` }} />
                    <u style={{ left: `${r.soft / max * 100}%` }} /><u className="hard" style={{ left: `${r.hard / max * 100}%` }} />
                  </div>
                  <small>{k(r.tokens)} of {k(r.soft)} soft / {k(r.hard)} hard{r.overrun ? ` (${r.overrun} overrun)` : ""} · {new Date(r.t).toLocaleString()}</small>
                </li>);
            })}
          </ul>)}
      </section>

      <section className="fuel-bottom">
        <div className="card"><h2>Crew leaderboard (7 days)</h2>
          <table className="fuel-table"><thead><tr><th>agent</th><th>runs</th><th>avg tokens</th><th>yield</th></tr></thead>
            <tbody>{(s?.crew ?? []).map((c) => (
              <tr key={c.agent}><td>{c.agent}</td><td>{c.runs_7d}</td><td>{k(c.avg_tokens)}</td>
                <td>{Object.entries(c.yield || {}).map(([a, b]) => `${b} ${a}`).join(", ") || "·"}</td></tr>))}</tbody></table>
        </div>
        <div className="card"><h2>Overrun log</h2>
          {!over.length ? <p className="dim">No overruns.</p> : (
            <ul className="fuel-log">{over.map((r, i) => (
              <li key={i}><b className={r.overrun ?? ""}>{r.overrun}</b> {r.agent} {k(r.tokens)} on class {r.class} (limit {k(r.overrun === "hard" ? r.hard : r.soft)})
                <small> {new Date(r.t).toLocaleString()}</small></li>))}</ul>)}
        </div>
      </section>
    </main>
  );
}

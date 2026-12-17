"use client";
// Engine stats (12-16, replaces /fuel): the engine's spec sheet plus a live diagnostic readout. The engine itself makes no
// LLM calls (engine tokens per application = 0); what burns the Claude 5-hour and weekly limits is the crew that steers it.
// Sections: limits, context breakdown (every part with tokens and % of the whole), per-unit costs, crew runs vs budget class
// (overruns are faults), crew table, and a built-in guide. Counts only, never prompt text. Source: GET /api/spend.
// Animation: a diagnostic run on load (scan line, rows filling, bars assembling, counters counting up) and a live trace
// while a crew run is active; everything is CSS plus a small counter, and prefers-reduced-motion switches it off.
import { useCallback, useEffect, useRef, useState } from "react";
import { Nav } from "../nav";
import { get, poll } from "@/lib/types";

type Run = { t: string; agent: string; model: string; class: string; tokens: number; soft: number; hard: number; tools: number;
  dur_s: number; overrun: string | null; h5_start: number | null; h5_end: number | null; cycle: number | null };
type Cat = { name: string; tokens: number; percent: number | null };
type Ctx = { tokens_used: number | null; window: number | null; percent: number | null; autocompact_pct: number | null; t?: string;
  categories: Cat[]; counts?: Record<string, number> };
type Spend = {
  ts: number; synthetic: boolean; context?: Ctx | null; context_trace?: { t: string; used: number | null; h5: number }[];
  window: { h5_pct: number | null; week_pct: number | null; h5_resets: string | null; burn_pp_per_h: number | null; dry_at: string | null; guard: { warn: number; stop: number } };
  per: { submissions_today: number; oas_today: number; tokens_today: number; engine_tokens: number; tokens_per_submission?: number | null; tokens_per_oa?: number | null };
  runs: Run[]; crew: { agent: string; runs_7d: number; avg_tokens: number; yield: Record<string, number>; overruns?: number }[];
};

const k = (n?: number | null) => n == null ? "·" : n >= 1000 ? `${Math.round(n / 100) / 10}k` : String(n);
const hhmm = (iso?: string | null) => iso ? new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : null;
const dur = (s: number) => s >= 90 ? `${Math.round(s / 60)} min` : `${s} s`;
const PAL = ["#6fb7ff", "#f2c14e", "#5ad6a2", "#c792ea", "#ff9f43", "#4dd0e1", "#f78fb3", "#9ccc65", "#b0bec5", "#ffd54f"];
const reduced = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** A number that counts up to its value (instant under prefers-reduced-motion). */
function Count({ to, fmt = (n: number) => String(Math.round(n)), ms = 1100, run }: { to: number | null | undefined; fmt?: (n: number) => string; ms?: number; run: number }) {
  const [v, setV] = useState(0);
  useEffect(() => {
    if (to == null) return;
    if (reduced()) { setV(to); return; }
    let raf = 0; const t0 = performance.now();
    const step = (t: number) => { const p = Math.min(1, (t - t0) / ms); setV(to * (1 - Math.pow(1 - p, 3))); if (p < 1) raf = requestAnimationFrame(step); };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [to, ms, run]);
  return <>{to == null ? "·" : fmt(v)}</>;
}

function Trace({ pts }: { pts: { used: number | null; h5: number }[] }) {
  const d = pts.filter((p) => p.used != null);
  if (d.length < 2) return <p className="dim small">Waiting for two usage readings to draw a trace.</p>;
  const max = Math.max(...d.map((p) => p.used!)) * 1.1 || 1;
  const xy = d.map((p, i) => `${(i / (d.length - 1)) * 300},${58 - (p.used! / max) * 52}`);
  const last = xy[xy.length - 1].split(",");
  return (
    <svg className="st-trace" viewBox="0 0 300 64" preserveAspectRatio="none" role="img" aria-label="context tokens over recent readings">
      <polyline points={xy.join(" ")} fill="none" />
      <circle cx={last[0]} cy={last[1]} r={3.5} className="st-dot" />
    </svg>
  );
}

function Gauge({ label, pct, warn, stop, note, run, idx }: { label: string; pct: number | null; warn: number; stop: number; note: string; run: number; idx: number }) {
  const v = pct == null ? 0 : Math.max(0, Math.min(100, pct));
  const tone = pct == null ? "grey" : v >= stop ? "alarm" : v >= warn ? "amber" : "ok";
  return (
    <div className={`st-gauge ${tone}`} style={{ ["--i" as string]: idx }}>
      <div className="st-gl"><b>{label}</b><span><Count to={pct} fmt={(n) => `${Math.round(n)}%`} run={run} /></span></div>
      <div className="st-rail" role="img" aria-label={pct == null ? `${label}: no reading` : `${label}: ${v}%`}>
        <i key={run} style={{ width: `${v}%` }} /><u style={{ left: `${warn}%` }} /><u className="stop" style={{ left: `${stop}%` }} />
      </div>
      <small>{note}</small>
    </div>
  );
}

export default function Stats() {
  const [s, setS] = useState<Spend | null>(null);
  const [err, setErr] = useState("");
  const [run, setRun] = useState(0);        // bumps to replay the diagnostic run
  const [sel, setSel] = useState<string | null>(null);
  const first = useRef(true);
  const load = useCallback(() => get<Spend>("/api/spend").then((d) => { setS(d); setErr(""); if (first.current) { first.current = false; setRun(1); } })
    .catch((e) => setErr(String(e.message || e))), []);
  useEffect(() => { load(); return poll(load, 15000); }, [load]);

  const w = s?.window, g = w?.guard ?? { warn: 70, stop: 80 };
  const c = s?.context ?? null;
  const win = c?.window ?? 0;
  const cats = c?.categories ?? [];
  const used = c?.tokens_used ?? cats.reduce((a, x) => a + x.tokens, 0);
  const buffer = win && c?.autocompact_pct ? Math.round(win * (1 - c.autocompact_pct / 100)) : 0;
  const free = win ? Math.max(0, win - used - buffer) : 0;
  const parts: { name: string; tokens: number; color: string; grey?: boolean }[] = [
    ...cats.map((x, i) => ({ name: x.name, tokens: x.tokens, color: PAL[i % PAL.length] })),
    ...(win ? [{ name: "Free space", tokens: free, color: "#1c2430", grey: true }, { name: "Autocompact buffer", tokens: buffer, color: "#2e3744", grey: true }] : []),
  ];
  const pctOf = (t: number) => win ? (t / win) * 100 : used ? (t / used) * 100 : 0;
  const over = (s?.runs ?? []).filter((r) => r.overrun);
  const now = Date.now();
  const lastT = Math.max(...[...(s?.runs ?? []).map((r) => +new Date(r.t)), c?.t ? +new Date(c.t) : 0, 0]);
  const live = !!s && now - lastT < 15 * 60e3;
  const dry = w?.dry_at ?? (w?.h5_pct != null && w.burn_pp_per_h ? new Date(now + (100 - w.h5_pct) / w.burn_pp_per_h * 3600e3).toISOString() : null);
  const detail = parts.find((p) => p.name === sel);
  const toggle = (n: string) => setSel(n);  // tap = same detail as hover (touch fires hover first, so no toggling)

  return (
    <main className="page engine-stats">
      <Nav />
      <header className="hero">
        <h1>Engine stats</h1>
        <p>The engine&apos;s spec sheet and a live diagnostic readout. Applying costs the engine no Claude tokens; the crew that steers it
          does, and this page shows every part of that cost: limits, context breakdown, crew runs against their budget class.
          {" "}<a href="#guide">How to read this page</a>.</p>
        <button type="button" className="st-rerun" onClick={() => { setRun((n) => n + 1); load(); }}>Re-run diagnostic</button>
        <span className={`st-live ${live ? "on" : ""}`} role="status">{live ? "crew run active: live trace" : "idle: last reading shown"}</span>
      </header>
      {err && <p className="note" role="alert">{err}</p>}
      {s?.synthetic && <p className="note" role="status">sample readings, live Claude usage is only on your machine</p>}
      {s && !s.runs.length && w?.h5_pct == null && !c && <p className="note" role="status">no spend recorded yet: spend_window / spend_record start filling this</p>}

      <div className="st-sheet" key={run}>
        <div className="st-scan" aria-hidden="true" />

        <section className="card st-sec" style={{ ["--i" as string]: 0 }}>
          <h2>Limits <small>5-hour and weekly windows</small></h2>
          <div className="st-gauges">
            <Gauge label="5-hour limit" pct={w?.h5_pct ?? null} warn={g.warn} stop={g.stop} run={run} idx={0}
                   note={dry ? `dry at ~${hhmm(dry)}${w?.burn_pp_per_h ? ` at ${w.burn_pp_per_h} pp/h` : ""}` : "no burn rate yet"} />
            <Gauge label="Weekly, all models" pct={w?.week_pct ?? null} warn={g.warn} stop={g.stop} run={run} idx={1}
                   note={`small tasks only from ${g.warn}%, clean stop at ${g.stop}%`} />
            <Gauge label="Context window" pct={c?.percent ?? (win ? used / win * 100 : null)} warn={g.warn} stop={g.stop} run={run} idx={2}
                   note={win ? `${k(used)} of ${k(win)} tokens${c?.autocompact_pct ? `, autocompact at ${c.autocompact_pct}%` : ""}` : "no context reading yet"} />
          </div>
          <div className="st-burn"><span>burn rate</span><b><Count to={w?.burn_pp_per_h ?? null} fmt={(n) => `${n.toFixed(1)} pp/h`} run={run} /></b></div>
        </section>

        <section className="card st-sec" style={{ ["--i" as string]: 1 }}>
          <h2>Context breakdown <small>every part, tokens and % of the whole window</small></h2>
          {!parts.length ? <p className="dim">No context categories recorded: spend_window with the get_usage context fills this.</p> : (
            <>
              <div className="st-seg" role="img" aria-label="context window split by category">
                {parts.map((p, i) => (
                  <button type="button" key={p.name} className={`${p.grey ? "grey" : ""} ${sel === p.name ? "sel" : ""}`}
                          style={{ width: `${pctOf(p.tokens)}%`, background: p.color, ["--d" as string]: `${i * 90}ms` }}
                          onMouseEnter={() => setSel(p.name)} onFocus={() => setSel(p.name)} onClick={() => toggle(p.name)}
                          aria-label={`${p.name}: ${p.tokens} tokens, ${pctOf(p.tokens).toFixed(1)}%`} />
                ))}
              </div>
              <p className="st-detail" aria-live="polite">{detail ? <><b style={{ color: detail.color }}>{detail.name}</b>: {detail.tokens.toLocaleString()} tokens, {pctOf(detail.tokens).toFixed(1)}% of the window{detail.grey ? "" : `, ${used ? Math.round(detail.tokens / used * 100) : 0}% of what is used`}</> : "Hover or tap a segment or row for detail."}</p>
              <div className="st-scroll"><table className="st-table">
                <thead><tr><th>part</th><th>tokens</th><th>% of whole</th><th className="bar"> </th></tr></thead>
                <tbody>
                  {parts.map((p, i) => (
                    <tr key={p.name} className={sel === p.name ? "sel" : ""} style={{ ["--i" as string]: i }} onMouseEnter={() => setSel(p.name)} onClick={() => toggle(p.name)}>
                      <td><i className="sw" style={{ background: p.color }} />{p.name}</td>
                      <td className="num"><Count to={p.tokens} fmt={(n) => Math.round(n).toLocaleString()} run={run} /></td>
                      <td className="num"><Count to={pctOf(p.tokens)} fmt={(n) => `${n.toFixed(1)}%`} run={run} /></td>
                      <td className="bar"><span><em style={{ width: `${Math.min(100, pctOf(p.tokens))}%`, background: p.color }} /></span></td>
                    </tr>))}
                  <tr className="total"><td>Used</td><td className="num">{used.toLocaleString()}</td><td className="num">{win ? `${(used / win * 100).toFixed(1)}%` : "·"}</td><td /></tr>
                </tbody>
              </table></div>
              {c?.counts && Object.keys(c.counts).length > 0 && (
                <ul className="st-counts">{Object.entries(c.counts).map(([n, v]) => <li key={n}><b>{v}</b> {n.toLowerCase()}</li>)}</ul>)}
              {s?.context_trace && <div className="st-tracebox"><span className="dim small">context tokens, recent readings{live ? " (live)" : ""}</span><Trace pts={s.context_trace} /></div>}
            </>)}
        </section>

        <section className="st-cards st-sec" style={{ ["--i" as string]: 2 }}>
          <div className="card"><h2><Count to={s?.per.tokens_per_submission} fmt={(n) => k(Math.round(n))} run={run} /></h2><p>tokens per submission</p></div>
          <div className="card"><h2><Count to={s?.per.tokens_per_oa} fmt={(n) => k(Math.round(n))} run={run} /></h2><p>tokens per OA</p></div>
          <div className="card zero"><h2>{s?.per.engine_tokens ?? 0}</h2><p>engine tokens per application: the engine makes no LLM calls</p></div>
          <div className={`card ${over.length ? "fault" : ""}`}><h2><Count to={over.length} run={run} /></h2><p>overrun faults in the log</p></div>
        </section>

        <section className="card st-sec" style={{ ["--i" as string]: 3 }}>
          <h2>Crew runs <small>tokens against the budget class</small></h2>
          {!s?.runs.length ? <p className="dim">No runs recorded.</p> : (
            <ul className="st-runs">
              {s.runs.slice(0, 20).map((r, i) => {
                const max = r.hard * 1.25;
                return (
                  <li key={i} className={r.overrun ? `fault ${r.overrun}` : ""} style={{ ["--i" as string]: i }} tabIndex={0}>
                    <div className="st-rh"><b>{r.agent}</b>{r.overrun && <span className="st-flag">FAULT {r.overrun} overrun</span>}
                      <span className="dim"> {r.model} · class {r.class} · {r.tools} tools · {dur(r.dur_s)}{r.h5_start != null && r.h5_end != null ? ` · 5h ${r.h5_start}% to ${r.h5_end}%` : ""}</span></div>
                    <div className="st-rbar"><i className={r.overrun ?? ""} style={{ width: `${Math.min(100, r.tokens / max * 100)}%` }} />
                      <u style={{ left: `${r.soft / max * 100}%` }} /><u className="hard" style={{ left: `${r.hard / max * 100}%` }} /></div>
                    <small>{k(r.tokens)} of {k(r.soft)} soft / {k(r.hard)} hard · {new Date(r.t).toLocaleString()}</small>
                  </li>);
              })}
            </ul>)}
        </section>

        <section className="card st-sec" style={{ ["--i" as string]: 4 }}>
          <h2>Crew, 7 days</h2>
          <div className="st-scroll"><table className="st-table">
            <thead><tr><th>agent</th><th>runs</th><th>avg tokens</th><th>overruns</th><th>yield</th></tr></thead>
            <tbody>{(s?.crew ?? []).map((x) => (
              <tr key={x.agent}><td>{x.agent}</td><td className="num">{x.runs_7d}</td><td className="num">{k(x.avg_tokens)}</td>
                <td className={`num ${x.overruns ? "bad" : ""}`}>{x.overruns ?? 0}</td>
                <td>{Object.entries(x.yield || {}).map(([a, b]) => `${b} ${a}`).join(", ") || "·"}</td></tr>))}</tbody></table></div>
        </section>
      </div>

      <section className="card st-guide" id="guide">
        <h2>How to read this page</h2>
        <dl>
          <dt>Why this page exists</dt><dd>The engine applies to jobs without calling an LLM, so <b>engine tokens per application is 0</b>. Claude tokens are spent by the crew (main chat, Captain, subagents) that watches and steers it, and they draw down your Claude limits.</dd>
          <dt>Limits</dt><dd>The 5-hour and weekly bars are the plan windows. Amber tick = {g.warn}%: only small tasks. Red tick = {g.stop}%: clean stop. Green is fine, amber is past the first tick, red is past the second. Burn rate is percentage points per hour over the latest readings; &quot;dry at&quot; is when the 5-hour window would hit 100% at that rate.</dd>
          <dt>Context breakdown</dt><dd>One row per part of the context window, as Claude&apos;s own context panel shows it: messages, system tools, MCP tools, system prompt, skills, MCP server instructions, deferred tools, memory files, then free space and the autocompact buffer (where compaction starts). % of whole is of the full window. The segmented bar is the same rows side by side; hover or tap either to see the other light up. Grey segments are not used.</dd>
          <dt>Per submission, per OA</dt><dd>Crew tokens spent today divided by applications submitted today (or OAs received). A dot means nothing to divide by yet.</dd>
          <dt>Crew runs and budget classes</dt><dd>Every run gets a class: XS 10k/20k, S 50k/100k, M 150k/250k, L 400k/600k tokens (soft/hard). The bar fills to the tokens used; the amber mark is the soft limit, the red mark the hard limit. Past soft the run is flagged as a <b>soft overrun fault</b> (finish the step and report), past hard as a <b>hard overrun fault</b> (it should have been stopped). Overruns tighten the next brief.</dd>
          <dt>Animation</dt><dd>On load the page runs a diagnostic: a scan line sweeps the sheet, rows fill in, bars assemble, numbers count up. While a crew run is active (a reading or run in the last 15 minutes) the trace is live. &quot;Re-run diagnostic&quot; replays it. With reduced motion set in your system, everything appears at once.</dd>
          <dt>Privacy</dt><dd>Counts only: agent names, models, classes, token counts, category names. Never prompt text. The public site shows invented sample readings.</dd>
        </dl>
      </section>
    </main>
  );
}

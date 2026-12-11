"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { Suspense, useState } from "react";
import { CallRow, CiBar, Verdict } from "@/components/SwingParts";
import { api, type SwingOverall } from "@/lib/api";
import { pct0, pctS } from "@/lib/format";

const card = "rounded-lg border border-slate-200 p-4 dark:border-slate-800";
const input = "rounded border border-slate-300 bg-white px-2 py-1 text-sm dark:border-slate-700 dark:bg-slate-900";
const NAV = [["accounts", "Accounts"], ["calls", "Calls"], ["capture", "Capture"], ["how", "How to read this"]] as const;

function overallText(o: SwingOverall, h: number): string {
  if (o.mean_excess === undefined) return o.note ?? "Not enough independent calls yet.";
  const verdict = o.ci_low! > 0 ? "a measurable edge so far" : o.ci_high! < 0 ? "worse than random days" : "no measurable edge";
  return `Across ${o.events} independent calls from all tracked accounts, the average call returned ${pctS(o.mean_raw)} over ${h} sessions, ${pctS(o.mean_excess)} more than the same stocks did on random days (90% range ${pctS(o.ci_low)} to ${pctS(o.ci_high)}). That is ${verdict}.`;
}

function Capture() {
  const qc = useQueryClient();
  const col = useQuery({ queryKey: ["swcol"], queryFn: api.swingCollector, refetchInterval: 15000 });
  const [text, setText] = useState("");
  const [handle, setHandle] = useState("");
  const [when, setWhen] = useState("");
  const [body, setBody] = useState("");
  const refresh = () => ["swov", "swfeed", "swcol"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const paste = useMutation({ mutationFn: () => api.swingIngest({ source: "csv", text }), onSuccess: () => { setText(""); refresh(); } });
  const one = useMutation({ mutationFn: () => api.swingIngest({ source: "paste", items: [{ handle, posted_at: when.replace("T", " "), text: body }] }), onSuccess: () => { setBody(""); refresh(); } });
  const run = useMutation({ mutationFn: api.swingCollect, onSuccess: () => setTimeout(refresh, 4000) });
  const forget = useMutation({ mutationFn: api.swingForget, onSuccess: refresh });
  const c = col.data;
  const res = (m: typeof paste) => m.data && <p role="status" className="mt-1 text-sm text-green-700 dark:text-green-400">Received {m.data.received}: {m.data.new} new, {m.data.duplicate} duplicates, {m.data.invalid} invalid, {m.data.calls} calls found{m.data.retrospective ? `, ${m.data.retrospective} retrospective` : ""}.{m.data.price_problems && m.data.price_problems.length > 0 ? ` No prices yet for ${m.data.price_problems.join(", ")}.` : ""}</p>;
  return (
    <div className="space-y-4">
      <section data-tour="swing-ext" className={card}>
        <h2 className="text-lg font-semibold">1. Chrome extension (you browse, it reads)</h2>
        <p className="text-sm text-slate-600 dark:text-slate-400">Free, and the safest way to capture X: it only reads the posts you scroll past, nothing logs in for you. Open <code>chrome://extensions</code>, switch on Developer mode, press <b>Load unpacked</b> and choose the <code>extension</code> folder of this project. Click its icon, switch capture on, then scroll your private X List. Posts appear here within seconds.</p>
        <p className="mt-1 text-xs text-slate-500">Posts captured live are <b>prospective</b>: they count toward the statistics. Anything you scroll back through is <b>retrospective</b>: shown, but it cannot prove skill.</p>
      </section>
      <section data-tour="swing-sync" className={card}>
        <h2 className="text-lg font-semibold">1b. Browser sync (uses the Chrome you are already logged in to)</h2>
        <p className="text-sm text-slate-600 dark:text-slate-400">No second window and no second login. Open the extension&apos;s icon and switch on <b>Browser sync</b>. Every few minutes the app may ask that Chrome to open your List (<code>SWING_LIST_URL</code> in <code>.env</code>) or an IPO search (<code>IPO_X_ENABLED=true</code>) in a <b>background tab</b>, read it once and close it. It follows the same limits as the logged-in collector below: at most one read per 30 minutes in market hours, and it stops and waits after any login wall, rate limit or challenge. Chrome must be open for it to run.</p>
        <p className="mt-1 text-xs text-slate-500">This replaces the separate browser window for most people. X still forbids automation, and this is your own account in your own browser, so the risk falls on that account.</p>
      </section>
      <section data-tour="swing-browser" className={card}>
        <h2 className="text-lg font-semibold">2. Separate logged-in browser window (optional, higher risk)</h2>
        <p className="text-sm text-slate-600 dark:text-slate-400">A separate Chrome window with its own profile reads <b>one private X List</b> on a schedule. <b>X&apos;s terms forbid automated collection, and the account you log in with can be limited or suspended: use a secondary account.</b> It is read-only, paces itself like a person, and stops for good measure at the first sign of a block. It never tries to get around one.</p>
        {c && (
          <ul className="mt-2 space-y-0.5 text-sm">
            <li>{c.node ? "✓" : "✗"} Node.js installed {!c.node && <span className="text-slate-500">(needed)</span>}</li>
            <li>{c.playwright ? "✓" : "✗"} Collector installed {!c.playwright && <span className="text-slate-500">(run <code>make swing-install</code>)</span>}</li>
            <li>{c.login_marker ? "✓" : "✗"} Logged in {c.login_marker ? <span className="text-slate-500">({c.login_marker.slice(0, 10)})</span> : <span className="text-slate-500">(run <code>make swing-login</code>, log in yourself in the window that opens)</span>}</li>
            <li>{c.list_url_set ? "✓" : "✗"} List address set {!c.list_url_set && <span className="text-slate-500">(put <code>SWING_LIST_URL=https://x.com/i/lists/…</code> in <code>.env</code>)</span>}</li>
          </ul>)}
        {c?.needs_login && <p role="alert" className="mt-1 text-sm text-amber-700 dark:text-amber-400">X asked for a login or a check. Run <code>make swing-login</code> again.</p>}
        {c && !c.allowed_now && c.pause_reason && <p className="mt-1 text-sm text-amber-700 dark:text-amber-400">{c.pause_reason}</p>}
        {c?.last_result && <p className="mt-1 text-xs text-slate-500">Last run: {String(c.last_result.message ?? (c.last_result.ok ? `${c.last_result.new ?? 0} new posts` : "blocked"))}. Runs today: {c.runs_today}. {c.last_run ? new Date(c.last_run * 1000).toLocaleString() : ""}</p>}
        <div className="mt-2 flex flex-wrap gap-2 text-sm">
          <button onClick={() => run.mutate()} disabled={run.isPending || !c?.ready} className="rounded bg-indigo-600 px-3 py-1 text-white disabled:opacity-50">Collect now</button>
          <button onClick={() => { if (confirm("Delete the saved X login (browser profile) from this computer?")) forget.mutate(); }} disabled={!c?.profile} className="rounded border border-slate-300 px-3 py-1 disabled:opacity-50 dark:border-slate-700">Forget my X session</button>
        </div>
      </section>
      <section data-tour="swing-paste" className={card}>
        <h2 className="text-lg font-semibold">3. Paste posts</h2>
        <p className="text-xs text-slate-500">CSV (handle, date and time in IST, text), JSON, or one post below. Old posts you paste are marked retrospective.</p>
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={4} aria-label="Posts to import" placeholder={"alice,2026-03-04 09:10,\"Buy $TCS @ 3450 SL 3400 TGT 3550\"\nbob,2026-03-04 10:05,\"$INFY breakout above 1560 target 1650 sl 1520\""} className={`${input} mt-1 w-full font-mono text-xs`} />
        <button onClick={() => paste.mutate()} disabled={paste.isPending || !text.trim()} className="mt-1 rounded border border-slate-300 px-3 py-1 text-sm dark:border-slate-700">Import</button>
        {paste.error && <p role="alert" className="text-sm text-red-600">{(paste.error as Error).message}</p>}
        {res(paste)}
        <div className="mt-3 grid gap-2 sm:grid-cols-[10rem_12rem_1fr_auto]">
          <input value={handle} onChange={(e) => setHandle(e.target.value)} placeholder="@handle" aria-label="Handle" className={input} />
          <input type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} aria-label="Posted at (India time)" className={input} />
          <input value={body} onChange={(e) => setBody(e.target.value)} placeholder="Post text" aria-label="Post text" className={input} />
          <button onClick={() => one.mutate()} disabled={one.isPending || !handle || !when || !body} className="rounded border border-slate-300 px-3 py-1 text-sm dark:border-slate-700">Add</button>
        </div>
        {one.error && <p role="alert" className="text-sm text-red-600">{(one.error as Error).message}</p>}
        {res(one)}
      </section>
    </div>
  );
}

function View() {
  const qc = useQueryClient();
  const [h, setH] = useState(10);
  const [scoredOnly, setScoredOnly] = useState(false);
  const [shown, setShown] = useState(25);
  const ov = useQuery({ queryKey: ["swov", h], queryFn: () => api.swingOverview(h), retry: false });
  const feed = useQuery({ queryKey: ["swfeed", scoredOnly], queryFn: () => api.swingFeed({ scoredOnly }), retry: false });
  const recompute = useMutation({ mutationFn: api.swingRecompute, onSuccess: () => ["swov", "swfeed"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })) });
  const o = ov.data;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3"><h1 className="text-2xl font-semibold">Swing calls: did the price follow?</h1>
        <span className="rounded bg-violet-600 px-2 py-0.5 text-xs text-white">Evidence about posted calls, not advice</span>
        <label className="ml-auto text-sm">Judge after <select value={h} onChange={(e) => setH(Number(e.target.value))} className={input}>{[3, 5, 10, 20].map((x) => <option key={x} value={x}>{x} sessions</option>)}</select></label></div>
      {o && (
        <section data-tour="swing-summary" className={card}>
          <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-5">
            {([["Accounts", o.counts.authors], ["Posts captured", o.counts.posts], ["Calls found", o.counts.calls], ["Scored", o.counts.scored], ["Retrospective", o.counts.retrospective_calls]] as const).map(([k, v]) => <div key={k}><div className="text-xs text-slate-500">{k}</div><div className="text-xl font-semibold tabular-nums">{v}</div></div>)}
          </div>
          <p className="mt-3 text-sm">{overallText(o.overall, h)}</p>
          {o.crowd.consensus_mean !== undefined && <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">Stocks called by two or more accounts within 3 days: {pctS(o.crowd.consensus_mean)} excess ({o.crowd.consensus_events} events) versus {pctS(o.crowd.solo_mean)} for stocks only one account called ({o.crowd.solo_events} events), p = {o.crowd.p?.toFixed(3)}.</p>}
          {Object.keys(o.by_cap).length > 0 && <p className="mt-1 text-xs text-slate-500">By company size: {Object.entries(o.by_cap).map(([k, v]) => `${k.replace("_", "/")}: ${v.mean_excess !== undefined ? pctS(v.mean_excess) : "too few"} (${v.events} events)`).join(" · ")}.</p>}
        </section>)}
      {ov.error && <p className={`${card} text-sm text-slate-600 dark:text-slate-400`}>{(ov.error as Error).message}</p>}
      <nav aria-label="Sections" className="flex gap-4 border-b border-slate-200 text-sm dark:border-slate-800" data-tour="swing-tabs">
        {NAV.map(([k, label]) => <a key={k} href={`#${k}`} className="-mb-px border-b-2 border-transparent px-1 py-1.5 text-slate-600 hover:text-indigo-600 dark:text-slate-400">{label}</a>)}</nav>

      <section id="accounts" data-tour="swing-accounts" className={`${card} scroll-mt-4`}>
        <h2 className="mb-1 text-lg font-semibold">Accounts</h2>
        <p className="mb-2 text-xs text-slate-500">Ranked by the sceptical estimate (small samples are pulled toward zero). A top rank on a small sample is mostly luck. Calls on illiquid stocks, suspected pumps, options, intraday, and posts captured late are left out and counted. A verdict needs at least {o?.min_events ?? 30} independent calls, and &quot;demonstrated edge&quot; survives correction for testing many accounts at once.</p>
        {o && o.leaderboard.length === 0 && <p className="text-sm text-slate-500">No tracked accounts yet. Capture some posts below.</p>}
        {o && o.leaderboard.length > 0 && (
          <div className="overflow-x-auto"><table className="w-full text-sm tabular-nums"><thead className="text-left text-xs text-slate-500"><tr><th>Account</th><th>Verdict</th><th>Independent calls</th><th title="Average return above what the same stocks did on random days">Excess ({h}d)</th><th>90% range</th><th title="Win rate versus the win rate of random days on the same stocks">Win rate</th><th>Left out</th></tr></thead>
            <tbody>{o.leaderboard.map((a) => (
              <tr key={a.author} className="border-t border-slate-200 dark:border-slate-800">
                <td className="py-1.5"><Link href={`/swing/author/${a.author}`} className="font-medium text-indigo-600 hover:underline dark:text-indigo-300">@{a.author}</Link></td>
                <td><Verdict v={a.verdict} /></td><td>{a.events} <span className="text-xs text-slate-500">of {a.calls}</span></td>
                <td title={a.shrunk_excess !== null ? `Sceptical estimate ${pctS(a.shrunk_excess)}` : ""}>{pctS(a.mean_excess)}</td><td><CiBar lo={a.ci_low} hi={a.ci_high} mean={a.mean_excess} /></td>
                <td>{pct0(a.win_rate)} <span className="text-xs text-slate-500">vs {pct0(a.base_win_rate)}</span></td>
                <td className="text-xs text-slate-500" title={Object.entries(a.excluded).map(([k, v]) => `${v} ${k}`).join(", ")}>{a.calls - a.included}</td></tr>))}</tbody></table></div>)}
      </section>

      <section id="calls" data-tour="swing-feed" className="scroll-mt-4 space-y-2">
        <div className="flex flex-wrap items-center gap-3"><h2 className="text-lg font-semibold">Calls</h2>
          <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={scoredOnly} onChange={(e) => setScoredOnly(e.target.checked)} />only calls already scored</label>
          <button onClick={() => recompute.mutate()} disabled={recompute.isPending} className="rounded border border-slate-300 px-2 py-0.5 text-sm dark:border-slate-700">{recompute.isPending ? "Working…" : "Re-read posts and refresh prices"}</button></div>
        {feed.isLoading && <div className="skeleton h-24" />}
        {feed.data?.length === 0 && <div className={`${card} text-sm`}><b>Nothing captured yet.</b> Install the extension or paste a few posts in the Capture section below to see how it works.</div>}
        {feed.data?.slice(0, shown).map((r) => <CallRow key={r.call_id} r={r} />)}
        {feed.data && feed.data.length > shown && <button onClick={() => setShown((n) => n + 25)} className="rounded border border-slate-300 px-3 py-1 text-sm dark:border-slate-700">Show 25 more ({feed.data.length - shown} left)</button>}
      </section>

      <div id="capture" className="scroll-mt-4"><Capture /></div>

      <section id="how" data-tour="swing-how" className={`${card} scroll-mt-4 space-y-2 text-sm`}>
        <h2 className="text-lg font-semibold">How a call is judged</h2>
        <ol className="list-decimal space-y-1 pl-5">
          <li><b>Reading the post.</b> The app finds the stock (a $cashtag, or a company name with trading words), whether it is bullish or bearish, and any entry, target and stop. Recaps (&quot;booked +12%&quot;), promotions and questions are not calls and are ignored.</li>
          <li><b>Entry.</b> Nobody can trade at the moment a post appears, so the entry is the <b>next market open</b> after the post. Posts during the session count from the next day&apos;s open.</li>
          <li><b>Outcome.</b> Return after 1, 3, 5, 10 and 20 sessions, the best and worst point along the way, and which of the stated target and stop traded first (if both are inside one day it is counted as the stop, to be fair to the sceptic).</li>
          <li><b>Fair comparison.</b> Each result is compared with what the <b>same stock did on random other days</b> and with the market index. A stock that rises steadily makes every caller look good; this removes that.</li>
          <li><b>Luck.</b> You follow many accounts, so some will look great by chance. Several calls on one stock in a week count as one event, results are corrected for the number of accounts, and small samples are shrunk toward zero.</li>
          <li><b>Honest capture.</b> Posts saved long after they were written are <b>retrospective</b> and cannot prove skill. Only posts captured live count toward verdicts.</li>
          <li><b>Small caps.</b> Thin stocks can be pushed around by a few buyers. Calls on illiquid stocks, suspected pump patterns and calls that could not have been bought (locked at the circuit) are excluded and shown separately.</li>
        </ol>
        <p className="text-xs text-slate-500">Expect most accounts to show &quot;insufficient sample&quot; or &quot;no demonstrated edge&quot;. That is a normal and useful result. Nothing here is a recommendation; many people who post calls are not SEBI-registered advisers.</p>
      </section>
    </div>
  );
}

export default function Page() { return <Suspense fallback={<div className="skeleton h-96" />}><View /></Suspense>; }

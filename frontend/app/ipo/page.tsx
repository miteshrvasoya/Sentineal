"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { Suspense, useMemo, useState } from "react";
import { Scatter, Spark } from "@/components/IpoCharts";
import { api, type IpoCorr, type IpoRow, type IpoStudy, type IpoTercile } from "@/lib/api";
import { inr, pct0, pctS, tone } from "@/lib/format";

const card = "rounded-lg border border-slate-200 p-4 dark:border-slate-800";
const input = "rounded border border-slate-300 bg-white px-2 py-1 text-sm dark:border-slate-700 dark:bg-slate-900";
const btn = "rounded border border-slate-300 px-3 py-1 text-sm disabled:opacity-50 dark:border-slate-700";
const NAV = [["now", "Open and upcoming"], ["study", "Does buzz matter?"], ["past", "Past IPOs"], ["data", "Data"], ["how", "How to read this"]] as const;
const STATUS: Record<string, string> = { upcoming: "bg-sky-600", open: "bg-green-600", closed: "bg-amber-600", listed: "bg-slate-500" };
const when = (d: string | null) => (d ? new Date(d + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "?");

function NowCard({ r }: { r: IpoRow }) {
  return (
    <Link href={`/ipo/${r.id}`} className={`${card} block hover:border-indigo-400`}>
      <div className="flex items-start justify-between gap-2"><h3 className="font-semibold leading-tight">{r.name.replace(/ (Limited|Ltd\.?)$/i, "")}</h3><span className={`shrink-0 rounded px-1.5 py-0.5 text-xs text-white ${STATUS[r.status]}`}>{r.status === "closed" ? "awaiting listing" : r.status}</span></div>
      <p className="text-xs text-slate-500">{r.segment === "sme" ? "SME" : "Mainboard"} · opens {when(r.open_date)} · closes {when(r.close_date)}{r.listing_date ? ` · lists ${when(r.listing_date)}` : ""}</p>
      <div className="mt-2 grid grid-cols-3 gap-2 text-sm tabular-nums">
        <div><div className="text-xs text-slate-500">Price</div>{r.price_lo && r.price_hi && r.price_lo !== r.price_hi ? `${inr(r.price_lo)}–${inr(r.price_hi)}` : inr(r.price_hi)}</div>
        <div><div className="text-xs text-slate-500" title="Grey market premium: what the unofficial market pays above the issue price, per share">GMP</div>{r.gmp_final === null ? "none yet" : <span className={tone(r.gmp_final)}>{inr(r.gmp_final)} <span className="text-xs">({pctS(r.gmp_pct, 0)})</span></span>}</div>
        <div><div className="text-xs text-slate-500">Subscribed</div>{r.subscription ? `${r.subscription.toFixed(1)}x` : "n/a"}</div>
      </div>
      <div className="mt-2 flex items-center justify-between text-xs text-slate-500"><Spark v={r.gmp_series ?? []} /><span>{r.news_n} news · {r.posts_n} posts</span></div>
    </Link>);
}

function corrText(c: IpoCorr | undefined) {
  if (!c || c.rho === null) return <span className="text-slate-500">n={c?.n ?? 0}: too few</span>;
  return <span title={c.ci ? `90% range ${c.ci[0].toFixed(2)} to ${c.ci[1].toFixed(2)}` : ""}>{c.rho >= 0 ? "+" : ""}{c.rho.toFixed(2)} <span className="text-xs text-slate-500">(n={c.n}{c.enough ? "" : ", too few"})</span></span>;
}

function Terciles({ rows, title }: { rows: IpoTercile[]; title: string }) {
  if (!rows.length) return null;
  const f = (v: { mean: number; median: number } | null) => (v ? <span title={`median ${pctS(v.median)}`}>{pctS(v.mean)}</span> : "n/a");
  return (
    <div className="overflow-x-auto"><table className="w-full text-sm tabular-nums"><caption className="pb-1 text-left text-xs font-medium text-slate-500">{title}</caption>
      <thead className="text-left text-xs text-slate-500"><tr><th>Group</th><th>IPOs</th><th>Listing gain</th><th>After 20 sessions</th><th>Now vs listing</th></tr></thead>
      <tbody>{rows.map((t) => <tr key={t.group} className="border-t border-slate-200 dark:border-slate-800"><td className="py-1">{t.group}</td><td>{t.n}</td><td className={tone(t.listing_gain?.mean)}>{f(t.listing_gain)}</td><td className={tone(t.after_20?.mean)}>{f(t.after_20)}</td><td className={tone(t.now_vs_listing?.mean)}>{f(t.now_vs_listing)}</td></tr>)}</tbody></table></div>);
}

function Study({ s, seg, setSeg }: { s: IpoStudy | undefined; seg: string; setSeg: (v: string) => void }) {
  const pts = s?.points ?? [];
  const mk = (xf: (p: IpoStudy["points"][number]) => number | null) => pts.flatMap((p) => { const x = xf(p); return x === null || x === undefined ? [] : [{ id: p.id, name: p.name, x, y: p.listing_gain }]; });
  return (
    <section id="study" data-tour="ipo-study" className={`${card} scroll-mt-4 space-y-3`}>
      <div className="flex flex-wrap items-center gap-3"><h2 className="text-lg font-semibold">Does buzz and GMP predict the listing?</h2>
        <label className="ml-auto text-sm">Show <select value={seg} onChange={(e) => setSeg(e.target.value)} className={input}><option value="all">all IPOs</option><option value="mainboard">mainboard only</option><option value="sme">SME only</option></select></label></div>
      {!s || s.summary.listed === 0 ? <p className="text-sm text-slate-600 dark:text-slate-400">Nothing to study yet. Use <b>Update IPOs</b> and <b>Fill history</b> in the Data section: the study needs listed IPOs with their prices.</p> : <>
        <p className="text-sm">Of {s.summary.listed} listed IPOs, {pct0(s.summary.share_listed_above_issue)} opened above their issue price; the average listing gain was {pctS(s.summary.mean_listing_gain)} (typical, the median: {pctS(s.summary.median_listing_gain)}). Coverage: GMP known for {s.summary.with_gmp}, news or posts for {s.summary.with_buzz}, subscription for {s.summary.with_subscription}.</p>
        <ul className="space-y-1 text-sm">{["gmp", "subscription", "buzz", "buzz_after"].map((k) => <li key={k} className="rounded bg-slate-50 p-2 dark:bg-slate-900">{s.sentences[k]}</li>)}</ul>
        <div className="grid gap-3 sm:grid-cols-3">
          <Scatter pts={mk((p) => p.gmp_pct)} xl="last GMP before listing (% of price)" yl="listing gain" diag label="GMP vs listing gain (dotted line: a perfect forecast)" />
          <Scatter pts={mk((p) => (p.buzz > 0 ? p.buzz : null))} xl="news + posts before listing" yl="listing gain" logX label="Buzz vs listing gain" />
          <Scatter pts={mk((p) => p.subscription)} xl="times subscribed" yl="listing gain" logX label="Subscription vs listing gain" />
        </div>
        <p className="text-xs text-slate-500">Rank correlation with the listing gain (−1 to +1; 0 means no link): GMP {corrText(s.correlations.gmp)} · subscription {corrText(s.correlations.subscription)} · buzz {corrText(s.correlations.buzz)} · news tone {corrText(s.correlations.news_sentiment)} · post tone {corrText(s.correlations.posts_sentiment)}. With fewer than {s.min_n} IPOs a number is not shown as a finding.</p>
        {s.gmp_accuracy.n > 0 && <p className="text-sm">How good was the GMP? On {s.gmp_accuracy.n} IPOs it was off by a typical {pct0(s.gmp_accuracy.median_abs_error)} of the issue price, and it got the direction (above or below the issue price) right {pct0(s.gmp_accuracy.direction_hit)} of the time. On average IPOs listed {pctS(s.gmp_accuracy.mean_error)} {s.gmp_accuracy.mean_error !== null && s.gmp_accuracy.mean_error < 0 ? "below" : "above"} what the GMP implied.</p>}
        <div className="grid gap-4 md:grid-cols-3"><Terciles rows={s.by_buzz} title="Split by amount of buzz" /><Terciles rows={s.by_gmp} title="Split by last GMP" /><Terciles rows={s.by_subscription} title="Split by subscription" /></div>
      </>}
    </section>);
}

type SortKey = "listing_date" | "gmp_pct" | "subscription" | "buzz" | "listing_gain" | "after_20" | "now_vs_listing" | "now_return";
function Past({ rows }: { rows: IpoRow[] }) {
  const [q, setQ] = useState("");
  const [seg, setSeg] = useState("all");
  const [sort, setSort] = useState<SortKey>("listing_date");
  const [shown, setShown] = useState(40);
  const list = useMemo(() => {
    const f = rows.filter((r) => (seg === "all" || r.segment === seg) && r.name.toLowerCase().includes(q.toLowerCase()));
    return [...f].sort((a, b) => sort === "listing_date" ? (b.listing_date ?? "").localeCompare(a.listing_date ?? "") : ((b[sort] ?? -1e9) as number) - ((a[sort] ?? -1e9) as number));
  }, [rows, q, seg, sort]);
  const th = (k: SortKey, label: string, tip?: string) => <th><button onClick={() => setSort(k)} title={tip} className={`text-left ${sort === k ? "font-semibold text-indigo-600 dark:text-indigo-300" : ""}`}>{label}{sort === k ? " ↓" : ""}</button></th>;
  return (
    <section id="past" data-tour="ipo-past" className={`${card} scroll-mt-4`}>
      <div className="mb-2 flex flex-wrap items-center gap-3"><h2 className="text-lg font-semibold">Past IPOs ({list.length})</h2>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by name" aria-label="Filter IPOs by name" className={`${input} ml-auto`} />
        <select value={seg} onChange={(e) => setSeg(e.target.value)} aria-label="Segment" className={input}><option value="all">all</option><option value="mainboard">mainboard</option><option value="sme">SME</option></select></div>
      {rows.length === 0 ? <p className="text-sm text-slate-500">No past IPOs loaded yet. Press <b>Update IPOs</b> then <b>Fill history</b> in the Data section.</p> : (
        <div className="overflow-x-auto"><table className="w-full text-sm tabular-nums"><thead className="text-left text-xs text-slate-500"><tr><th>IPO</th>{th("listing_date", "Listed")}<th>Issue</th>{th("gmp_pct", "Last GMP", "Grey market premium just before listing, as % of the issue price")}{th("subscription", "Subscribed")}{th("buzz", "Buzz", "News articles + posts from 3 weeks before the issue until listing")}{th("listing_gain", "Listing gain", "Listing-day open versus issue price")}{th("after_20", "+20 sessions", "Close 20 sessions after listing versus the listing open")}{th("now_vs_listing", "Now vs listing")}{th("now_return", "Now vs issue")}</tr></thead>
          <tbody>{list.slice(0, shown).map((r) => (
            <tr key={r.id} className="border-t border-slate-200 dark:border-slate-800">
              <td className="py-1.5"><Link href={`/ipo/${r.id}`} className="font-medium text-indigo-600 hover:underline dark:text-indigo-300">{r.name.replace(/ (Limited|Ltd\.?)$/i, "")}</Link>{r.segment === "sme" && <span className="ml-1 rounded bg-slate-200 px-1 text-xs dark:bg-slate-800">SME</span>}</td>
              <td>{when(r.listing_date)}</td><td>{inr(r.issue_price)}</td><td className={tone(r.gmp_pct)}>{r.gmp_pct === null ? "n/a" : pctS(r.gmp_pct, 0)}</td><td>{r.subscription ? `${r.subscription.toFixed(1)}x` : "n/a"}</td>
              <td>{r.has_buzz_data ? <span title={`${r.news_n} news, ${r.posts_n} posts`}>{r.buzz}</span> : "n/a"}</td>
              <td className={tone(r.listing_gain)} title={r.listing_source ?? ""}>{pctS(r.listing_gain)}</td><td className={tone(r.after_20)}>{pctS(r.after_20)}</td><td className={tone(r.now_vs_listing)}>{pctS(r.now_vs_listing)}</td><td className={tone(r.now_return)}>{pctS(r.now_return)}</td></tr>))}</tbody></table></div>)}
      {list.length > shown && <button onClick={() => setShown((n) => n + 40)} className={`${btn} mt-2`}>Show 40 more ({list.length - shown} left)</button>}
    </section>);
}

function Data({ cov, x, xEnabled }: { cov: { ipos: number; listed: number; linked: number; with_prices: number; with_gmp: number; with_news: number; with_posts: number; posts: number; news: number; gmp_readings: number } | undefined; x: { node: boolean; playwright: boolean; login_marker: string | null; ready: boolean; allowed_now: boolean; pause_reason: string; needs_login: boolean } | undefined; xEnabled: boolean }) {
  const qc = useQueryClient();
  const refresh = () => ["ipoov", "ipostudy"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const [gmpText, setGmpText] = useState("");
  const [postText, setPostText] = useState("");
  const sync = useMutation({ mutationFn: api.ipoSync, onSuccess: refresh });
  const [bf, setBf] = useState<{ remaining: number; log: string } | null>(null);
  const backfill = useMutation({
    mutationFn: async () => { let r = await api.ipoBackfill(); for (let i = 0; i < 40 && !r.done && r.news_fetched + r.prices_added > 0; i++) { setBf({ remaining: r.remaining_news + r.remaining_prices, log: `${r.remaining_news} news and ${r.remaining_prices} price histories left…` }); refresh(); r = await api.ipoBackfill(); } return r; },
    onSuccess: (r) => { setBf({ remaining: r.remaining_news + r.remaining_prices, log: r.done ? "Done." : `Paused with ${r.remaining_news} news and ${r.remaining_prices} price histories left (a site may be limiting requests). Run again later.` }); refresh(); },
  });
  const check = useMutation({ mutationFn: api.ipoCheck });
  const gmp = useMutation({ mutationFn: () => api.ipoGmp({ text: gmpText }), onSuccess: () => { setGmpText(""); refresh(); } });
  const posts = useMutation({ mutationFn: () => api.ipoPosts({ source: "csv", text: postText }), onSuccess: () => { setPostText(""); refresh(); } });
  const xrun = useMutation({ mutationFn: api.ipoCollect, onSuccess: () => setTimeout(refresh, 3000) });
  const rep = (r: { source: string; ok: boolean; rows: number; error?: string }[]) => r.map((s) => <li key={s.source + s.rows}>{s.ok ? "✓" : "✗"} {s.source}: {s.ok ? `${s.rows} rows read` : s.error}</li>);
  return (
    <section id="data" data-tour="ipo-data" className={`${card} scroll-mt-4 space-y-4`}>
      <h2 className="text-lg font-semibold">Data: where it comes from and how to add more</h2>
      {cov && <p className="text-sm text-slate-600 dark:text-slate-400">{cov.ipos} IPOs known, {cov.listed} listed in the period; {cov.linked} linked to a stock, {cov.with_prices} with prices, {cov.with_gmp} with a GMP, {cov.with_news} with news and {cov.with_posts} with posts. Stored: {cov.gmp_readings} GMP readings, {cov.news} news articles, {cov.posts} posts.</p>}
      <div className="flex flex-wrap gap-2"><button onClick={() => sync.mutate()} disabled={sync.isPending} className="rounded bg-indigo-600 px-3 py-1 text-sm text-white disabled:opacity-50">{sync.isPending ? "Reading websites…" : "Update IPOs and GMP"}</button>
        <button onClick={() => backfill.mutate()} disabled={backfill.isPending} className={btn}>{backfill.isPending ? "Filling…" : "Fill history (prices and news)"}</button>
        <button onClick={() => check.mutate()} disabled={check.isPending} className={btn}>Test the websites</button></div>
      {sync.data && <ul className="text-xs text-slate-600 dark:text-slate-400">{rep(sync.data.lists.report)}{rep(sync.data.gmp.report)}<li>{sync.data.lists.new + sync.data.gmp.new_ipos} new IPOs, {sync.data.gmp.readings} GMP readings today, {sync.data.linked} stocks linked.</li></ul>}
      {check.data && <ul className="text-xs text-slate-600 dark:text-slate-400">{rep(check.data.list)}{rep(check.data.gmp)}</ul>}
      {sync.error && <p role="alert" className="text-sm text-red-600">{(sync.error as Error).message}</p>}
      {bf && <p role="status" className="text-xs text-slate-600 dark:text-slate-400">{bf.log}</p>}
      <p className="text-xs text-slate-500">If a website shows ✗, its layout probably changed or it blocked the request. Fix its address in <code>config/ipo_sources.yaml</code>, or add the GMP and posts by hand below. Nothing is guessed. GMP is only kept going forward (one reading a day) unless you paste history or posts that state it.</p>

      <div data-tour="ipo-x" className="rounded border border-slate-200 p-3 text-sm dark:border-slate-800">
        <h3 className="font-semibold">Posts on X about IPOs</h3>
        <p className="text-xs text-slate-600 dark:text-slate-400"><b>Easiest:</b> with the Chrome extension on, just open an X search such as <code>Alpha Foods IPO GMP</code> (Latest tab) and scroll. Posts on search pages are sent to this page automatically; only posts about IPOs it knows are kept. <b>Hands-off:</b> the logged-in browser from the Swing page can search for one IPO at a time (open IPOs first, then recent, then older history) when <code>IPO_X_ENABLED=true</code> is in <code>.env</code>. It shares one safety budget with the swing collector and stops at the first block. As with swing, use a secondary account: X&apos;s terms forbid automation.</p>
        {x && <p className="mt-1 text-xs">{x.ready || x.login_marker ? "✓" : "✗"} Browser login {x.login_marker ? "found" : "missing (run make swing-login)"} · {xEnabled ? "✓ scheduled searches on" : "scheduled searches off"}{!x.allowed_now && x.pause_reason ? ` · ${x.pause_reason}` : ""}</p>}
        <button onClick={() => xrun.mutate()} disabled={xrun.isPending || !x?.login_marker} className={`${btn} mt-1`}>Search X for the next IPO now</button>
        {xrun.data && <span role="status" className="ml-2 text-xs text-slate-600 dark:text-slate-400">{String(xrun.data.message ?? (xrun.data.ok ? `${xrun.data.ipo}: ${xrun.data.new ?? 0} new posts` : "stopped"))}</span>}
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        <div><h3 className="text-sm font-semibold">Paste GMP history</h3><p className="text-xs text-slate-500">One reading per line: IPO name, date, GMP in rupees.</p>
          <textarea value={gmpText} onChange={(e) => setGmpText(e.target.value)} rows={3} aria-label="GMP lines" placeholder={"Alpha Foods, 2026-01-05, 20\nAlpha Foods, 2026-01-06, 28"} className={`${input} w-full font-mono text-xs`} />
          <button onClick={() => gmp.mutate()} disabled={gmp.isPending || !gmpText.trim()} className={btn}>Add GMP</button>{gmp.data && <span role="status" className="ml-2 text-xs text-green-700 dark:text-green-400">{gmp.data.added} added</span>}
          {gmp.error && <p role="alert" className="text-xs text-red-600">{(gmp.error as Error).message}</p>}</div>
        <div><h3 className="text-sm font-semibold">Paste posts</h3><p className="text-xs text-slate-500">CSV: handle, date and time (IST), text. Posts that are not about a known IPO are ignored.</p>
          <textarea value={postText} onChange={(e) => setPostText(e.target.value)} rows={3} aria-label="Posts to import" placeholder={'trader1,2026-01-07 09:10,"Alpha Foods IPO GMP Rs 30, subscribed 5x"'} className={`${input} w-full font-mono text-xs`} />
          <button onClick={() => posts.mutate()} disabled={posts.isPending || !postText.trim()} className={btn}>Import</button>{posts.data && <span role="status" className="ml-2 text-xs text-green-700 dark:text-green-400">{posts.data.new} new, {posts.data.not_about_an_ipo} not about an IPO</span>}
          {posts.error && <p role="alert" className="text-xs text-red-600">{(posts.error as Error).message}</p>}</div>
      </div>
    </section>);
}

function View() {
  const [seg, setSeg] = useState("all");
  const ov = useQuery({ queryKey: ["ipoov"], queryFn: () => api.ipoOverview(2), retry: false });
  const study = useQuery({ queryKey: ["ipostudy", seg], queryFn: () => api.ipoStudy(2, seg), retry: false });
  const o = ov.data;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3"><h1 className="text-2xl font-semibold">IPOs: GMP, buzz and what happened next</h1>
        <span className="rounded bg-violet-600 px-2 py-0.5 text-xs text-white">Personal research, not advice</span></div>
      <p className="text-sm text-slate-600 dark:text-slate-400">The <b>GMP</b> (grey market premium) is an unofficial price people pay for IPO shares before they list. It is a rumour, not a guarantee. This page keeps the GMP and the online buzz for every IPO, then checks what really happened at listing and afterwards.</p>
      <nav aria-label="Sections" className="flex flex-wrap gap-4 border-b border-slate-200 text-sm dark:border-slate-800">{NAV.map(([k, l]) => <a key={k} href={`#${k}`} className="-mb-px border-b-2 border-transparent px-1 py-1.5 text-slate-600 hover:text-indigo-600 dark:text-slate-400">{l}</a>)}</nav>
      {ov.error && <p className={`${card} text-sm`}>{(ov.error as Error).message}</p>}
      <section id="now" data-tour="ipo-now" className="scroll-mt-4 space-y-2"><h2 className="text-lg font-semibold">Open and upcoming</h2>
        {ov.isLoading && <div className="skeleton h-28" />}
        {o && o.current.length === 0 && <div className={`${card} text-sm`}><b>No open or upcoming IPOs stored.</b> Press <b>Update IPOs and GMP</b> in the Data section to read the calendar.</div>}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{o?.current.map((r) => <NowCard key={r.id} r={r} />)}</div></section>
      <Study s={study.data} seg={seg} setSeg={setSeg} />
      <Past rows={o?.listed ?? []} />
      <Data cov={o?.coverage} x={o?.x} xEnabled={!!o?.x_enabled} />
      <section id="how" data-tour="ipo-how" className={`${card} scroll-mt-4 space-y-2 text-sm`}>
        <h2 className="text-lg font-semibold">How to read this</h2>
        <ol className="list-decimal space-y-1 pl-5">
          <li><b>Listing gain</b> = the share&apos;s opening price on listing day compared with the issue price. It is what an applicant who got shares and sold at the open would have made, before costs and tax.</li>
          <li><b>GMP</b> is quoted in rupees per share and shown here also as % of the issue price. The &quot;last GMP&quot; is the final reading <i>before</i> listing: later readings are not a forecast any more.</li>
          <li><b>Buzz</b> is the number of news articles and X posts about the IPO from three weeks before it opened until listing day. News tone and post tone are rough word-based scores, not understanding.</li>
          <li><b>After listing</b> numbers start from the listing-day open, not the issue price, because that is the first price you could have bought at without a lucky allotment.</li>
          <li><b>Correlation is not cause.</b> A great business in a hot market tends to be both talked about and to list well. A link in the data does not mean buzz moves the price, and with few IPOs (under {study.data?.min_n ?? 12}) the page says &quot;too few&quot; instead of a number.</li>
          <li><b>Gaps in the data</b> are shown as n/a, never filled in. GMP and posts for old IPOs exist only if a website or X search provided them or you pasted them.</li>
        </ol>
        <p className="text-xs text-slate-500">Grey-market trading is unofficial and unregulated in India, and GMP figures on websites can be promoted or wrong. Everything here is for your own learning and research.</p>
      </section>
    </div>);
}

export default function Page() { return <Suspense fallback={<div className="skeleton h-96" />}><View /></Suspense>; }

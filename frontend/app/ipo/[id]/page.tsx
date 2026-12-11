"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense, useState } from "react";
import { GmpBuzzChart, GmpTable, SinceListingChart, SubscriptionPanel } from "@/components/IpoCharts";
import Term from "@/components/Term";
import { api } from "@/lib/api";
import { inr, pctS, tone } from "@/lib/format";

const card = "rounded-lg border border-slate-200 p-4 dark:border-slate-800";
const input = "rounded border border-slate-300 bg-white px-2 py-1 text-sm dark:border-slate-700 dark:bg-slate-900";
const btn = "rounded border border-slate-300 px-3 py-1 text-sm disabled:opacity-50 dark:border-slate-700";
const when = (t: number) => new Date(t * 1000).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "2-digit" });
const tone3 = (s: number) => (s > 0.15 ? "text-green-700 dark:text-green-400" : s < -0.15 ? "text-red-600 dark:text-red-400" : "text-slate-500");
const fmtN = (v: number | null | undefined, d = 1) => (v === null || v === undefined || !Number.isFinite(v) ? "n/a" : v.toFixed(d));

function Fact({ k, v, tip, cls = "" }: { k: React.ReactNode; v: React.ReactNode; tip?: string; cls?: string }) {
  return <div title={tip}><div className="text-xs text-slate-500">{k}</div><div className={`text-lg font-semibold tabular-nums ${cls}`}>{v}</div></div>;
}

function View() {
  const id = Number(useParams().id);
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["ipo", id], queryFn: () => api.ipo(id), retry: false });
  const [sym, setSym] = useState("");
  const [g, setG] = useState("");
  const [gd, setGd] = useState("");
  const [paste, setPaste] = useState("");
  const [more, setMore] = useState(false);
  const done = () => { qc.invalidateQueries({ queryKey: ["ipo", id] }); qc.invalidateQueries({ queryKey: ["ipoov"] }); };
  const refresh = useMutation({ mutationFn: () => api.ipoRefresh(id), onSuccess: done });
  const link = useMutation({ mutationFn: () => api.ipoPatch(id, { symbol: sym }), onSuccess: () => { setSym(""); done(); refresh.mutate(); } });
  const addG = useMutation({ mutationFn: () => api.ipoGmp({ ipo_id: id, gmp: Number(g), day: gd || undefined }), onSuccess: () => { setG(""); done(); } });
  const [sr, setSr] = useState({ retail: "", nii: "", qib: "", total: "" });
  const addS = useMutation({ mutationFn: () => api.ipoSub({ ipo_id: id, ...Object.fromEntries(Object.entries(sr).filter(([, v]) => v !== "").map(([k, v]) => [k, Number(v)])) }), onSuccess: () => { setSr({ retail: "", nii: "", qib: "", total: "" }); done(); } });
  const addP = useMutation({ mutationFn: () => api.ipoPosts({ source: "csv", text: paste, ipo_id: id }), onSuccess: () => { setPaste(""); done(); } });
  if (q.isLoading) return <div className="skeleton h-96" />;
  if (q.error || !q.data) return <p className={card}>{(q.error as Error)?.message ?? "Not found."} <Link href="/ipo" className="text-indigo-600 underline">Back to IPOs</Link></p>;
  const d = q.data, r = d.ipo;
  const listed = r.status === "listed";
  const piot = d.fundamentals?.piotroski;
  const score = piot && typeof piot === "object" && "score" in piot ? (piot as { score: number }).score : null;
  return (
    <div className="space-y-4">
      <div><Link href="/ipo" className="text-sm text-indigo-600 hover:underline dark:text-indigo-300">← All IPOs</Link>
        <h1 className="text-2xl font-semibold">{r.name} <span className="rounded bg-slate-500 px-2 py-0.5 align-middle text-xs font-normal text-white">{r.status === "closed" ? "awaiting listing" : r.status}</span> {r.segment === "sme" && <span className="rounded bg-slate-200 px-1.5 py-0.5 align-middle text-xs font-normal dark:bg-slate-800">SME</span>}</h1>
        <p className="text-xs text-slate-500">Opens {r.open_date ?? "?"} · closes {r.close_date ?? "?"} · lists {r.listing_date ?? "not known yet"}{r.lot_size ? ` · lot of ${r.lot_size} shares` : ""}{r.size_cr ? ` · issue size ₹${r.size_cr.toLocaleString("en-IN")} Cr` : ""} · data from {d.sources.join(", ") || "manual entry"}</p></div>

      <section className={`${card} grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6`} data-tour="ipo-facts">
        <Fact k="Issue price" v={r.price_lo && r.price_hi && r.price_lo !== r.price_hi ? `${inr(r.price_lo)}–${inr(r.price_hi)}` : inr(r.price_hi)} />
        <Fact k={<Term k="gmp">GMP (last)</Term>} v={r.gmp_final === null ? "n/a" : `${inr(r.gmp_final)} (${pctS(r.gmp_pct, 0)})`} cls={tone(r.gmp_final)} tip="Last reading before listing" />
        <Fact k="GMP implied listing" v={r.gmp_estimated_listing ? inr(r.gmp_estimated_listing) : "n/a"} />
        <Fact k={<Term k="subscription">Subscribed</Term>} v={r.subscription ? `${fmtN(r.subscription)}x` : "n/a"} tip={r.sub_retail || r.sub_nii || r.sub_qib ? `Retail ${fmtN(r.sub_retail)}x · NII ${fmtN(r.sub_nii)}x · QIB ${fmtN(r.sub_qib)}x` : undefined} />
        <Fact k={<Term k="listinggain">Listing gain</Term>} v={listed ? pctS(r.listing_gain) : "not listed"} cls={tone(r.listing_gain)} tip={r.listing_open ? `Opened at ${inr(r.listing_open, 2)} (${r.listing_source})` : undefined} />
        <Fact k="Now vs issue" v={listed ? pctS(r.now_return) : "n/a"} cls={tone(r.now_return)} tip={r.now ? `Last close ${inr(r.now, 2)}` : undefined} />
      </section>

      <section className={card} data-tour="ipo-gmp-chart"><h2 className="mb-1 text-lg font-semibold">GMP and buzz, day by day</h2>
        <p className="mb-1 text-xs text-slate-500">Green line: the GMP readings (several sources are combined by their middle value each day). Bars: how many posts and news articles appeared that day. Does the buzz rise first, or the GMP?</p>
        <GmpBuzzChart d={d} />
        <div className="mt-3 grid gap-3 border-t border-slate-200 pt-3 text-sm dark:border-slate-800 sm:grid-cols-2">
          <div><div className="text-xs font-medium text-slate-500">Add a GMP reading by hand</div>
            <div className="mt-1 flex flex-wrap gap-2"><input type="number" value={g} onChange={(e) => setG(e.target.value)} placeholder="₹ per share" aria-label="GMP in rupees" className={`${input} w-28`} /><input type="date" value={gd} onChange={(e) => setGd(e.target.value)} aria-label="Date (blank: today)" className={input} /><button onClick={() => addG.mutate()} disabled={addG.isPending || g === ""} className={btn}>Add</button></div>
            {addG.error && <p role="alert" className="text-xs text-red-600">{(addG.error as Error).message}</p>}</div>
          <div><div className="text-xs font-medium text-slate-500">Paste posts about this IPO (CSV: handle, date time, text)</div>
            <div className="mt-1 flex gap-2"><input value={paste} onChange={(e) => setPaste(e.target.value)} aria-label="Posts CSV" placeholder='user,2026-01-07 09:10,"GMP Rs 30 today"' className={`${input} min-w-0 flex-1 font-mono text-xs`} /><button onClick={() => addP.mutate()} disabled={addP.isPending || !paste.trim()} className={btn}>Import</button></div>
            {addP.data && <p role="status" className="text-xs text-green-700 dark:text-green-400">{addP.data.new} new posts</p>}</div></div>
      </section>

      <section className={card} data-tour="ipo-gmp-data"><h2 className="mb-1 text-lg font-semibold">GMP data</h2>
        <p className="mb-2 text-xs text-slate-500">Every reading we hold, day by day: the combined value, how far the websites disagreed, and the listing price the premium implies (issue price + GMP). The grey market is unofficial; treat all of it as a rumour.</p>
        <GmpTable d={d} /></section>

      <section className={card} data-tour="ipo-subscription"><h2 className="mb-1 text-lg font-semibold"><Term k="subscription">Subscription</Term> by investor group</h2>
        <SubscriptionPanel d={d} />
        <div className="mt-3 border-t border-slate-200 pt-3 dark:border-slate-800">
          <div className="text-xs font-medium text-slate-500">Add today&apos;s numbers by hand (times subscribed, leave blank what you do not know)</div>
          <div className="mt-1 flex flex-wrap gap-2 text-sm">
            {(["retail", "nii", "qib", "total"] as const).map((k) => <input key={k} type="number" value={sr[k]} onChange={(e) => setSr({ ...sr, [k]: e.target.value })} placeholder={k === "total" ? "overall" : k.toUpperCase() === "RETAIL" ? "retail" : k.toUpperCase()} aria-label={`${k} times subscribed`} className={`${input} w-24`} />)}
            <button onClick={() => addS.mutate()} disabled={addS.isPending || Object.values(sr).every((v) => v === "")} className={btn}>Add</button></div>
          {addS.error && <p role="alert" className="text-xs text-red-600">{(addS.error as Error).message}</p>}</div>
      </section>

      <section className={card} data-tour="ipo-price"><div className="flex flex-wrap items-center gap-3"><h2 className="text-lg font-semibold">Price since listing</h2>
        {r.symbol ? <Link href={`/s/${r.symbol}`} className="text-sm text-indigo-600 hover:underline dark:text-indigo-300">{r.symbol}: open the full stock page →</Link> : <span className="text-sm text-amber-700 dark:text-amber-400">Stock not linked yet.</span>}
        <button onClick={() => refresh.mutate()} disabled={refresh.isPending} className={`${btn} ml-auto`}>{refresh.isPending ? "Fetching…" : "Refresh data"}</button></div>
        {!r.symbol && <div className="mt-1 flex gap-2 text-sm"><input value={sym} onChange={(e) => setSym(e.target.value)} placeholder="NSE symbol, e.g. ALPHAFOOD" aria-label="NSE symbol" className={input} /><button onClick={() => link.mutate()} disabled={!sym.trim() || link.isPending} className={btn}>Link</button></div>}
        <SinceListingChart d={d} />
        {listed && r.sessions > 0 && <p className="text-xs tabular-nums text-slate-600 dark:text-slate-400">Day 1 close {pctS(r.day1_gain)} · after 5 sessions {pctS(r.after_5)} · 20 sessions {pctS(r.after_20)} · 60 sessions {pctS(r.after_60)} (the last three measured from the listing open) · best {pctS(r.peak_return)} · worst {pctS(r.trough_return)} versus the issue price.</p>}
        {Object.keys(refresh.data ?? {}).length > 0 && <p className="text-xs text-slate-500">{JSON.stringify(refresh.data)}</p>}
      </section>

      {d.fundamentals && (
        <section className={card} data-tour="ipo-fund"><h2 className="text-lg font-semibold">The company today</h2>
          <div className="mt-1 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4 lg:grid-cols-6">
            {([["P/E", d.fundamentals.ratios.pe], ["Return on equity", d.fundamentals.ratios.roe, true], ["Debt / equity", d.fundamentals.ratios.debt_equity], ["Net margin", d.fundamentals.ratios.net_margin, true], ["Revenue growth", d.fundamentals.ratios.revenue_growth, true], ["Profit growth", d.fundamentals.ratios.earnings_growth, true]] as [string, number | null, boolean?][]).map(([k, v, p]) =>
              <Fact key={k} k={k} v={v === null || v === undefined ? "n/a" : p ? pctS(v) : fmtN(v)} />)}</div>
          <p className="mt-1 text-xs text-slate-500">{score !== null ? `Financial health score ${score} of 9. ` : ""}Sector: {d.fundamentals.sector || "unknown"}. Figures are the latest available ({d.fundamentals.stale_days} days old), not the numbers in the IPO prospectus. <Link href={`/s/${r.symbol}/fundamentals`} className="text-indigo-600 underline dark:text-indigo-300">Full fundamentals</Link></p></section>)}
      {!d.fundamentals && r.symbol && <p className={`${card} text-sm text-slate-600 dark:text-slate-400`}>Company fundamentals are not loaded. Press <b>Refresh data</b> above.</p>}

      <div className="grid gap-4 lg:grid-cols-2">
        <section className={card} data-tour="ipo-news"><h2 className="text-lg font-semibold">News ({r.news_n} before listing)</h2>
          {d.news.length === 0 ? <p className="text-sm text-slate-500">No news stored yet. Refresh data to fetch it.</p> : <ul className="mt-1 space-y-1.5 text-sm">{d.news.map((n, i) => <li key={i}><a href={n.url} target="_blank" rel="noreferrer noopener" className="hover:underline">{n.title}</a> <span className="text-xs text-slate-500">{n.source} · {when(n.published_at)}</span> <span className={`text-xs ${tone3(n.sentiment)}`}>{n.sentiment > 0.15 ? "positive" : n.sentiment < -0.15 ? "negative" : "neutral"}</span></li>)}</ul>}</section>
        <section className={card} data-tour="ipo-posts"><h2 className="text-lg font-semibold">Posts ({r.posts_n} before listing)</h2>
          {d.posts.length === 0 ? <p className="text-sm text-slate-500">No posts stored yet. Scroll an X search for this IPO with the Chrome extension on, or paste some above.</p> : <ul className="mt-1 space-y-2 text-sm">{d.posts.slice(0, more ? 60 : 12).map((p, i) => <li key={i}><span className="text-xs text-slate-500">@{p.handle} · {when(p.posted_at)}{p.gmp !== null ? ` · says GMP ${inr(p.gmp)}` : ""}</span><br />{p.url ? <a href={p.url} target="_blank" rel="noreferrer noopener" className="hover:underline">{p.text}</a> : p.text}</li>)}</ul>}
          {d.posts.length > 12 && !more && <button onClick={() => setMore(true)} className={`${btn} mt-2`}>Show all {d.posts.length} stored</button>}</section>
      </div>
      <p className="text-xs text-slate-500">News and post tone scores are rough word-based estimates. GMP is an unofficial rumour. Personal research only, not advice.</p>
    </div>);
}

export default function Page() { return <Suspense fallback={<div className="skeleton h-96" />}><View /></Suspense>; }

"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import StockImpact from "@/components/StockImpact";
import { api } from "@/lib/api";

const card = "rounded-lg border border-slate-200 p-4 dark:border-slate-800";
const btn = "rounded border border-slate-300 px-3 py-1 text-sm disabled:opacity-50 dark:border-slate-700";
const ago = (t: number | null) => { if (!t) return "never"; const m = Math.round((Date.now() / 1000 - t) / 60); return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`; };

export default function Page() {
  const qc = useQueryClient();
  const [days, setDays] = useState(3);
  const q = useQuery({ queryKey: ["pulse", days], queryFn: () => api.pulse(days), retry: false });
  const refresh = useMutation({ mutationFn: () => api.pulseRefresh(true), onSuccess: () => qc.invalidateQueries({ queryKey: ["pulse"] }) });
  const d = q.data;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">News impact</h1>
        <button onClick={() => refresh.mutate()} disabled={refresh.isPending} data-tour="pulse-refresh" className={btn}>{refresh.isPending ? "Reading the news…" : "Read the latest news"}</button>
        <label className="text-sm">Look back <select value={days} onChange={(e) => setDays(Number(e.target.value))} className="rounded border border-slate-300 bg-white px-1 py-0.5 dark:border-slate-700 dark:bg-slate-900" aria-label="Days of news">{[1, 3, 7, 14].map((x) => <option key={x} value={x}>{x} day{x > 1 ? "s" : ""}</option>)}</select></label>
        {d && <span className="text-xs text-slate-500">{d.n_articles} headlines · last read {ago(d.last_fetch)}</span>}
      </div>
      <p className="text-sm text-slate-600 dark:text-slate-400">Headlines about the economy, the world and the market are sorted into themes (a trade deal, oil prices, interest rates…). Each theme is linked to the kinds of companies it usually affects, so you can see who may benefit or be hurt, including your own stocks. It is a rule of thumb, not a forecast.</p>
      {refresh.data?.skipped && <p role="status" className="text-sm text-slate-500">{refresh.data.message}</p>}
      {refresh.data && !refresh.data.skipped && <p role="status" className="text-sm text-green-700 dark:text-green-400">{refresh.data.new} new headlines, {refresh.data.with_themes} matched a theme{refresh.data.errors ? `, ${refresh.data.errors} searches failed` : ""}.</p>}
      {q.isLoading && <div className="skeleton h-40" />}
      {q.error && <p role="alert" className="text-sm text-red-600">{(q.error as Error).message}</p>}
      {d && d.n_articles === 0 && <p className={card}>No headlines yet. Press <b>Read the latest news</b> (it searches Google News, which is free and needs no key). With the scheduler on, it repeats every hour.</p>}
      {d && d.mine.length > 0 && (
        <section className={card} data-tour="pulse-mine"><h2 className="mb-2 text-lg font-semibold">Affecting your stocks and watch list</h2>
          <div className="grid gap-2 lg:grid-cols-2">{d.mine.map((s) => <StockImpact key={s.symbol} s={s} open={d.mine.length <= 3} />)}</div></section>)}
      {d && d.drivers.length > 0 && (
        <section className={card} data-tour="pulse-themes"><h2 className="mb-2 text-lg font-semibold">What is in the news</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {d.drivers.map((x) => (
              <div key={x.id} className="rounded border border-slate-200 p-3 text-sm dark:border-slate-800">
                <div className="flex items-center justify-between gap-2"><b>{x.label}</b>
                  <span className={`text-xs font-semibold ${x.net > 0.15 ? "text-green-700 dark:text-green-400" : x.net < -0.15 ? "text-red-600 dark:text-red-400" : "text-slate-500"}`}>{x.read} · {x.n} headline{x.n > 1 ? "s" : ""}</span></div>
                <p className="text-xs text-slate-500">{x.why}</p>
                <ul className="mt-1 space-y-0.5 text-xs">{x.headlines.map((h) => <li key={h.url} className="truncate"><span className={h.dir > 0 ? "text-green-700 dark:text-green-400" : "text-red-600 dark:text-red-400"}>{h.dir > 0 ? "▲" : "▼"}</span> <a href={h.url} target="_blank" rel="noreferrer noopener" className="hover:underline">{h.title}</a> <span className="text-slate-500">· {h.source}</span></li>)}</ul>
              </div>))}
          </div></section>)}
      {d && (d.benefit.length > 0 || d.hurt.length > 0) && (
        <section className="grid gap-4 lg:grid-cols-2" data-tour="pulse-stocks">
          <div className={card}><h2 className="mb-2 text-lg font-semibold text-green-700 dark:text-green-400">May benefit</h2><div className="space-y-2">{d.benefit.map((s) => <StockImpact key={s.symbol} s={s} />)}{d.benefit.length === 0 && <p className="text-sm text-slate-500">Nothing stands out.</p>}</div></div>
          <div className={card}><h2 className="mb-2 text-lg font-semibold text-red-600 dark:text-red-400">May be hurt</h2><div className="space-y-2">{d.hurt.map((s) => <StockImpact key={s.symbol} s={s} />)}{d.hurt.length === 0 && <p className="text-sm text-slate-500">Nothing stands out.</p>}</div></div>
        </section>)}
      {d && d.articles.length > 0 && (
        <details className={card}><summary className="cursor-pointer font-semibold">All headlines read ({d.articles.length} latest)</summary>
          <ul className="mt-2 space-y-1 text-sm">{d.articles.map((a) => <li key={a.url}><a href={a.url} target="_blank" rel="noreferrer noopener" className="hover:underline">{a.title}</a> <span className="text-xs text-slate-500">· {a.source}{a.drivers.length ? ` · ${a.drivers.map((x) => x.label).join(", ")}` : " · no theme matched"}</span></li>)}</ul></details>)}
      <section className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200" data-tour="pulse-how">
        <b>How to read this.</b> The link between a theme and a kind of company is written by hand in <code>config/impact.yaml</code> (you can edit it), from sector and business traits. Only about {d?.stocks_scored ?? "a few hundred"} well-known companies are mapped; others are not scored. Tone comes from a sentiment model and can be wrong. Prices may have already moved on the news. Treat each card as a question to look into, never as advice.
      </section>
    </div>
  );
}

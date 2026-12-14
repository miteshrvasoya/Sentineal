"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useRef } from "react";
import StockImpact from "@/components/StockImpact";
import { api } from "@/lib/api";
import { inr, inrShort, pctS, tone } from "@/lib/format";

const card = "rounded-lg border border-slate-200 p-4 dark:border-slate-800";
const stepStyle = { todo: "border-indigo-500 bg-indigo-50 dark:bg-indigo-950/40", fix: "border-red-500 bg-red-50 dark:bg-red-950/40", look: "border-amber-500 bg-amber-50 dark:bg-amber-950/40", info: "border-slate-300 bg-slate-50 dark:border-slate-700 dark:bg-slate-900", ok: "border-green-500 bg-green-50 dark:bg-green-950/40" } as const;
const stepIcon = { todo: "➕", fix: "🛠️", look: "👀", info: "ℹ️", ok: "✅" } as const;
const KEY = "ql-auto-refresh";

export default function Page() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["today"], queryFn: api.today, retry: false });
  const refresh = useMutation({ mutationFn: api.refreshAll, onSuccess: () => qc.invalidateQueries() });
  const tried = useRef(false);
  const d = q.data;
  // Out-of-date data is brought up to date once when you open this page (at most every 20 minutes), so you never have to know which button to press.
  useEffect(() => {
    if (!d || tried.current || !d.fresh.stale) return;
    tried.current = true;
    try { const last = Number(sessionStorage.getItem(KEY) ?? 0); if (Date.now() - last < 20 * 60_000) return; sessionStorage.setItem(KEY, String(Date.now())); } catch { /* storage blocked: still refresh once */ }
    refresh.mutate();
  }, [d]); // eslint-disable-line react-hooks/exhaustive-deps
  const f = d?.fresh;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">Today</h1>
        <button onClick={() => refresh.mutate()} disabled={refresh.isPending} data-tour="today-refresh" className="rounded border border-slate-300 px-3 py-1 text-sm disabled:opacity-50 dark:border-slate-700">{refresh.isPending ? "Updating…" : "Update now"}</button>
        {f && <span className={`text-xs ${f.stale ? "text-amber-600" : "text-slate-500"}`} data-tour="today-fresh">Prices as of {f.prices_as_of ?? "never"}{f.prices_stale ? " (out of date)" : ""} · news read {f.news_ago} · IPOs {f.ipo_ago}</span>}
        {d && <span className="rounded bg-slate-500 px-2 py-0.5 text-xs text-white">{d.market.open ? "market open" : "market closed"}</span>}
      </div>
      {q.isLoading && <div className="skeleton h-40" />}
      {q.error && <p role="alert" className="text-sm text-red-600">{(q.error as Error).message}. Is the backend running? Start it with <code>make dev</code>.</p>}
      {refresh.isError && <p role="alert" className="text-sm text-red-600">Update failed: {(refresh.error as Error).message}</p>}
      {d && (
        <>
          <p className="text-lg" data-tour="today-headline">{d.headline}</p>
          <section aria-label="What to do next" data-tour="today-steps" className="grid gap-2 md:grid-cols-2">
            {d.steps.map((s, i) => (
              <Link key={i} href={s.href} className={`block rounded-lg border-l-4 p-3 text-sm hover:opacity-90 ${stepStyle[s.level]}`}>
                <div className="font-medium">{stepIcon[s.level]} {s.title}</div><div className="text-slate-600 dark:text-slate-400">{s.text}</div>
              </Link>))}
          </section>
          {!d.empty && (
            <section className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-tour="today-money">
              <div className={card}><div className="text-xs text-slate-500">Worth today</div><div className="text-2xl font-semibold tabular-nums">{inrShort(d.summary.value)}</div></div>
              <div className={card}><div className="text-xs text-slate-500">Today</div><div className={`text-2xl font-semibold tabular-nums ${tone(d.summary.day_change)}`}>{d.summary.day_change >= 0 ? "+" : ""}{inr(d.summary.day_change)}</div><div className={`text-xs ${tone(d.summary.day_change)}`}>{d.summary.day_change_pct === null ? "" : pctS(d.summary.day_change_pct)}</div></div>
              <div className={card}><div className="text-xs text-slate-500">Profit or loss so far</div><div className={`text-2xl font-semibold tabular-nums ${tone(d.summary.pl)}`}>{d.summary.pl >= 0 ? "+" : ""}{inrShort(d.summary.pl)}</div><div className={`text-xs ${tone(d.summary.pl)}`}>{d.summary.pl_pct === null ? "" : pctS(d.summary.pl_pct)}</div></div>
              <div className={card}><div className="mb-1 text-xs text-slate-500">Biggest moves today</div>{d.movers.length === 0 ? <div className="text-sm text-slate-500">None yet</div> : d.movers.map((m) => <div key={m.symbol} className="flex justify-between text-sm"><Link href={`/s/${m.symbol}`} className="text-indigo-600 hover:underline dark:text-indigo-300">{m.symbol}</Link><span className={`tabular-nums ${tone(m.day_change)}`}>{m.day_change >= 0 ? "+" : ""}{inr(m.day_change)}</span></div>)}</div>
            </section>)}
          {d.news.length > 0 && (
            <section className={card} data-tour="today-news"><div className="mb-2 flex items-center"><h2 className="text-base font-semibold">News that may affect your stocks</h2><Link href="/pulse" className="ml-auto text-sm text-indigo-600 hover:underline dark:text-indigo-300">All news impact →</Link></div>
              <div className="grid gap-2 lg:grid-cols-2">{d.news.map((s) => <StockImpact key={s.symbol} s={s} />)}</div></section>)}
          {d.ipos.length > 0 && (
            <section className={card} data-tour="today-ipos"><div className="mb-2 flex items-center"><h2 className="text-base font-semibold">IPOs open or coming</h2><Link href="/ipo" className="ml-auto text-sm text-indigo-600 hover:underline dark:text-indigo-300">All IPOs →</Link></div>
              <ul className="space-y-1 text-sm">{d.ipos.map((i) => <li key={i.id}><Link href={`/ipo/${i.id}`} className="font-medium text-indigo-600 hover:underline dark:text-indigo-300">{i.name}</Link> <span className="text-xs text-slate-500">{i.status === "open" ? `open, closes ${i.close_date ?? "?"}` : `opens ${i.open_date ?? "soon"}`}{i.price_hi ? ` · up to ${inr(i.price_hi)}` : ""}{i.gmp !== null ? ` · GMP ${inr(i.gmp)}` : ""}{i.sub_total ? ` · subscribed ${i.sub_total.toFixed(1)}x` : ""}</span></li>)}</ul></section>)}
          {d.setup.problems > 0 && <p className="text-sm text-slate-500" data-tour="today-setup">{d.setup.problems} setup item{d.setup.problems > 1 ? "s need" : " needs"} attention. <Link href="/setup" className="text-indigo-600 underline dark:text-indigo-300">Open the setup check</Link>.</p>}
          {d.setup.problems === 0 && <p className="text-xs text-slate-500"><Link href="/setup" className="underline">Setup check</Link>: everything needed is working.</p>}
        </>)}
      <p className="text-xs text-slate-500">Educational tool, not investment advice. Figures come from free public sources and can be delayed or wrong.</p>
    </div>
  );
}

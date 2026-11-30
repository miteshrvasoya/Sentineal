"use client";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense } from "react";
import SymbolTabs from "@/components/SymbolTabs";
import { CallRow } from "@/components/SwingParts";
import { api } from "@/lib/api";
import { pctS } from "@/lib/format";

function View() {
  const symbol = decodeURIComponent(String(useParams().symbol)).toUpperCase();
  const q = useQuery({ queryKey: ["swstock", symbol], queryFn: () => api.swingStock(symbol) });
  const d = q.data;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3"><h1 className="text-2xl font-semibold">{symbol}</h1><span className="rounded bg-violet-600 px-2 py-0.5 text-xs text-white">Calls from tracked accounts</span></div>
      <SymbolTabs />
      {q.isLoading && <div className="skeleton h-24" />}
      {d && d.mentions.length === 0 && <p className="rounded-lg border border-slate-200 p-4 text-sm dark:border-slate-800">No tracked account has called {symbol} yet. Capture posts on the <Link href="/swing" className="text-indigo-600 underline dark:text-indigo-300">Swing</Link> page.</p>}
      {d && d.mentions.length > 0 && (
        <>
          <p className="text-sm">{d.mentions.length} calls from {d.authors} account{d.authors === 1 ? "" : "s"}; {d.recent_7d} in the last 7 days.{d.n_scored > 0 && <> Across the {d.n_scored} already scored, the average result was {pctS(d.mean_excess)} versus random days on this stock (tiny samples mean very little).</>}</p>
          <div className="space-y-2">{d.mentions.map((m) => <CallRow key={m.call_id} r={m} />)}</div>
        </>)}
      <p className="text-xs text-slate-500">Evidence about what posted calls did afterwards. Not advice, and not an endorsement of anyone who posts.</p>
    </div>
  );
}

export default function Page() { return <Suspense fallback={<div className="skeleton h-96" />}><View /></Suspense>; }

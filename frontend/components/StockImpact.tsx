"use client";
import Link from "next/link";
import type { PulseStock } from "@/lib/api";

export default function StockImpact({ s, open = false }: { s: PulseStock; open?: boolean }) {
  const good = s.score > 0;
  return (
    <details open={open} className="rounded border border-slate-200 p-2 text-sm dark:border-slate-800">
      <summary className="flex cursor-pointer flex-wrap items-center gap-2">
        <Link href={`/s/${s.symbol}`} className="font-medium text-indigo-600 hover:underline dark:text-indigo-300" onClick={(e) => e.stopPropagation()}>{s.symbol}</Link>
        <span className="truncate text-xs text-slate-500">{s.name}</span>
        {s.owned && <span className="rounded bg-sky-100 px-1 text-[10px] text-sky-800 dark:bg-sky-950 dark:text-sky-300">you own</span>}
        {!s.owned && s.watched && <span className="rounded bg-slate-200 px-1 text-[10px] dark:bg-slate-800">watching</span>}
        <span className={`ml-auto whitespace-nowrap text-xs font-semibold ${good ? "text-green-700 dark:text-green-400" : "text-red-600 dark:text-red-400"}`}>{good ? "▲" : "▼"} {s.label}</span>
      </summary>
      <ul className="mt-2 space-y-2">
        {s.why.map((w) => (
          <li key={w.driver} className="text-xs">
            <b>{w.label}</b> <span className="text-slate-500">({w.read})</span>: {w.contribution > 0 ? "helps" : "hurts"} because {w.because || "of its business"}.
            <div className="text-slate-500">{w.rule}</div>
            {w.headline && <a href={w.headline.url} target="_blank" rel="noreferrer noopener" className="block truncate text-indigo-600 hover:underline dark:text-indigo-300">“{w.headline.title}” · {w.headline.source}</a>}
          </li>))}
      </ul>
    </details>
  );
}

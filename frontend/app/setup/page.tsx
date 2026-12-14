"use client";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";

const icon = { ok: "✅", warn: "⚠️", fail: "❌" } as const;
const border = { ok: "border-green-500", warn: "border-amber-500", fail: "border-red-500" } as const;

export default function Page() {
  const q = useQuery({ queryKey: ["setup"], queryFn: api.setupCheck, retry: false, refetchInterval: 15000 });
  const d = q.data;
  const required = d?.checks.filter((c) => !c.optional) ?? [], optional = d?.checks.filter((c) => c.optional) ?? [];
  const row = (c: NonNullable<typeof d>["checks"][number]) => (
    <li key={c.id} className={`rounded-lg border-l-4 p-3 text-sm ${border[c.status]} bg-white dark:bg-slate-900`}>
      <div className="font-medium">{icon[c.status]} {c.title}</div><div className="text-slate-600 dark:text-slate-400">{c.message}</div>
      {c.fix && <div className="mt-1 text-xs"><b>What to do:</b> {c.fix}</div>}
    </li>);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3"><h1 className="text-2xl font-semibold">Setup check</h1><Link href="/today" className="text-sm text-indigo-600 hover:underline dark:text-indigo-300">← Today</Link></div>
      <p className="text-sm text-slate-600 dark:text-slate-400">A plain list of what is working and what is not. This page re-checks itself every 15 seconds, so fix an item and watch it turn green.</p>
      {q.isLoading && <div className="skeleton h-40" />}
      {q.error && <p role="alert" className="text-sm text-red-600">{(q.error as Error).message}. The backend is not reachable: start it with <code>make dev</code> and keep that window open.</p>}
      {d && (
        <>
          <p className="text-lg" data-tour="setup-summary">{d.problems === 0 ? "Everything the app needs is working." : `${d.problems} thing${d.problems > 1 ? "s" : ""} to fix.`}{d.optional_missing > 0 ? ` ${d.optional_missing} optional extra${d.optional_missing > 1 ? "s are" : " is"} not set up.` : ""}</p>
          <section data-tour="setup-required"><h2 className="mb-2 text-lg font-semibold">Needed</h2><ul className="grid gap-2 md:grid-cols-2">{required.map(row)}</ul></section>
          <section data-tour="setup-optional"><h2 className="mb-2 text-lg font-semibold">Optional extras</h2><ul className="grid gap-2 md:grid-cols-2">{optional.map(row)}</ul></section>
          <p className="text-xs text-slate-500">Settings live in the <code>.env</code> file in the project folder (copy <code>.env.example</code> if you have none). Restart <code>make dev</code> after changing it. Keys stay on this computer.</p>
        </>)}
    </div>
  );
}

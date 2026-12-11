"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, type Portfolio } from "@/lib/api";
import { setMember } from "@/lib/member";
import { inrShort, pctS, tone } from "@/lib/format";

const input = "rounded border border-slate-300 bg-white px-2 py-1 text-sm dark:border-slate-700 dark:bg-slate-900";

/** Pick whose investments you are looking at: everyone in the family added together, or one person. Add people here. */
export default function FamilyBar({ member, p }: { member: number | null; p?: Portfolio }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["members"], queryFn: api.members, retry: false });
  const [adding, setAdding] = useState(false);
  const [name, setName] = useState("");
  const [key, setKey] = useState("");
  const ms = q.data ?? [];
  useEffect(() => { if (member !== null && ms.length && !ms.some((m) => m.id === member)) setMember(null); }, [ms, member]);
  const all = () => qc.invalidateQueries();
  const add = useMutation({ mutationFn: () => api.memberAdd(name, key), onSuccess: (m) => { setName(""); setKey(""); setAdding(false); all(); setMember(m.id); } });
  const del = useMutation({ mutationFn: (id: number) => api.memberDelete(id), onSuccess: () => { setMember(null); all(); } });
  const cur = ms.find((m) => m.id === member);
  const tab = (on: boolean) => `rounded-full border px-3 py-1 text-sm ${on ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-300 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"}`;
  return (
    <section data-tour="family-bar" aria-label="Family members" className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium">Whose investments?</span>
        {ms.length > 1 && <button onClick={() => setMember(null)} aria-pressed={member === null} className={tab(member === null)}>Everyone</button>}
        {ms.map((m) => <button key={m.id} onClick={() => setMember(m.id)} aria-pressed={member === m.id} className={tab(member === m.id || ms.length === 1)}>{m.name}</button>)}
        <button onClick={() => setAdding(!adding)} className="rounded-full border border-dashed border-slate-400 px-3 py-1 text-sm text-slate-600 dark:text-slate-300">+ Add a family member</button>
      </div>
      {adding && (
        <form onSubmit={(e) => { e.preventDefault(); add.mutate(); }} className="mt-2 space-y-1">
          <div className="flex flex-wrap items-end gap-2">
            <label className="text-sm"><div className="text-xs text-slate-500">Name</div><input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Dad" className={`${input} w-36`} required /></label>
            <label className="text-sm"><div className="text-xs text-slate-500">Angel One key word (optional)</div><input value={key} onChange={(e) => setKey(e.target.value)} placeholder="e.g. DAD" className={`${input} w-36`} /></label>
            <button disabled={add.isPending || !name.trim()} className="rounded bg-indigo-600 px-3 py-1 text-sm text-white disabled:opacity-50">Add</button>
          </div>
          <p className="text-xs text-slate-500">If they use Angel One too, put their keys in the <code>.env</code> file as <code>ANGEL_{key.trim().toUpperCase() || "DAD"}_API_KEY</code>, <code>_CLIENT_CODE</code>, <code>_PIN</code> and <code>_TOTP_SECRET</code>. Their keys stay on this computer, just like yours. Otherwise add their trades by hand below.</p>
          {add.error && <p role="alert" className="text-xs text-red-600">{(add.error as Error).message}</p>}
        </form>)}
      {member === null && ms.length > 1 && p?.members && p.members.length > 1 && (
        <div className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {p.members.map((m) => (
            <button key={m.id} onClick={() => setMember(m.id)} className="rounded border border-slate-200 p-2 text-left text-sm hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-900">
              <div className="flex justify-between"><b>{m.name}</b><span className="text-xs text-slate-500">{m.share === null ? "" : `${(m.share * 100).toFixed(0)}% of the family`}</span></div>
              <div className="tabular-nums">{inrShort(m.value)} <span className={`text-xs ${tone(m.pl)}`}>{m.pl_pct === null ? "" : pctS(m.pl_pct)}</span></div>
              <div className="text-xs text-slate-500">{m.holdings} stock{m.holdings === 1 ? "" : "s"}</div>
            </button>))}
        </div>)}
      {cur && cur.id !== 1 && (
        <p className="mt-2 text-xs text-slate-500">Showing {cur.name} only. {cur.angel_configured ? "Angel One keys found." : cur.env_key ? `Angel One keys missing in .env (${cur.needs.join(", ")}).` : "No Angel One keys: add their trades below."}{" "}
          <button onClick={() => { if (confirm(`Remove ${cur.name} and all ${cur.transactions} trades recorded for them? This cannot be undone.`)) del.mutate(cur.id); }} className="text-red-600 underline">Remove {cur.name}</button></p>)}
    </section>
  );
}

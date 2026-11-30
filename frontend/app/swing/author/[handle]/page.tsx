"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { Suspense, useState } from "react";
import InteractiveChart from "@/components/InteractiveChart";
import { CallRow, CiBar, Verdict } from "@/components/SwingParts";
import { api } from "@/lib/api";
import { pct0, pctS } from "@/lib/format";

const card = "rounded-lg border border-slate-200 p-4 dark:border-slate-800";

function View() {
  const handle = decodeURIComponent(String(useParams().handle));
  const router = useRouter();
  const qc = useQueryClient();
  const [h] = useState(10);
  const q = useQuery({ queryKey: ["swauthor", handle, h], queryFn: () => api.swingAuthor(handle, h), retry: false });
  const track = useMutation({ mutationFn: (t: boolean) => api.swingTrack(handle, t), onSuccess: () => qc.invalidateQueries({ queryKey: ["swauthor"] }) });
  const del = useMutation({ mutationFn: () => api.swingDelete(handle), onSuccess: () => router.push("/swing") });
  const a = q.data, r = a?.report;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3"><h1 className="text-2xl font-semibold">@{handle}</h1>{a?.display_name && <span className="text-slate-500">{a.display_name}</span>}{r && <Verdict v={r.verdict} />}
        <Link href="/swing" className="ml-auto text-sm text-indigo-600 underline dark:text-indigo-300">All accounts</Link></div>
      {q.error && <p className={`${card} text-sm`}>{(q.error as Error).message}</p>}
      {a && r && (
        <>
          <section data-tour="swing-author" className={card}>
            <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              <div><div className="text-xs text-slate-500">Independent calls counted</div><div className="text-xl font-semibold tabular-nums">{r.events}</div><div className="text-xs text-slate-500">of {r.calls} calls, {a.posts} posts</div></div>
              <div><div className="text-xs text-slate-500">Average excess after {h} sessions</div><div className="text-xl font-semibold tabular-nums">{pctS(r.mean_excess)}</div><CiBar lo={r.ci_low} hi={r.ci_high} mean={r.mean_excess} /></div>
              <div><div className="text-xs text-slate-500">Win rate</div><div className="text-xl font-semibold tabular-nums">{pct0(r.win_rate)}</div><div className="text-xs text-slate-500">random days on the same stocks: {pct0(r.base_win_rate)}</div></div>
              <div><div className="text-xs text-slate-500">Sceptical estimate</div><div className="text-xl font-semibold tabular-nums">{pctS(r.shrunk_excess)}</div><div className="text-xs text-slate-500">small samples pulled toward zero</div></div>
            </div>
            {r.verdict === "insufficient sample" && <p className="mt-2 text-sm text-amber-700 dark:text-amber-400">Only {r.events} independent calls so far; at least 30 are needed before anything can be said. Early results like these are mostly luck.</p>}
            {r.target_rate !== undefined && <p className="mt-2 text-sm">Of calls with a stated target and stop: target reached first {pct0(r.target_rate)}, stop hit first {pct0(r.stop_rate)}; average trade result {pctS(r.mean_trade_return)}.</p>}
            {r.earlier_excess !== undefined && <p className="mt-1 text-sm">Earlier half {pctS(r.earlier_excess)}, recent half {pctS(r.recent_excess)}{r.recent_excess! < r.earlier_excess! - 0.01 ? ": getting worse" : ""}.</p>}
            {Object.keys(r.excluded).length > 0 && <p className="mt-1 text-xs text-slate-500">Left out of the numbers: {Object.entries(r.excluded).map(([k, v]) => `${v} ${k}`).join(", ")}.</p>}
            <p className="mt-1 text-xs text-slate-500">Kinds of posts captured: {Object.entries(a.kinds).map(([k, v]) => `${v} ${k}`).join(", ")}. Recaps and promotions are never counted as calls.</p>
          </section>
          {a.curve.length > 1 && (
            <section className={card}><h2 className="mb-1 font-semibold">Running total of excess return, call by call</h2>
              <InteractiveChart series={[{ name: "Cumulative excess", color: "#6366f1", area: true, points: a.curve }]} fmt={(v) => `${(v * 100).toFixed(0)}%`} label="Cumulative excess return" valueName="Excess" />
              <p className="text-xs text-slate-500">Each step is one independent call&apos;s return minus what the same stock did on random days. A line that drifts up steadily would be skill; one that wanders around zero is chance.</p></section>)}
        </>)}
      {a && (
        <section className="space-y-2"><h2 className="font-semibold">Calls</h2>{a.calls.map((c) => <CallRow key={c.call_id} r={c} showAuthor={false} />)}{a.calls.length === 0 && <p className="text-sm text-slate-500">No calls extracted.</p>}</section>)}
      {a && (
        <section className={`${card} flex flex-wrap items-center gap-3 text-sm`}><span>Tracking: <b>{a.tracked ? "yes" : "no"}</b></span>
          <button onClick={() => track.mutate(!a.tracked)} className="rounded border border-slate-300 px-2 py-0.5 dark:border-slate-700">{a.tracked ? "Stop tracking (hide from the leaderboard)" : "Track again"}</button>
          <button onClick={() => { if (confirm(`Delete everything stored about @${handle}?`)) del.mutate(); }} className="rounded border border-red-300 px-2 py-0.5 text-red-700 dark:border-red-800 dark:text-red-400">Delete all data about this account</button></section>)}
    </div>
  );
}

export default function Page() { return <Suspense fallback={<div className="skeleton h-96" />}><View /></Suspense>; }

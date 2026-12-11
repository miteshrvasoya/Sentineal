"use client";
// Shows every background job (collectors, syncs, refreshes, scheduled runs) with a progress bar, so you always know something started.
import { useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Job } from "@/lib/api";

export default function ActivityTray() {
  const qc = useQueryClient();
  const seen = useRef<Record<string, string>>({});
  const q = useQuery({
    queryKey: ["jobs-active"],
    queryFn: () => api.jobsActive(),
    refetchInterval: (query) => ((query.state.data?.length ?? 0) > 0 ? 1500 : 3000),
    retry: false,
  });
  const jobs = q.data ?? [];
  // when a job finishes, refresh the data on screen so results appear without a manual reload
  useEffect(() => {
    let finished = false;
    for (const j of jobs) {
      if (seen.current[j.id] === "running" && j.status !== "running" && j.status !== "queued") finished = true;
      seen.current[j.id] = j.status;
    }
    if (finished) qc.invalidateQueries({ predicate: (x) => x.queryKey[0] !== "jobs-active" });
  }, [jobs, qc]);
  if (jobs.length === 0) return null;
  return (
    <div role="status" aria-live="polite" data-tour="activity-tray"
      className="fixed bottom-12 right-3 z-40 w-80 max-w-[calc(100vw-1.5rem)] space-y-2 rounded border border-slate-300 bg-white p-3 text-xs shadow-lg dark:border-slate-700 dark:bg-slate-900">
      <div className="font-semibold">Working in the background</div>
      {jobs.map((j) => <Row key={j.id} j={j} />)}
    </div>
  );
}

function Row({ j }: { j: Job }) {
  const running = j.status === "running" || j.status === "queued";
  const failed = j.status === "failed";
  const pct = Math.round((j.progress ?? 0) * (j.progress <= 1 ? 100 : 1));
  const indeterminate = running && pct <= 0;
  return (
    <div>
      <div className="flex items-center justify-between gap-2">
        <span className="truncate">{j.label ?? j.kind}{j.symbol ? ` · ${j.symbol}` : ""}</span>
        <span className={failed ? "text-red-600" : running ? "text-slate-500" : "text-emerald-600"}>
          {failed ? "failed" : running ? (indeterminate ? "started" : `${pct}%`) : "done ✓"}
        </span>
      </div>
      <div className="mt-1 h-1.5 overflow-hidden rounded bg-slate-200 dark:bg-slate-700" role="progressbar"
        aria-valuemin={0} aria-valuemax={100} aria-valuenow={indeterminate ? undefined : running ? pct : 100}>
        <div className={`h-full rounded ${failed ? "bg-red-500" : running ? "bg-indigo-500" : "bg-emerald-500"} ${indeterminate ? "w-1/3 animate-pulse" : ""}`}
          style={indeterminate ? undefined : { width: `${running ? pct : 100}%` }} />
      </div>
      {(j.detail || (failed && j.error)) && <div className="mt-0.5 text-slate-500">{failed ? j.error : j.detail}</div>}
    </div>
  );
}

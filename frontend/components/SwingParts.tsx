"use client";
import Link from "next/link";
import type { SwingFeedRow } from "@/lib/api";
import { inr, pctS, tone } from "@/lib/format";

export const VERDICT_STYLE: Record<string, string> = {
  "demonstrated edge": "bg-green-600 text-white",
  "no demonstrated edge": "bg-slate-500 text-white",
  "insufficient sample": "bg-amber-500 text-white",
  "worse than chance": "bg-red-600 text-white",
};
export const Verdict = ({ v }: { v: string }) => <span className={`whitespace-nowrap rounded px-1.5 py-0.5 text-xs ${VERDICT_STYLE[v] ?? "bg-slate-400 text-white"}`}>{v}</span>;

const FLAG_TEXT: Record<string, [string, string]> = {
  pump_suspect: ["pump suspect", "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300"],
  liquidity_low: ["illiquid", "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"],
  intraday: ["intraday", "bg-slate-200 dark:bg-slate-800"],
  index_call: ["index", "bg-slate-200 dark:bg-slate-800"],
  fno_call: ["options/futures", "bg-slate-200 dark:bg-slate-800"],
  chased_a_move: ["posted after a big move", "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300"],
  name_match_only: ["stock guessed from name", "bg-slate-200 dark:bg-slate-800"],
  levels_inconsistent: ["levels do not add up", "bg-slate-200 dark:bg-slate-800"],
  levels_implausible: ["levels look like a typo", "bg-slate-200 dark:bg-slate-800"],
  ambiguous_bar: ["target and stop in one day", "bg-slate-200 dark:bg-slate-800"],
  running: ["still running", "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300"],
};

export const ago = (t: number) => {
  const m = Math.round((Date.now() / 1000 - t) / 60);
  return m < 60 ? `${Math.max(m, 1)} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`;
};

function state(r: SwingFeedRow): { text: string; cls: string } {
  switch (r.status) {
    case "ok": {
      const bits = [`Entered ${inr(r.entry_px ?? null, 2)} on ${r.entry_date}`, r.last_close ? `now ${inr(r.last_close, 2)} (${pctS(r.pnl)})` : "", r.sessions && r.window ? `session ${Math.min(r.sessions, r.window)} of ${r.window}` : ""];
      if (r.hit === "target") bits.push(`target reached on day ${r.days_to_hit}`);
      else if (r.hit === "stop") bits.push(`stop hit on day ${r.days_to_hit}`);
      else if (r.target || r.stop) bits.push("neither level reached yet");
      return { text: bits.filter(Boolean).join(" · "), cls: tone(r.pnl) };
    }
    case "pending": return { text: "Waiting for prices to be fetched", cls: "text-slate-500" };
    case "too_recent": return { text: "Too recent: the entry open has not traded yet", cls: "text-slate-500" };
    case "not_filled": return { text: "Price never reached the stated entry, so this call was not filled", cls: "text-slate-500" };
    case "unfillable": return { text: "Locked at the circuit at the open: it could not have been bought", cls: "text-amber-600" };
    case "no_prices": return { text: "No price history available for this stock", cls: "text-amber-600" };
    default: return { text: r.status, cls: "text-slate-500" };
  }
}

export function CallRow({ r, showAuthor = true }: { r: SwingFeedRow; showAuthor?: boolean }) {
  const st = state(r);
  const lv = [r.entry_lo != null ? `Entry ${r.entry_lo === r.entry_hi ? r.entry_lo : `${r.entry_lo}-${r.entry_hi}`}` : "", r.target != null ? `Target ${r.target}` : "", r.stop != null ? `Stop ${r.stop}` : ""].filter(Boolean);
  return (
    <article className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        {showAuthor && <Link href={`/swing/author/${r.author}`} className="font-medium text-indigo-600 hover:underline dark:text-indigo-300">@{r.author}</Link>}
        <span className="text-xs text-slate-500">{ago(r.posted_at)}</span>
        <Link href={`/s/${r.symbol}`} className="font-semibold hover:underline">{r.symbol}</Link>
        <span className={`rounded px-1.5 py-0.5 text-xs text-white ${r.direction === "bull" ? "bg-green-600" : r.direction === "bear" ? "bg-red-600" : "bg-slate-400"}`}>{r.direction === "bull" ? "Bullish" : r.direction === "bear" ? "Bearish" : "No view"}</span>
        {r.owned && <span className="rounded bg-sky-100 px-1.5 py-0.5 text-xs text-sky-800 dark:bg-sky-950 dark:text-sky-300">you own this</span>}
        {r.retrospective && <span title="Captured long after it was posted, so it cannot prove skill (you may have saved only the winners)" className="rounded bg-slate-200 px-1.5 py-0.5 text-xs dark:bg-slate-800">retrospective</span>}
        {r.flags.filter((f) => FLAG_TEXT[f]).map((f) => <span key={f} className={`rounded px-1.5 py-0.5 text-xs ${FLAG_TEXT[f][1]}`}>{FLAG_TEXT[f][0]}</span>)}
        {r.url && <a href={r.url} target="_blank" rel="noreferrer" className="ml-auto text-xs text-slate-500 underline">open post</a>}
      </div>
      <p className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-700 dark:text-slate-300">{r.text}</p>
      {lv.length > 0 && <p className="mt-1 text-xs text-slate-500">Read from the post: {lv.join(" · ")}</p>}
      <p className={`mt-1 text-sm ${st.cls}`}>{st.text}</p>
      {r.excluded_because && r.status === "ok" && <p className="mt-0.5 text-xs text-slate-500">Not counted in the statistics: {r.excluded_because}.</p>}
    </article>
  );
}

/** 90% range of an account's excess return around zero. */
export function CiBar({ lo, hi, mean, scale = 0.08 }: { lo: number | null; hi: number | null; mean: number | null; scale?: number }) {
  if (lo === null || hi === null || mean === null) return <span className="text-xs text-slate-400">n/a</span>;
  const W = 120, x = (v: number) => W / 2 + Math.max(-1, Math.min(1, v / scale)) * (W / 2 - 2);
  return (
    <svg width={W} height="16" role="img" aria-label={`Excess return ${pctS(mean)}, 90% range ${pctS(lo)} to ${pctS(hi)}`}>
      <line x1={W / 2} x2={W / 2} y1="0" y2="16" stroke="currentColor" opacity="0.4" />
      <line x1={x(lo)} x2={x(hi)} y1="8" y2="8" stroke={lo > 0 ? "#16a34a" : hi < 0 ? "#dc2626" : "#64748b"} strokeWidth="3" />
      <circle cx={x(mean)} cy="8" r="3" fill="currentColor" />
    </svg>
  );
}

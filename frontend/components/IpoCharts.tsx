"use client";
import Link from "next/link";
import { useState } from "react";
import type { IpoDetail } from "@/lib/api";
import { inr, pctS } from "@/lib/format";

const day = (d: string) => new Date(d + "T00:00:00Z").getTime() / 86400000;
const iso = (n: number) => new Date(n * 86400000).toISOString().slice(0, 10);
const nice = (d: string) => new Date(d + "T00:00:00Z").toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "UTC" });

/** GMP over time (line, rupees and % of the issue price) with the number of posts and news articles per day as bars underneath, and the key dates marked.
 *  The whole point: see whether the grey-market premium and the internet buzz move together. */
export function GmpBuzzChart({ d }: { d: IpoDetail }) {
  const [hover, setHover] = useState<number | null>(null);
  const [zoom, setZoom] = useState<"all" | "recent">("all");
  const [showSrc, setShowSrc] = useState(true);
  const r = d.ipo, ip = r.issue_price ?? 0;
  const g = d.gmp.combined;
  const table = d.gmp.table ?? [];
  const lastDay = [...g.map((x) => x.day), ...[r.listing_date, r.close_date].filter((x): x is string => !!x)].sort().pop();
  const from = zoom === "recent" && lastDay ? iso(day(lastDay) - 10) : "";
  const inRange = (k: string) => k >= from;
  const dates = [...g.map((x) => x.day), ...Object.keys(d.daily.posts), ...Object.keys(d.daily.news), ...[r.open_date, r.close_date, r.listing_date].filter((x): x is string => !!x)].filter(inRange);
  if (dates.length < 2) return <p className="text-sm text-slate-500">No GMP readings or posts yet. Use &quot;Update IPOs&quot; on the IPO page, add a reading below, or search X for this IPO.</p>;
  const a = Math.min(...dates.map(day)) - 1, b = Math.max(...dates.map(day)) + 1, span = b - a;
  const W = 680, H = 250, L = 44, R = 44, T = 14, B = 22, barH = 54, plotB = H - B - barH - 10;
  const x = (dd: number) => L + ((dd - a) / span) * (W - L - R);
  const vals = [...g.map((p) => p.gmp), ...table.flatMap((t) => [t.lo, t.hi])];
  const lo = Math.min(0, ...vals), hi = Math.max(1, ...vals), sp = hi - lo || 1;
  const y = (v: number) => T + (1 - (v - lo) / sp) * (plotB - T);
  const maxBar = Math.max(1, ...Object.values(d.daily.posts).map((v) => v.n), ...Object.values(d.daily.news).map((v) => v.n));
  const bw = Math.max(2, ((W - L - R) / span) * 0.38);
  const gv = g.filter((p) => inRange(p.day));
  const band = table.filter((t) => inRange(t.day) && t.hi > t.lo);
  const SRC = ["#0ea5e9", "#d946ef", "#f97316", "#14b8a6", "#a3a3a3"];
  const srcs = Object.entries(d.gmp.sources);
  const path = gv.map((p, i) => `${i ? "L" : "M"}${x(day(p.day)).toFixed(1)},${y(p.gmp).toFixed(1)}`).join(" ");
  const marks: [string | null, string][] = [[r.open_date, "opens"], [r.close_date, "closes"], [r.listing_date, "lists"]];
  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    setHover(Math.round(a + ((px - L) / (W - L - R)) * span));
  };
  const hd = hover === null || hover < a || hover > b ? null : iso(hover);
  const hg = hd ? g.find((p) => p.day === hd) : null;
  const ht = hd ? table.find((t) => t.day === hd) : null;
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="GMP over time with posts and news per day" className="w-full touch-none" onPointerMove={onMove} onPointerLeave={() => setHover(null)}>
        <line x1={L} x2={W - R} y1={y(0)} y2={y(0)} stroke="currentColor" opacity="0.25" strokeDasharray="3 3" />
        {marks.map(([m, label]) => m && <g key={label}><line x1={x(day(m))} x2={x(day(m))} y1={T} y2={H - B} stroke="#94a3b8" strokeDasharray="4 3" /><text x={x(day(m)) + 2} y={T + 8} fontSize="9" fill="#64748b">{label} {nice(m)}</text></g>)}
        {Object.entries(d.daily.news).filter(([k]) => inRange(k)).map(([k, v]) => <rect key={"n" + k} x={x(day(k)) - bw} y={H - B - (v.n / maxBar) * barH} width={bw} height={(v.n / maxBar) * barH} fill="#f59e0b" opacity="0.85"><title>{nice(k)}: {v.n} news article(s)</title></rect>)}
        {Object.entries(d.daily.posts).filter(([k]) => inRange(k)).map(([k, v]) => <rect key={"p" + k} x={x(day(k))} y={H - B - (v.n / maxBar) * barH} width={bw} height={(v.n / maxBar) * barH} fill="#6366f1" opacity="0.85"><title>{nice(k)}: {v.n} post(s)</title></rect>)}
        {band.map((t) => <line key={"b" + t.day} x1={x(day(t.day))} x2={x(day(t.day))} y1={y(t.hi)} y2={y(t.lo)} stroke="#16a34a" strokeWidth="6" opacity="0.18"><title>{nice(t.day)}: readings ranged {inr(t.lo)} to {inr(t.hi)}</title></line>)}
        {showSrc && srcs.length > 1 && srcs.map(([name, pts], si) => <g key={name}><path d={pts.filter((p) => inRange(p.day)).map((p, i) => `${i ? "L" : "M"}${x(day(p.day)).toFixed(1)},${y(p.gmp).toFixed(1)}`).join(" ")} fill="none" stroke={SRC[si % SRC.length]} strokeWidth="1.2" strokeDasharray="4 2" />{pts.filter((p) => inRange(p.day)).map((p) => <circle key={p.day} cx={x(day(p.day))} cy={y(p.gmp)} r="2" fill={SRC[si % SRC.length]}><title>{name}: {inr(p.gmp)} on {nice(p.day)}</title></circle>)}</g>)}
        {gv.length > 0 && <path d={path} fill="none" stroke="#16a34a" strokeWidth="2" />}
        {gv.map((p) => <circle key={p.day} cx={x(day(p.day))} cy={y(p.gmp)} r="3" fill="#16a34a" />)}
        <text x={L - 4} y={y(hi) + 3} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.7">{inr(hi)}</text>
        <text x={L - 4} y={y(lo) + 3} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.7">{inr(lo)}</text>
        {ip > 0 && <><text x={W - R + 4} y={y(hi) + 3} fontSize="10" fill="currentColor" opacity="0.7">{pctS(hi / ip, 0)}</text><text x={W - R + 4} y={y(lo) + 3} fontSize="10" fill="currentColor" opacity="0.7">{pctS(lo / ip, 0)}</text></>}
        <text x={L} y={H - 4} fontSize="10" fill="currentColor" opacity="0.6">{nice(iso(a + 1))}</text>
        <text x={W - R} y={H - 4} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.6">{nice(iso(b - 1))}</text>
        {hd && <line x1={x(hover!)} x2={x(hover!)} y1={T} y2={H - B} stroke="currentColor" opacity="0.4" />}
      </svg>
      <p className="min-h-5 text-xs tabular-nums text-slate-600 dark:text-slate-400" aria-live="polite">
        {hd ? <>{nice(hd)}: GMP {hg ? `${inr(hg.gmp)}${ip ? ` (${pctS(hg.gmp / ip, 0)} of the price)` : ""}${ht && ht.n > 1 ? `, ${ht.n} readings from ${inr(ht.lo)} to ${inr(ht.hi)}` : ""}${ht?.implied ? `, so a listing near ${inr(ht.implied)}` : ""}` : "no reading"} · {d.daily.posts[hd]?.n ?? 0} posts · {d.daily.news[hd]?.n ?? 0} news articles</> : "Move over the chart to read a day."}
      </p>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <button onClick={() => setZoom(zoom === "all" ? "recent" : "all")} className="rounded border border-slate-300 px-2 py-0.5 dark:border-slate-700">{zoom === "all" ? "Zoom: last 10 days" : "Show everything"}</button>
        {srcs.length > 1 && <label className="flex items-center gap-1"><input type="checkbox" checked={showSrc} onChange={(e) => setShowSrc(e.target.checked)} />each website&apos;s line</label>}
        {showSrc && srcs.length > 1 && srcs.map(([name], si) => <span key={name} className="text-slate-500"><span className="mr-1 inline-block h-0.5 w-3 align-middle" style={{ background: SRC[si % SRC.length] }} />{name}</span>)}
      </div>
      <p className="flex flex-wrap gap-3 text-xs text-slate-500"><span><span className="mr-1 inline-block h-2 w-3 bg-green-600" />GMP (₹ per share, left; % of issue price, right)</span><span><span className="mr-1 inline-block h-2 w-3 bg-indigo-500" />posts per day</span><span><span className="mr-1 inline-block h-2 w-3 bg-amber-500" />news articles per day</span></p>
    </div>
  );
}

/** Price since listing as % above/below the issue price (the dotted line is the price you paid for the shares in the IPO). */
export function SinceListingChart({ d }: { d: IpoDetail }) {
  const [hover, setHover] = useState<number | null>(null);
  const ip = d.ipo.issue_price;
  const p = d.price;
  if (!ip || p.length < 2) return <p className="text-sm text-slate-500">No price history since listing yet. {d.ipo.symbol ? "Press Refresh data." : "The stock is not linked yet: enter its NSE symbol above."}</p>;
  const pts = [{ day: p[0].day, v: p[0].o / ip - 1 }, ...p.map((q) => ({ day: q.day, v: q.c / ip - 1 }))];
  const W = 680, H = 190, L = 44, R = 10, T = 10, B = 20;
  const lo = Math.min(0, ...pts.map((q) => q.v)), hi = Math.max(0, ...pts.map((q) => q.v)), sp = hi - lo || 1;
  const x = (i: number) => L + (i / (pts.length - 1)) * (W - L - R), y = (v: number) => T + (1 - (v - lo) / sp) * (H - T - B);
  const path = pts.map((q, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(q.v).toFixed(1)}`).join(" ");
  const h = hover === null ? null : pts[Math.max(0, Math.min(pts.length - 1, hover))];
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Price since listing compared with the issue price" className="w-full touch-none"
        onPointerMove={(e) => { const bx = e.currentTarget.getBoundingClientRect(); setHover(Math.round((((e.clientX - bx.left) / bx.width) * W - L) / (W - L - R) * (pts.length - 1))); }} onPointerLeave={() => setHover(null)}>
        <line x1={L} x2={W - R} y1={y(0)} y2={y(0)} stroke="currentColor" opacity="0.4" strokeDasharray="4 3" />
        <path d={path} fill="none" stroke="#6366f1" strokeWidth="1.8" />
        <circle cx={x(0)} cy={y(pts[0].v)} r="4" fill="#f59e0b"><title>Listing-day open</title></circle>
        <text x={L - 4} y={y(hi) + 3} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.7">{pctS(hi, 0)}</text>
        <text x={L - 4} y={y(lo) + 3} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.7">{pctS(lo, 0)}</text>
        <text x={L - 4} y={y(0) + 3} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.7">issue</text>
        <text x={L} y={H - 4} fontSize="10" fill="currentColor" opacity="0.6">{nice(pts[0].day)}</text>
        <text x={W - R} y={H - 4} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.6">{nice(pts[pts.length - 1].day)}</text>
        {h && <line x1={x(hover!)} x2={x(hover!)} y1={T} y2={H - B} stroke="currentColor" opacity="0.4" />}
      </svg>
      <p className="min-h-5 text-xs tabular-nums text-slate-600 dark:text-slate-400" aria-live="polite">{h ? `${nice(h.day)}: ${pctS(h.v)} versus the issue price (${inr(ip * (1 + h.v), 2)})` : "Orange dot: the listing-day open. Dotted line: the price you would have paid in the IPO."}</p>
    </div>
  );
}

export function Spark({ v, w = 90, h = 26 }: { v: { gmp: number }[]; w?: number; h?: number }) {
  if (v.length < 2) return <span className="text-xs text-slate-400">no trend yet</span>;
  const lo = Math.min(...v.map((p) => p.gmp)), hi = Math.max(...v.map((p) => p.gmp)), sp = hi - lo || 1;
  const pts = v.map((p, i) => `${((i / (v.length - 1)) * (w - 4) + 2).toFixed(1)},${(h - 3 - ((p.gmp - lo) / sp) * (h - 6)).toFixed(1)}`).join(" ");
  const up = v[v.length - 1].gmp >= v[0].gmp;
  return <svg viewBox={`0 0 ${w} ${h}`} width={w} height={h} role="img" aria-label={`GMP trend, ${up ? "rising" : "falling"}`}><polyline points={pts} fill="none" stroke={up ? "#16a34a" : "#dc2626"} strokeWidth="1.6" /></svg>;
}

/** One dot per IPO. Click a dot to open that IPO. `diag` draws the line where the horizontal value equals the vertical one (a perfect GMP forecast). */
export function Scatter({ pts, xl, yl, logX = false, diag = false, label }: { pts: { id: number; name: string; x: number; y: number }[]; xl: string; yl: string; logX?: boolean; diag?: boolean; label: string }) {
  const [hover, setHover] = useState<number | null>(null);
  if (pts.length < 3) return <p className="text-sm text-slate-500">Not enough IPOs with both numbers yet for the &quot;{label}&quot; picture.</p>;
  const W = 340, H = 220, L = 40, R = 8, T = 8, B = 28;
  const X = pts.map((p) => (logX ? Math.log10(Math.max(p.x, 0.1)) : p.x)), Y = pts.map((p) => p.y);
  const xlo = Math.min(...X), xhi = Math.max(...X), ylo = Math.min(0, ...Y), yhi = Math.max(0.01, ...Y);
  const sx = (v: number) => L + ((v - xlo) / (xhi - xlo || 1)) * (W - L - R), sy = (v: number) => T + (1 - (v - ylo) / (yhi - ylo || 1)) * (H - T - B);
  const fmtX = (v: number) => (logX ? `${Math.round(10 ** v)}x` : pctS(v, 0));
  const dlo = Math.max(xlo, ylo), dhi = Math.min(xhi, yhi);
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} className="w-full">
        <line x1={L} x2={W - R} y1={sy(0)} y2={sy(0)} stroke="currentColor" opacity="0.3" strokeDasharray="3 3" />
        {diag && !logX && dhi > dlo && <line x1={sx(dlo)} y1={sy(dlo)} x2={sx(dhi)} y2={sy(dhi)} stroke="#16a34a" opacity="0.5" strokeDasharray="4 3" />}
        {pts.map((p, i) => <Link key={p.id} href={`/ipo/${p.id}`}><circle cx={sx(X[i])} cy={sy(Y[i])} r={hover === i ? 6 : 4} fill="#6366f1" opacity="0.75" onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}><title>{p.name}: {fmtX(X[i])} → {pctS(p.y, 0)}</title></circle></Link>)}
        <text x={L - 4} y={sy(yhi) + 3} fontSize="9" textAnchor="end" fill="currentColor" opacity="0.7">{pctS(yhi, 0)}</text>
        <text x={L - 4} y={sy(ylo) + 3} fontSize="9" textAnchor="end" fill="currentColor" opacity="0.7">{pctS(ylo, 0)}</text>
        <text x={L} y={H - 14} fontSize="9" fill="currentColor" opacity="0.7">{fmtX(xlo)}</text>
        <text x={W - R} y={H - 14} fontSize="9" textAnchor="end" fill="currentColor" opacity="0.7">{fmtX(xhi)}</text>
        <text x={(L + W) / 2} y={H - 2} fontSize="10" textAnchor="middle" fill="currentColor" opacity="0.8">{xl}</text>
        <text x="10" y={H / 2} fontSize="10" fill="currentColor" opacity="0.8" transform={`rotate(-90 10 ${H / 2})`} textAnchor="middle">{yl}</text>
      </svg>
      <figcaption className="text-center text-xs text-slate-500">{hover !== null ? pts[hover].name : label}</figcaption>
    </figure>
  );
}


const csvEsc = (v: unknown) => (v === null || v === undefined ? "" : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));

/** Every day's GMP: the combined (middle) value, the spread between websites, the listing price it implies and each website's own reading. Downloadable. */
export function GmpTable({ d }: { d: IpoDetail }) {
  const t = d.gmp.table ?? [], names = d.gmp.source_names ?? [], s = d.gmp.summary;
  if (t.length === 0) return <p className="text-sm text-slate-500">No GMP readings stored yet.</p>;
  const csv = () => {
    const head = ["day", "gmp", "low", "high", "readings", "change", "implied_listing_price", "gmp_pct_of_issue_price", ...names, "median_gmp_stated_in_posts"];
    const rows = t.map((r) => [r.day, r.gmp, r.lo, r.hi, r.n, r.change, r.implied, r.pct === null ? "" : (r.pct * 100).toFixed(1), ...names.map((n) => r.by_source[n]), r.posts]);
    const blob = new Blob([[head, ...rows].map((r) => r.map(csvEsc).join(",")).join("\n")], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `gmp-${d.ipo.name.replace(/\W+/g, "-").toLowerCase()}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  };
  return (
    <div>
      {s && <p className="mb-2 text-xs tabular-nums text-slate-600 dark:text-slate-400">{s.days} days of readings · first {inr(s.first)} → last {inr(s.last)} ({s.trend >= 0 ? "up" : "down"} {inr(Math.abs(s.trend))}) · peak {inr(s.peak)} · lowest {inr(s.low)} · widest disagreement between sources on one day {inr(s.disagreement)}</p>}
      <div className="max-h-72 overflow-auto rounded border border-slate-200 dark:border-slate-800">
        <table className="w-full text-xs tabular-nums">
          <thead className="sticky top-0 bg-slate-100 text-left dark:bg-slate-900"><tr><th className="p-1">Day</th><th className="p-1 text-right">GMP ₹</th><th className="p-1 text-right">% of price</th><th className="p-1 text-right">Change</th><th className="p-1 text-right">Range</th><th className="p-1 text-right">Implied listing</th>{names.map((n) => <th key={n} className="p-1 text-right">{n}</th>)}</tr></thead>
          <tbody>{[...t].reverse().map((r) => <tr key={r.day} className="border-t border-slate-200 dark:border-slate-800"><td className="p-1">{r.day}</td><td className="p-1 text-right font-medium">{inr(r.gmp)}</td><td className="p-1 text-right">{r.pct === null ? "" : pctS(r.pct, 0)}</td><td className="p-1 text-right">{r.change === null ? "" : (r.change >= 0 ? "+" : "") + inr(r.change)}</td><td className="p-1 text-right">{r.n > 1 ? `${inr(r.lo)} to ${inr(r.hi)}` : "1 reading"}</td><td className="p-1 text-right">{r.implied === null ? "" : inr(r.implied)}</td>{names.map((n) => <td key={n} className="p-1 text-right">{r.by_source[n] === null || r.by_source[n] === undefined ? "" : inr(r.by_source[n] as number)}</td>)}</tr>)}</tbody>
        </table>
      </div>
      <button onClick={csv} className="mt-2 rounded border border-slate-300 px-2 py-0.5 text-xs dark:border-slate-700">Download as CSV</button>
    </div>
  );
}

/** Subscription: how many times the shares offered were applied for, by investor group. Above 1x (the dotted line) there are more buyers than shares. */
export function SubscriptionPanel({ d }: { d: IpoDetail }) {
  const sub = d.subscription, L = sub.latest;
  const cats: [keyof typeof L, string, string][] = [["retail", "Retail (small investors, like you)", "#6366f1"], ["nii", "NII / HNI (rich individuals)", "#f59e0b"], ["qib", "QIB (big institutions)", "#16a34a"], ["total", "Overall", "#64748b"]];
  const max = Math.max(2, ...cats.map(([k]) => L[k] ?? 0));
  const days = sub.days;
  const W = 680, H = 140, Lp = 36, T = 8, B = 18;
  const dmax = Math.max(2, ...days.flatMap((r) => [r.retail, r.nii, r.qib].map((v) => v ?? 0)));
  const x = (i: number) => Lp + (days.length < 2 ? 0.5 : i / (days.length - 1)) * (W - Lp - 10), y = (v: number) => T + (1 - v / dmax) * (H - T - B);
  const line = (k: "retail" | "nii" | "qib") => days.map((r, i) => (r[k] === null ? "" : `${i ? "L" : "M"}${x(i).toFixed(1)},${y(r[k] as number).toFixed(1)}`)).filter(Boolean).join(" ").replace(/^L/, "M");
  const none = cats.every(([k]) => L[k] === null);
  if (none) return <p className="text-sm text-slate-500">No subscription numbers yet. They appear once the IPO is open and a website lists them (press &quot;Update IPOs&quot; on the IPO page), or add them below.</p>;
  return (
    <div className="space-y-3">
      <div className="space-y-1.5">
        {cats.map(([k, label, c]) => L[k] === null ? null : <div key={k}>
          <div className="flex justify-between text-xs"><span>{label}</span><span className="font-semibold tabular-nums">{L[k]!.toFixed(2)}x</span></div>
          <div className="relative h-3 rounded bg-slate-200 dark:bg-slate-800" role="img" aria-label={`${label}: ${L[k]!.toFixed(2)} times subscribed`}>
            <div className="h-full rounded" style={{ width: `${Math.min(100, (L[k]! / max) * 100)}%`, background: c }} />
            <div className="absolute inset-y-0 border-l-2 border-dotted border-slate-900 dark:border-white" style={{ left: `${(1 / max) * 100}%` }} title="1x = exactly enough applications for the shares on offer" />
          </div></div>)}
      </div>
      {sub.retail_chance !== null && <p className="rounded bg-slate-100 p-2 text-xs dark:bg-slate-900">
        {L.retail! <= 1 ? "Retail is not fully subscribed, so every valid application should get its shares." : `Retail is ${L.retail!.toFixed(1)}x subscribed, so roughly 1 application in ${L.retail!.toFixed(0)} gets a lot (a draw, so applying more in different family accounts is the only way to raise the odds; one application per PAN).`}
        {sub.lot_cost ? ` One lot costs about ${inr(sub.lot_cost)} at the top of the price band.` : ""} A rough guide, not a promise.</p>}
      {days.length >= 2 && <div>
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Subscription by day" className="w-full">
          <line x1={Lp} x2={W - 10} y1={y(1)} y2={y(1)} stroke="currentColor" strokeDasharray="3 3" opacity="0.4" />
          {(["retail", "nii", "qib"] as const).map((k, i) => <path key={k} d={line(k)} fill="none" stroke={["#6366f1", "#f59e0b", "#16a34a"][i]} strokeWidth="2" />)}
          <text x={Lp - 4} y={y(dmax) + 3} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.7">{dmax.toFixed(0)}x</text>
          <text x={Lp - 4} y={y(1) + 3} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.7">1x</text>
          <text x={Lp} y={H - 4} fontSize="10" fill="currentColor" opacity="0.6">{days[0].day}</text>
          <text x={W - 10} y={H - 4} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.6">{days[days.length - 1].day}</text>
        </svg>
        <p className="text-xs text-slate-500">Day by day (one snapshot per day we looked): <span className="text-indigo-500">retail</span>, <span className="text-amber-500">NII</span>, <span className="text-green-600">QIB</span>. Big institutions usually apply on the last day, so the QIB line jumps at the end.</p>
      </div>}
    </div>
  );
}

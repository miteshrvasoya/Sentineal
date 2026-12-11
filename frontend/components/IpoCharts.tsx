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
  const r = d.ipo, ip = r.issue_price ?? 0;
  const g = d.gmp.combined;
  const dates = [...g.map((x) => x.day), ...Object.keys(d.daily.posts), ...Object.keys(d.daily.news), ...[r.open_date, r.close_date, r.listing_date].filter((x): x is string => !!x)];
  if (dates.length < 2) return <p className="text-sm text-slate-500">No GMP readings or posts yet. Use &quot;Update IPOs&quot; on the IPO page, add a reading below, or search X for this IPO.</p>;
  const a = Math.min(...dates.map(day)) - 1, b = Math.max(...dates.map(day)) + 1, span = b - a;
  const W = 680, H = 250, L = 44, R = 44, T = 14, B = 22, barH = 54, plotB = H - B - barH - 10;
  const x = (dd: number) => L + ((dd - a) / span) * (W - L - R);
  const vals = g.map((p) => p.gmp);
  const lo = Math.min(0, ...vals), hi = Math.max(1, ...vals), sp = hi - lo || 1;
  const y = (v: number) => T + (1 - (v - lo) / sp) * (plotB - T);
  const maxBar = Math.max(1, ...Object.values(d.daily.posts).map((v) => v.n), ...Object.values(d.daily.news).map((v) => v.n));
  const bw = Math.max(2, ((W - L - R) / span) * 0.38);
  const path = g.map((p, i) => `${i ? "L" : "M"}${x(day(p.day)).toFixed(1)},${y(p.gmp).toFixed(1)}`).join(" ");
  const marks: [string | null, string][] = [[r.open_date, "opens"], [r.close_date, "closes"], [r.listing_date, "lists"]];
  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    setHover(Math.round(a + ((px - L) / (W - L - R)) * span));
  };
  const hd = hover === null || hover < a || hover > b ? null : iso(hover);
  const hg = hd ? g.find((p) => p.day === hd) : null;
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="GMP over time with posts and news per day" className="w-full touch-none" onPointerMove={onMove} onPointerLeave={() => setHover(null)}>
        <line x1={L} x2={W - R} y1={y(0)} y2={y(0)} stroke="currentColor" opacity="0.25" strokeDasharray="3 3" />
        {marks.map(([m, label]) => m && <g key={label}><line x1={x(day(m))} x2={x(day(m))} y1={T} y2={H - B} stroke="#94a3b8" strokeDasharray="4 3" /><text x={x(day(m)) + 2} y={T + 8} fontSize="9" fill="#64748b">{label} {nice(m)}</text></g>)}
        {Object.entries(d.daily.news).map(([k, v]) => <rect key={"n" + k} x={x(day(k)) - bw} y={H - B - (v.n / maxBar) * barH} width={bw} height={(v.n / maxBar) * barH} fill="#f59e0b" opacity="0.85"><title>{nice(k)}: {v.n} news article(s)</title></rect>)}
        {Object.entries(d.daily.posts).map(([k, v]) => <rect key={"p" + k} x={x(day(k))} y={H - B - (v.n / maxBar) * barH} width={bw} height={(v.n / maxBar) * barH} fill="#6366f1" opacity="0.85"><title>{nice(k)}: {v.n} post(s)</title></rect>)}
        {g.length > 0 && <path d={path} fill="none" stroke="#16a34a" strokeWidth="2" />}
        {g.map((p) => <circle key={p.day} cx={x(day(p.day))} cy={y(p.gmp)} r="3" fill="#16a34a" />)}
        <text x={L - 4} y={y(hi) + 3} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.7">{inr(hi)}</text>
        <text x={L - 4} y={y(lo) + 3} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.7">{inr(lo)}</text>
        {ip > 0 && <><text x={W - R + 4} y={y(hi) + 3} fontSize="10" fill="currentColor" opacity="0.7">{pctS(hi / ip, 0)}</text><text x={W - R + 4} y={y(lo) + 3} fontSize="10" fill="currentColor" opacity="0.7">{pctS(lo / ip, 0)}</text></>}
        <text x={L} y={H - 4} fontSize="10" fill="currentColor" opacity="0.6">{nice(iso(a + 1))}</text>
        <text x={W - R} y={H - 4} fontSize="10" textAnchor="end" fill="currentColor" opacity="0.6">{nice(iso(b - 1))}</text>
        {hd && <line x1={x(hover!)} x2={x(hover!)} y1={T} y2={H - B} stroke="currentColor" opacity="0.4" />}
      </svg>
      <p className="min-h-5 text-xs tabular-nums text-slate-600 dark:text-slate-400" aria-live="polite">
        {hd ? <>{nice(hd)}: GMP {hg ? `${inr(hg.gmp)}${ip ? ` (${pctS(hg.gmp / ip, 0)} of the price)` : ""}` : "no reading"} · {d.daily.posts[hd]?.n ?? 0} posts · {d.daily.news[hd]?.n ?? 0} news articles</> : "Move over the chart to read a day."}
      </p>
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

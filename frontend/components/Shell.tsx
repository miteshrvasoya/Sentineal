"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useMode } from "@/lib/mode";
import MarketBar from "./MarketBar";
import SearchBox from "./SearchBox";
import ThemeToggle from "./ThemeToggle";
import TourMenu, { WhatsNewBanner } from "./TourMenu";
import Watchlist from "./Watchlist";
import ActivityTray from "./ActivityTray";

const link = "text-sm font-medium hover:underline";

/** Related pages live under one heading; the tabs under the header show the others in the group. */
const GROUPS = [
  { label: "Today", href: "/today", paths: ["/today", "/setup"] },
  { label: "My investments", href: "/", paths: ["/"] },
  { label: "News & markets", href: "/pulse", paths: ["/pulse", "/briefing", "/market", "/screener"] },
  { label: "Ideas", href: "/discover", paths: ["/discover", "/swing", "/ipo"] },
  { label: "Ask", href: "/chat", paths: ["/chat"] },
  { label: "Learn", href: "/learn", paths: ["/learn", "/guide"] },
];
const TABS: { paths: string[]; tabs: { label: string; href: string; advanced?: boolean; hint: string }[] }[] = [
  { paths: ["/pulse", "/briefing", "/market", "/screener"], tabs: [
    { label: "News impact", href: "/pulse", hint: "Which news affects which of your stocks" },
    { label: "Daily briefing", href: "/briefing", advanced: true, hint: "The day in one page" },
    { label: "Market", href: "/market", advanced: true, hint: "Breadth, sectors, strength" },
    { label: "Screener", href: "/screener", advanced: true, hint: "Filter stocks by rules" }] },
  { paths: ["/discover", "/swing", "/ipo"], tabs: [
    { label: "Find stocks", href: "/discover", hint: "Short and long term ideas" },
    { label: "Swing calls", href: "/swing", hint: "Calls posted on X, tested" },
    { label: "IPOs", href: "/ipo", hint: "GMP, subscription and buzz" }] },
  { paths: ["/today", "/setup"], tabs: [
    { label: "Today", href: "/today", hint: "What matters now" },
    { label: "Setup check", href: "/setup", hint: "What is working and what is not" }] },
  { paths: ["/learn", "/guide"], tabs: [
    { label: "Lessons", href: "/learn", hint: "Plain-language lessons" },
    { label: "Guide", href: "/guide", advanced: true, hint: "What every phase does" }] },
];

function SectionTabs({ path, simple }: { path: string; simple: boolean }) {
  const g = TABS.find((x) => x.paths.some((p) => path.startsWith(p)));
  if (!g) return null;
  const tabs = g.tabs.filter((t) => !(simple && t.advanced));
  if (tabs.length < 2) return null;
  return (
    <div role="tablist" aria-label="Related pages" data-tour="section-tabs" className="mb-3 flex flex-wrap gap-1 border-b border-slate-200 dark:border-slate-800">
      {tabs.map((t) => {
        const on = path.startsWith(t.href);
        return <Link key={t.href} href={t.href} role="tab" aria-selected={on} title={t.hint}
          className={`-mb-px border-b-2 px-3 py-1.5 text-sm ${on ? "border-indigo-600 font-medium text-indigo-700 dark:border-indigo-400 dark:text-indigo-300" : "border-transparent text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"}`}>{t.label}</Link>;
      })}
    </div>
  );
}

export default function Shell({ children }: { children: React.ReactNode }) {
  const { mode, setMode } = useMode();
  const simple = mode === "simple";
  const path = usePathname() ?? "/";
  const router = useRouter();
  useEffect(() => {   // the first page of a visit is Today; links to "/" from inside the app still open the portfolio
    try {
      const first = !sessionStorage.getItem("ql-visited");
      sessionStorage.setItem("ql-visited", "1");
      if (first && window.location.pathname === "/" && !window.location.search) router.replace("/today");
    } catch { /* storage blocked: stay where we are */ }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-slate-200 px-4 py-2 dark:border-slate-800">
        <Link href="/today" className="text-lg font-bold">Quant<span className="text-indigo-500">Lens</span></Link>
        <SearchBox />
        <nav aria-label="Main" className="flex flex-wrap items-center gap-x-4 gap-y-1" data-tour="main-nav">
          {GROUPS.map((g) => {
            const on = g.paths.some((p) => (p === "/" ? path === "/" : path.startsWith(p)));
            return <Link key={g.label} href={g.href} aria-current={on ? "page" : undefined} className={`${link} ${on ? "text-indigo-600 underline underline-offset-4 dark:text-indigo-300" : ""}`}>{g.label}</Link>;
          })}
          {simple ? <Link href="/settings" className="text-sm text-slate-500 hover:underline">Settings</Link> : <Link href="/settings" className="text-sm text-slate-500 hover:underline">Data health &amp; AI</Link>}
        </nav>
        <div data-tour="market-bar"><MarketBar /></div>
        <div className="ml-auto flex items-center gap-2">
          <div role="group" aria-label="View mode" data-tour="mode-toggle" className="flex overflow-hidden rounded border border-slate-300 text-xs dark:border-slate-700">
            <button onClick={() => setMode("simple")} aria-pressed={simple} title="Plain English, only what a beginner needs"
              className={`px-2 py-1 ${simple ? "bg-indigo-600 text-white" : "hover:bg-slate-100 dark:hover:bg-slate-800"}`}>Simple</button>
            <button onClick={() => setMode("advanced")} aria-pressed={!simple} title="Charts, models, backtests and all the analysis tools"
              className={`px-2 py-1 ${!simple ? "bg-indigo-600 text-white" : "hover:bg-slate-100 dark:hover:bg-slate-800"}`}>Advanced</button>
          </div>
          <TourMenu />
          <ThemeToggle />
        </div>
      </header>
      <WhatsNewBanner />
      <div className="flex flex-1 flex-col md:flex-row">
        <aside data-tour="watchlist" className="border-b border-slate-200 p-3 dark:border-slate-800 md:w-60 md:border-b-0 md:border-r"><Watchlist /></aside>
        <main className="min-w-0 flex-1 p-4"><SectionTabs path={path} simple={simple} />{children}</main>
      </div>
      <ActivityTray />
      <footer role="note" data-tour="disclaimer" className="border-t border-amber-300 bg-amber-50 px-4 py-2 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200">
        Educational tool, not investment advice. Data may be delayed or wrong. Investing can lose money. No score or idea here is a guarantee.
      </footer>
    </div>
  );
}

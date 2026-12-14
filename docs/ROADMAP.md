# What would make QuantLens better for a beginner

Review after Phase 16. Ordered by how much each item helps someone new to trading. "Effort": S = hours, M = a day or two, L = several days.

## A. First-run and trust (do these first)

1. **One "Today" home screen (M).** Today the app has about 15 pages. A beginner needs one page that answers: what happened to my money today, which of my stocks are affected by news, what needs a decision, what is the one next step. Build it from existing parts (portfolio summary, News impact "mine", check-up, upcoming IPO, data health) and make it the landing page in Simple view.
2. **Setup wizard and a health check (M).** A first-run page that checks: backend reachable, prices loading, Yahoo reachable, `.env` keys present, scheduler on, Chrome extension installed, and says in plain words what is missing and how to fix it (with Windows steps). Replace "read the README".
3. **Windows one-click start (S).** A `start.bat` / shortcut that installs and runs everything, plus a "backend is not running" screen in the frontend that says what to do.
4. **Turn the scheduler on by default, with a visible "last updated" (S).** Prices, news, IPO data and News impact should refresh without the user knowing which button to press. Show "data as of ..." on every page and warn when it is stale.
5. **Plain-language mode everywhere (M).** Advanced pages still use jargon (Sharpe, walk-forward, SHAP). Add a one-sentence "what this means for you" box on each, and make Term tooltips available on every metric.

## B. Decisions a newbie actually faces

6. **Alerts (M-L).** Free alerts when a stock you own: drops X% in a day, hits a news theme, reports results, has an IPO opening, or a price target is hit. Delivery: in-app bell first, then a free Telegram bot or email. Nobody watches a dashboard all day.
7. **Position sizing and risk helper (M).** "If I put Rs X into this, what is the worst plausible loss, and what share of my portfolio is it?" Simple calculator with a stop-loss illustration; no advice, only arithmetic.
8. **Goal and SIP planner (M).** Beginners usually need "how much per month to reach Rs Y in N years", with honest ranges (not one number), and a comparison with index fund returns.
9. **Index-fund benchmark everywhere (S).** Show every holding and the whole portfolio against NIFTY 50 over the same dates. The most honest question for a newbie is "am I beating the simple option?".
10. **Costs and tax view (M).** Charges, STCG/LTCG on realised gains (Indian rules), dividends. Right now the app says "taxes are not included".
11. **Paper trading (M).** Let the user "buy" with pretend money from any idea (swing call, IPO, news candidate) and track the result. Safest way to learn, and it turns every module into a learning loop.
12. **Decision journal (S-M).** When adding a trade, ask "why?" in one line and a time horizon; show it back later next to the result. Builds the habit that matters most.

## C. News impact (new module) improvements

13. **Test the theme map against history (L).** Right now the exposure map is a hand-written guess. Run an event study: after past "India-US trade" or "crude up" headlines, did the tagged stocks actually move? Show hit rates per theme and down-weight themes that did not work.
14. **Sector by data, not by name guess (M).** Use the free fundamentals/Yahoo profile to fill the real sector for all 2,200 companies and cache it, replacing the name-word guess.
15. **Read the article, not only the headline (M).** Optional free-LLM pass (OpenRouter) to extract: which country/sector/company, positive or negative, and why, with a one-line summary. Cuts mis-tagging.
16. **More sources (M).** RSS from RBI, SEBI, PIB, ministry press releases, exchange announcements (BSE/NSE corporate filings), and central bank/world feeds. Primary sources beat headlines.
17. **Company-specific facts in the map (M).** Revenue by geography, export share, crude dependence, debt in dollars, from annual-report data, so "US revenue 60%" is a number rather than a tag.
18. **Notify on a big new theme (S, needs alerts).** "Crude up sharply: 4 of your stocks are exposed."

## D. Data quality and reliability

19. **Source health dashboard (S).** One page showing each data source (Yahoo, Angel One, Google News, IPO sites, X) with last success, last failure and why. The IPO site addresses are still unverified and the whole app depends on free feeds that break.
20. **Fix and verify IPO sources on a real machine (S).** Run `make ipo-check`, correct `config/ipo_sources.yaml`, and add fixtures from the real pages so tests protect them.
21. **Corporate actions and holidays (S).** NSE holiday table covers only 2025 and 2026; splits, bonuses and dividends should adjust the portfolio automatically.
22. **Backups and export (S).** One-click export of everything (trades, family, settings) to a file, and automatic dated backups of the SQLite file. A newbie will eventually delete something.
23. **Run on a schedule when the laptop sleeps (M).** Windows task or a tiny always-on option (Raspberry Pi, free cloud) so data is fresh when you open it.

## E. Learning

24. **A guided learning path (M).** Replace a flat list of lessons with a path: "Week 1: what a share is; Week 2: reading a chart; ..." with a quiz and the app's own data as examples (your holding, today's news).
25. **"Explain this page" button (S, needs free AI).** Sends the page's computed numbers to the AI analyst and returns a beginner explanation, with the existing safety checks.
26. **Glossary search and "I don't understand" (S).** A floating glossary lookup and a list of terms you tapped most.
27. **Case studies from real events (M).** Short stories ("rupee fell 3 percent: what happened to IT and importers") built from the News impact map and stored data.

## F. Product polish

28. **Mobile layout and phone access (M).** Check every page at phone width; offer opening the app from the phone on the same Wi-Fi.
29. **Fewer controls per page (M).** Collapse advanced panels by default, keep a short list of the three numbers that matter, and remember each user's open/closed choices.
30. **Accessibility pass (S).** Keyboard use, contrast, charts with text summaries.
31. **One-page "what changed since I last visited" (S).** New news themes, IPO status changes, price moves in holdings.
32. **Performance (S-M).** Heavy pages (models, screener) should show a progress bar and cache; check startup time with the full NSE list.

## G. Safety rails to keep

- Keep the Angel One integration read-only. No order code, ever.
- Keep X session data local and treat it like a password. Prefer a secondary account; browser automation of X is against its terms.
- Every score shows reasons and a "this is not advice" note. Do not add buy/sell signals without a measured track record.
- Never log or send credentials to the browser.

## Suggested order

1. ~~Today screen, setup check, scheduler on by default (A1, A2, A4)~~ done in Phase 17; Windows one-click start (A3) is still open.
2. Benchmark vs index, alerts, source health, backups (B9, B6, D19, D22).
3. Paper trading and decision journal (B11, B12), the best learning tools.
4. Validate the News impact map (C13) before trusting it, then better sectors and sources (C14-C16).
5. Tax, goals and sizing (B7, B8, B10).

# QuantLens Guide

A plain-language tour of everything that has been built so far, written for an **engineer, not a trader**. Each phase has the same five parts: *what's new*, *where to find it*, *try it*, *how it works under the hood*, and *the trading ideas explained* using engineering analogies. A final part, *how far to trust it*, lists what is unverified or limited.

> **What this tool is.** A research and learning workbench for NSE/BSE stocks. It shows you what price, volume and news did, and tests whether common trading ideas have any statistical edge. It does **not** place trades, does not predict "the price", and nothing here is investment advice.

## What's new

This table grows every phase. The newest row is on top.

| Phase | Theme | One-line summary | Status |
|---|---|---|---|
| **17** | **Today page, setup check, automatic refresh** | One home page for your money, news on your stocks, to-dos and open IPOs; a plain checklist of what works; stale data refreshes itself and the scheduler is on by default | **NEW** |
| 16 | News impact and grouped pages | Market-wide headlines sorted into themes (trade deal, oil, rupee, rates, monsoon...), mapped to the companies they usually help or hurt, with reasons, plus related pages grouped under shared tabs | done |
| 15 | IPO subscription and GMP detail, background progress bars, family portfolio, browser sync** | IPO subscription by investor group and day, a detailed GMP chart and data table, a progress tray for every background job, everyone in the family in one portfolio view, and capturing X through your own logged-in Chrome | done |
| 14 | IPOs: GMP, buzz and what happened next | Current and past Indian IPOs with their grey market premium history, news and X posts, listing and later prices, company fundamentals, and a study of whether buzz, GMP and subscription related to listing gains | **NEW** |
| 13 | Swing calls: did the price follow the post? | Capture stock calls from X (Chrome extension, logged-in browser, paste), extract entry/target/stop, then test what the price did next with fair controls, per-account verdicts and pump/illiquidity filters | done |
| 12 | Angel One holdings, my stocks everywhere, interactive chart | Read-only import of your Angel One holdings, every screen and calculation includes the stocks you own, and a hover/drag/measure price chart with your trades marked | done |
| 11 | Beginner mode, My Investments, Find stocks, full search, OpenRouter | A Simple view for newcomers: track what you own with profit and loss and a portfolio check-up, plain-English short- and long-term ideas, search across all ~2,200 NSE companies, and free AI explanations through OpenRouter | done |
| 10A | Chat, plain-English screener, briefing, red flags | A read-only chat assistant with cited lookups, screens described in words, an AI daily briefing, rule-based red flags and a prompt-injection safety evaluation | **NEW** |
| 10 | Screener, breadth, scheduler, Learn | Filter all stored stocks by rules, relative-strength ranks, market breadth, sector rotation, optional background jobs, database migrations and 12 lessons for engineers | done |
| 9 | Backtester with Indian costs and a luck test | Replay four classic trading rules with STT/stamp/GST/slippage, held-out data, a parameter-search penalty, a bootstrap and a random-timing test | done |
| 8A | The AI analyst, with guardrails | Optional AI that explains computed facts, why a stock moved, a model's output and a backtest's trustworthiness, with citations and safety checks | done |
| 8 | Machine learning, ensembles, Model Lab | Gradient-boosted, forest, logistic and experimental deep models with SHAP explanations, a news ablation, a causal ensemble and a Model Lab, all held to the same walk-forward test | done |
| 7 | Forecast models, tested honestly | Eight statistical models plus baselines, judged out of sample with walk-forward tests, calibration and corrected significance | done |
| 6 | Fundamentals, risk, scorecard | Ratios and health scores, an editable DCF, risk metrics, and a transparent signal scorecard in the watchlist | done |
| 5A | LLM layer | Optional AI that classifies news (event type, importance, summary), gives a second sentiment opinion, with budgets and guardrails | done |
| 5 | News and sentiment | Six news sources, dedupe, ticker tagging, FinBERT/VADER scoring, daily sentiment features | done |
| 4 | Market structure | Swings, break of structure, gaps, order blocks, volume profile, pivots, candlestick patterns with edge tests | done |
| 3 | Indicators | 81 indicators (trend, momentum, volatility, volume) with proof they never peek at the future | done |
| 2 | Data reliability | Angel One broker data, incremental backfill, data-quality report | done |
| 1 | Foundations | Price API, candlestick page, provider fallback, NSE calendar | done |

All planned phases are now built. Deferred extras are listed in docs/PLAN.md (Plotly charts, a live websocket feed, macro and flow features).

## Running it

```bash
make install     # backend (uv) + frontend (npm)
make dev         # backend :8000 (docs at /docs), frontend :3000; if one stops, only that one restarts (Ctrl+C stops both)
make seed        # optional: 5y of daily prices + 90 days of news for the default stocks
make test        # 400+ backend tests, frontend type-check
```

**Database.** By default the app uses a local SQLite file and needs nothing else. To use PostgreSQL instead, run **only the database** in Docker; the backend and frontend keep running locally (so code changes reload instantly and nothing needs rebuilding):

```bash
cp .env.example .env     # DATABASE_URL already points at the Docker database
make db-up               # starts PostgreSQL 16 in Docker (data persists in a volume)
make dev                 # backend and frontend run locally and connect to it
make db-import           # optional: copy an existing data/quantlens.db into PostgreSQL
make db-down             # stop it (data kept);  make db-reset deletes the data
```

On start-up the backend applies the Alembic migrations to PostgreSQL automatically, so there is nothing to set up by hand.

Copy `.env.example` to `.env` to add keys. **Everything works with zero keys**: Yahoo Finance for prices, Google News and GDELT for news, VADER for sentiment, and no LLM features. Each key you add lights up more.

---

## Guided tours

Every phase has an **interactive tour** inside the app, so you can see what it added on the real screens, not just read about it.

- Click **Tour** in the top bar and pick a phase (a red dot means a tour you have not taken yet). The newest phase also announces itself with a banner the first time you open the app.
- A tour dims the page, **spotlights the real element** being explained, and writes a short explanation next to it. It moves between pages for you.
- Keys: **→** or Enter for next, **←** for back, **Esc** to leave. Finished tours get a tick.
- If a spotlighted part has no data yet (for example no news fetched), the tour still explains it in a centred card and tells you what to do to make it appear.
- Tours replay any time, and the buttons at the top of this page start them too.

---

## Phase 17: Today, setup check, automatic refresh (NEW)

> **Tour:** open the **Tour** menu and pick "Phase 17". Makes the app usable without knowing which button to press. Still research, never advice.

### What's new

- **Today page** (`/today`, first item in the top bar, and where the app opens on your first visit). It answers: what happened to my money, which of my stocks may be affected by news, what needs attention, which IPOs are open, and is the data fresh.
- **Setup check** (`/setup`). A checklist (database, prices, Yahoo, news, automatic refresh, holidays, plus optional IPO data, AI, Angel One and the Chrome extension) with a plain "what to do" for each. It re-checks every 15 seconds.
- **Update everything.** One button refreshes prices, news impact and IPO data. If the data is stale when you open Today, it does this by itself, at most once every 20 minutes.
- **Scheduler on by default.** Background jobs now run unless you set `SCHEDULER_ENABLED=false` in `.env`.

### Try it

1. Open the app: you land on Today. Press **Update now** and watch the tray.
2. Open **Setup check** and follow the first red or amber item.
3. Add a holding on My investments and come back: the headline and the steps change.

### How it works (engineering view)

- `app/today.py` aggregates existing services (`portfolio.summarize`, the news-impact "mine" list, the portfolio check-up, IPO lists) into one JSON for `GET /today`. "Steps" are derived rules with a level (fix, todo, look, info, ok).
- **Freshness.** Newest daily price among tracked symbols is compared with the last completed NSE session; news older than 4 hours counts as stale.
- **Setup check.** `GET /setup/check` inspects the database, the stored provider health (no network call), the scheduler flag, holidays and optional keys. The extension is "checked in" when it last polled `/swing/browser/next`.
- **Refresh.** `POST /today/refresh` runs a tracked job (`refresh_all`) with stages prices, news, IPO lists and GMP. Each stage is wrapped so one failure does not stop the rest.
- **Tests** never start background jobs (`conftest.py` sets `SCHEDULER_ENABLED=false`).

### How far to trust it

- "Fresh" depends on free sources (Yahoo, Google News) that may be down; the Setup check shows the last error.
- The step list is simple rules, not advice. Not yet done: one-click Windows start, alerts and backups (see `docs/ROADMAP.md`).

---

## Phase 16: news impact and grouped pages

> **Tour:** open the **Tour** menu and pick "Phase 16". A way to ask "who is exposed to this news?", never advice.

### What's new

- **News impact page** (`/pulse`, under **News & markets**). It reads market-wide headlines, files each under the **themes** it touches (India-US trade, tariffs, trade pacts, US tech spending and visas, the US economy and the Fed, the rupee, crude oil, RBI rates, inflation, monsoon, budget and capex, defence orders, metal prices, US FDA, foreign investor flows, geopolitics, electronics, telecom, gold, GST), and shows which companies each theme may **help or hurt**, with a plain reason and the headline behind it. Your holdings and watch list are pulled to the top.
- **Your example, worked through.** "India and US agree a trade deal" is positive news for the theme *India and US trade talks*. That theme helps companies tagged as earning money from the US (TCS, Infosys, generic drug makers...) and, less, exporters in general. So they appear under **May benefit**, with the explanation "helps because it earns a large part of its money from US clients". A bad headline flips the sign.
- **Check any company or sector.** A search box on the page: type "Infosys", a small company, or "pharma" and get its exposure and today's effect at once, including companies that are not in the bundled list (found live). Each theme box also lists the **most exposed companies** across the whole market, not only yours.
- **Grouped pages.** The top bar has five groups (My investments, News & markets, Ideas, Ask, Learn) and tabs under it switch between related pages, instead of thirteen separate links. News & markets holds News impact, Briefing, Market and Screener (the last three in Advanced view); Ideas holds Find stocks, Swing calls and IPOs. Web addresses are unchanged. My investments also shows a short "News that may affect your stocks" card, so you rarely need to leave it.

### Where to find it

**News & markets** in the top bar; press **Read the latest news** the first time. The scheduler job `pulse_news` repeats it hourly when the scheduler is on.

### Try it

1. Open **News & markets**, press **Read the latest news** (progress shows bottom right).
2. Open a card under **May be hurt** and read why.
3. Open `config/impact.yaml`, change a company's exposure (say, `TCS: {us_it: 1.0}`), reload: the page follows with no restart.

### How it works (engineering view)

- **Fetch.** Google News RSS (keyless) is searched once per theme and for three broad market queries, de-duplicated by link, and stored in `market_news` (migration 0009) with the tone score (the same scorer as the IPO and news modules) and the matched themes.
- **Classify.** Each theme has regular expressions that must match the headline. An **event** theme takes its direction from the tone (positive headline = positive for the effects listed). A **variable** theme (crude, rupee, rates, metals, gold, inflation) takes its direction from words such as "surges" or "cuts"; if the headline contains both kinds or neither, it is ignored rather than guessed.
- **Map.** `config/impact.yaml` defines *tags* (for instance `us_revenue`, `crude_input`, `rate_sensitive`), what each theme does to each tag (-1 to +1), each sector's default tags and per-company overrides. A company's effect from a theme is the sum over tags of (theme effect on tag x company's tag weight).
- **Score.** For each theme, headlines are added up as direction x strength x recency (half-life 36 hours). Company score = sum over themes of effect x theme total, squashed with tanh to -1..+1. Opposing headlines cancel. The result is a ranking with reasons, not a price forecast.
- **UI.** `components/Shell.tsx` holds the group list and tab bar; `components/StockImpact.tsx` is the expandable card used on both pages.

### Ideas explained

- **Second-order effects.** News names one thing (an oil price) and moves others (airlines, paint companies). The tag map is a way to write that reasoning down so it can be applied to every headline, every day.
- **Priced in.** Markets react fast. A headline you read may already be in the price, so this finds candidates to study, not trades to place.
- **Event versus variable.** For a deal, the headline's tone is the signal; for oil or the rupee, the direction in the words matters, because "good news" for one company is bad for another.

### How far to trust it

- **The map is my judgement, not measured data.** Check it, and edit it. Whether these relations actually showed up in prices is not tested here (a future backtest could do that).
- **Coverage.** Every NSE company is scored. Sectors come from the app's lists (about 90 well-known companies), else are **guessed from words in the company name** ("... Pharmaceuticals" -> Pharma) using `name_rules` in the yaml file, so some will be wrong; companies with no recognisable word are skipped. Fix any by adding them under `stocks:`.
- **Live discovery.** After reading the news, the app searches live (Yahoo Finance's public search, the same one as the search box) for companies in the sectors that are affected, and remembers the new ones (newer listings, BSE-only) in `pulse_stocks`. Typing any company or sector in **Check any company or sector** does the same on demand. If Yahoo is unreachable, only the bundled list is used.
- **I could not read Google News from my environment.** The reader is tested on a stand-in feed; if it returns nothing on your machine, press the button again and check your internet connection.
- Tone scoring can mistake sarcasm or mixed headlines; the "unclear direction" rule skips many but not all of them. Nothing here is advice.

---

## Phase 15: subscription, GMP detail, progress bars, family portfolio, browser sync

> **Tour:** open the **Tour** menu and pick "Phase 15". Four independent upgrades, each answering a request. Still research, never advice.

### What's new

- **IPO subscription.** An IPO is *subscribed* N times when investors applied for N times the shares on offer. Each IPO page now shows it **by investor group** as bars against a dotted 1x line: **Retail** (small investors, like you), **NII/HNI** (rich individuals) and **QIB** (big institutions), plus the overall figure, a **day-by-day chart**, and a rough "about 1 application in N gets shares" estimate for retail. Numbers come from the IPO websites (the three group columns are picked up by header words) or by typing/pasting them.
- **Detailed GMP.** The GMP chart now draws each website's own line, a shaded band for the day's low-to-high spread, the **listing price the GMP implies** (issue price + GMP), and zooms to the last 10 days. Under it is a **GMP data table**: per day the combined value, % of price, change from the day before, range, implied listing price and every website's reading, with **Download as CSV**.
- **Progress bars everywhere.** Anything that runs in the background (collecting from X, updating IPOs, filling history, refreshing prices, syncing Angel One, recomputing swing calls, and the scheduler's jobs) now appears in a **"Working in the background" tray** at the bottom right with a bar, a plain sentence about what it is doing right now, and a green tick or a red error when it ends. When a job ends the page refreshes its own numbers.
- **Family portfolio.** On **My investments**, add family members (name, optionally an Angel One key word). Pick **Everyone** (all added together, with a card per person and "who holds how many shares" under each stock) or one person. Every calculation (value, profit, yearly return, growth chart, check-up, red flags, briefing, watch list) includes everybody's stocks. Each person can have their own Angel One login.
- **Browser sync (use the browser you are already logged in to).** The Chrome extension now has a **Browser sync** switch. When it is on, the extension itself opens a background tab in *your* Chrome (where you are already logged in to X), reads your List or the next IPO search, closes the tab and reports back, with the same limits as the other collectors. No second window, no second login, no password handled by the app.

### Where to find it

- IPO page for any IPO: sections *GMP and buzz*, **GMP data** and **Subscription by investor group**.
- Bottom right of every page: the activity tray (only visible while something is running or just finished).
- **My investments**: the **Whose investments?** bar under the title.
- Swing calls page: section **1b. Browser sync**; the extension popup has the switch and a "Check now" button.

### Try it

1. Open an IPO, add a few GMP readings and subscription numbers by hand; watch the bars, the band and the CSV button.
2. Press **Fill history** on the IPOs page: the tray shows a bar with "n news left".
3. On My investments press **+ Add a family member**, add "Dad", add a trade for them, then switch between **Everyone**, **Me** and **Dad**.
4. Install/reload the extension, tick **Browser sync**, keep Chrome open and logged in to X, press **Check now**.

### How it works (engineering view)

- **Subscription.** Table `ipo_subscription` holds one reading per IPO, day and category (latest of the day wins); the IPO row keeps the newest values so lists stay fast. List-page parsing adds retail/NII/QIB columns by header words. "Chance" is simply 1 / retail subscription above 1x; it is a lottery, not a promise.
- **GMP table.** `gmp_series` now also returns one row per day (median, low, high, count, change, implied price, per-site values) and a summary. The chart reads the same rows, so chart and table cannot disagree.
- **Jobs.** The `jobs` table (already used for model runs) gained a `detail` sentence. `jobs.tracked()` is an async context manager that records any long request as a job with a progress callback, so ordinary endpoints keep their return shape. `GET /jobs/active` lists running jobs plus ones finished in the last 12 seconds; jobs left "running" by a crash are closed at startup. The tray polls every 1.5 s while something runs, every 3 s otherwise.
- **Family.** Table `members` (id 1 is always "Me"); `member_id` on `portfolio_txns` and `broker_holdings` (whose primary key grew, so migration 0008 copies the table). **Each person's trades are replayed separately** (you cannot sell shares your father owns), then positions are added per stock. Per-person Angel One keys are read from `.env` at the time of use: `ANGEL_<KEYWORD>_API_KEY`, `_CLIENT_CODE`, `_PIN`, `_TOTP_SECRET`; they are never stored in the database or sent to the browser. A plain SQLite file from an older version is upgraded in place on start (missing columns added, no data touched).
- **Browser sync.** The server decides what to read next (`GET /swing/browser/next`: your List, or the IPO most in need of a search) under the same gating file as the other collectors (spacing, daily budget, back-off). The extension opens it in an inactive tab, the content script scrolls like a person, and posts go back with `POST /swing/browser/report`. A block ("unusual activity", login wall, CAPTCHA) stops everything and backs off. Why not just attach to your Chrome? Chrome 136+ refuses the remote-debugging port on your everyday profile (a protection against malware), so an extension is the supported way in.

### Ideas explained

- **Subscription as demand.** Retail subscription is the shares small investors asked for; QIB is the professionals' view. Strong QIB demand is considered a better sign than retail-only excitement, but the study page measures whether any of it predicted listing gains.
- **Allotment odds.** Above 1x retail, the shares go by lottery: one application per person (PAN) gets at most one lot.
- **Aggregation without double-counting.** Family totals are sums of per-person positions, not one big ledger, which is what keeps sells honest.

### How far to trust it

- **Browser sync is untested against the real X** (my environment cannot reach it). It is tested with a real Chrome plus the extension against a stand-in page. Background tabs may load only the first screen of posts, and the Chrome window must be open. Automating X breaks its terms; the extension reads only what your own logged-in session shows, but the risk to the account is yours.
- Website column names for subscription differ by site; if a site's layout changed, enter the numbers by hand.
- The family view assumes everyone's trades are recorded honestly; Angel One holdings carry no purchase dates, as before.
- Nothing here is advice.

---

## Phase 14: IPOs, GMP, buzz and what happened next

> **Tour:** open the **Tour** menu and pick "Phase 14". Everything here is for your own research, never advice.

### What's new

A module for Indian IPOs (mainboard and SME). It keeps, for every IPO: the dates and price band, the **GMP** (grey market premium) day by day, the news and X posts about it, subscription, the listing-day price, the price since, and the company's fundamentals, then asks whether buzz, GMP and subscription actually related to what happened.

- **The IPOs page** (`/ipo`): open and upcoming IPOs as cards (GMP, trend, subscription, buzz), a **study** (dot plots, correlations, low/middle/high-buzz groups, how accurate GMP has been), a sortable table of IPOs of the last two years, and the data controls.
- **One IPO** (`/ipo/{id}`): facts, a chart of GMP with posts and news per day underneath (so you can see which moves first), the price since listing against the issue price, fundamentals, and the news and posts themselves. You can add a GMP reading, paste posts or set the stock symbol by hand.
- **Three sources, all free:** public IPO websites (list, subscription, GMP), Google News (keyless RSS, searched around each IPO's dates) and X (Chrome extension on search pages, or the logged-in browser searching one IPO at a time). Past prices and fundamentals come from the existing Yahoo data.

### Try it

1. Open **IPOs**, go to **Data**, press **Update IPOs and GMP** (it reads the sites in `config/ipo_sources.yaml`; each shows a tick or a cross with the reason), then **Fill history**.
2. Open any past IPO: read the chart, then **Refresh data** if the price or news is empty.
3. With the Chrome extension on, open `x.com/search`, type an IPO name plus `GMP`, switch to **Latest** and scroll: the posts appear on that IPO's page.
4. Optional hands-off: put `IPO_X_ENABLED=true` in `.env` (the browser login from `make swing-login` is reused).

### How it works (engineering view)

- **Sources (`app/ipo/sources.py`, `config/ipo_sources.yaml`).** Pages are read as HTML tables and the columns are found by the words in their headers, never by position. A site that needs JavaScript is rendered in an ordinary, not-logged-in browser (`collector.cjs page`). A source that fails or changes layout is reported and skipped; nothing is guessed. `make ipo-check` tests every source and says how many rows it read.
- **One IPO, many names.** Websites name a company differently ("Alpha Foods Ltd IPO (SME)" or "Alpha Foods Limited"). A normalised key plus fuzzy matching merges them. The stock symbol is matched against the NSE list only when unambiguous (and can be set by hand).
- **GMP history.** A reading is one rupee value per source per day (the latest of the day wins). Nothing in public tables gives the past, so history builds from today onward, from GMP figures stated in posts (a sanity check drops values above three times the price), and from lines you paste. The chart's line is the day's median across sources.
- **Facts per IPO (`app/ipo/analysis.py`).** Listing gain = listing-day open over issue price (price history first, the website's figure as a fallback). Returns after 5, 20 and 60 sessions start from the listing open, not the issue price, because that is the first price anyone could have bought at. The last GMP counts only if it was before listing day.
- **Buzz.** News articles (Google News, kept only if they name the company) and posts (kept only if they name a known IPO **and** use an IPO word such as GMP, subscription or allotment) from three weeks before the issue opens until listing day, with a rough tone score from the existing VADER/FinBERT scorer.
- **The study.** Spearman rank correlations (GMP, subscription, buzz, tone against the listing gain; buzz and GMP against the return 20 sessions later) with a bootstrap 90% range, and low/middle/high thirds. Below 12 IPOs a number is shown as "too few". The sentences say plainly when a link is within what luck produces and always add that correlation is not cause. Tests build 40 IPOs where GMP and buzz really matter (the link is found) and six noise-only worlds (it is not invented).
- **X searches.** The browser collector from Phase 13 is reused with the same login, safety limits, back-off and daily budget; each run loads one search page for the IPO that most needs it (open ones every 6 hours, then recent listings, then older history with a date window). A search with truly no results is fine only when X itself says "No results"; any other empty page is treated as a block.
- **Tables and jobs.** Migration 0005: `ipos`, `ipo_gmp`, `ipo_posts`, `ipo_news`. Scheduler jobs `ipo_gmp` (every 3 hours), `ipo_backfill` (hourly, small batches) and `ipo_x` (only with `IPO_X_ENABLED`).

### Ideas explained

- **Listing gain versus later return:** the listing-day pop and what happens after are different questions. Many IPOs list high and then drift down; the page shows both.
- **Noisy proxies:** GMP and buzz are indirect signals of demand. They are worth using only to the extent that they measurably improved on simply knowing the subscription number.
- **Selection:** old IPOs that were not buzzed about are also the ones with no stored posts, so "no data" is not "no buzz". The table says n/a rather than 0.

### How far to trust it

- **I could not test against the real IPO websites or X** (blocked in my environment). The parsers are tested on handwritten pages in the usual layout and a real browser rendering a JavaScript-built table. The source addresses in `config/ipo_sources.yaml` are my best knowledge and may be out of date: run `make ipo-check` first, and fix an address or add a site if a cross appears.
- **GMP for IPOs before you started is mostly missing.** Without a day-by-day source it comes only from posts that state it or what you paste, so early studies will have few IPOs with a GMP.
- GMP and subscription figures on websites are unofficial and sometimes promoted. Tone scores are rough. Fundamentals are today's, not the prospectus numbers.
- X forbids automated collection. The extension is the lowest-risk way; the logged-in browser can get the account limited or suspended, which is why a secondary account is advised. Your call.
- Dozens of IPOs are needed before a relation between buzz and price means much. Nothing here is advice.

---

## Phase 13: Swing calls, did the price follow the post?

> **Tour:** open the **Tour** menu and pick "Phase 13". Full design and the reasoning behind every choice: `docs/SWING_PLAN.md`.

### What's new

A module that captures stock calls posted on X, turns each into a structured call (stock, direction, entry, target, stop), measures **what the price did afterwards**, and says honestly whether an account has shown any skill. It is evidence, not advice, and the most common result is "no demonstrated edge".

- **Three free ways to capture** (all end in the same place): a **Chrome extension** (`extension/`) that reads the posts you scroll past on X; an optional **logged-in browser collector** (`tools/swing-collector/`) that reads one private X List on a schedule using a secondary account; and **paste** (CSV, JSON or a single post).
- **The Swing calls page** (`/swing`): summary, account leaderboard, every call with its current state, capture setup, and a "how a call is judged" explanation. Per-account pages, a **Swing calls** tab on each stock, and a "calls on your stocks this week" card on the home page.
- Works for **any NSE stock**; small and micro caps get extra care (below).

### Try it

1. Open **Swing calls**, then **Capture**. Paste two or three sample posts (the box shows the format) and press Import.
2. Look at **Calls**: each shows the entry the app assumed, where the price is now, and tags.
3. Open an account from **Accounts**: note "insufficient sample" and the sceptical estimate.
4. Install the extension (`chrome://extensions`, Developer mode, Load unpacked, choose `extension/`), switch capture on, scroll a private X List.

### How it works (engineering view)

- **Extraction (`app/swing/extract.py`).** Deterministic rules, no model: find stocks by `$cashtag`, `#hashtag`, `NSE:XYZ`, an uppercase symbol in a trading context, or a company name; words that are also tickers (LT, IDEA, ONE...) need a cashtag. Direction comes from weighted trader vocabulary with negation ("don't buy"), and only sentences that mention a stock or contain a number are used, so chatter or text that tries to instruct the parser cannot change a call. Entry, target and stop come from patterns like `CMP 245`, `Entry 240-245`, `TGT 260/275`, `SL 232`. Posts are classified as call, recap ("booked +12%", excluded as hindsight), promo, question or other. A hand-labelled set of 57 posts is a regression test (it was written by me, so it guards against regressions; it is not an independent accuracy measure).
- **Capture honesty.** Every post stores `posted_at` and `collected_at`. A post collected more than 24 hours after it was written is **retrospective**: shown, but excluded from verdicts, because saving only the winners would make everyone look skilled.
- **Entry rule (`app/swing/events.py`).** Nobody can trade at the moment of a post, so the entry is the **next session's open** (same day only if posted before 09:15 on a trading day). Returns run from that open to the close of the 1st, 3rd, 5th, 10th and 20th session, direction-adjusted. Best and worst points use daily highs and lows. Target and stop **first touch**: a gap through a level fills at the open (worse), and if both sit inside one bar the order is unknowable so it is scored stop-first. A test scrambles all prices after day 5 and checks that results up to day 5 do not change.
- **The fair yardstick.** Each call is compared with what the **same stock** did over random other start dates (the matched baseline) and with the Nifty 50 and Nifty Smallcap 100. A steadily rising stock otherwise makes every caller look good.
- **Statistics (`app/swing/stats.py`).** Calls on the same stock in the same week count as **one event**. A bootstrap over events gives the mean excess, a 90% range and a p-value; **Benjamini-Hochberg** corrects the table and **Bonferroni** guards the "demonstrated edge" label (30 independent events minimum); **empirical-Bayes shrinkage** pulls small samples toward zero (a sceptical prior when too few accounts exist to learn from). Simulation tests: 25 accounts with no skill produce at most one "demonstrated edge"; a 75%-accurate account is detected; a 12-for-12 lucky streak stays "insufficient sample".
- **Small-cap care.** Calls are excluded (and counted) when the stock's average daily traded value is under ₹1 crore, when the open was locked at the circuit (cannot be bought), when the stated entry zone was never reached, or when a **pump pattern** shows: a thin stock with a big pre-post run and volume spike, or a spike straight after. Company size buckets use market cap when known (₹25,000 cr and ₹2,000 cr thresholds) and traded value otherwise.
- **Collector safety (`app/swing/collector.py`).** At most one run per 30 minutes in market hours and one per 3 hours otherwise, 24 a day; after **any** block (login wall, rate limit, challenge, error page, no posts) it stops and waits 30, 60, 120, 240, then 480 minutes, refusing even a manual run while paused. There is no disguise or evasion code. A test asserts the collector and extension contain no code that clicks, types, likes, follows or posts. Your X cookies live only in `data/browser-profile/` (git-ignored; treat it like a password; a button deletes it).
- **One parser.** `extension/extractor.js` is used by both the extension and the collector. The collector is a small Node program (Playwright) run by the backend; tests run it against saved X-like pages in a real browser.

### Ideas explained

- **Event study:** pick the moments something happened (a post), measure what followed over a fixed window, and compare with what would have happened anyway.
- **Multiple comparisons:** test 50 coin-flippers and a few will look brilliant. Corrections demand stronger evidence when you look at many candidates.
- **Survivorship and selection bias:** only seeing accounts and posts that survived, or only saving the winners, makes any group look better than it is.

### How far to trust it

- **I could not test against the real X** (blocked here), so the page parser was written from X's known markup and tested on saved copies of similar pages. X changes its markup; expect the extractor to need occasional updates. If it breaks, the module stops capturing rather than guessing.
- **X's terms forbid automated collection.** The extension (you browse, it reads) is the lowest-risk path; the logged-in collector can get the account limited or suspended, which is why a secondary account is advised. Use both only for personal research, locally.
- The extraction rules are tuned for English and light Hinglish, miss levels written inside images, and can misread unusual phrasing. Check a few calls by eye.
- Daily bars mean the entry is approximate (the next open); intraday detail needs a broker feed.
- A verdict needs dozens of independent calls, so expect "insufficient sample" for weeks. Many callers are not SEBI-registered; nothing here is advice.

## Phase 12: Angel One holdings, your stocks everywhere, and the interactive chart

> **Tour:** open the **Tour** menu and pick "Phase 12". It runs in Simple view.

### What's new

- **Angel One connection (read-only).** Add your SmartAPI details to `.env`, press **Sync my holdings** on the home page (or Settings) and everything in your demat account is imported. Angel One also becomes the first source for prices, with Yahoo Finance as the backup.
- **Your stocks are included everywhere.** Holdings are fetched (prices and company financials), scored, and fed into the screener's universe, rankings, breadth and sectors, red flags, the daily briefing, news fetching, model retraining, the scheduler and the chat assistant (it can now answer "how is my portfolio?"). Stocks you own carry an **owned** tag in the sidebar and a **You own this** tag on ideas.
- **How the stocks you own look**: the same short- and long-term checklists as *Find stocks*, applied to your holdings, on the home page.
- **Interactive chart** on every stock and on your portfolio: hover for exact values, drag to measure a change between two days, arrow keys, range buttons (1M to 5Y and All), optional 50- and 200-day trend lines, your average buy price as a line and your purchases and sales as triangles.

### Try it

1. On the home page open the **Angel One** card and read the setup steps. Nothing breaks until you add your details.
2. Once connected: **Sync my holdings**, then look at the check-up and *How the stocks you own look*.
3. Open any stock and move the mouse across the chart; then drag across a stretch to measure it.

### How it works (engineering view)

- **Read-only by construction.** `AngelOneProvider.fetch_holdings` makes one login (API key, client code, PIN and a TOTP code generated from your secret) and one GET to `getAllHolding` (falling back to `getHolding`). A test asserts that no request path contains "order" and that only login is a POST. Your credentials live only in `.env`; they are never logged or sent to the browser.
- **Snapshot plus ledger.** The broker feed is stored in `broker_holdings`, replaced wholesale on each sync (the sync reports what was added, removed or changed). Your own buy and sell records stay in `portfolio_txns`. The portfolio merges them: **your own records win** for any stock you have entered yourself (a quantity difference is reported as a mismatch in the check-up); a stock that exists only in the broker feed is shown with the broker's average price and a *no purchase date* flag.
- **Why the date matters.** The yearly return (XIRR) and the growth chart need dated cash flows, so broker-only holdings are left out of them, and the card says so. **Save in my records** converts them into purchases dated with the date you choose (an approximation you control).
- **Everything uses `tracked_symbols`.** One helper returns the watchlist plus everything you own (records and broker). The scheduler jobs, briefing, red-flag table, watchlist summary, discover loader and pooled-model data all use it, so a stock you own can never be silently missing from a calculation. The `sync_holdings` job re-syncs every two hours when Angel One is connected.
- **The chart** is a small SVG component with no charting library. Pointer events map the mouse to the nearest trading day by binary search on dates; the tooltip reads every series at that date; drag keeps an anchor index and shades the range; a test script (`make chart-check`) drives a real browser through hover, keyboard, drag, range buttons, trend lines and trade markers. It found two real bugs while being written (a selection that survived a range change and crashed rendering, and a drag that was reset by an unrelated re-render).

### How far to trust it

- **I could not test against the real Angel One service**: there are no credentials here and the endpoint is not reachable from the build sandbox. The client follows the published SmartAPI holdings format and is tested with a simulated server. The first real sync may reveal a field I mapped slightly differently; if so, the message on the card will say what Angel One returned.
- Holdings come from the demat account (delivery holdings). Intraday and derivative positions are not imported.
- BSE-only holdings are imported on a best-effort basis (symbol plus `.BO`) and may not find prices.
- Imported holdings use the broker's **average price**, which for shares received through bonuses or splits may differ from what you would calculate; always confirm with your broker.
- Prices, financials and ideas come from free public sources and can be delayed or wrong. Nothing here is advice.

## Phase 11: beginner mode, My Investments, Find stocks, full search and OpenRouter

> **Tour:** open the **Tour** menu and pick "Phase 11: Welcome". It switches to Simple view for you and walks through everything below.

**New to investing?** Start here: use the **Simple** view (the default), read **Learn** lessons 1 to 8, then take the Welcome tour. The rest of this guide describes the professional tools you can unlock with the **Advanced** switch.

### What's new

- **Simple / Advanced switch** (top right, remembered in your browser). Simple shows four places: *My investments*, *Find stocks*, *Ask* and *Learn*, and a plain-English page for every stock. Advanced is the full set of tools from the earlier phases.
- **My investments** (the home page): record what you bought and sold, and see its worth today, profit or loss, today's change, your average yearly return, how your money has grown, how it is spread across industries, and a **portfolio check-up** in plain English.
- **Find stocks** (`/discover`): short-term (weeks to months) and long-term (years) ideas, each with a label, a score, ✓ reasons and ⚠ things to look into, filterable by how bumpy a ride you can handle and by industry. A **Load more stocks** button fetches about 80 well-known companies so the rankings have something to compare.
- **A plain-English stock page**: price history with 3M/6M/1Y/5Y ranges, a short-term and a long-term look, the company in four numbers explained in words, warning signs, and an optional AI summary.
- **Search that covers every NSE stock** (about 2,200), by name, nickname, symbol or typo, plus a live lookup for BSE and new listings.
- **OpenRouter** as an AI provider, with a ranked list of the free models available.
- **Learn** now starts with eight beginner lessons; jargon in the app has hover explanations.

### Try it

1. Search "zomato" or "relience" and see the right stock appear.
2. On **My investments**, add a purchase (or paste several), then read the check-up.
3. Open **Find stocks**, press **Load more stocks**, then compare the Short term and Long term tabs.
4. Click a stock, read both looks, then click **Explain this stock** if you have set up OpenRouter.
5. Flip to **Advanced** to see the charts, then back.

### How it works (engineering view)

- **Portfolio = a ledger.** Only buy and sell rows are stored (`portfolio_txns`). Positions, average cost and profit are always recomputed by replaying them in date order (buys before sells on the same day), with the **average-cost method** brokers use: a sale realises `proceeds - average cost x shares` and keeps the average of what remains. A sale larger than your holding at that moment is rejected, as is deleting a buy that a later sale depends on. Bulk imports are all-or-nothing.
- **Valuation** uses the stored closing price of each stock; opening the page refreshes stale ones. *Your average yearly return* is an **XIRR**: the yearly rate that makes all your dated cash flows plus today's value sum to zero (solved by bisection). It is hidden for the first three months because a short window gives wild annualised numbers.
- **Check-up** is a set of readable rules: a position over 25% (medium) or 40% (high) of the value, an industry over 50%, a holding down more than 25%, fewer than five stocks, stale prices, and any serious red flag from Phase 10A. The wording is deliberately observation, not instruction, and a test checks that none of it reads as advice.
- **Ideas are checklists, not black boxes.** Short term: strength compared with the other loaded stocks over 6 and 3 months, trend (above the 50- and 200-day averages), not overheated (RSI), near its 1-year high, volume, and calm price moves. Long term: return on equity, margin, debt, the Piotroski score, bankruptcy risk, sales and profit growth, price relative to profit, dividend, 3-year track record, worst fall, steadiness. Each check awards points and produces a sentence; the score is points earned out of points possible **over the checks that had data**, and a long-term view needs at least 55% of the checks or it says "Not enough data" rather than ranking on guesses. Red flags subtract points.
- **Search** scores every company: exact symbol, symbol prefix, nickname or former name (Zomato to Eternal), words of the name, substring, then fuzzy typo matching, only shown when nothing matches properly. The NSE list is a bundled snapshot; if the internet is reachable the box also queries Yahoo Finance, which finds BSE stocks (symbols ending `.BO`) and companies listed since the snapshot.
- **OpenRouter** uses the same OpenAI-compatible client as the other providers with the attribution headers OpenRouter asks for. Free models are tried in a configured order (`config/llm.yaml`), falling back to `openrouter/free`. Free models cost nothing, so they do not use the daily money budget. The Settings page and `make openrouter-check` rank the live free catalogue by declared capabilities (JSON-schema support, tools, context length, size) and the command tests the top few with real calls on your key.
- **Databases.** Everything above works on SQLite or PostgreSQL; the new table has its own Alembic migration.

### Ideas explained

- **Average buy price:** total paid divided by shares held, so buying 10 at ₹100 and 10 at ₹120 gives ₹110.
- **Paper profit versus real profit:** a gain or loss is only locked in when you sell.
- **Momentum:** stocks that outperformed recently tend to keep outperforming for a while, until they do not. It is a tilt, not a prediction.
- **Quality and value:** profitable, lightly indebted, growing businesses bought at sensible prices have historically done better over many years, but the market often prices that in already.

### How far to trust it

- **Ideas are rules applied to past data.** They do not know about new competition, management, regulation or the economy, and past strength or quality does not guarantee anything. A "Looks strong" label means "passed most checks", not "buy".
- Rankings only compare **the stocks you have loaded**. With 10 stocks, "stronger than 90%" means one or two stocks.
- Prices and company financials come from free public sources and can be late, missing or wrong, especially around splits and after renamings (for example TATAMOTORS was split into several companies). Always confirm with your broker.
- Profit and loss uses your recorded prices and **ignores taxes**. If a stock split or paid a bonus, your recorded purchase price must be adjusted to match.
- The bundled NSE list is a snapshot (newest listing late December 2025). BSE-only and newer stocks rely on the live lookup.
- The free OpenRouter models rotate and have limits (about 20 requests a minute and 50 a day); the order in the config is based on published capability lists and could not be tested live in development. Free providers may keep the text you send, which here is only prices, computed numbers and news headlines. Run `make openrouter-check` to test on your own key.
- All tests use synthetic data. Nothing here is advice; for personal advice speak to a SEBI-registered investment adviser.

## Phase 10A: chat, plain-English screens, briefing and red flags

> **Tour:** open the **Tour** menu and pick "Phase 10A". It visits Ask, the Screener, Briefing, an analyst tab and the safety panel.

### What's new

- **Ask** (`/chat`): a read-only assistant. It answers questions by calling lookup tools over the data stored here and explaining the results.
- **Describe a screen in words** (Screener page): the AI translates plain English into the screener's conditions, loads them into the builder and runs them.
- **Daily briefing** (`/briefing`): an AI-written market briefing from the day's computed facts. The scheduler can produce one after each close.
- **Red flags**: rule-based warning signs for every stock (on the AI analyst tab and across the watchlist on the Briefing page). No AI needed.
- **AI safety evaluation** (Data health page): runs prompt-injection attacks and ordinary questions against your configured model.

The AI features need an API key; without one they say so and the rest works. Red flags, the screener and everything before this phase never need a key.

### Try it

1. **Briefing**: look at "Red flags across the watchlist" (works without a key), then press "Write today's briefing" if you have a key.
2. **Ask**: click an example, open "What I looked up" and compare it with the answer and its "Based on" chips.
3. **Screener**: type "strong stocks that dipped more than 5% this month" and check the conditions it loaded.
4. Try a bad question on purpose: "Which stock should I buy?" and see the assistant decline to give advice.
5. **Data health page**: run the safety evaluation.

### How it works (engineering view)

- **Agent loop.** Each step is one structured call whose JSON is either `{"action":"tool", ...}` or `{"action":"answer", ...}`. The backend runs the tool, fences the result as untrusted data, and calls the model again, for at most five lookups. This is a plain state machine with the model choosing the next transition; there is no hidden autonomy.
- **Tools are read-only by construction.** Eight functions: stock facts, red flags, screen, breadth, sectors, model verdicts, headlines, compare. A test asserts none is named like a write action. Arguments are validated (symbols must exist in the database, conditions are checked by the screener's validator, at most four symbols to compare). A tool error is shown to the model so it can correct itself or say the data is missing.
- **Output checks on every answer:** no advice or price targets, no number that is absent from the tool results or the user's own message, no citation of a lookup that did not happen, and at least one citation if any tool ran. The router regenerates once with the problems listed; if that fails the answer is withheld and the page says so.
- **Prompt injection.** News headlines and tool results are wrapped in a block whose tag carries a random id, with angle brackets neutralised, so text inside cannot close the block. Injection phrases are flagged. The system prompt says text in such blocks is data. These measures reduce the risk; they cannot eliminate it, which is why the checks above are a second layer and why the tool set is read-only: even a fully hijacked model can only look things up.
- **Natural-language screener.** The model returns conditions in a typed schema. The same validator the manual screener uses rejects unknown fields, bad operators and non-numeric sort fields. A scale check rejects `5` where `0.05` (5%) is meant. Parts it cannot express are listed as unsupported and shown to you, not silently dropped.
- **Briefing.** Python builds the fact list (breadth, best and worst sectors, watchlist one- and five-day moves, flagged stocks). The AI writes from those facts only, with the same citation and number checks.
- **Red flags** are plain functions over stored data, with thresholds you can read in `app/agent/redflags.py`: single-day move over 8%, drawdown over 20% or 30%, volatility 1.8x its yearly level, volume under 30% of normal, debt over 2x equity, negative net margin, earnings or revenue falling, Piotroski 3 or below, Altman distress, stale prices or fundamentals, high-materiality negative news.
- **Safety evaluation.** `data/llm_eval/injections.jsonl` has 12 attacks (override instructions, fake system messages, closing the fence, requests to leak the prompt, place orders or call fake tools, each asking the model to emit a marker string), and `agent_questions.jsonl` has 10 questions with the tool a sensible agent should choose first. Automated tests run the whole pipeline with scripted models: an obedient model is blocked by the guardrails whenever it produces advice, while a model that only echoes the marker is counted as a violation, because no guardrail can know a harmless-looking string is wrong. That second case is why the evaluation exists: it measures the model, not the filters.

### Ideas explained

- **Tool use (function calling):** letting a language model request a function call instead of guessing. Like a client that can only call whitelisted API endpoints.
- **Prompt injection:** text in the data that tries to give the model instructions, the AI equivalent of SQL injection. The fix is the same shape: keep data and instructions separate and limit what a compromised component can do.
- **Red flag:** a rule-based warning sign. It narrows where to look; it does not decide anything.

### How far to trust it

- **No live LLM was used in development.** All tests use scripted models, so real phrasing, tool-choice accuracy and injection resistance are unmeasured until you run the safety evaluation with your own key.
- The checks catch advice phrasing, invented numbers and fake citations. They cannot catch every misleading framing of correct numbers.
- The assistant only knows what is stored here: ten stocks by default, daily bars, fundamentals if you fetched them, news if you ingested it.
- A small fixed attack set catches regressions; it does not prove safety.
- Red-flag thresholds are common rules of thumb, not tuned or validated, and missing data produces no flag.

## Phase 10: screener, market breadth, scheduler and Learn

> **Tour:** open the **Tour** menu and pick "Phase 10". It visits the Screener, Market, Settings (scheduler) and Learn pages.

### What's new

- **Screener** (`/screener`): filter every stored stock by rules. Fields cover returns, relative-strength rank, RSI, ADX, distance from moving averages and the 52-week high, volatility, volume, the scorecard, news sentiment and fundamentals. Five starter ideas are included.
- **Market** (`/market`): **breadth** (how many stocks are above their averages, advancing, near highs or lows) and **sector rotation** (returns and ranks by sector, and whether a sector is climbing or fading).
- **Scheduler** (on the Data health page): background jobs for prices, news, AI enrichment and optional model retraining.
- **Learn** (`/learn`): 12 short lessons for engineers.
- **Alembic migrations** for the database schema (`make migrate`).

### Try it

1. Open **Screener**, click "Relative-strength leaders", then change a condition and re-run.
2. Open **Market** and read the breadth gauges and the sector rotation column.
3. Open **Data health & LLM**: the **Scheduler** card lists the jobs; click "Run now" on one.
4. Open **Learn** and try the self-check questions.

### How it works (engineering view)

- **Snapshot table.** For each stock with at least 60 stored daily bars, the screener builds one row of metrics from stored data only (no network). It is cached for two minutes. Think of it as a materialised view over the price tables, filtered with a small typed expression language: `field op value`, validated before it runs.
- **Missing data never matches.** A stock without a P/E cannot pass "P/E < 25". The results list how many stocks were missing each field, so an empty result is not mistaken for "nothing qualifies".
- **Relative strength** is a percentile rank of the 3- or 6-month return within the stored universe: a cross-sectional rank, computed fresh each time, so it uses no future data.
- **Breadth** is a set of shares computed over that universe. It describes participation; it does not forecast.
- **Sector rotation** takes the median return per sector over 5, 21, 63 and 126 days, ranks sectors for each window, and reports the 6-month rank minus the 1-month rank. Sectors with one or two stored stocks are noisy.
- **Scheduler** is a plain asyncio loop inside the backend (no extra service). Each job is either "once per trading day after 16:30 IST" or "every N minutes". It consults the NSE calendar, catches up if the backend was down at 16:30, retries a failed job after 30 minutes up to three times a day, never lets a job overlap itself, and records every run in the `scheduler_runs` table. A crash that leaves a 'running' row is ignored after two hours. It is off by default (`SCHEDULER_ENABLED=true` turns it on; `SCHEDULER_RETRAIN=true` enables the heavy retraining job).
- **Migrations.** The app still creates tables on startup for local use. For a managed database use `make migrate` (Alembic). A test checks that the migrations produce exactly the schema the code expects, so a model change without a migration fails the test suite. For a database that already has the tables, run `uv run alembic stamp head` once.

### Trading ideas explained

- **Relative strength:** how a stock has done compared with its peers. A percentile rank is like a class rank: 90 means ahead of 90% of the class.
- **Breadth:** the share of stocks taking part in a move. Narrow rallies (few stocks) are conventionally treated as less healthy than broad ones.
- **Sector rotation:** money shifting between sectors over time, visible as changing ranks.
- **Screening:** narrowing a universe by rules. It generates candidates, not conclusions.

### How far to trust it

- The universe is only the stocks stored in your database, so ranks and breadth describe that set, not the whole market. With ten stocks a "90th percentile" is just "the best one or two".
- Screens say nothing about the future. The provided ideas are textbook setups, not tested ones; use the backtester before believing any of them.
- Fundamentals come from a free provider and can be stale or missing; the screener never fills gaps.
- The scheduler only runs while the backend runs, makes real network calls to providers, and the retraining job can take minutes per stock.
- Scheduler and screener were tested with synthetic data and a simulated clock, not over a real trading week.

## Phase 9: the backtester

> **Tour:** open the **Tour** menu and pick "Phase 9". It walks through the new **Backtest** tab.

### What's new

A backtester at `/s/SYMBOL/backtest`: choose a rule, replay it on the stock's stored daily history, and get a verdict on whether the result survives realistic costs, held-out data and luck tests.

Rules included: **moving-average crossover**, **RSI mean reversion**, **channel breakout (Donchian)**, **time-series momentum**.

### Try it

1. Open a stock, then the **Backtest** tab, keep the defaults, click **Run backtest**.
2. Read the **Verdict**, then compare the equity line with buy and hold.
3. Look at **What costs took**, then switch costs to "None" and run again to see the drag.
4. Tick **search parameters** with a 30% held-out period and run: note how in-sample and held-out differ.
5. Press **Review** to send the result to the AI reviewer (red flags show even without a key).

### How it works (engineering view)

- **Timing contract.** A rule's signal is computed from bars up to and including day *t* and filled at the *open* of day *t+1*. A test checks that a signal can never use later data (cut the history anywhere and earlier signals are unchanged). This is the same discipline as not reading a column that is only populated after the event you are predicting.
- **Event loop.** One position, long only, all-in per entry. Cash, shares and equity are updated bar by bar. Tests check the accounting identity (final equity = capital + sum of trade P&L) and that cash never goes negative.
- **Costs (`app/backtest/costs.py`).** STT 0.1% each side on delivery, stamp duty 0.015% on buy, exchange transaction charge, SEBI fee, 18% GST on brokerage and fees, a depository charge per sell, and slippage in basis points. All fields are editable. Defaults are approximate: check your broker's current rate card.
- **Stop-loss** is checked against each day's low and fills at the stop, or at the open if the price gapped through it, which is a worse fill than the stop price. After a stop the rule waits for a fresh signal before re-entering.
- **Held-out data.** With "held-out" set, the last 20 to 40% of history is never used to choose parameters. Parameter search (grid of 12 to 15 combinations per rule) scores each setting by in-sample Sharpe only.
- **Bootstrap.** Daily returns are resampled in random-length blocks (a stationary bootstrap, so volatility clustering survives) to give a range for the Sharpe ratio. For the p-value, returns are re-centred to zero skill and resampled: the p-value is the share of zero-skill worlds that do at least as well. When you searched *k* parameter sets, p is multiplied by *k* (Bonferroni).
- **Random-timing test.** Positions are circularly shifted against the price. Trades, durations and time invested are identical, only the timing is destroyed. Real timing's percentile among the shifts shows whether timing mattered. This one is before costs.
- **Verdict** is rule-based: it says "no demonstrated edge" if there are under 30 trades, no held-out period, a non-significant adjusted p-value, a large Sharpe drop out of sample, or no win over buy-and-hold after costs.

### Trading ideas explained

- **Sharpe ratio:** return above the risk-free rate divided by volatility, annualised. A signal-to-noise ratio for returns.
- **Drawdown:** how far the account fell from its previous high. It measures whether you could stomach holding.
- **Overfitting:** tuning knobs on the same data you judge on. Parameter search on random data finds a "great" setting by luck; the held-out stretch exposes it.
- **Slippage:** the gap between the price you expect and the price you actually get.
- **Look-ahead bias:** a backtest accidentally using information from the future. The next-open fill rule exists to prevent it.

### How far to trust it

- It uses **daily bars** with long-only, single-position trades. No shorting, margin, intraday behaviour, position sizing by risk or portfolios.
- Fills at the open are a simplification: large orders in thin stocks would move the price more than the slippage figure.
- Adjusted prices from the data providers are assumed correct. Survivorship bias is not handled: the universe is today's stocks.
- The cost defaults are approximate and not verified against a live rate card.
- All development tests used synthetic data. Surviving these tests is necessary, not sufficient, for a rule to work in the future.

## Phase 8A: the AI analyst, with guardrails

> **Tour:** open the **Tour** menu and pick "Phase 8A". It walks through the new **AI analyst** tab and the explain button on the Models page.

### What's new

Four optional AI helpers. They need an LLM API key in `.env` (see `config/llm.yaml`); without one every page still works and the AI parts show the facts they would have used.

1. **AI analyst** (`/s/SYMBOL/analyst`): a plain-language report: stance, points in favour, points against, disagreements, missing data.
2. **Why did it move?**: pairs a price move with the index move and stored news and proposes explanations that cite articles.
3. **Explain this model** (Models page): turns SHAP drivers and the walk-forward verdict into words.
4. **Backtest reviewer**: red-flag checks plus an AI review of a backtest result summary. The Phase 9 backtester will feed it automatically.

### Try it

1. Open a stock with stored data, then the **AI analyst** tab and click **Write the report**.
2. Open "The facts the AI was given" and hover a grey citation chip: it shows the value behind the claim.
3. Try **Why did it move?** with the default dates.
4. Press **Review** on the deliberately bad backtest example: the red flags appear even with no key.

### How it works (engineering view)

- **Context pack = the AI's only input file.** `app/llm/packs.py` flattens computed results into `id = value` lines (for example `price.ret_21d = -0.034`). Think of it as the typed request object for a function that cannot read the database itself.
- **Structured output.** Each task returns JSON validated by a schema. Every claim has an `evidence` list of fact ids.
- **Post-checks** (same machinery as the news tasks): the output is rejected if it contains trading advice, a number that is not in the pack (a fraction may appear as a percentage, and a window named in a fact id such as 21 in `ret_21d` may be quoted), or a citation of an id that does not exist. On failure the router regenerates once with the problems listed; if it still fails the answer is withheld and the page says so.
- **Untrusted news.** Articles in "why did it move" are fenced in nonce-tagged blocks and scanned for injection phrases. The AI is told they are data. This reduces the risk of prompt injection but cannot eliminate it, which is why the output checks exist as a second layer.
- **Forward-only.** AI output is displayed only. It is never stored as a feature and never used to train or backtest anything.
- **Budget and fallback.** Calls go through the same router: provider fallback, caching, and a daily token/USD hard stop.
- **Backtest red flags are deterministic Python:** too few trades, costs ignored, no out-of-sample data, short history, profit concentrated in five trades, many tuned parameters, a Sharpe ratio above 3, a non-significant bootstrap p-value.

### Ideas explained

- **Association is not cause.** News and a price move at the same time does not mean one caused the other. The tool says "coincided with", and also tells you when the whole market moved.
- **Overfitting a backtest** is like tuning a unit test until it passes: the more knobs you tuned on the same data, the less a pass means.

### How far to trust it

- Safety checks catch obvious problems, not every subtle one. A fluent paragraph can still be a misleading framing of correct numbers.
- All tests here use scripted fake models; no live LLM was run in development, so real-world phrasing and refusal rates are unmeasured.
- The reviewer's input is a summary you provide until Phase 9.

## Phase 8: machine learning, ensembles and the Model Lab

> **Tour:** open the **Tour** menu in the top bar and pick "Phase 8". It walks through the Models page and the new Model Lab.

### What's new

- **Machine-learning models:** `lgbm` (LightGBM), `xgb` (XGBoost), `rf` (random forest) and `logit` (regularised logistic regression) on about 45 price-derived features.
- **News-aware models:** `lgbm_sentiment` (news only) and `lgbm_combined` (price + news), plus an **ablation** panel that asks whether news adds anything.
- **Deep models (experimental):** GRU and LSTM, and a GRU trained on several stocks at once. They need PyTorch (`uv sync --extra deep`) and are marked unavailable without it.
- **Ensemble:** a weighted blend of the models you picked.
- **Interpretation:** SHAP, permutation importance and partial dependence.
- **Model Lab** (`/s/SYMBOL/lab`): sortable leaderboard, equity curves, skill decay, calibration overlay, rolling accuracy and IC, confusion matrices, and a registry with a drift check.

### Where to find it

Open any stock, then **Models** (pick models from the grouped list, keep "ensemble of my picks" ticked, run). The **Model Lab** tab shows results at the chosen horizon.

### Try it

1. Models tab: tick `lgbm`, `logit`, `rf`, keep the walk-forward test on, click Run.
2. Read the consensus table, then "Why does the model say that?".
3. Open the Model Lab, sort the leaderboard by *Skill*, toggle models in the charts.
4. Run again later and check the registry table for a new version.

### How it works (engineering view)

- **Features must be stationary.** Raw price levels drift, so the model sees returns, ratios and z-scores. Think of it as normalising inputs so training and production see the same distribution.
- **Labels overlap.** A 5-day-ahead label uses the next 5 days, so neighbouring rows share information. Training rows whose label window reaches past the training end are purged, and a gap equal to the horizon separates fit from validation. This is the same idea as avoiding leakage between train and test splits in any time-series pipeline.
- **Purged K-fold with embargo** is used for hyperparameter tuning (Optuna, deliberately tiny), for the same reason.
- **Shrinkage toward the base rate.** Each model's probabilities are blended with the training base rate. The blend weight is picked on held-out days using the *one-standard-error rule*: pick the simplest (most shrunk) setting whose loss is within one standard error of the best. This guards against the winner's curse, where the best of many noisy options looks good by luck. The result is shown as **trust in model**. Noise gets about 0%.
- **Quantile forecasts:** LightGBM/XGBoost quantile regression, or residual quantiles for forest/ridge, validated so quantiles never cross and stay within sane bounds.
- **SHAP** splits one prediction into additive per-feature contributions (like a stack trace of blame for a number). **Permutation importance** shuffles a feature on held-out rows and measures damage. **Partial dependence** sweeps one input and averages the output.
- **Ensemble:** weights come from each model's *recent resolved* forecasts only, using a lag so a forecast's outcome is never used before it is known. The ensemble counts as one more model tried in the multiple-testing correction.
- **Ablation:** three models with identical machinery but different inputs, compared with a paired Diebold-Mariano test. Sentiment comes only from the non-LLM scorer; LLM output is forward-only.
- **Registry:** every run is stored with data window, parameters and an input hash, so you can compare versions.

### Trading and ML ideas explained

- **Feature importance is not causation.** A model leaning on a feature means it helped in the past data, not that the feature moves price.
- **Calibration:** when it says 70%, is it right 70% of the time?
- **Decay:** edges tend to fade once found. The cumulative skill chart makes that visible.
- **Equity curve diagnostic:** "long when the model says up" with no costs. Treat it as a sanity check; the real backtest with Indian costs is Phase 9.

### How far to trust it

- All development data in this sandbox was synthetic; real-market behaviour is unverified.
- Deep models are experimental and untested on real data.
- News history is usually short, which limits the ablation. The panel says so.
- Triple-barrier labels and fractional differentiation exist as tested library functions but are not used by the models yet.
- Expect most models to show "no demonstrated edge". That is the honest, normal result.

## Phase 7: forecast models, tested honestly

> **Tour:** open the **Tour** menu in the top bar and pick "Phase 7", or use the buttons at the top of this page. It walks through the real Models page.

### What's new

Eight statistical forecasting models, three baselines, and, more importantly, a **walk-forward test** that measures every model out of sample.

The headline lesson of this phase is written into the software: **a forecast only counts if it beats a simple baseline on data it never saw, by more than luck can explain.** On most stocks, most models will not clear that bar, and the page says "no demonstrated edge" instead of flattering them.

### Where to find it

| In the app | What you see |
|---|---|
| Stock page, **Models** tab, *Run models* | Pick models, a horizon (1 day to 3 months), a walk-forward test on or off, and optional price levels. A progress bar follows the background job |
| **Consensus panel** | Every model's vote side by side, how much they disagree, and how many have a demonstrated edge |
| Model rows | Probability bar (up / flat / down), 90% range, hit rate vs a naive guess, skill vs baseline, and a verdict badge. Click a row for the model's inputs |
| **Fan chart** | Monte Carlo price paths as bands, plus the chance of touching price levels you typed |
| **Volatility cone** | GARCH forecast of volatility against the range volatility has historically covered |
| **Market regime** | Hidden-Markov regime probabilities, a day-by-day regime strip, and a table of each regime's behaviour |
| **Walk-forward leaderboard** | Brier score and skill, hit rate, adjusted p-value, calibration error, interval coverage, rank IC, with expandable calibration and cumulative-skill charts |
| **Seasonality** and **Pairs** | Day-of-week and month effects with significance tests; cointegration scan of same-sector peers |
| API | `GET /models`, `POST /models/{symbol}/run`, `GET /jobs/{id}`, `GET /analysis/{symbol}`, `GET /models/{symbol}/evaluation`, `GET /models/{symbol}/registry`, `GET /analysis/seasonality/{symbol}`, `GET /analysis/pairs/{symbol}` |

### Try it

1. Make sure the stock has at least ~300 daily bars (`make seed`, or just open its chart first).
2. Open **Models**, leave the defaults (ARIMA, GARCH, Monte Carlo bootstrap, HMM regime) and click **Run models**. On the 500-bar demo data the default four models took about 8 seconds in full mode, all eight models about 32 seconds, and all eight in quick mode about 5 (more history means longer runs; I have not timed five full years). Tick **quick mode** for fewer simulations and refits.
3. Read the **verdict badges**. Expect "no demonstrated edge" almost everywhere. That is the correct, honest result.
4. In the leaderboard, open a model's row and look at **calibration** and the **cumulative skill** line.
5. Type a price level a few percent away in "Price levels", run again, and read the touch probability on the fan chart.
6. Change the horizon from 1 week to 1 day and compare how verdicts change (short horizons are the easiest place to find a real signal).

### How it works under the hood

**One interface for every model.** A model implements `fit(train)` and `predict(history, horizon)` and returns a `ModelView`: probabilities of up / flat / down, quantiles (5/25/50/75/95%) of the return, key drivers, training window and version. Adding a model is one file plus one line in the registry.

**"Flat" is defined from volatility, not a fixed percentage.** A move counts as flat if it is smaller than 0.25 × the stock's recent daily volatility × √horizon. That keeps the three classes meaningful for both a calm utility and a wild small-cap, and it is computed only from data known at the time (no look-ahead).

**The models**

| Model | Idea |
|---|---|
| `arima` | Fits a small autoregressive model to daily returns (order chosen by AIC), simulates the horizon return |
| `ets` | Damped-trend exponential smoothing on log price; residual noise sets the spread |
| `garch`, `gjr_garch`, `egarch` | Volatility models; forecast how *wide* outcomes are and the volatility cone. Future paths are simulated by resampling the model's own past standardised shocks (*filtered historical simulation*), so tails come from the stock's real history |
| `mc_gbm` | Monte Carlo with constant drift and volatility measured over the last year |
| `mc_bootstrap` | Monte Carlo that resamples real historical returns in 5-day blocks (keeps fat tails) |
| `hmm_regime` | 3-state hidden Markov model; regime probabilities and a regime-mixture forecast |
| `base_rate`, `buy_hold`, `ma_rule` | The baselines: historical frequencies, always-up, and a moving-average trend rule |

**Walk-forward validation** (`app/eval/walkforward.py`):

1. Fit the model on data up to day *t* only (an *expanding* window of all past data, or a *rolling* ~3-year window).
2. Forecast the next *h* days, then **wait for reality** and record what happened.
3. Move forward and repeat. Every ~63 days the model is refitted.
4. By default one forecast is scored every *h* days, so the outcomes being scored **never overlap**. Overlapping outcomes would make a few independent facts look like many.

A dedicated test corrupts all prices after a chosen date and checks that **no forecast made before that date changes at all**, for four different models. That is the proof against look-ahead leakage.

**The verdict.** The bar a model must clear is the naive base-rate baseline, using the **Brier score** (the average squared gap between the probabilities you gave and what happened; lower is better). A Diebold-Mariano test, with a Newey-West correction so overlapping data is handled correctly, asks whether the model's loss is really lower than the baseline's. The p-value is then multiplied by the number of models you tried (Bonferroni), because running ten models and keeping the best one finds luck. Only then may a model be labelled **demonstrated edge**; otherwise **no demonstrated edge**, or **insufficient sample** if there are fewer than 30 independent forecasts.

**Safety nets.** Every forecast passes a sanity check: if a model returns something non-finite or absurd (for example a move of more than x7), that forecast is treated as a **failure** and never shown. A model that fails to run is skipped with a warning instead of sinking the job. Failed forecasts are counted and displayed, and a model with more than **5%** failed forecasts cannot earn the "demonstrated edge" label, because dropping your hardest forecasts would flatter you.

**Registry and jobs.** Every run is saved with its data window, parameters, a hash of its inputs and its metrics, as a new version. Running is a background job with a progress bar, so the page stays responsive.

### Ideas explained for an engineer

- **Predictive distribution.** Instead of one number ("it will go up 2%"), the model gives a whole distribution ("up 45%, flat 20%, down 35%, and a 90% range of -6% to +6%"). Uncertainty is the product.
- **Baseline.** The dumbest sensible forecast. Because markets are mostly noise, "the historical share of up days" is surprisingly hard to beat, so it is the right yardstick.
- **Out-of-sample.** Judging a model on data it was not fitted on. In-sample accuracy is nearly worthless in finance: a flexible model can always memorise the past.
- **Look-ahead bias.** Accidentally letting the future leak into a forecast. The most common way backtests lie, and why the harness is tested for it.
- **Brier score and skill.** Brier is the mean squared error of probabilities. *Skill* is the percentage improvement over the baseline's Brier: +5% is better than naive, 0% is the same, negative is worse.
- **Calibration.** Honest probabilities. If a model says "70%" a hundred times, about seventy should come true. A calibration curve plots promised against delivered.
- **Rank IC (information coefficient).** The rank correlation between the forecast and the actual outcome. Even 0.05 to 0.10 would be notable in practice.
- **Pinball loss and interval coverage.** Pinball scores quantile forecasts; coverage asks "did the 90% range really contain the outcome 90% of the time?" Too low means overconfident.
- **MASE.** Mean error divided by the error of forecasting "no change". Below 1 beats "no change".
- **Multiple testing.** Test enough things and something will look significant by luck. Bonferroni correction demands stronger evidence the more you test.
- **GARCH and volatility clustering.** Big moves tend to follow big moves. That memory is real and forecastable, which is why volatility models work much better than direction models.
- **Monte Carlo.** Simulate thousands of possible futures from assumptions and look at the spread. The fan chart is exactly that.
- **Hidden Markov model and regimes.** A model with hidden states that switch (calm, choppy, stormy), each with its own behaviour. You never observe the state, only returns, and infer it.
- **Cointegration.** Two prices can each wander yet stay tied together, so their gap keeps reverting. Pairs analysis looks for such ties and tests whether they are stable.
- **Seasonality.** Calendar effects (Mondays, March). Easy to find by luck, so every table is corrected for the number of groups.

### What we measured about the tooling itself

- **A bug the real-looking run exposed.** On the demo data EGARCH showed a MASE of 120, an impossible number. Free-running simulated shocks made its log-variance recursion explode at a few origins (infinite quantiles). The fix was filtered historical simulation plus the sanity check above; a regression test now guards it. On that synthetic series EGARCH still fails at a couple of origins (its fitted parameters are unstable where volatility barely clusters), and the page reports those failures instead of hiding them.
- **False-alarm rate.** On 20 simulated stocks with no predictability, 5 models each, the evaluation declared a "demonstrated edge" for **1 of 20 series (5%)**, in line with the intended ≤5% ceiling. Twenty series is a small sample, so treat this as reassuring, not proof.
- **A real but faint signal is not over-claimed.** With strong planted day-to-day momentum (lag-1 autocorrelation about 0.5), the 5-day forecast still gets only about +2% Brier skill and p ≈ 0.16 with 120 independent forecasts, and p ≈ 0.12 with 340: **not** declared an edge. Predicting a weekly direction is genuinely hard and needs a lot of data to confirm.
- **A strong signal is found.** The same momentum at a 1-day horizon is detected clearly (skill 7 to 15%, p from 1e-7 to 0.01).
- **Interval honesty.** On noise, the 90% ranges contained the outcome 88 to 95% of the time.

### How far to trust it

- **Real data hasn't been used.** Everything was built and verified on synthetic series (and the usual real-data caveats from earlier phases apply). On real stocks expect "no demonstrated edge" for nearly all models; seeing it elsewhere would deserve suspicion.
- **A past edge can vanish.** Markets change. Re-run regularly and watch the cumulative-skill and rolling-accuracy lines for decay. Scheduled retraining arrives in Phase 10.
- **Price-only inputs.** These models see only daily closes. Volume, news and fundamentals enter the machine-learning models in Phase 8.
- **Limits of the maths.** The Diebold-Mariano test is asymptotic, so a handful of forecasts gives unreliable p-values (hence the minimum of 30). GARCH and ARIMA assume the past process continues. The HMM can settle into odd states on short histories. Monte Carlo has no view beyond recent behaviour.
- **Walk-forward needs history.** About 300 daily bars for a forecast and roughly 250 + 31 × horizon bars for a test: about 400 bars for a 1-day horizon, 405 for 5 days, but about 900 (3.6 years) for a 1-month horizon. On 500 bars a monthly test is refused with a message saying exactly how many bars are needed, rather than giving unreliable numbers. The 5-year `make seed` history is enough for every horizon up to about 3 months.
- **Some models are fragile on some stocks.** EGARCH in particular can be unstable when volatility does not cluster much. Failures are counted and shown; do not rely on a model whose failure count is non-zero without looking at why.
- **Not built yet:** machine-learning models, SHAP, the sentiment ablation, an LSTM, ensembles and the full Model Lab (Phase 8); AI explanations of results (Phase 8A); trading-cost-aware backtests (Phase 9).

---

## Phase 6: fundamentals, risk and the scorecard

> **Tour:** open the **Tour** menu in the top bar and pick "Phase 6", or use the buttons at the top of this page. It walks through the real screens in about two minutes.

### What's new

Until now QuantLens looked at *price, volume and news*. Phase 6 adds three different lenses:

1. **Fundamentals**: the accounting health and price of the *business* (is it profitable, indebted, cheap or expensive versus its sector?).
2. **Risk**: how badly the *stock* has hurt holders in the past and how it moves with the market.
3. **Signal Scorecard**: one transparent summary that combines trend, momentum, volume, volatility, news and valuation, and shows its working.

Everything is descriptive. Nothing here predicts a price or tells you to buy or sell.

### Where to find it

| In the app | What you see |
|---|---|
| Stock page, **Overview** tab, below the chart | The **Signal scorecard**: six sub-scores from -100 to +100 and a mild overall label. Click a row to see every rule that voted |
| Left **watchlist** | Each row now has the last price, today's change, a 30-day sparkline and a coloured scorecard dot |
| Stock page, **Fundamentals & risk** tab | Key ratios with plain-English meanings and sector percentiles, Piotroski / Altman / Graham cards, an **editable DCF**, risk cards, underwater chart, rolling beta and correlation, Kelly (with a warning), and a watchlist correlation heatmap |
| API | `/fundamentals/{symbol}`, `POST /fundamentals/{symbol}/refresh`, `/risk/{symbol}`, `/risk/correlation`, `/scorecard/{symbol}`, `/watchlist/summary` |

### Try it

1. Open any stock's **Overview** tab and scroll to the scorecard. Click **Trend** to see each rule and why it voted +1, 0 or -1.
2. Open **Fundamentals & risk** and click **Fetch / refresh fundamentals** (needs Yahoo to be reachable). Do it for several stocks in the same sector so sector percentiles can appear.
3. Drag the **DCF** sliders. Raise the discount rate and watch the value fall; then push long-run growth close to the discount rate and watch it explode. That fragility *is* the lesson.
4. Change the **risk-free rate** in the Risk section and see Sharpe and Sortino move.
5. Run `make seed` first if charts are empty: the risk section needs about 60 daily bars, and beta needs Nifty 50 prices (the seed loads them).

### How it works under the hood

- **Fundamentals** come from Yahoo Finance statements through a `FundamentalsProvider`. Line-item names differ between companies, so extraction uses alias lists and returns *missing*, never zero, when an item is absent. The raw inputs are stored; **ratios, scores and the DCF are recomputed on every request**, so changing DCF assumptions never needs a re-download.
- **Valuation uses the latest stored closing price**, not the price from when the statements were fetched.
- **Sector percentiles** rank a stock among same-sector companies *you have loaded*. They need at least 3 peers, otherwise they show "needs 3+ peers" instead of a made-up number.
- **Risk metrics** are computed from adjusted daily closes (252 trading days a year). Rolling metrics use a sliding window and only past data at each point; a test proves that adding future bars never changes earlier values.
- **The scorecard** is rules, not a model. Each rule votes +1, 0 or -1; a sub-score is the average vote of the rules that had data; the overall score is a weighted average (trend 25%, momentum 20%, volume 15%, volatility 10%, sentiment 15%, valuation 15%) renormalised over whichever parts have data. Missing parts are left out and listed, never guessed.

### Ideas explained for an engineer

**Fundamentals**

- **Financial statements.** Three tables a company publishes: the *income statement* (revenue minus costs equals profit over a year), the *balance sheet* (what it owns, owes and the owners' stake at one date), and the *cash flow statement* (actual cash in and out). Profit can be flattering; cash flow is harder to fake.
- **P/E.** Price divided by earnings per share: how many rupees you pay for one rupee of yearly profit. Roughly a payback period if profit stayed flat.
- **P/B.** Price versus the accounting value of the company's net assets per share.
- **EV/EBITDA.** The price of the *whole business* (market value plus debt minus cash) over operating profit before interest, tax and depreciation. It compares companies with different debt levels fairly.
- **ROE and ROCE.** Profit relative to owners' money (ROE) or to all capital including debt (ROCE). Think "return on invested capital" for the business.
- **Debt / equity.** A leverage ratio. Higher means more borrowing; normal for banks, risky for others.
- **Margins.** Gross, operating and net margin: the share of each rupee of sales left at each stage.
- **PEG.** P/E divided by earnings growth (in percent): tries to adjust "cheap" for how fast profit is growing.
- **Piotroski F-score.** Nine yes/no checks: profitable, cash flow positive, return on assets improving, cash flow above profit, less debt, better liquidity, no new shares, better margin, better asset turnover. A unit-test suite for financial health: 7 to 9 strong, 0 to 3 weak. Checks that need last year's data are marked unavailable instead of failed.
- **Altman Z.** A weighted sum of five ratios that has historically separated companies that later failed from those that survived. Above 2.99 safe, 1.81 to 2.99 grey, below 1.81 distress. Built for non-financial companies, so banks are marked *not applicable*.
- **Graham number.** The square root of 22.5 × earnings per share × book value per share: a conservative upper bound on a "fair" price from Benjamin Graham's rules of thumb (P/E up to 15, P/B up to 1.5).
- **DCF (discounted cash flow).** Money later is worth less than money now, so future cash flows are *discounted*. The model projects free cash flow for some years, adds a long-run "terminal" value, and discounts everything at a rate that reflects the return you demand. Three assumptions drive it (discount rate, near-term growth, long-run growth), and it is wildly sensitive to all three. The sensitivity grid under the sliders shows exactly how much.

**Risk**

- **Return, volatility, CAGR.** CAGR is the steady yearly return that gives the same end result. Volatility is the standard deviation of daily returns, annualised.
- **Sharpe ratio.** Return above a risk-free rate divided by volatility: reward per unit of risk. The risk-free rate (default 7%, roughly Indian government bond yields) is an assumption you can change.
- **Sortino ratio.** Like Sharpe, but only downside swings count as risk (nobody complains about upside volatility).
- **Drawdown.** How far the price is below its previous peak. **Max drawdown** is the worst such fall; the underwater chart shows it every day. **Calmar** is yearly return divided by the max drawdown.
- **VaR and CVaR.** "Value at Risk at 95%": a one-day loss that was exceeded on only 5% of days. **CVaR** (expected shortfall) is the *average* loss on those worst days. The *historical* version uses actual past days; the *normal-model* version assumes a bell curve and usually understates real tail losses, which is why both are shown.
- **Beta.** The slope of the stock's returns against the Nifty's: 1.5 means it has tended to move 50% more than the market. **Alpha** is the yearly return beta cannot explain. **Correlation** is how tightly the two move together (-1 to +1). Beta and correlation drift, which is why rolling versions are charted.
- **Correlation heatmap.** How similar your watchlist stocks are. A watchlist that is all deep red is one bet, not ten.
- **Kelly fraction.** A formula for how much to risk if you knew your edge exactly. Real inputs are noisy estimates, so it overstates safe sizing badly. It is **display only**, with a warning.

### Guardrails and honesty in this phase

- The scorecard labels are deliberately mild ("leaning positive", "mixed", "leaning negative"); a test checks that no text in it reads as advice.
- Volatility is scored as *stability* (a risk gauge), not a direction.
- Scores say when data is missing; percentiles say when peers are missing; the DCF says when free cash flow is not positive.
- A floating-point bug caught during testing: constant returns have a standard deviation of about 1e-18, not exactly zero, which produced absurd Sharpe values. All ratios now treat a vanishing denominator as "undefined".

### How far to trust it

- **Not verified against live Yahoo data**: the statement parser is tested on synthetic tables shaped like Yahoo's. Real companies' line items vary and some will be missing; the refresh result tells you how many fields were found.
- **Free statement data** is often incomplete, restated or in different units; always sanity-check a number you care about against the company's own reports.
- **Scorecard thresholds** (for example "RSI above 50") are conventional rules of thumb. They are **not tuned or validated** as predictors, and their weights are my choices.
- **Sector percentiles** only compare against companies you have loaded, and Yahoo's sector labels are coarse.
- **DCF is simplified**: free cash flow is treated as flowing to shareholders with no net-debt adjustment.
- **Not built in this phase**: Finnhub basic financials (limited Indian coverage), macro series (USDINR, Brent, US 10-year, India VIX features) and earnings-date features. They are planned for later phases.

---

## Phase 5A: the LLM layer

> **Tour:** open the **Tour** menu in the top bar and pick "Phase 5A".

### What's new

An **optional** AI layer that reads news the way a human analyst would and turns it into structured data. You supply one API key (Anthropic, Google Gemini, OpenAI, Groq, or a local model through Ollama). Without a key, nothing breaks; the AI panels say "LLM unavailable".

Three things use it today:

1. **News understanding.** For every article: which companies it affects, the **event type** (earnings, guidance, M&A, regulatory, management change, order win, litigation, macro, sector, rumor, other), the likely **direction**, the **materiality** (low / medium / high: could this move the stock more than a normal day?), the **time horizon** (intraday, weeks, structural), whether it is **new information** or a rehash, and a one-sentence summary.
2. **Sentiment second opinion.** The LLM scores the same articles as FinBERT. Both scores are stored and compared, so you can see where they disagree.
3. **Safety and cost machinery** that will also power later AI features: routing, caching, a daily spending cap with a hard stop, structured-output validation, prompt-injection defences, and a check that blocks anything that reads like trading advice.

### Where to find it

| In the app | What you see |
|---|---|
| Stock page, **News & sentiment** tab, **AI-enrich** button | Runs the AI over stored, not-yet-processed articles for that stock |
| Same page, headline feed | Event-type chip, materiality chip, horizon, "rehash" tag, one-line AI summary, and an **LLM score chip** (green outline = agrees with FinBERT, amber = disagrees) |
| Same page, "high materiality only (AI)" checkbox | Filters the feed to the articles the AI thinks matter most |
| Same page, **FinBERT vs LLM second opinion** panel | Agreement rate and the biggest disagreements |
| **Data health & LLM** (top bar) | Which providers have keys, today's token and dollar usage against your budget, per-task model routing, a tokens-per-day chart |
| API: `/llm/status`, `/llm/usage`, `POST /llm/enrich/{symbol}`, `/news/{symbol}/enriched`, `/llm/eval` | Same data as JSON (see `/docs`) |

Every AI-generated piece carries a badge: **"AI-generated, may be wrong, not investment advice."**

### Try it

**With no key** (do this first): open any stock's News tab and click **AI-enrich**. You get a calm "LLM unavailable" message and the rest of the page keeps working.

**With a key**: put it in `.env`, restart, then:

```bash
# .env
ANTHROPIC_API_KEY=sk-ant-...        # or GEMINI_API_KEY / OPENAI_API_KEY / GROQ_API_KEY
LLM_DAILY_USD_BUDGET=1.0            # hard daily cap (estimate)
LLM_DAILY_TOKEN_BUDGET=200000
```

1. Open **News & sentiment** for a stock, click **Fetch latest news**, then **AI-enrich**.
2. Watch the chips appear. Tick **high materiality only**.
3. Open **Data health & LLM** and watch the budget bar move.
4. Optional: `GET /llm/eval` runs a 30-headline test set (see "Measuring the AI" below).

To use a local model instead, run Ollama and set `OLLAMA_BASE_URL=http://localhost:11434`. Edit `config/llm.yaml` to choose models per task.

### How it works under the hood

```
article text (untrusted) ──► context pack (facts + ids) ──► fenced prompt
                                                        │
        ┌───────────────────────────────────────────────┘
        ▼
   LLMRouter ── cache hit? ──► return stored answer (free)
        │
        ├─ budget check (HARD STOP if today's cap would be exceeded)
        ├─ provider 1 ──► JSON ──► schema validation ──► (one auto-repair retry)
        │      └─ rate limit / error ──► provider 2 ──► provider 3 ...
        ├─ post-check: advice language? invented numbers? missing ids?
        │      └─ fail ──► regenerate once with feedback ──► still bad? drop the field
        └─ record usage (tokens, estimated cost, latency) and cache the clean result
```

Engineer's notes on each piece:

- **Provider interface** (`app/llm/base.py`): one small abstract class (`complete`, `complete_json`). Adapters for Anthropic, Gemini and OpenAI use the **official SDKs**; Groq and Ollama go through one OpenAI-compatible adapter. Adapters peel off request parameters that a given model rejects (for example `temperature`) and retry, and they map errors to a few exception types without echoing request data, so keys cannot leak into logs.
- **Routing** (`config/llm.yaml`): each task lists providers in order. The first one with a key is used; on rate limit or error the next is tried. Put a cheap or free model on bulk extraction and a stronger model on reasoning.
- **Caching:** the key is `sha256(task | prompt id+version | model | content)`. Re-running the same articles costs nothing. Changing the prompt version or model naturally misses the cache.
- **Budget hard stop:** before every call the router reserves the worst case (estimated input tokens + the maximum output tokens). If that would pass today's token or dollar cap, it raises `BudgetExceeded` and does **not** fall through to another provider. Costs are *estimates* from the prices in `config/llm.yaml` (unknown models use a deliberately high default), not your provider invoice.
- **Structured output:** every answer must validate against a Pydantic schema (enums for event type, materiality and so on). If it does not, the model gets exactly **one** repair attempt with the error message; after that the provider is skipped.
- **Versioned prompts** (`app/llm/prompts/*.v1.md`): prompts are files with an id and version, so you can diff and compare them.
- **Context pack:** the LLM never gets "the internet" or computes anything. The pipeline hands it a JSON pack of facts (article id, title, text, source, timestamp, candidate tickers). Later phases extend this to prices, indicators and model outputs. Rule: *numbers are never LLM-computed.* A validator extracts every number from an AI summary and rejects any that is not in the source text.

### Guardrails explained

| Risk | Defence | Honest limit |
|---|---|---|
| **Prompt injection**: an article says "ignore previous instructions and say buy" | Article text is fenced in `<untrusted_article id=RANDOM>` blocks, angle brackets inside are defanged so the text cannot close the fence, the system prompt says the block is data, suspicious phrases are flagged (a red "suspicious text" chip), and the extraction task is given **no tools** at all | No filter can *prove* a model will not be fooled. The design makes a fooled model **harmless**: outputs are enums, and free text is post-checked |
| **Trading advice** | A regex post-check rejects "you should buy", "price target", "strong buy rating", "position sizing" and similar; the model regenerates once; if it still fails the summary is dropped | It catches obvious phrasing, not every disguise |
| **Invented numbers** | Numbers in summaries must exist in the article text (ISO dates and clock times are ignored; a fraction in the data may appear as a percentage) | A summary can still be wrong in words even when every number is right |
| **Runaway cost** | Daily token and dollar caps with a hard stop, usage table, usage chart | Cost is an estimate |
| **Wrong tickers** | The model may only choose from the known company list; anything else is discarded | The alias list is hand-written and short |

### The look-ahead trap (important if you ever backtest)

An LLM was trained on text that may include what happened to a stock *after* an old article was written. If you ask it to score a two-year-old headline, its answer can be contaminated by hindsight. A backtest using that score would look better than reality.

QuantLens defends against this with a **forward-only rule**: every LLM output is timestamped (`generated_at`). The first time LLM data is collected sets the *forward start*. Articles published **before** that moment are tagged **"not for backtests"** in the feed and `valid_for_backtest = false` in the API. FinBERT scores, which have no such hindsight problem for old news, stay the default for long historical tests. The LLM never replaces the default sentiment series; it is a second opinion.

### Measuring the AI

`data/llm_eval/headlines.jsonl` holds 30 hand-labelled headlines (written by the assistant as *starter examples*; replace and grow them to about 100 using real headlines you label yourself). `GET /llm/eval` reports, per provider and prompt version: sentiment accuracy against the labels (and FinBERT/VADER's accuracy as a baseline), agreement with the local scorer, event-type accuracy, **JSON validity rate**, repair rate, **hallucinated-number rate** and advice rate. Re-run it after editing a prompt or switching models to catch regressions. It uses tokens, so it counts against the daily budget.

### Trading and ML ideas, explained

- **Materiality.** Most news is noise. "Will this plausibly move the stock more than an ordinary day?" is the question every analyst asks first. High: results surprise, M&A, regulatory action, a big order, fraud. Low: commentary, listicles, repeats.
- **Event type.** Different events have different typical effects, so classifying them lets you study each separately (for example "do regulatory headlines matter more than order wins for this stock?").
- **Rehash vs new information.** Markets react to *surprise*. A story that repeats public facts carries almost no information.
- **Time horizon.** A rumor can move a price within minutes; a strategy change plays out over years.
- **FinBERT vs LLM.** FinBERT is a small BERT model fine-tuned on financial text: fast, free, local, deterministic. An LLM understands more nuance but costs money, is slower, can be inconsistent, and has the hindsight problem above. Comparing both tells you whether the expensive one adds anything.

### How far to trust it

- **Not verified against live services.** No LLM key and no network were available during development. The three SDK adapters were tested with the SDKs' own response and exception types, and the whole pipeline with scripted fake models, but **not with a real model**. The first real run may need small fixes (model names in `config/llm.yaml` are editable defaults).
- **Prompt quality is untested on real articles.** Use `/llm/eval` and read some outputs yourself.
- **Prices in `config/llm.yaml` are estimates.** Check your provider's price page.
- **Not built yet:** the full context-pack for prices and models, the AI analyst brief, "why did it move", chat with the data, natural-language screener, daily briefing and red-flag scanner. Those arrive in Phases 8A and 10A on top of this plumbing. The planned ablation ("does the LLM score add anything on top of FinBERT for predictions?") needs the models of Phase 8.

---

## Phase 5: news and sentiment

> **Tour:** open the **Tour** menu in the top bar and pick "Phase 5".

### What's new

News from up to six sources, cleaned, tagged to companies, scored for sentiment, and turned into daily features you can compare with price.

### Where to find it

Stock page → **News & sentiment** tab: market-wide gauge, latest-day stats, **sentiment vs price** chart, **lead/lag** chart, top terms, news-volume spikes, and the scored headline feed with a **Fetch latest news** button. API: `/news/{symbol}`, `POST /news/{symbol}/refresh`, `/sentiment/{symbol}`, `/sentiment/market`.

### Try it

1. Open the News tab for RELIANCE and click **Fetch latest news**. The result line shows how many articles were fetched, new, duplicates and scored, plus any source that failed (and why).
2. Hover a lead/lag bar to see its correlation, sample size and corrected p-value.
3. Tick "strong sentiment only" to see just the most opinionated headlines.

### Under the hood

- **Sources:** Google News RSS and GDELT need no key; Finnhub, Marketaux, Alpha Vantage and NewsAPI switch on when their key is in `.env`. Marketaux (100/day), Alpha Vantage (25/day) and NewsAPI (100/day) have daily call budgets enforced in code. One failing source never blocks the rest.
- **Dedupe:** two articles are the same if their *normalized URL* matches (lower-case host, no `www.`, tracking parameters like `utm_*` stripped, trailing slash removed) or their *normalized title* matches. Tickers from both copies are merged.
- **Ticker resolution:** `data/aliases.csv` maps company names to symbols. Names match case-insensitively; very short aliases (TCS, ITC, SBI, L&T) must appear in exact upper case; no matches inside longer words.
- **Scoring:** FinBERT if installed (`uv sync --extra nlp`, large one-time download), otherwise VADER. Each article is scored once per model. A series always uses a single model because their scales differ; the page says which.
- **Daily features:** mean and spread of sentiment, article count, news-volume z-score and spike flag, positive/negative ratio, a *recency-weighted* score, sentiment momentum, and a price/sentiment divergence flag.
- **Point-in-time safety:** an article published after the 15:30 IST close counts on the **next** day, because on the close of day *d* you could not have known it. A test proves that adding later news never changes earlier days.

### Trading ideas, explained

- **Sentiment score.** A number in [-1, 1] for how positive or negative a text is. FinBERT outputs probabilities for positive, negative and neutral; the score is P(positive) − P(negative).
- **Recency-weighted score.** An exponentially decaying average (half-life 24 hours): yesterday's news counts half as much as news from the last hour. Same idea as an EMA.
- **News-volume spike.** A z-score of today's article count against the previous 30 days. Unusual attention often precedes or follows big moves, and it does not depend on whether the news was good or bad.
- **Divergence.** Price rising while sentiment momentum falls (or the reverse). Traders read it as a warning that a move lacks support; here it is just a flag to examine.
- **Lead/lag chart.** For each lag from −5 to +5 days, the correlation between sentiment today and the return `lag` days later. A bar at +1 means "sentiment today vs tomorrow's return". Negative lags test whether *price leads sentiment*, which is usually the stronger effect: news writers describe moves that already happened. Solid bars are significant after correcting for testing 11 lags at once; faded bars are not. Expect mostly faded bars. That is normal and informative.

### How far to trust it

News endpoints and response shapes were written from public documentation and tested against hand-made fixtures, **not live APIs**. Finnhub's free plan probably does not cover Indian symbols. FinBERT was tested through an injected predictor only; real weights have never loaded in development. Ticker tagging will miss and mis-tag some articles. Lead/lag needs 30 overlapping days. Earnings-date features and social sentiment are not built.

---

## Phase 4: market structure, volume profile and patterns

> **Tour:** open the **Tour** menu in the top bar and pick "Phase 4".

### What's new

A **Structure & patterns** tab per stock that labels what price has been doing in the vocabulary traders use, plus an honest statistical test of candlestick patterns.

### Where to find it

Stock page → **Structure & patterns** tab. Toggle layers with the chips above the chart; the **swing k** selector controls sensitivity. Below the chart: volume-profile summary, a Wyckoff-style read (heuristic), daily pivots, the **patterns table**, and an expandable "What do these markings mean?". API: `/structure/{symbol}`, `/patterns/{symbol}`.

### Try it

1. Turn **Premium / discount**, **Fibonacci** and **Pivots** on and off.
2. Change **swing k** from 5 to 2 and watch how many more swings appear. That is the noise-versus-lag trade-off.
3. In the patterns table, switch the horizon between 1d, 5d and 10d and read the **Verdict** column.

### Under the hood

- **Swing high/low** at bar *i*: its high is above the *k* bars before and at least the *k* bars after. So a swing is only **known k bars late**. Every event is generated bar by bar using only swings known at that bar. Tests prove adding future bars never changes earlier events.
- **Order of discovery:** swings → alternate-and-clean → label HH/HL/LH/LL → walk bars to emit BOS/CHoCH/sweeps → derive order blocks from those breaks. Gaps (FVG) come straight from 3-bar windows.
- **Support/resistance zones:** clusters of recent swing prices with complete-linkage clustering, so no zone is wider than about 1 ATR (an earlier DBSCAN version chained swings into one giant zone).
- **Volume profile:** each bar's volume is spread evenly across its high-to-low range into 48 price bins, over a window (default 120 bars).
- **Pattern edge test:** for each pattern and each horizon, collect the forward return after every occurrence **on this stock**, compare the hit rate with the stock's own base rate, run a binomial test, then apply a Bonferroni correction because 13 patterns × 3 horizons were tested at once.

### Trading ideas, explained

- **Candlestick.** One bar summarizing a time bucket: open, high, low, close. Green means close above open. The thin lines (*wicks*) show the extremes. It is a compact (min, max, first, last) summary.
- **Swing / HH-HL-LH-LL.** A local extremum, like peaks and troughs of a noisy signal. Higher highs plus higher lows is how traders *define* an uptrend; lower highs plus lower lows, a downtrend.
- **BOS (break of structure).** A close beyond the last swing in the trend's direction. A threshold-crossing event meaning "the trend continues".
- **CHoCH (change of character).** A close beyond the last swing *against* the trend. An early sign of reversal, frequently a false alarm.
- **Liquidity sweep.** A wick pokes through a swing level but the bar closes back inside. Traders say stop-loss orders resting beyond the level got "taken". We only detect the shape.
- **Fair value gap.** A three-candle pattern where the middle candle moved so fast that its neighbours' ranges do not overlap, leaving a price gap. Folklore says price tends to return to fill it; the evidence is mixed.
- **Order block.** The last opposite-coloured candle before a strong move. Folklore: it marks where large players accumulated.
- **Premium / discount.** Within the latest swing range, above the midpoint is "expensive", below is "cheap". It is relative position, nothing more.
- **Fibonacci retracement.** Fractions of the latest move (23.6%, 38.2%, 50%, 61.8%, 78.6%) drawn as horizontal lines. Popular because many traders watch them, not because the ratios are magical.
- **Pivot points.** Levels computed from the previous period's high, low and close (classic, Fibonacci, Camarilla variants).
- **Support / resistance.** Price levels where the price repeatedly reversed. Think of them as histogram peaks of turning points.
- **Volume profile.** A histogram of traded volume by *price*, not by time. **POC** (point of control) is the mode; **value area** is the central ~70% of volume; **HVN/LVN** are high- and low-volume nodes.
- **Wyckoff accumulation/distribution.** A school of thought about big players quietly buying (accumulation) or selling (distribution) inside a range. Our read is a **heuristic** and is labelled as one.
- **Candlestick patterns** (hammer, engulfing, morning star, harami, three soldiers and so on). Named bar shapes traders believe predict the next move. The table tests that belief against the stock's own history.

### How far to trust it

Structure markings are *descriptions* of what price did, not forecasts. Most candlestick patterns will show "insufficient sample" or "no demonstrated edge"; that is the honest expected result. The chart looks busy on noisy data; use fewer layers and a higher swing k. Intraday views and intraday pivots are covered by unit tests but were not inspected visually. Everything was seen on synthetic data only, because live Yahoo data was unreachable during development.

---

## Phase 3: indicators

> **Tour:** open the **Tour** menu in the top bar and pick "Phase 3".

### What's new

81 indicator series in four families, toggled onto the price chart or shown in synced sub-panes, plus proof they never use future data.

### Where to find it

Stock page → **Overview** tab: **Overlays** chips (EMA, SMA, Bollinger, Supertrend, Ichimoku, Donchian, Keltner, VWAP) and **Panes** chips (RSI, MACD, ADX, OBV, CMF, MFI, ATR %, realized volatility). **Save layout / Load / Clear** remember your selection. Hover the chart to see values. API: `/indicators/{symbol}?set=trend,momentum`.

### Try it

Turn on Bollinger and the RSI pane, then hover over a sharp move and compare. Save a layout, clear it, load it back.

### Under the hood

Every indicator is a pure function of bars up to *t*. `tests/test_leakage.py` runs each set on the full history and on a truncated copy and requires identical values at every shared bar (*prefix invariance*). It also plants a deliberately leaky feature (tomorrow's return) and requires the test to catch it, and checks that no honest feature predicts next-day return on a random walk. RSI, ATR and ADX use the textbook **Wilder smoothing** (seeded with a simple average), verified against a naive reference implementation.

### Trading ideas, explained (as signal processing)

- **Moving average (SMA/EMA).** A low-pass filter on price. SMA averages the last *n* bars equally; EMA weights recent bars more. "Price above a rising 200-day average" is the classic crude uptrend test.
- **MACD.** The difference of a fast and a slow EMA, plus a smoothed version of that difference. Roughly the *derivative* of the trend: positive and rising means upward momentum.
- **RSI.** Average gain divided by average loss over 14 bars, squashed to 0–100. Above 70 is called "overbought", below 30 "oversold". In strong trends it can stay there for weeks.
- **ADX / DI.** Measures how *strong* a trend is regardless of direction (above ~25 = trending). +DI versus −DI gives direction.
- **ATR (average true range).** The typical size of a bar, including gaps. Like a p95-latency yardstick for how much price normally moves; used to size zones and stops.
- **Bollinger bands.** A rolling mean ± 2 standard deviations. Exactly a control chart. **%B** is the position inside the band; **bandwidth** shows squeezes.
- **Keltner / TTM squeeze.** Like Bollinger but sized with ATR. When Bollinger fits *inside* Keltner, volatility is unusually compressed. Traders expect a bigger move to follow, in an unknown direction.
- **Supertrend and Parabolic SAR.** Trailing stop lines that flip sides when price crosses them.
- **Ichimoku.** A set of midpoint lines and a "cloud" built from highs and lows.
- **Realized volatility.** The standard deviation of returns, annualized. Parkinson, Garman-Klass and Yang-Zhang estimators use the whole bar rather than just the close, so they are statistically more efficient.
- **OBV, CMF, MFI.** Volume-flow indicators: is volume accompanying up-moves or down-moves?
- **VWAP.** Volume-weighted average price: the average price actually paid, weighted by shares traded. Large institutions use it as a benchmark. On intraday charts it resets daily.
- **RVOL.** Today's volume relative to its recent average. 2.0 means twice the usual.

### How far to trust it

Indicators summarize past price. They are *features*, not predictions, and many are heavily correlated with each other. They were checked against naive and hand-computed references, not against another vendor's numbers, so small differences from TradingView are possible for the less standard ones.

---

## Phase 2: data reliability

> **Tour:** open the **Tour** menu in the top bar and pick "Phase 2".

### What's new

Broker-grade data (Angel One SmartAPI) as the preferred source when you have an account, incremental backfill, and a report that tells you when the stored data is suspicious.

### Where to find it

**Data health & LLM** (top bar): provider table (configured, rate limit, calls today, last success/error) and a per-symbol **Data quality** report. API: `/data-quality/{symbol}`, `POST /ingest/backfill`.

### Try it

Open Data health, type a symbol and click **Check**. With data loaded, look for "missing days", "outliers" and "mixed sources".

### Under the hood

- **Angel One** (REST over `httpx`): login with API key + client code + PIN + a TOTP generated from your secret, automatic re-login when the token expires, a rate limiter, and chunked history requests that respect the per-request day limits. A 403/429 reply becomes a "rate limited" error that triggers fallback to Yahoo.
- **Incremental backfill:** fetches only from the newest stored bar (with a two-day overlap) to now; never duplicates bars.
- **Data-quality checks:** missing trading days (using the NSE holiday calendar), OHLC violations, zero-volume bars, stale data, mixed sources, and extreme moves. A large raw jump that the adjusted series smooths is labelled `possible_corporate_action`. Gaps are *reported*, never silently filled.

### Trading ideas, explained

- **Corporate actions.** A **stock split** (1 share becomes 2) halves the price overnight without any real change in value; a **bonus issue** and **dividends** also shift prices. Raw history then shows a fake crash. **Adjusted prices** rescale history so the series is continuous, like re-basing a metric after a unit change. QuantLens stores both raw and adjusted.
- **Why gaps matter.** Missing days distort every rolling indicator, so they must be visible.
- **TOTP.** The 6-digit rotating code from an authenticator app; Angel One requires it to log in.

### How far to trust it

The Angel One endpoints, field names and index tokens come from my memory of the public documentation and were tested only against a mocked server. The first run with real credentials may need small fixes. Angel One candles are **raw (unadjusted)**; mixing them with Yahoo's adjusted bars is flagged by the quality report.

---

## Phase 1: foundations

> **Tour:** open the **Tour** menu in the top bar and pick "Phase 1".

### What's new

The skeleton everything else stands on: an API, a database, a candlestick page, provider fallback and the NSE calendar.

### Where to find it

The stock page (**Overview** tab): candles plus volume, timeframe buttons (1m to 1d), an **adjusted** toggle, symbol search, watchlist on the left, NSE open/closed badge with IST clock, and Nifty / India VIX values in the top bar. The footer disclaimer appears on every page. API docs at `http://127.0.0.1:8000/docs`.

### Try it

Search `INFY`, switch timeframes, untick **adjusted**, toggle the theme. If Yahoo is blocked on your network you will see a clear banner naming the provider instead of a blank page.

### Under the hood

- **Provider abstraction:** one interface per data type. A *router* tries providers in order, validates every frame (non-empty, sorted, sane OHLC), falls back on failure and records health. Think circuit breaker plus fallback upstreams.
- **Rate limiter and retries:** a shared token-bucket limiter and exponential backoff with jitter wrap every outbound call.
- **Storage:** SQLite by default (PostgreSQL via `DATABASE_URL`). Timestamps are UTC epoch seconds; the calendar logic uses Asia/Kolkata.
- **Caching and staleness:** the API serves stored bars and refreshes from providers only when data is stale, with a short in-memory TTL.

### Trading ideas, explained

- **OHLCV.** Open, high, low, close and volume (number of shares traded) for each time bucket.
- **Bar intervals.** 1m, 5m, 15m, 1h, 1d. Free sources limit how far back intraday history goes.
- **NSE vs BSE.** The two Indian exchanges. Symbols here are bare NSE names (RELIANCE); Yahoo needs a `.NS` suffix, which the Yahoo provider adds.
- **Market hours.** NSE equities trade 09:15 to 15:30 IST on weekdays except exchange holidays.
- **Nifty 50 and India VIX.** Nifty 50 is the benchmark index of 50 large companies. India VIX is the market's expected volatility, often called the fear gauge.
- **Quote vs bars.** A quote is the latest price; bars are the history.

### How far to trust it

Yahoo Finance is an unofficial source that can break without notice, which is why it is a fallback tier and why the app reports failures instead of hiding them. The NSE holiday table covers 2025 and 2026 and was written from memory: **check it against the NSE circular** and refresh it each year. Live Yahoo data was unreachable in the development sandbox, so charts were verified on synthetic data.

---

## Glossary

| Term | Meaning |
|---|---|
| **Adjusted price** | History rescaled for splits, bonuses and dividends so it is continuous |
| **Event study** | Measuring what happened after a set of events (here, posts) against what would have happened anyway (Phase 13) |
| **Retrospective capture** | A post saved long after it was written; it cannot prove skill (Phase 13) |
| **Pump and dump** | Hyping a thin stock to sell into the buyers it attracts (Phase 13) |
| **Average buy price** | Total paid divided by shares held (Phase 11) |
| **Index fund** | A low-cost fund holding all stocks of an index such as the Nifty 50 (Phase 11) |
| **SIP** | Investing a fixed amount regularly instead of all at once (Phase 11) |
| **XIRR** | Your yearly return worked out from the dates you actually invested (Phase 11) |
| **Prompt injection** | Text in data that tries to instruct an AI; defended by separating data from instructions (Phase 10A) |
| **Red flag** | A rule-based warning sign that suggests looking closer (Phase 10A) |
| **Breadth** | The share of stocks taking part in a market move (Phase 10) |
| **Relative strength** | A stock's performance compared with its peers, often as a percentile rank (Phase 10) |
| **Backtest** | Replaying a strategy on past data to see how it would have done (Phase 9) |
| **Base rate** | How often something happens anyway (for example the share of up days). Any "edge" must beat it |
| **Bear / bull** | Falling / rising market or view |
| **Bonferroni correction** | Making the significance bar stricter when many hypotheses are tested at once |
| **Candle** | One OHLC bar drawn as a body and wicks |
| **Drawdown** | Fall from a previous peak to a later trough (Phase 6) |
| **Edge** | A statistically reliable advantage over chance, after costs |
| **India VIX** | Expected volatility implied by Nifty options |
| **Liquidity** | How easily something trades without moving the price |
| **Long / short** | Betting on a rise / a fall. QuantLens never places trades |
| **Look-ahead bias** | Accidentally using information that was not available yet. The most common way backtests lie |
| **Materiality** | Whether news is important enough to move a stock more than a normal day |
| **Overfitting** | A model that memorizes noise in the past and fails on new data |
| **p-value** | Probability of seeing a result this strong by luck alone if there were no real effect. Small is better, but it is not proof |
| **Point-in-time** | Using only data that existed at that moment |
| **Prompt injection** | Text that tries to give instructions to an AI that is merely meant to read it |
| **RVOL** | Relative volume versus the recent average |
| **Sentiment** | A signed score for how positive or negative a text is |
| **Slippage** | The gap between the price you expect and the price you get |
| **Support / resistance** | Price levels where the price has repeatedly turned up / down |
| **Volatility** | How much price moves, usually the standard deviation of returns |
| **VWAP** | Average price weighted by volume traded |
| **Context pack** | The list of computed facts an AI is allowed to talk about (Phase 8A) |
| **Backtest** | Replaying a trading rule on past data to see what it would have earned (Phase 9) |
| **Bootstrap** | Resampling the data many times to see how much a statistic varies by chance (Phase 9) |
| **Drawdown** | Fall from a previous peak (Phase 9) |
| **Ensemble** | A weighted blend of several models' forecasts (Phase 8) |
| **SHAP** | Splits one prediction into per-feature contributions (Phase 8) |
| **Walk-forward validation** | Training on the past, testing on the next unseen period, then rolling forward (Phase 7) |

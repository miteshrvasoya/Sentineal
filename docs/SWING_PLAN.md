# Phase 13 plan: Swing-trading signals module ("Social calls: did the price follow?")

Status: **built (13.1 to 13.5 and the chat/briefing integration)** on 2026-11-30. Decided with you: secondary X account, any stocks (small caps get extra care, not exclusivity), both collectors. Deferred: Reddit/Telegram/news-pick collectors (13.6), optional LLM extraction (13.7), twikit plug-in (13.9). Architecture and method below are as built; see the Phase 13 section of the in-app Guide for how to use it.

## 1. What we are building (and what we are not)

**Goal.** Collect public stock calls that traders post (mainly on X), turn each post into a structured *call* (stock, direction, entry, target, stop-loss, time), then measure **what the price did afterwards** and whether the author, or the crowd of authors, has shown any real skill.

**Output is evidence, not advice.** The module never says "buy this". It answers: *"@alice posted 41 swing calls in the last year. After a realistic entry, 54% were up after 10 trading days, but the same stocks on random days were up 53%. No demonstrated edge."* That is the same honest standard the Model Lab and Backtester already apply, and the same expectation applies: most accounts will show no edge, and a few will look lucky.

**Cost: ₹0.** Everything below uses free software, free price data (Yahoo Finance, Angel One if connected), and optional free LLMs (OpenRouter free models). The only thing that is not free is the official X API, which is why it is not the main path (section 2).

## 2. The hard part: getting X posts for free

I researched the current state (links at the end). The honest picture:

| Option | Free? | Reliable? | Rules / risk | Verdict |
|---|---|---|---|---|
| **Official X API** | **No.** The free tier was closed to new developers on 6 Feb 2026; reading is pay-per-use at about $5 per 1,000 posts | Yes | Allowed | Not usable under "completely free" |
| **Server-side scraping** (twikit, twscrape) with a login | Yes | Breaks every few weeks | Violates X's terms; the login account can be banned; ban risk is rated high | Optional plug-in, off by default, "at your own risk" |
| **Nitter / snscrape** | Yes | **Dead** (guest accounts blocked, projects stalled) | n/a | Do not use |
| **You browse, we capture (browser extension)** | Yes | **Robust** (reads the page you already opened) | You are viewing your own feed; nothing logs in on your behalf, no automation, no bulk crawling. Still technically reading X pages, so keep it personal and low volume | **Recommended primary path** |
| **Paste / CSV import** | Yes | Yes | Fine | Always available fallback |
| **X data archive** | Yes | Yes | Own account only | Only useful for your own posts |

**Recommendation.** Build the module **source-agnostic** and start with the two paths that cannot break or get you banned: **a small browser extension** (you scroll your followed accounts or an X List as usual; the extension sends the posts it sees to your local app) and **paste/CSV import**. Add the twikit-style scraper later only if you explicitly ask for it, with the risk spelled out.

### 2a. Update (2026-11-30): the logged-in browser collector you suggested

**Verdict: yes, it is feasible and free, and it becomes a second collector next to the extension. It carries a real risk to the X account you log in with, so I recommend a secondary account and a low-footprint design.**

How it would work (Playwright is already in the project for browser tests):

1. **One-time login, by you, in a visible window.** `make swing-login` opens Chrome with a dedicated profile folder (`data/browser-profile/`, git-ignored). You log in yourself, including any 2FA. The app **never sees or stores your password**; only the browser's own session cookies live in that folder, so treat the folder like a password (never commit, never upload; a "Forget my session" button deletes it).
2. **Scheduled, read-only collection.** `make swing-collect` (or a scheduler job) reopens the same profile, loads **one private X List** page (one page instead of dozens of profiles means far fewer requests), scrolls a few screens with ordinary human-length pauses, and reads the posts with the **same JavaScript extractor the Chrome extension uses** (so there is one parser to test and maintain). It never clicks like, follow, repost or post, and never opens DMs.
3. **Small footprint by design.** At most one run per 30 minutes during market hours (09:00 to 16:30 IST) and a few off-hours, at most about 150 posts per run and a daily cap. It **stops, backs off (30, 60, 120 minutes) and tells you** on any login wall, "something went wrong" page, rate-limit message or challenge, instead of retrying harder.
4. **We will not try to disguise the automation.** No fingerprint spoofing or anti-detection tricks. It drives real Chrome with a real profile at human pace; if X decides to block it, the module stops and falls back to the extension and paste import. That keeps the behaviour honest and the footprint small.
5. **Headless or visible?** Headless is possible, but a headless browser is the easiest kind for X to flag. Default: reuse the dedicated profile in a normal (visible, minimised) Chrome window; headless is an option you can switch on.

**What can go wrong (so you decide with open eyes).** X's terms forbid automated collection even of public posts. The realistic outcomes are: it works for weeks; X shows a login challenge or temporarily limits the account; or it suspends the account. The suspension risk lands on the account you log in with, which is why a **secondary account** (free to create, follows the same List) is strongly recommended, or the extension, where *you* do the browsing. I cannot test against the real X from my build environment (it is blocked there), so the page parser will be built and tested against saved page fixtures and will need a first real-world check on your machine.

### 2b. Small caps only: what changes

Restricting the study to small caps makes it more interesting and much harder to do honestly:

- **Pump-and-dump becomes the main hazard.** Thin stocks can be moved by a few buyers, and coordinated calling on obscure names is exactly what SEBI has acted against. Pump suspicion (price and volume spike *before* the post, several accounts on the same name within hours, spike then reversal) moves from a side flag to a headline column, and flagged calls are **excluded from skill statistics** (shown separately).
- **Fillability.** Small caps hit circuit limits and have wide spreads. A call whose next open is at the upper circuit with almost no volume could not have been bought; it is scored **unfillable**, not a win. Entry uses a higher slippage assumption, scaled by the stock's average daily traded value (price times volume), and calls on stocks below a liquidity floor (default ₹1 crore a day) are shown but excluded from statistics.
- **Surveillance and segment flags.** Stocks in the trade-for-trade segment (NSE series BE/BZ) or under ASM/GSM surveillance behave differently; the NSE list we ship contains the series, so we keep it and flag it.
- **Benchmark.** Excess return is measured against the **Nifty Smallcap 100** index (Yahoo `^CNXSC`, falling back to Nifty 50) as well as the matched-random-dates baseline, because small caps move together in rallies and crashes.
- **Defining "small cap".** There is no free official list in our data. Default rule: market cap below ₹25,000 crore from the fundamentals feed when available, otherwise "not in the large/mid list we ship", with the threshold configurable. Micro caps (below ₹2,000 crore) are tagged separately because they behave differently again.
- **Thinner data.** Fundamentals are often missing for small caps, and daily bars from Yahoo can have gaps; the app already marks missing data rather than guessing, and calls whose price history is too gappy are excluded and counted.

### Free companion sources (worth adding because X alone is thin and biased)

| Source | How | Why |
|---|---|---|
| **News "stock picks" articles** | Google News RSS (already in the app) for queries like "stocks to buy swing", "technical picks"; extract the named analyst, stock, target, stop | Stable, legal, free, and analysts' calls are usually explicit (entry, target, SL) |
| **Reddit** (r/IndianStockMarket, r/IndiaInvestments) | Official API free tier for personal, non-commercial use (OAuth, rate-limited) | Official, stable; different crowd |
| **Telegram public channels** | Official Telegram API (your own api_id) through a user client | Many Indian swing callers post here with clean entry/target/SL formats |
| StockTwits | Their terms forbid automated extraction outside an approved API | **Excluded** |

## 3. Architecture (fits the existing project)

```
 collectors (pluggable)            normalise + dedupe            extract                 measure                    present
 ──────────────────────           ─────────────────────         ───────────             ─────────────             ──────────
 browser extension  ─┐
 paste / CSV import ─┤            signals table                 symbols (cashtag,       event study (daily        /swing  feed + captured posts
 news picks (RSS)   ─┼──► POST ──► (id, source, author,   ──►   name, alias)       ──►  bars, next-open     ──►  author scorecards + leaderboard
 reddit / telegram  ─┤   /swing/    posted_at UTC, url,          direction + intent       entry, forward           per-stock "mentions" tab
 (optional twikit)  ─┘   ingest     text_hash, raw)              entry/target/stop        returns, MFE/MAE,        briefing + ideas integration
                                                                 call vs recap vs         target/stop hits)        "owned stock was mentioned"
                                                                 question/spam            + controls + stats
```

Reuses what already exists: `app/search.py` (company names and aliases for entity matching), `app/nlp` (VADER and optional FinBERT for sentiment), `app/llm` router with guardrails (optional structured extraction, same "numbers must appear in the text" check), `app/backtest/stats.py` (stationary bootstrap, random-timing luck test), `app/features/sentiment.py` (`lead_lag` with Bonferroni), `app/data/prices.py` and the provider fallback (Angel One first, Yahoo second), the scheduler, Alembic migrations, and the in-app guide/tour/Learn system.

### Data model (new tables, Alembic migration 0004)

- `signal_authors(id, platform, handle, display_name, added_at, tracked, notes)`: who you follow.
- `signals(id, source, platform_post_id, author_id, posted_at_utc, collected_at_utc, url, text, text_hash, lang, kind, raw_json)`; unique on (platform, post id) and on (author, text_hash) for dedupe. **`collected_at` is kept separately from `posted_at`** (see the bias section).
- `signal_calls(id, signal_id, symbol, direction, entry_price, target_price, stop_price, horizon_days, confidence, extractor, version, flags)`: one row per stock in a post.
- `call_outcomes(call_id, entry_date, entry_px, r1, r3, r5, r10, r20, mfe, mae, hit_target, hit_stop, first_touch, days_to_exit, excess_vs_nifty_5, excess_vs_nifty_10, pre_ret_5, vol_spike, computed_at)`: derived, recomputable.
- `author_stats(author_id, window, n_calls, hit_rate, mean_excess, ci_low, ci_high, p_adj, verdict, updated_at)`: cached leaderboard.

## 4. Turning a post into a call (extraction)

Layered, cheapest first, every layer testable offline:

1. **Cleaning and typing.** Strip links and emoji noise, detect language (English plus Hinglish), classify the post as `call`, `recap` ("booked +12%", "TGT hit", "told you at 450"), `question` ("thoughts on TCS?"), `news`, `ad/promo`, or `other`. **Recaps and promos are excluded from performance statistics** (a recap is hindsight by construction).
2. **Symbols.** `$TCS`/`#TCS` cashtags and hashtags first; then company names and aliases from the NSE list (2,200 names). Ambiguous words that are also tickers (LT, ITC, IDEA, BEL, GAIL…) need a cashtag or trading context ("CMP", "SL", "TGT", "chart"). Index calls (Nifty, BankNifty) and F&O strike calls are tagged and **kept out of the equity study** unless you ask for them.
3. **Direction and levels** with a rule engine tuned to Indian trader language: *buy / long / accumulate / breakout / BTST / positional / swing* → bullish; *sell / short / avoid / breakdown / exit* → bearish; patterns for `CMP 245`, `Entry 240-245`, `SL 232`, `TGT 260/275`, `T1 T2`, `stoploss`, `for 1-2 weeks`. Levels must be plausible against that day's real price (within ±25%) or the call is flagged `levels_implausible`.
4. **Optional free LLM pass** (OpenRouter free models, already integrated) for messy posts. Same guardrails as the rest of the app: JSON schema, every number must appear in the post text, no advice, cached, budget-free because the models are free.
5. **Sentiment score** (VADER, optionally FinBERT) as a secondary feature, not the primary signal. Explicit calls beat tone.
6. **Quality gate.** The extractor is itself evaluated: a hand-labelled set of about 150 real-style posts (committed to the repo) with precision/recall for symbol, direction and levels, run in CI the way the headline eval is today. No extractor change ships if it lowers those numbers.

## 5. Measuring "how the stock moved after the post" (the core method)

This is an **event study**. The rules below exist to avoid the usual ways such analyses fool people.

**Reference time and entry.** A post has an exact UTC time. Convert to IST and to the NSE calendar:
- Posted before 09:15 or on a holiday → entry is the **next session's open**.
- Posted during the session → entry is the **next session's open** (conservative: nobody can trade at the post's own price, and daily bars cannot tell us the intraday price). If Angel One intraday is connected, a later refinement uses the next 5-minute bar.
- Posted after the close → next session's open.
- If the author stated an entry zone, we also record whether price ever traded inside it afterwards (a call that needed a pullback that never came is **not filled**, not a win).

**Outcomes** (daily bars, adjusted for splits and dividends, all direction-adjusted so a bearish call that falls counts as positive):
- Forward return at +1, +3, +5, +10, +20 sessions from the entry open to the close.
- **MFE / MAE**: best and worst excursion inside the swing window using highs and lows (what a stop-loss would have felt like).
- **Target/stop first touch** within a configured window (default 15 sessions): which level traded first. When both are inside one daily bar the order is unknowable, so it is scored conservatively as *stop first* and flagged `ambiguous_bar`.
- **Excess return** versus Nifty 50 over the same window (market-adjusted), and versus a **matched random baseline**: the same stock, the same holding period, drawn from random past start dates (so a stock in a steady uptrend does not make every caller look good).
- **Before the post**: return over the previous 5 and 20 sessions and the volume spike. Many posts arrive *after* a move; this separates "predicted the move" from "chased the move".
- **Attention effect**: abnormal volume and volatility in the 1 to 3 sessions after the post (crowds can move small caps), and a **pump-suspicion flag** (thin liquidity, large jump before and after, multiple accounts posting the same obscure name within hours).

**Statistics** (reusing the backtester's machinery):
- **Cluster correctly.** Several accounts posting the same stock the same day, or one account repeating a call, count as **one independent event** for inference; windows that overlap are handled by clustering by (stock, week) and bootstrapping clusters.
- **Bootstrap confidence interval** for the mean excess return and the hit rate, and a **luck test** (shuffle the call dates against the price series, as in the backtester) for each account.
- **Multiple testing.** You will track dozens of accounts; the best one will always look good by chance. P-values are corrected (Benjamini-Hochberg across accounts, Bonferroni for the headline verdicts) and each account's estimate is **shrunk toward the group average** (empirical Bayes) so a 5-for-5 streak does not outrank 60 calls at 58%.
- **Minimum sample**: at least 30 independent calls for a verdict, otherwise "insufficient sample". Same vocabulary as elsewhere: *demonstrated edge / no demonstrated edge / insufficient sample*.
- **Crowd signal test.** Daily per-stock mention count and net direction versus the next 1 to 10 sessions using the existing `lead_lag` correlation (Bonferroni across lags), plus a permutation test, to answer "do stocks that many accounts mention go up afterwards?".
- **Decay.** Rolling 6-month results per account, and a "was good, no longer good" flag (the same drift idea as the Model Registry).

**Bias controls written into the design (and tested):**
1. **Capture bias.** If you only save posts that turned out well, every account looks brilliant. Each call stores `collected_at`; a post collected more than 24 hours after it was posted is marked **retrospective** and shown separately; accounts' official statistics use **prospective captures only** (the extension runs continuously on a followed list). Retrospective data is shown but labelled "cannot prove skill".
2. **Survivorship.** Deleted posts and accounts that vanish cannot be seen later. The extension records posts when first seen, and the scorecard shows how many were captured live versus imported.
3. **Look-ahead.** Prices after `collected_at` are never used to *decide* anything at capture time, and the extraction step never sees prices except for the plausibility check on the stated levels at the post's own date.
4. **Hindsight posts** are excluded by the recap classifier (and counted so you can see how many were dropped).
5. **Regime.** Results are split by Nifty trend (above or below its 200-day average) so an account that only works in bull markets shows it.
6. **Costs.** An optional "after Indian trading costs" line uses the backtester's cost model so tiny gross edges are not mistaken for tradable ones.

## 6. How you use it (UI)

- **`/swing` (Advanced mode, plus a plain-English "Swing ideas" entry in Simple mode):** live feed of captured calls with the extracted stock/levels and the *current* state ("entry 245, price now 252, target 260 not hit, stop 232 not hit, day 4 of 15").
- **Author page `/swing/author/<handle>`:** calls table, equity-style curve of the author's calls, hit rate versus random baseline, confidence intervals, verdict, prospective versus retrospective split, pump flags.
- **Leaderboard:** sortable, with the shrinkage estimate, sample size and verdict, and a bold reminder that a top rank on a small sample is mostly luck.
- **Stock page tab "Mentions":** who mentioned this stock, when, what happened after; and an "owned stock was mentioned" note on your portfolio.
- **Capture:** an "Add posts" box (paste text/URLs/CSV) and the extension install steps.
- **Briefing and chat integration:** "3 tracked accounts posted about stocks you own today"; the chat assistant gets read-only tools (`swing_mentions`, `author_record`).
- A **Phase 13 tour**, a guide section, Learn lessons (what an event study is, why most callers show no edge, how pump-and-dump works), as the standing rule requires.

## 7. Legal, safety and ethics

- **Terms of service.** Reading X pages programmatically conflicts with X's terms even when the content is public. The extension keeps this personal-scale and user-driven (you load the pages, it reads what you see, no logins or crawling on your behalf). Data stays in your local database, is never redistributed, and only minimal fields are stored (text, handle, post id, time, URL). The optional twikit-style scraper is isolated, off by default, and documented as against X's terms with a real ban risk for the account you use.
- **Not advice, and not an endorsement.** Many callers are not SEBI-registered; the module says so, shows the evidence, and never produces a buy/sell instruction. Pump-and-dump flags are shown prominently.
- **Prompt injection.** Post text is untrusted. It is fenced exactly like news text, never concatenated into instructions, and LLM output is validated against the post text.
- **Privacy.** Public handles are personal data under India's DPDP Act in principle; the module is for your own research, local only, with a one-click "delete this author's data".
- **API keys.** None required for the recommended path.

## 8. Phased build with acceptance tests (each phase is committed separately)

| Step | Deliverable | Done when (tests) |
|---|---|---|
| **13.1 Data + ingest** | Tables and migration, paste/CSV/JSON ingest endpoint, dedupe, timezone handling | duplicates collapse; IST/UTC session mapping verified on hand-built posts around 09:15, 15:30, weekends and holidays |
| **13.2 Extraction** | Cleaner, post-type classifier, symbol matcher, direction/levels rules, plausibility check | precision/recall on the committed labelled set above agreed thresholds; ambiguous tickers behave; recaps excluded |
| **13.3 Event study** | Entry rule, forward returns, MFE/MAE, target/stop first-touch, excess vs Nifty, random baseline | hand-computed examples match; "corrupt the future" test: outcomes before a date never change when later prices change; planted skill is detected, planted noise is not |
| **13.4 Statistics** | Clustered bootstrap, luck test, BH correction, shrinkage, verdicts, retrospective split | simulated accounts: 0 true skill gives about the nominal false-positive rate; planted skill is detected; small samples say "insufficient" |
| **13.5 UI + collectors** | `/swing`, author page, leaderboard, stock "Mentions" tab, Chrome extension **and** the logged-in browser collector (shared JS extractor, `make swing-login` / `make swing-collect`), tour, guide, Learn | `make tour-check` and a new browser check pass; extractor tested against saved copies of X markup (extension and Playwright run the same function); collector stop/backoff rules tested with simulated login walls and rate-limit pages |
| **13.6 Extra sources** | News-picks collector (Google News RSS), Reddit, Telegram (optional, each behind a switch) | recorded-fixture tests for each parser |
| **13.7 LLM extraction (optional)** | OpenRouter free-model structured extraction with the existing guardrails | extractor eval does not regress; numbers not in the text are rejected |
| **13.8 Integration** | Briefing/chat tools, owned-stock mentions, scheduler job | tests |
| **13.9 Optional twikit plug-in** | Only if you ask for it (the logged-in browser collector largely replaces it) | opt-in, rate-limited, loud warning |

## 9. Honest limits to expect

- **Small samples.** A caller with 20 calls cannot be judged. Expect "insufficient sample" for most accounts for months.
- **No intraday precision at first.** Daily bars mean entry is approximate; intraday refinement needs Angel One connected.
- **Image-only calls** (a chart screenshot with the levels drawn on it) cannot be read without OCR; they are counted and flagged, not guessed.
- **Selection of whom you follow.** If you only follow accounts that already look successful, the sample is biased before any maths happens. The module can show the *average* result of all tracked accounts as a reality check.
- **Extension upkeep.** X changes its page markup; the extension will need occasional updates (a risk of every capture method except official APIs).
- **Findings may be negative.** The most likely conclusion for most accounts is "no demonstrated edge". That is a valid and useful result.

## 10. Decisions so far, and open questions

**Answered by you (2026-11-30):** Chrome extension is acceptable but **for small caps only**; you also want a **logged-in headless/automated browser** collector using your own account. Both are now in the plan (sections 2a and 2b).

**Still open** (my recommended default in brackets; I will use the default for anything you do not answer):

- **Which account does the automated browser log in with?** [A secondary account. Using your main one risks that account.]
- **How is "small cap" defined?** [Market cap below ₹25,000 crore, micro-cap below ₹2,000 crore; configurable.]
- **Collectors to build first.** [Both: the extension and the logged-in browser share one parser.]

The original list, for reference:

1. **How many accounts, and do you follow them from a logged-in X account or a List?** [10 to 50, a private X List, so the extension reads one page.]
2. **Is the browser-extension + paste approach acceptable instead of automated scraping?** [Yes. It is the only free path that does not break or risk a ban.]
3. **Do you want the risky automated scraper (twikit) as an optional extra later?** [No for now.]
4. **Scope of calls:** cash equities on NSE only, or also Nifty/BankNifty and options calls? [Cash equities only; index/options tagged and set aside.]
5. **What is "swing" for you?** [2 to 15 trading days, so outcomes at +3, +5, +10 and a 15-session target/stop window.]
6. **Extra sources:** do you also want Telegram channels, Reddit and news "stock picks" included? [News picks first (easy and stable), then Reddit; Telegram if you use it.]
7. **Past posts:** can you gather older posts of these accounts (for example by scrolling their profile once with the extension)? [Yes; they are labelled retrospective and excluded from official stats, but they give an early look.]
8. **Alerts:** when a tracked account posts about a stock you own or watch, do you want it in the briefing and sidebar? [Yes, as information only.]
9. **Time zone/market:** all NSE (IST). Any BSE-only names? [NSE only.]
10. **Strictness of "edge":** I propose 30 independent calls minimum and corrected significance. Are you comfortable with most accounts being "insufficient" or "no edge"? [Yes.]

## Sources consulted for section 2

- X API pricing and the end of the free tier for new developers: [Blotato](https://www.blotato.com/blog/twitter-api-pricing), [bundle.social](https://bundle.social/blog/x-api-pricing-2026-costs-limits), [twitterapi.io](https://twitterapi.io/blog/can-you-use-x-api-for-free). These are third-party summaries; confirm current rates on X's developer pricing page before relying on them.
- Scraping tools and their status: [Scrapfly](https://scrapfly.io/blog/posts/how-to-scrape-twitter), [DEV Community comparison](https://dev.to/ashish_soni08/comprehensive-guide-to-twitterx-scraping-frameworks-and-tools-in-2026-37p2), [Tweepy vs Twikit vs snscrape](https://www.twitterapis.com/blogs/tweepy-vs-twikit-vs-snscrape-which-twitter-scraper-should-you-use-in-2026). Vendor blogs with commercial interests; the broad picture (nitter dead, snscrape broken, twikit workable but risky) is consistent across them.
- Other platforms' data rules: [StockTwits terms](https://stocktwits.com/terms), [Telegram content licensing](https://telegram.org/tos/content-licensing), [Reddit data policy coverage](https://ca.news.yahoo.com/reddit-locks-down-public-data-164936476.html).

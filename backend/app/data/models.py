"""ORM tables. Timestamps are UTC epoch seconds (ints)."""
from sqlalchemy import BigInteger, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.data.db import Base


class Symbol(Base):
    __tablename__ = "symbols"
    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), default="")
    sector: Mapped[str] = mapped_column(String(64), default="")
    exchange: Mapped[str] = mapped_column(String(8), default="NSE")


class WatchlistItem(Base):
    __tablename__ = "watchlist"
    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    added_at: Mapped[int] = mapped_column(BigInteger, default=0)


class Price(Base):
    __tablename__ = "prices"
    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    interval: Mapped[str] = mapped_column(String(8), primary_key=True)
    ts: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    adj_close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float, default=0.0)
    source: Mapped[str] = mapped_column(String(32), default="")


class ProviderHealth(Base):
    __tablename__ = "provider_health"
    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    last_success: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    last_error: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    last_error_msg: Mapped[str] = mapped_column(Text, default="")
    calls_today: Mapped[int] = mapped_column(Integer, default=0)
    day: Mapped[str] = mapped_column(String(10), default="")


class Article(Base):
    __tablename__ = "articles"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)        # sha1(normalized url)[:16]
    title_hash: Mapped[str] = mapped_column(String(16), index=True)
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(128), default="")
    provider: Mapped[str] = mapped_column(String(32), default="")
    published: Mapped[int] = mapped_column(BigInteger, index=True)       # UTC epoch seconds
    fetched: Mapped[int] = mapped_column(BigInteger, default=0)
    provider_score: Mapped[float | None] = mapped_column(Float, nullable=True)


class ArticleTicker(Base):
    __tablename__ = "article_tickers"
    article_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), primary_key=True, index=True)


class ArticleScore(Base):
    """One row per (article, model): every article is scored at most once per model."""
    __tablename__ = "article_scores"
    article_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    model: Mapped[str] = mapped_column(String(32), primary_key=True)
    pos: Mapped[float] = mapped_column(Float)
    neg: Mapped[float] = mapped_column(Float)
    neu: Mapped[float] = mapped_column(Float)
    score: Mapped[float] = mapped_column(Float)                           # pos - neg, in [-1, 1]
    scored_at: Mapped[int] = mapped_column(BigInteger, default=0)


class LLMUsage(Base):
    """One row per LLM attempt (including cache hits and failures) for spend tracking and the usage chart."""
    __tablename__ = "llm_usage"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[int] = mapped_column(BigInteger, index=True)
    day: Mapped[str] = mapped_column(String(10), index=True)             # IST date
    task: Mapped[str] = mapped_column(String(48))
    provider: Mapped[str] = mapped_column(String(24), default="")
    model: Mapped[str] = mapped_column(String(64), default="")
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)          # ESTIMATE from config pricing
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    cached: Mapped[int] = mapped_column(Integer, default=0)
    ok: Mapped[int] = mapped_column(Integer, default=1)
    error: Mapped[str] = mapped_column(String(200), default="")


class LLMCache(Base):
    """key = sha256(task | prompt id+version | model | content hash)."""
    __tablename__ = "llm_cache"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(64))
    created: Mapped[int] = mapped_column(BigInteger)


class ArticleEnrichment(Base):
    """LLM understanding of one article. `generated_at` matters: see the look-ahead warning in the guide."""
    __tablename__ = "article_enrichment"
    article_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    prompt_id: Mapped[str] = mapped_column(String(32))
    prompt_version: Mapped[int] = mapped_column(Integer)
    provider: Mapped[str] = mapped_column(String(24))
    model: Mapped[str] = mapped_column(String(64))
    generated_at: Mapped[int] = mapped_column(BigInteger, index=True)
    tickers: Mapped[str] = mapped_column(Text, default="[]")             # JSON list
    event_type: Mapped[str] = mapped_column(String(24))
    direction: Mapped[str] = mapped_column(String(12))
    materiality: Mapped[str] = mapped_column(String(8))
    horizon: Mapped[str] = mapped_column(String(12))
    is_new_information: Mapped[int] = mapped_column(Integer, default=1)
    summary: Mapped[str] = mapped_column(Text, default="")
    flags: Mapped[str] = mapped_column(Text, default="[]")               # JSON list: injection_suspected, summary_removed...


class FundamentalsSnapshot(Base):
    """Latest raw inputs per symbol (JSON of features.fundamentals.Inputs). Ratios are recomputed on read so DCF
    assumptions and sector percentiles never need a re-fetch."""
    __tablename__ = "fundamentals_snapshot"
    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    sector: Mapped[str] = mapped_column(String(64), default="", index=True)
    fetched_at: Mapped[int] = mapped_column(BigInteger)
    payload: Mapped[str] = mapped_column(Text)


class ModelRun(Base):
    """Model registry: one row per (symbol, model, run). Keeps the forecast, parameters, data window and walk-forward
    metrics so performance drift and decay can be tracked across versions."""
    __tablename__ = "model_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    model: Mapped[str] = mapped_column(String(32), index=True)
    horizon: Mapped[int] = mapped_column(Integer)
    version: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16), default="statistical")
    trained_at: Mapped[int] = mapped_column(BigInteger)
    train_start: Mapped[str] = mapped_column(String(10), default="")
    train_end: Mapped[str] = mapped_column(String(10), default="")
    n_train: Mapped[int] = mapped_column(Integer, default=0)
    feature_hash: Mapped[str] = mapped_column(String(32), default="")
    params: Mapped[str] = mapped_column(Text, default="{}")
    view: Mapped[str] = mapped_column(Text, default="{}")
    metrics: Mapped[str] = mapped_column(Text, default="")


class JobRecord(Base):
    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    kind: Mapped[str] = mapped_column(String(24))
    symbol: Mapped[str] = mapped_column(String(32), default="")
    status: Mapped[str] = mapped_column(String(12), default="queued")      # queued | running | done | failed
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    created: Mapped[int] = mapped_column(BigInteger, default=0)
    started: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    finished: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    result: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str] = mapped_column(Text, default="")
    detail: Mapped[str] = mapped_column(String(160), default="")          # what it is doing right now, in words (shown on the progress bar)


class SchedulerRun(Base):
    __tablename__ = "scheduler_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job: Mapped[str] = mapped_column(String(32), index=True)
    trigger: Mapped[str] = mapped_column(String(12), default="schedule")      # schedule | manual
    started: Mapped[int] = mapped_column(BigInteger, default=0)
    finished: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="running")        # running | ok | failed
    result: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str] = mapped_column(Text, default="")


class Member(Base):
    """A person whose investments are tracked (you, a parent, a spouse...). Id 1 is always "Me"."""
    __tablename__ = "members"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)
    env_key: Mapped[str] = mapped_column(String(20), default="")             # Angel One keys in .env are ANGEL_<ENV_KEY>_API_KEY etc.; blank = the default ANGEL_* keys
    created: Mapped[int] = mapped_column(BigInteger, default=0)


class PortfolioTxn(Base):
    """One buy or sell the user made. Positions, average cost and profit are always derived from these rows."""
    __tablename__ = "portfolio_txns"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(4))                    # buy | sell
    qty: Mapped[float] = mapped_column(Float)
    price: Mapped[float] = mapped_column(Float)
    fees: Mapped[float] = mapped_column(Float, default=0.0)         # brokerage, taxes and charges paid on this trade, rupees
    date: Mapped[str] = mapped_column(String(10), index=True)       # YYYY-MM-DD
    note: Mapped[str] = mapped_column(Text, default="")
    created: Mapped[int] = mapped_column(BigInteger, default=0)
    member_id: Mapped[int] = mapped_column(Integer, default=1, index=True)


class BrokerHolding(Base):
    """Latest snapshot of what a broker says you hold (read-only import). Replaced wholesale on every sync."""
    __tablename__ = "broker_holdings"
    member_id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    source: Mapped[str] = mapped_column(String(16), primary_key=True)        # angelone
    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    exchange: Mapped[str] = mapped_column(String(8), default="NSE")
    isin: Mapped[str] = mapped_column(String(16), default="")
    qty: Mapped[float] = mapped_column(Float)
    avg_price: Mapped[float] = mapped_column(Float)
    ltp: Mapped[float | None] = mapped_column(Float, nullable=True)         # broker's last traded price at sync time
    synced_at: Mapped[int] = mapped_column(BigInteger, default=0)


# ---------------- Phase 13: swing-trading signals ----------------

class SignalAuthor(Base):
    __tablename__ = "signal_authors"
    __table_args__ = (UniqueConstraint("platform", "handle", name="uq_signal_author"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(12), default="x")
    handle: Mapped[str] = mapped_column(String(40))
    display_name: Mapped[str] = mapped_column(String(80), default="")
    tracked: Mapped[int] = mapped_column(Integer, default=1)
    added_at: Mapped[int] = mapped_column(BigInteger, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")


class Signal(Base):
    """One captured post. `posted_at` and `collected_at` are kept apart on purpose: a post captured long after it was written
    cannot prove skill (you may have saved only the winners)."""
    __tablename__ = "signals"
    __table_args__ = (UniqueConstraint("platform", "post_id", name="uq_signal_post"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(12), default="x")
    post_id: Mapped[str] = mapped_column(String(40))
    author_id: Mapped[int] = mapped_column(Integer, ForeignKey("signal_authors.id"), index=True)
    posted_at: Mapped[int] = mapped_column(BigInteger, index=True)          # UTC epoch seconds
    collected_at: Mapped[int] = mapped_column(BigInteger, default=0)
    url: Mapped[str] = mapped_column(Text, default="")
    text: Mapped[str] = mapped_column(Text, default="")
    text_hash: Mapped[str] = mapped_column(String(16), index=True)
    kind: Mapped[str] = mapped_column(String(12), default="other")            # call | recap | question | news | promo | other
    retrospective: Mapped[int] = mapped_column(Integer, default=0)
    has_image: Mapped[int] = mapped_column(Integer, default=0)
    is_repost: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(16), default="paste")          # extension | browser | paste | csv | news
    flags: Mapped[str] = mapped_column(Text, default="[]")


class SignalCall(Base):
    __tablename__ = "signal_calls"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    signal_id: Mapped[int] = mapped_column(Integer, ForeignKey("signals.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    direction: Mapped[str] = mapped_column(String(8), default="neutral")      # bull | bear | neutral
    entry_lo: Mapped[float | None] = mapped_column(Float, nullable=True)
    entry_hi: Mapped[float | None] = mapped_column(Float, nullable=True)
    target: Mapped[float | None] = mapped_column(Float, nullable=True)
    target2: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop: Mapped[float | None] = mapped_column(Float, nullable=True)
    horizon_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    extractor: Mapped[str] = mapped_column(String(24), default="rules.v1")
    flags: Mapped[str] = mapped_column(Text, default="[]")


class CallOutcome(Base):
    """What the price did after a call. Derived data: safe to delete and recompute."""
    __tablename__ = "call_outcomes"
    call_id: Mapped[int] = mapped_column(Integer, ForeignKey("signal_calls.id"), primary_key=True)
    computed_at: Mapped[int] = mapped_column(BigInteger, default=0)
    status: Mapped[str] = mapped_column(String(16), default="ok")             # ok | no_prices | unfillable | not_filled | too_recent
    payload: Mapped[str] = mapped_column(Text, default="{}")


class Ipo(Base):
    """One Indian IPO (mainboard or SME). Dates are ISO strings (YYYY-MM-DD, IST calendar days)."""
    __tablename__ = "ipos"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(80), unique=True, index=True)     # normalised name, used to match across websites
    name: Mapped[str] = mapped_column(String(120))
    segment: Mapped[str] = mapped_column(String(10), default="mainboard")     # mainboard | sme
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    open_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    close_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    listing_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    price_lo: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_hi: Mapped[float | None] = mapped_column(Float, nullable=True)
    lot_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    size_cr: Mapped[float | None] = mapped_column(Float, nullable=True)
    sub_total: Mapped[float | None] = mapped_column(Float, nullable=True)     # times subscribed
    sub_retail: Mapped[float | None] = mapped_column(Float, nullable=True)
    sub_nii: Mapped[float | None] = mapped_column(Float, nullable=True)
    sub_qib: Mapped[float | None] = mapped_column(Float, nullable=True)
    listing_price_site: Mapped[float | None] = mapped_column(Float, nullable=True)   # as reported by a website (backup for the price history)
    sources: Mapped[str] = mapped_column(Text, default="[]")
    updated_at: Mapped[int] = mapped_column(BigInteger, default=0)
    symbol_checked: Mapped[int] = mapped_column(BigInteger, default=0)
    news_fetched_at: Mapped[int] = mapped_column(BigInteger, default=0)
    x_searched_at: Mapped[int] = mapped_column(BigInteger, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")


class IpoGmp(Base):
    """Grey-market premium readings: rupees per share on a day, from one source. The latest reading of the day wins."""
    __tablename__ = "ipo_gmp"
    __table_args__ = (UniqueConstraint("ipo_id", "day", "source", name="uq_ipo_gmp"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipo_id: Mapped[int] = mapped_column(Integer, ForeignKey("ipos.id"), index=True)
    day: Mapped[str] = mapped_column(String(10))
    ts: Mapped[int] = mapped_column(BigInteger, default=0)
    gmp: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(40), default="")
    kind: Mapped[str] = mapped_column(String(8), default="site")              # site | manual


class IpoSub(Base):
    """Subscription (how many times the shares on offer were applied for) by day and category. Latest reading of the day wins."""
    __tablename__ = "ipo_subscription"
    __table_args__ = (UniqueConstraint("ipo_id", "day", "category", name="uq_ipo_sub"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipo_id: Mapped[int] = mapped_column(Integer, ForeignKey("ipos.id"), index=True)
    day: Mapped[str] = mapped_column(String(10))
    category: Mapped[str] = mapped_column(String(10))                         # retail | nii | qib | total
    times: Mapped[float] = mapped_column(Float)
    ts: Mapped[int] = mapped_column(BigInteger, default=0)
    source: Mapped[str] = mapped_column(String(40), default="")


class PulseStock(Base):
    """A company found through live stock search that is not in the bundled NSE list, with the sector it was placed in."""
    __tablename__ = "pulse_stocks"
    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), default="")
    sector: Mapped[str] = mapped_column(String(40), default="")
    exchange: Mapped[str] = mapped_column(String(8), default="NSE")
    found_at: Mapped[int] = mapped_column(BigInteger, default=0)


class MarketNews(Base):
    """A market, economy or world headline, and which news themes ("drivers") it touches and in which direction."""
    __tablename__ = "market_news"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    url_hash: Mapped[str] = mapped_column(String(16), unique=True)
    title: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(60), default="")
    published_at: Mapped[int] = mapped_column(BigInteger, index=True)
    fetched_at: Mapped[int] = mapped_column(BigInteger, default=0)
    sentiment: Mapped[float] = mapped_column(Float, default=0.0)
    hits: Mapped[str] = mapped_column(Text, default="[]")                    # JSON [{id, dir, strength}]


class IpoPost(Base):
    __tablename__ = "ipo_posts"
    __table_args__ = (UniqueConstraint("ipo_id", "post_id", name="uq_ipo_post"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipo_id: Mapped[int] = mapped_column(Integer, ForeignKey("ipos.id"), index=True)
    post_id: Mapped[str] = mapped_column(String(40))
    handle: Mapped[str] = mapped_column(String(40), default="")
    posted_at: Mapped[int] = mapped_column(BigInteger, index=True)
    text: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(Text, default="")
    gmp: Mapped[float | None] = mapped_column(Float, nullable=True)          # the GMP the post states, when it states one
    sentiment: Mapped[float] = mapped_column(Float, default=0.0)
    source: Mapped[str] = mapped_column(String(16), default="paste")
    collected_at: Mapped[int] = mapped_column(BigInteger, default=0)


class IpoNews(Base):
    __tablename__ = "ipo_news"
    __table_args__ = (UniqueConstraint("ipo_id", "url_hash", name="uq_ipo_news"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipo_id: Mapped[int] = mapped_column(Integer, ForeignKey("ipos.id"), index=True)
    url_hash: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(60), default="")
    published_at: Mapped[int] = mapped_column(BigInteger, index=True)
    sentiment: Mapped[float] = mapped_column(Float, default=0.0)

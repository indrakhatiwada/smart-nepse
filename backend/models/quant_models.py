"""
Database models for NEPSE Financial Intelligence Platform
Extended schema for quantitative analysis, sentiment, and news data
"""
from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Date, Boolean, 
    Text, ForeignKey, Table, JSON, UniqueConstraint, Index
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

Base = declarative_base()

# Association table for article tags
article_tags = Table(
    'article_tags',
    Base.metadata,
    Column('article_id', String, ForeignKey('news_articles.id')),
    Column('tag', String)
)


class NewsArticle(Base):
    """News articles scraped from various sources"""
    __tablename__ = 'news_articles'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source = Column(String(50), nullable=False, index=True)
    source_url = Column(String(500), unique=True, nullable=False)
    title = Column(String(500), nullable=False)
    content = Column(Text)
    summary = Column(Text)
    category = Column(String(50), index=True)
    author = Column(String(100))
    published_at = Column(DateTime)
    scraped_at = Column(DateTime, default=datetime.utcnow)
    content_hash = Column(String(64), unique=True)
    article_metadata = Column(JSON)
    tags = Column(JSON)  # List of tags/keywords
    is_processed = Column(Boolean, default=False)
    
    # Relationships
    sentiment_analyses = relationship("SentimentAnalysis", back_populates="article")
    
    __table_args__ = (
        Index('idx_news_source_date', 'source', 'published_at'),
        Index('idx_news_category_date', 'category', 'published_at'),
    )


class SentimentAnalysis(Base):
    """Sentiment analysis results for news articles"""
    __tablename__ = 'sentiment_analysis'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    article_id = Column(String, ForeignKey('news_articles.id'), nullable=False)
    symbol = Column(String(20), index=True)
    sentiment_score = Column(Float)  # -1 to 1
    sentiment_class = Column(String(20))  # bullish, bearish, neutral
    confidence = Column(Float)  # 0 to 1
    urgency = Column(String(20))  # low, medium, high, breaking
    impact_prediction = Column(String(20))  # low, medium, high
    emotions = Column(JSON)  # {optimism: 0.8, fear: 0.1, ...}
    keywords = Column(JSON)  # [{word: "profit", weight: 0.9, sentiment: "positive"}, ...]
    entities = Column(JSON)  # extracted companies, people, etc.
    model = Column(String(50))  # gpt-4, claude, etc.
    analyzed_at = Column(DateTime, default=datetime.utcnow)
    processing_time_ms = Column(Integer)
    
    # Quantitative predictions derived from sentiment
    implied_price_target = Column(Float)
    expected_return_7d = Column(Float)
    expected_return_30d = Column(Float)
    probability_up = Column(Float)
    risk_score = Column(Float)
    
    # Relationships
    article = relationship("NewsArticle", back_populates="sentiment_analyses")
    
    __table_args__ = (
        Index('idx_sentiment_symbol_date', 'symbol', 'analyzed_at'),
        Index('idx_sentiment_score', 'sentiment_score'),
    )


class StockSentimentHistory(Base):
    """Aggregated daily sentiment history per stock"""
    __tablename__ = 'stock_sentiment_history'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False, index=True)
    date = Column(Date, nullable=False)
    avg_sentiment = Column(Float)
    article_count = Column(Integer, default=0)
    bullish_count = Column(Integer, default=0)
    bearish_count = Column(Integer, default=0)
    neutral_count = Column(Integer, default=0)
    sentiment_volatility = Column(Float)
    momentum_score = Column(Float)
    
    __table_args__ = (
        UniqueConstraint('symbol', 'date', name='uq_sentiment_history'),
        Index('idx_sentiment_history_symbol_date', 'symbol', 'date'),
    )


class MarketSentiment(Base):
    """Overall market sentiment aggregated daily"""
    __tablename__ = 'market_sentiment'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(Date, unique=True, nullable=False)
    overall_score = Column(Float)
    classification = Column(String(20))  # bullish, bearish, neutral
    bullish_stocks_pct = Column(Float)
    bearish_stocks_pct = Column(Float)
    neutral_stocks_pct = Column(Float)
    fear_greed_index = Column(Integer)  # 0-100
    advance_decline_ratio = Column(Float)
    total_articles = Column(Integer)
    
    # Smart money signals
    institutional_flow = Column(String(20))
    insider_buying = Column(String(20))
    short_interest = Column(String(20))


class IPOModel(Base):
    """IPO/FPO tracking and analysis"""
    __tablename__ = 'ipo_calendar'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    symbol = Column(String(20), nullable=False, index=True)
    company_name = Column(String(200), nullable=False)
    sector = Column(String(50))
    issue_type = Column(String(20))  # IPO, FPO, Right Share
    
    # Dates
    opening_date = Column(Date)
    closing_date = Column(Date)
    allotment_date = Column(Date)
    listing_date = Column(Date)
    
    # Issue details
    units_offered = Column(Integer)
    issue_price = Column(Float)
    total_amount = Column(Float)
    min_units = Column(Integer)
    max_units = Column(Integer)
    
    # Analysis
    pe_ratio = Column(Float)
    pb_ratio = Column(Float)
    ev_ebitda = Column(Float)
    revenue_cagr_3y = Column(Float)
    earnings_cagr_3y = Column(Float)
    
    # Predictions
    expected_return_listing = Column(Float)
    confidence_interval_low = Column(Float)
    confidence_interval_high = Column(Float)
    oversubscription_multiple = Column(Float)
    allotment_probability = Column(Float)
    investment_rating = Column(String(20))  # strong_buy, buy, hold, avoid
    score = Column(Float)
    
    # Results
    actual_oversubscription = Column(Float)
    actual_listing_return = Column(Float)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CorporateAction(Base):
    """Corporate actions (dividends, bonuses, splits)"""
    __tablename__ = 'corporate_actions'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    symbol = Column(String(20), nullable=False, index=True)
    action_type = Column(String(30), nullable=False)  # dividend, bonus, split, agm
    announcement_date = Column(Date)
    record_date = Column(Date)
    ex_date = Column(Date)
    details = Column(Text)
    amount_per_share = Column(Float)  # For dividends
    ratio = Column(String(20))  # For bonus/split (e.g., "1:10")
    source = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)


class AlphaFactor(Base):
    """Multi-factor alpha scores"""
    __tablename__ = 'alpha_factors'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False, index=True)
    date = Column(Date, nullable=False)
    
    # Momentum factors
    momentum_12m = Column(Float)
    momentum_6m = Column(Float)
    momentum_3m = Column(Float)
    momentum_1m = Column(Float)
    momentum_composite = Column(Float)
    
    # Value factors
    pe_ratio = Column(Float)
    pb_ratio = Column(Float)
    ps_ratio = Column(Float)
    dividend_yield = Column(Float)
    ev_ebitda = Column(Float)
    value_composite = Column(Float)
    
    # Quality factors
    roe = Column(Float)
    roa = Column(Float)
    gross_margin = Column(Float)
    operating_margin = Column(Float)
    debt_to_equity = Column(Float)
    interest_coverage = Column(Float)
    quality_composite = Column(Float)
    
    # Growth factors
    revenue_growth_yoy = Column(Float)
    earnings_growth_yoy = Column(Float)
    revenue_growth_3y_cagr = Column(Float)
    earnings_growth_3y_cagr = Column(Float)
    growth_composite = Column(Float)
    
    # Sentiment factors
    news_sentiment = Column(Float)
    sentiment_momentum = Column(Float)
    sentiment_volatility = Column(Float)
    sentiment_composite = Column(Float)
    
    # Multi-factor score
    total_score = Column(Float)
    rank = Column(Integer)
    quantile = Column(Float)  # 0-1 percentile
    expected_return = Column(Float)
    information_coefficient = Column(Float)
    
    __table_args__ = (
        UniqueConstraint('symbol', 'date', name='uq_alpha_factors'),
        Index('idx_alpha_symbol_date', 'symbol', 'date'),
        Index('idx_alpha_score', 'total_score'),
    )


class TechnicalIndicator(Base):
    """Technical indicators for stocks"""
    __tablename__ = 'technical_indicators'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False)
    
    # RSI
    rsi_14 = Column(Float)
    rsi_7 = Column(Float)
    rsi_21 = Column(Float)
    
    # MACD
    macd_line = Column(Float)
    macd_signal = Column(Float)
    macd_histogram = Column(Float)
    macd_trend = Column(String(20))
    
    # Moving Averages
    sma_20 = Column(Float)
    sma_50 = Column(Float)
    sma_200 = Column(Float)
    ema_12 = Column(Float)
    ema_26 = Column(Float)
    
    # Bollinger Bands
    bb_upper = Column(Float)
    bb_middle = Column(Float)
    bb_lower = Column(Float)
    bb_position = Column(Float)
    bb_squeeze = Column(Boolean)
    
    # Stochastic
    stoch_k = Column(Float)
    stoch_d = Column(Float)
    
    # Volume
    obv = Column(Float)  # On Balance Volume
    adl = Column(Float)  # Accumulation/Distribution Line
    
    # Signals
    composite_momentum = Column(Float)
    signal = Column(String(20))  # strong_buy, buy, neutral, sell, strong_sell
    signal_confidence = Column(Float)
    
    __table_args__ = (
        UniqueConstraint('symbol', 'timestamp', name='uq_technical'),
        Index('idx_technical_symbol_time', 'symbol', 'timestamp'),
    )


class RiskMetric(Base):
    """Risk metrics for stocks"""
    __tablename__ = 'risk_metrics'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False, index=True)
    date = Column(Date, nullable=False)
    
    # Volatility
    volatility_daily = Column(Float)
    volatility_annual = Column(Float)
    garman_klass_vol = Column(Float)
    parkinson_vol = Column(Float)
    
    # VaR
    var_parametric_95 = Column(Float)
    var_parametric_99 = Column(Float)
    var_historical_95 = Column(Float)
    var_historical_99 = Column(Float)
    var_monte_carlo_95 = Column(Float)
    
    # CVaR (Expected Shortfall)
    cvar_parametric_95 = Column(Float)
    cvar_historical_95 = Column(Float)
    
    # Drawdown
    current_drawdown = Column(Float)
    max_drawdown = Column(Float)
    avg_drawdown = Column(Float)
    avg_drawdown_duration = Column(Integer)
    
    # Tail risk
    skewness = Column(Float)
    kurtosis = Column(Float)
    jarque_bera_pvalue = Column(Float)
    extreme_loss_prob = Column(Float)
    
    # Beta & correlations
    market_beta = Column(Float)
    adjusted_beta = Column(Float)
    r_squared = Column(Float)
    
    # Risk-adjusted returns
    sharpe_ratio = Column(Float)
    sortino_ratio = Column(Float)
    calmar_ratio = Column(Float)
    treynor_ratio = Column(Float)
    
    __table_args__ = (
        UniqueConstraint('symbol', 'date', name='uq_risk_metrics'),
        Index('idx_risk_symbol_date', 'symbol', 'date'),
    )


class CorrelationMatrix(Base):
    """Cross-asset correlation matrix"""
    __tablename__ = 'correlation_matrix'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol_1 = Column(String(20), nullable=False, index=True)
    symbol_2 = Column(String(20), nullable=False, index=True)
    date = Column(Date, nullable=False)
    correlation = Column(Float)
    beta = Column(Float)
    covariance = Column(Float)
    period_days = Column(Integer, default=252)
    
    __table_args__ = (
        UniqueConstraint('symbol_1', 'symbol_2', 'date', name='uq_correlation'),
        Index('idx_corr_symbol1', 'symbol_1', 'date'),
    )


class MarketMicrostructure(Base):
    """Market microstructure data"""
    __tablename__ = 'market_microstructure'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False)
    
    # Order flow
    buy_pressure = Column(Float)
    sell_pressure = Column(Float)
    order_imbalance = Column(Float)
    upticks = Column(Integer)
    downticks = Column(Integer)
    tick_ratio = Column(Float)
    
    # Liquidity
    bid_ask_spread = Column(Float)
    spread_pct = Column(Float)
    depth_bid = Column(Integer)
    depth_ask = Column(Integer)
    amihud_illiquidity = Column(Float)
    
    # VWAP
    vwap_daily = Column(Float)
    vwap_position = Column(Float)  # current price relative to VWAP
    
    __table_args__ = (
        Index('idx_micro_symbol_time', 'symbol', 'timestamp'),
    )


class TradingSignal(Base):
    """Generated trading signals"""
    __tablename__ = 'trading_signals'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    symbol = Column(String(20), nullable=False, index=True)
    signal_type = Column(String(50), nullable=False)  # momentum, mean_reversion, sentiment, etc.
    direction = Column(String(10), nullable=False)  # buy, sell
    strength = Column(Float)  # 0-1
    confidence = Column(Float)  # 0-1
    
    # Entry/Exit
    entry_price = Column(Float)
    stop_loss = Column(Float)
    take_profit = Column(Float)
    risk_reward_ratio = Column(Float)
    
    # Rationale
    rationale = Column(JSON)
    factors_contributing = Column(JSON)
    
    # Status
    status = Column(String(20), default='active')  # active, triggered, expired, cancelled
    created_at = Column(DateTime, default=datetime.utcnow)
    expired_at = Column(DateTime)
    triggered_at = Column(DateTime)
    pnl_realized = Column(Float)
    
    __table_args__ = (
        Index('idx_signal_symbol_status', 'symbol', 'status'),
        Index('idx_signal_created', 'created_at'),
    )


class StrategyModel(Base):
    """Trading strategy definitions"""
    __tablename__ = 'strategies'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), nullable=False)
    description = Column(Text)
    type = Column(String(50))  # multi_factor, momentum, mean_reversion, etc.
    
    # Strategy configuration
    config_json = Column(JSON)
    
    # Universe filters
    universe_filters = Column(JSON)
    
    # Risk management
    max_positions = Column(Integer)
    max_single_position = Column(Float)
    stop_loss = Column(Float)
    take_profit = Column(Float)
    
    # Performance tracking
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    backtests = relationship("BacktestResult", back_populates="strategy")


class BacktestResult(Base):
    """Strategy backtest results"""
    __tablename__ = 'backtest_results'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    strategy_id = Column(String, ForeignKey('strategies.id'), nullable=False)
    
    # Period
    start_date = Column(Date)
    end_date = Column(Date)
    trading_days = Column(Integer)
    
    # Capital
    initial_capital = Column(Float)
    final_equity = Column(Float)
    
    # Returns
    total_return = Column(Float)
    annualized_return = Column(Float)
    cagr = Column(Float)
    volatility_annual = Column(Float)
    
    # Risk-adjusted metrics
    sharpe_ratio = Column(Float)
    sortino_ratio = Column(Float)
    max_drawdown = Column(Float)
    calmar_ratio = Column(Float)
    
    # Trade statistics
    total_trades = Column(Integer)
    winning_trades = Column(Integer)
    losing_trades = Column(Integer)
    win_rate = Column(Float)
    profit_factor = Column(Float)
    avg_trade_return = Column(Float)
    avg_holding_period = Column(Float)
    turnover_annual = Column(Float)
    
    # Benchmark
    benchmark = Column(String(20))
    benchmark_return = Column(Float)
    alpha = Column(Float)
    beta = Column(Float)
    information_ratio = Column(Float)
    
    # Detailed results
    equity_curve = Column(JSON)
    trade_log = Column(JSON)
    monthly_returns = Column(JSON)
    monte_carlo_results = Column(JSON)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    strategy = relationship("StrategyModel", back_populates="backtests")


class ScrapingJob(Base):
    """Track scraping jobs"""
    __tablename__ = 'scraping_jobs'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source = Column(String(50), nullable=False)
    status = Column(String(20), default='queued')  # queued, running, completed, failed
    
    # Stats
    articles_scraped = Column(Integer, default=0)
    articles_new = Column(Integer, default=0)
    articles_duplicated = Column(Integer, default=0)
    errors = Column(JSON)
    
    # Timing
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    execution_time_ms = Column(Integer)
    
    # Metadata
    category = Column(String(50))
    date_from = Column(Date)
    date_to = Column(Date)
    
    created_at = Column(DateTime, default=datetime.utcnow)


class PriceAlert(Base):
    """User-defined price alerts"""
    __tablename__ = 'price_alerts'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    alert_type = Column(String(20), nullable=False)  # price_above, price_below, percent_change
    threshold_value = Column(Float, nullable=False)
    current_value_when_set = Column(Float)
    is_active = Column(Boolean, default=True)
    triggered_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)


# Helper function to create all tables
def create_tables(engine):
    """Create all tables in the database"""
    Base.metadata.create_all(engine)


# Helper function to drop all tables
def drop_tables(engine):
    """Drop all tables from the database"""
    Base.metadata.drop_all(engine)
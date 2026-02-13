"""
Database models for NEPSE Comprehensive Financial Platform
"""
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, JSON, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from datetime import datetime
import enum

Base = declarative_base()

# Enums
class TransactionType(enum.Enum):
    BUY = "buy"
    SELL = "sell"
    DIVIDEND = "dividend"
    BONUS = "bonus"
    SPLIT = "split"
    RIGHT = "right"

class PortfolioType(enum.Enum):
    REAL = "real"
    VIRTUAL = "virtual"
    PAPER = "paper"

class AlertType(enum.Enum):
    PRICE_ABOVE = "price_above"
    PRICE_BELOW = "price_below"
    PERCENT_CHANGE = "percent_change"
    VOLUME_SPIKE = "volume_spike"

# User Model
class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    full_name = Column(String)
    phone = Column(String)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    profile_photo_url = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = Column(DateTime)
    
    # Relationships
    portfolios = relationship("Portfolio", back_populates="user", cascade="all, delete-orphan")
    watchlists = relationship("Watchlist", back_populates="user", cascade="all, delete-orphan")
    alerts = relationship("PriceAlert", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    preferences = relationship("UserPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")

# User Session Model
class UserSession(Base):
    __tablename__ = "user_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    token = Column(String, unique=True, index=True)
    refresh_token = Column(String, unique=True, index=True)
    ip_address = Column(String)
    user_agent = Column(String)
    expires_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    
    user = relationship("User", back_populates="sessions")

# Portfolio Model
class Portfolio(Base):
    __tablename__ = "portfolios"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text)
    portfolio_type = Column(Enum(PortfolioType), default=PortfolioType.REAL)
    initial_capital = Column(Float, default=0.0)
    currency = Column(String, default="NPR")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = relationship("User", back_populates="portfolios")
    holdings = relationship("Holding", back_populates="portfolio", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="portfolio", cascade="all, delete-orphan")
    snapshots = relationship("PortfolioSnapshot", back_populates="portfolio", cascade="all, delete-orphan")

# Holding Model
class Holding(Base):
    __tablename__ = "holdings"
    
    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id"), nullable=False)
    symbol = Column(String, nullable=False, index=True)
    company_name = Column(String)
    sector = Column(String)
    quantity = Column(Integer, default=0)
    avg_buy_price = Column(Float, default=0.0)
    total_invested = Column(Float, default=0.0)
    current_price = Column(Float)
    current_value = Column(Float)
    unrealized_pnl = Column(Float, default=0.0)
    unrealized_pnl_pct = Column(Float, default=0.0)
    last_updated = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    portfolio = relationship("Portfolio", back_populates="holdings")
    transactions = relationship("Transaction", back_populates="holding")
    dividends = relationship("Dividend", back_populates="holding", cascade="all, delete-orphan")

# Transaction Model
class Transaction(Base):
    __tablename__ = "transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id"), nullable=False)
    holding_id = Column(Integer, ForeignKey("holdings.id"), nullable=True)
    symbol = Column(String, nullable=False, index=True)
    transaction_type = Column(Enum(TransactionType), nullable=False)
    quantity = Column(Integer)
    price = Column(Float)
    total_amount = Column(Float)
    brokerage_fee = Column(Float, default=0.0)
    sebon_fee = Column(Float, default=0.0)
    dp_fee = Column(Float, default=0.0)
    capital_gain_tax = Column(Float, default=0.0)
    total_charges = Column(Float, default=0.0)
    net_amount = Column(Float)
    transaction_date = Column(DateTime, nullable=False)
    settlement_date = Column(DateTime)
    broker_code = Column(String)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    portfolio = relationship("Portfolio", back_populates="transactions")
    holding = relationship("Holding", back_populates="transactions")

# Watchlist Model
class Watchlist(Base):
    __tablename__ = "watchlists"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text)
    is_default = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User", back_populates="watchlists")
    items = relationship("WatchlistItem", back_populates="watchlist", cascade="all, delete-orphan")

# Watchlist Item Model
class WatchlistItem(Base):
    __tablename__ = "watchlist_items"
    
    id = Column(Integer, primary_key=True, index=True)
    watchlist_id = Column(Integer, ForeignKey("watchlists.id"), nullable=False)
    symbol = Column(String, nullable=False, index=True)
    company_name = Column(String)
    sector = Column(String)
    added_at = Column(DateTime, default=datetime.utcnow)
    alert_high = Column(Float)
    alert_low = Column(Float)
    notes = Column(Text)
    
    watchlist = relationship("Watchlist", back_populates="items")

# Price Alert Model
class PriceAlert(Base):
    __tablename__ = "price_alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    symbol = Column(String, nullable=False, index=True)
    alert_type = Column(Enum(AlertType), nullable=False)
    threshold_value = Column(Float, nullable=False)
    current_value_when_set = Column(Float)
    is_active = Column(Boolean, default=True)
    triggered_at = Column(DateTime)
    notification_sent = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User", back_populates="alerts")

# Dividend Model
class Dividend(Base):
    __tablename__ = "dividends"
    
    id = Column(Integer, primary_key=True, index=True)
    holding_id = Column(Integer, ForeignKey("holdings.id"), nullable=False)
    symbol = Column(String, nullable=False)
    dividend_type = Column(String, nullable=False)  # cash, bonus, right
    amount_per_share = Column(Float)
    total_amount = Column(Float)
    record_date = Column(DateTime)
    ex_date = Column(DateTime)
    payment_date = Column(DateTime)
    status = Column(String, default="announced")  # announced, recorded, paid
    created_at = Column(DateTime, default=datetime.utcnow)
    
    holding = relationship("Holding", back_populates="dividends")

# Portfolio Snapshot Model (for historical tracking)
class PortfolioSnapshot(Base):
    __tablename__ = "portfolio_snapshots"
    
    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id"), nullable=False)
    date = Column(DateTime, nullable=False)
    total_value = Column(Float)
    total_invested = Column(Float)
    cash_balance = Column(Float)
    day_pnl = Column(Float)
    total_pnl = Column(Float)
    total_return_pct = Column(Float)
    holdings_count = Column(Integer)
    sector_allocation = Column(JSON)
    top_gainers = Column(JSON)
    top_losers = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    portfolio = relationship("Portfolio", back_populates="snapshots")

# User Preferences Model
class UserPreference(Base):
    __tablename__ = "user_preferences"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    theme = Column(String, default="dark")
    default_portfolio_id = Column(Integer)
    currency_display = Column(String, default="NPR")
    timezone = Column(String, default="Asia/Kathmandu")
    email_notifications = Column(Boolean, default=True)
    push_notifications = Column(Boolean, default=True)
    alert_sounds = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = relationship("User", back_populates="preferences")

# Market Data Cache Model
class MarketDataCache(Base):
    __tablename__ = "market_data_cache"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, nullable=False, index=True)
    date = Column(DateTime, nullable=False)
    open_price = Column(Float)
    high_price = Column(Float)
    low_price = Column(Float)
    close_price = Column(Float)
    volume = Column(Integer)
    turnover = Column(Float)
    trades_count = Column(Integer)
    cached_at = Column(DateTime, default=datetime.utcnow)
    data_source = Column(String)

# Database setup
DATABASE_URL = "sqlite:///./nepse_finance.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    """Initialize the database"""
    Base.metadata.create_all(bind=engine)

def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

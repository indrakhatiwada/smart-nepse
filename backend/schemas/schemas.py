"""
Pydantic schemas for data validation
"""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime
from decimal import Decimal

# User Schemas
class UserBase(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    full_name: Optional[str] = None
    phone: Optional[str] = None

class UserCreate(UserBase):
    password: str = Field(..., min_length=8)

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    profile_photo_url: Optional[str] = None

class UserResponse(UserBase):
    id: int
    is_active: bool
    is_verified: bool
    created_at: datetime
    last_login: Optional[datetime] = None
    
    class Config:
        from_attributes = True

# Auth Schemas
class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class TokenPayload(BaseModel):
    sub: Optional[str] = None
    type: Optional[str] = None

class LoginRequest(BaseModel):
    username: str
    password: str

class RefreshTokenRequest(BaseModel):
    refresh_token: str

# Portfolio Schemas
class PortfolioBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    portfolio_type: str = "real"
    initial_capital: float = Field(default=0.0, ge=0)

class PortfolioCreate(PortfolioBase):
    pass

class PortfolioUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None

class PortfolioResponse(PortfolioBase):
    id: int
    user_id: int
    currency: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    total_value: Optional[float] = None
    total_pnl: Optional[float] = None
    total_return_pct: Optional[float] = None
    
    class Config:
        from_attributes = True

# Holding Schemas
class HoldingBase(BaseModel):
    symbol: str
    company_name: Optional[str] = None
    sector: Optional[str] = None
    quantity: int = Field(default=0, ge=0)
    avg_buy_price: float = Field(default=0.0, ge=0)

class HoldingCreate(HoldingBase):
    portfolio_id: int

class HoldingUpdate(BaseModel):
    quantity: Optional[int] = None
    avg_buy_price: Optional[float] = None
    current_price: Optional[float] = None

class HoldingResponse(HoldingBase):
    id: int
    portfolio_id: int
    total_invested: float
    current_price: Optional[float] = None
    current_value: Optional[float] = None
    unrealized_pnl: float
    unrealized_pnl_pct: float
    last_updated: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

# Transaction Schemas
class TransactionBase(BaseModel):
    symbol: str
    transaction_type: str
    quantity: Optional[int] = Field(None, ge=0)
    price: Optional[float] = Field(None, ge=0)
    total_amount: Optional[float] = None
    brokerage_fee: float = 0.0
    sebon_fee: float = 0.0
    dp_fee: float = 0.0
    capital_gain_tax: float = 0.0
    total_charges: float = 0.0
    net_amount: Optional[float] = None
    transaction_date: datetime
    settlement_date: Optional[datetime] = None
    broker_code: Optional[str] = None
    notes: Optional[str] = None

class TransactionCreate(TransactionBase):
    portfolio_id: int
    holding_id: Optional[int] = None

class TransactionUpdate(BaseModel):
    notes: Optional[str] = None

class TransactionResponse(TransactionBase):
    id: int
    portfolio_id: int
    holding_id: Optional[int] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

# Watchlist Schemas
class WatchlistBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None

class WatchlistCreate(WatchlistBase):
    pass

class WatchlistResponse(WatchlistBase):
    id: int
    user_id: int
    is_default: bool
    created_at: datetime
    items: List["WatchlistItemResponse"] = []
    
    class Config:
        from_attributes = True

class WatchlistItemBase(BaseModel):
    symbol: str
    company_name: Optional[str] = None
    sector: Optional[str] = None
    alert_high: Optional[float] = None
    alert_low: Optional[float] = None
    notes: Optional[str] = None

class WatchlistItemCreate(WatchlistItemBase):
    watchlist_id: int

class WatchlistItemResponse(WatchlistItemBase):
    id: int
    watchlist_id: int
    added_at: datetime
    
    class Config:
        from_attributes = True

# Alert Schemas
class PriceAlertBase(BaseModel):
    symbol: str
    alert_type: str
    threshold_value: float
    current_value_when_set: Optional[float] = None

class PriceAlertCreate(PriceAlertBase):
    pass

class PriceAlertUpdate(BaseModel):
    is_active: Optional[bool] = None
    threshold_value: Optional[float] = None

class PriceAlertResponse(PriceAlertBase):
    id: int
    user_id: int
    is_active: bool
    triggered_at: Optional[datetime] = None
    notification_sent: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

# Market Data Schemas
class StockPrice(BaseModel):
    symbol: str
    securityName: str
    openPrice: float
    highPrice: float
    lowPrice: float
    closePrice: float
    previousDayClosePrice: float
    totalTradedQuantity: int
    totalTradedValue: float
    totalTrades: int
    change: float
    changePercent: float
    isUp: bool
    lastUpdatedTime: Optional[str] = None

class MarketSummary(BaseModel):
    totalStocks: int
    gainers: int
    losers: int
    unchanged: int
    totalVolume: int
    totalValue: float
    totalTrades: int
    timestamp: Optional[str] = None

# Dashboard Schemas
class DashboardOverview(BaseModel):
    total_portfolios: int
    total_value: float
    total_invested: float
    total_pnl: float
    total_return_pct: float
    today_pnl: float
    active_alerts: int
    watchlist_items: int

class PortfolioPerformance(BaseModel):
    date: datetime
    value: float
    invested: float
    pnl: float

class SectorAllocation(BaseModel):
    sector: str
    value: float
    percentage: float
    count: int

# Update forward references
WatchlistResponse.model_rebuild()

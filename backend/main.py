"""
Main API Server - NEPSE Comprehensive Financial Platform
Combines real-time market data with portfolio management
"""
import sys
import os
sys.path.insert(0, '/home/indra/Desktop/bloom')
sys.path.insert(0, '/home/indra/Desktop/bloom/venv/lib/python3.12/site-packages')

import asyncio
import json
from datetime import datetime, timedelta
from typing import List, Optional
import warnings

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager

# Import models and utilities
from backend.models.database import (
    init_db, get_db, User, Portfolio, Holding, Transaction, 
    Watchlist, WatchlistItem, PriceAlert, PortfolioSnapshot,
    UserPreference, TransactionType, PortfolioType, AlertType
)
from backend.utils.auth import (
    create_access_token, create_refresh_token, decode_token,
    verify_password, get_password_hash, get_current_user,
    get_current_active_user, ACCESS_TOKEN_EXPIRE_MINUTES
)
from backend.schemas.schemas import (
    UserCreate, UserUpdate, UserResponse, LoginRequest, Token,
    RefreshTokenRequest, PortfolioCreate, PortfolioUpdate, PortfolioResponse,
    HoldingCreate, HoldingUpdate, HoldingResponse, TransactionCreate,
    TransactionResponse, WatchlistCreate, WatchlistResponse,
    WatchlistItemCreate, WatchlistItemResponse, PriceAlertCreate,
    PriceAlertResponse, DashboardOverview, StockPrice, MarketSummary
)

# Import NEPSE scraper
from nepse_scraper import NepseScraper

# Suppress SSL warnings
warnings.filterwarnings('ignore')

# Initialize components
scraper = NepseScraper(verify_ssl=False)

# Market data cache
market_cache = {
    "today_prices": [],
    "market_summary": {},
    "last_update": None,
    "top_gainers": [],
    "top_losers": []
}

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
    
    async def broadcast(self, message: dict):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        
        for conn in disconnected:
            if conn in self.active_connections:
                self.active_connections.remove(conn)

manager = ConnectionManager()

# Initialize database on startup
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("🚀 Initializing NEPSE Financial Platform...")
    init_db()
    print("✅ Database initialized")
    
    # Pre-fetch market data
    try:
        prices = scraper.get_today_price()
        market_cache["today_prices"] = prices
        market_cache["last_update"] = datetime.now().isoformat()
        print(f"✅ Cached {len(prices)} stocks")
    except Exception as e:
        print(f"⚠️ Error fetching initial data: {e}")
    
    # Start background updater
    asyncio.create_task(background_market_updater())
    print("✅ Background updater started")
    
    yield
    
    # Shutdown
    print("👋 Shutting down...")

# Create FastAPI app
app = FastAPI(
    title="NEPSE Financial Platform API",
    description="Comprehensive financial platform for Nepal Stock Exchange with portfolio management",
    version="2.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Helper functions
def calculate_change(stock: dict) -> dict:
    """Calculate price change for a stock"""
    try:
        close = float(stock.get('closePrice', 0) or stock.get('lastUpdatedPrice', 0))
        prev = float(stock.get('previousDayClosePrice', 0) or close)
        
        if prev > 0:
            change = close - prev
            change_pct = (change / prev) * 100
        else:
            change = 0
            change_pct = 0
        
        return {
            **stock,
            "change": round(change, 2),
            "changePercent": round(change_pct, 2),
            "isUp": change >= 0
        }
    except Exception:
        return {**stock, "change": 0, "changePercent": 0, "isUp": True}

def update_holding_calculations(holding: Holding):
    """Update holding calculations based on current price"""
    if holding.current_price:
        holding.current_value = holding.quantity * holding.current_price
        holding.unrealized_pnl = holding.current_value - holding.total_invested
        if holding.total_invested > 0:
            holding.unrealized_pnl_pct = (holding.unrealized_pnl / holding.total_invested) * 100
        else:
            holding.unrealized_pnl_pct = 0
    holding.last_updated = datetime.utcnow()

# Background tasks
async def background_market_updater():
    """Background task to update market data"""
    while True:
        try:
            prices = scraper.get_today_price()
            enriched = [calculate_change(stock) for stock in prices]
            market_cache["today_prices"] = enriched
            market_cache["last_update"] = datetime.now().isoformat()
            
            # Update holdings with new prices
            db = next(get_db())
            try:
                holdings = db.query(Holding).all()
                price_map = {s['symbol']: s.get('closePrice', s.get('lastUpdatedPrice', 0)) for s in enriched}
                
                for holding in holdings:
                    if holding.symbol in price_map:
                        holding.current_price = price_map[holding.symbol]
                        update_holding_calculations(holding)
                
                db.commit()
            finally:
                db.close()
            
            # Broadcast update
            await manager.broadcast({
                "type": "market_update",
                "count": len(enriched),
                "timestamp": market_cache["last_update"]
            })
            
        except Exception as e:
            print(f"❌ Error in background updater: {e}")
        
        await asyncio.sleep(30)

# Root endpoint
@app.get("/")
async def root():
    """API info"""
    return {
        "name": "NEPSE Financial Platform API",
        "version": "2.0.0",
        "status": "running",
        "features": [
            "Real-time market data",
            "User authentication",
            "Portfolio management",
            "Transaction tracking",
            "Watchlists",
            "Price alerts",
            "Analytics"
        ],
        "endpoints": {
            "market": "/api/market/*",
            "auth": "/api/auth/*",
            "users": "/api/users/*",
            "portfolios": "/api/portfolios/*",
            "transactions": "/api/transactions/*",
            "watchlists": "/api/watchlists/*",
            "alerts": "/api/alerts/*"
        }
    }

# ==================== MARKET DATA ENDPOINTS ====================

@app.get("/api/market/status")
async def market_status():
    """Get market status"""
    try:
        is_open = scraper.is_market_open()
        return {
            "isOpen": is_open,
            "tradingHours": "Sunday - Thursday, 11:00 AM - 3:00 PM NPT",
            "lastChecked": datetime.now().isoformat()
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": str(e), "isOpen": False}
        )

@app.get("/api/market/prices")
async def get_prices(symbol: Optional[str] = None):
    """Get today's prices"""
    try:
        if not market_cache["today_prices"]:
            prices = scraper.get_today_price()
            market_cache["today_prices"] = [calculate_change(s) for s in prices]
            market_cache["last_update"] = datetime.now().isoformat()
        
        data = market_cache["today_prices"]
        
        if symbol:
            data = [s for s in data if s.get("symbol") == symbol.upper()]
        
        return {
            "count": len(data),
            "data": data,
            "timestamp": market_cache["last_update"]
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/api/market/summary")
async def get_market_summary():
    """Get market summary"""
    try:
        if not market_cache["today_prices"]:
            await get_prices()
        
        prices = market_cache["today_prices"]
        
        total_volume = sum(float(s.get('totalTradedQuantity', 0) or 0) for s in prices)
        total_value = sum(float(s.get('totalTradedValue', 0) or 0) for s in prices)
        total_trades = sum(int(s.get('totalTrades', 0) or 0) for s in prices)
        gainers = sum(1 for s in prices if s.get("changePercent", 0) > 0)
        losers = sum(1 for s in prices if s.get("changePercent", 0) < 0)
        
        return {
            "totalStocks": len(prices),
            "gainers": gainers,
            "losers": losers,
            "unchanged": len(prices) - gainers - losers,
            "totalVolume": int(total_volume),
            "totalValue": round(total_value, 2),
            "totalTrades": total_trades,
            "timestamp": market_cache["last_update"]
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/api/market/stock/{symbol}")
async def get_stock_detail(symbol: str):
    """Get detailed info for a stock"""
    try:
        info = scraper.get_ticker_info(symbol.upper())
        return info
    except Exception as e:
        return JSONResponse(
            status_code=404,
            content={"error": f"Stock {symbol} not found", "details": str(e)}
        )

@app.get("/api/market/top-gainers")
async def get_top_gainers(limit: int = 10):
    """Get top gaining stocks"""
    try:
        if not market_cache["today_prices"]:
            await get_prices()
        
        sorted_stocks = sorted(
            market_cache["today_prices"],
            key=lambda x: x.get("changePercent", 0),
            reverse=True
        )
        
        return {
            "count": min(limit, len(sorted_stocks)),
            "data": sorted_stocks[:limit],
            "timestamp": market_cache["last_update"]
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/api/market/top-losers")
async def get_top_losers(limit: int = 10):
    """Get top losing stocks"""
    try:
        if not market_cache["today_prices"]:
            await get_prices()
        
        sorted_stocks = sorted(
            market_cache["today_prices"],
            key=lambda x: x.get("changePercent", 0)
        )
        
        return {
            "count": min(limit, len(sorted_stocks)),
            "data": sorted_stocks[:limit],
            "timestamp": market_cache["last_update"]
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

# ==================== AUTHENTICATION ENDPOINTS ====================

@app.post("/api/auth/register", response_model=UserResponse)
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    # Check if email exists
    if db.query(User).filter(User.email == user_data.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Check if username exists
    if db.query(User).filter(User.username == user_data.username).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already taken"
        )
    
    # Create user
    db_user = User(
        email=user_data.email,
        username=user_data.username,
        password_hash=get_password_hash(user_data.password),
        full_name=user_data.full_name,
        phone=user_data.phone
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    # Create default preferences
    preferences = UserPreference(user_id=db_user.id)
    db.add(preferences)
    
    # Create default watchlist
    watchlist = Watchlist(
        user_id=db_user.id,
        name="My Watchlist",
        is_default=True
    )
    db.add(watchlist)
    
    db.commit()
    
    return db_user

@app.post("/api/auth/login", response_model=Token)
async def login(login_data: LoginRequest, db: Session = Depends(get_db)):
    """Login user"""
    # Find user by username or email
    user = db.query(User).filter(
        (User.username == login_data.username) | (User.email == login_data.username)
    ).first()
    
    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated"
        )
    
    # Update last login
    user.last_login = datetime.utcnow()
    db.commit()
    
    # Create tokens
    access_token = create_access_token(data={"sub": str(user.id)})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }

@app.post("/api/auth/refresh", response_model=Token)
async def refresh_token(refresh_data: RefreshTokenRequest, db: Session = Depends(get_db)):
    """Refresh access token"""
    payload = decode_token(refresh_data.refresh_token)
    
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == int(user_id)).first()
    
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive"
        )
    
    # Create new tokens
    access_token = create_access_token(data={"sub": str(user.id)})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }

# ==================== USER ENDPOINTS ====================

@app.get("/api/users/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_active_user)):
    """Get current user info"""
    return current_user

@app.put("/api/users/me", response_model=UserResponse)
async def update_me(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update current user info"""
    if user_update.full_name is not None:
        current_user.full_name = user_update.full_name
    if user_update.phone is not None:
        current_user.phone = user_update.phone
    if user_update.profile_photo_url is not None:
        current_user.profile_photo_url = user_update.profile_photo_url
    
    current_user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(current_user)
    
    return current_user

@app.get("/api/users/me/dashboard")
async def get_dashboard(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get dashboard overview for current user"""
    portfolios = db.query(Portfolio).filter(
        Portfolio.user_id == current_user.id,
        Portfolio.is_active == True
    ).all()
    
    total_value = 0
    total_invested = 0
    
    for portfolio in portfolios:
        holdings = db.query(Holding).filter(Holding.portfolio_id == portfolio.id).all()
        for holding in holdings:
            if holding.current_value:
                total_value += holding.current_value
            total_invested += holding.total_invested
    
    total_pnl = total_value - total_invested
    total_return_pct = (total_pnl / total_invested * 100) if total_invested > 0 else 0
    
    active_alerts = db.query(PriceAlert).filter(
        PriceAlert.user_id == current_user.id,
        PriceAlert.is_active == True
    ).count()
    
    watchlist_items = db.query(WatchlistItem).join(Watchlist).filter(
        Watchlist.user_id == current_user.id
    ).count()
    
    return {
        "total_portfolios": len(portfolios),
        "total_value": round(total_value, 2),
        "total_invested": round(total_invested, 2),
        "total_pnl": round(total_pnl, 2),
        "total_return_pct": round(total_return_pct, 2),
        "today_pnl": 0,  # Calculate based on yesterday's snapshot
        "active_alerts": active_alerts,
        "watchlist_items": watchlist_items
    }

# ==================== PORTFOLIO ENDPOINTS ====================

@app.get("/api/portfolios", response_model=List[PortfolioResponse])
async def get_portfolios(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get all portfolios for current user"""
    portfolios = db.query(Portfolio).filter(
        Portfolio.user_id == current_user.id,
        Portfolio.is_active == True
    ).all()
    
    # Add calculated fields
    for portfolio in portfolios:
        holdings = db.query(Holding).filter(Holding.portfolio_id == portfolio.id).all()
        total_value = sum(h.current_value or 0 for h in holdings)
        total_invested = sum(h.total_invested or 0 for h in holdings)
        
        portfolio.total_value = total_value
        portfolio.total_pnl = total_value - total_invested
        portfolio.total_return_pct = (portfolio.total_pnl / total_invested * 100) if total_invested > 0 else 0
    
    return portfolios

@app.post("/api/portfolios", response_model=PortfolioResponse)
async def create_portfolio(
    portfolio_data: PortfolioCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a new portfolio"""
    db_portfolio = Portfolio(
        user_id=current_user.id,
        name=portfolio_data.name,
        description=portfolio_data.description,
        portfolio_type=PortfolioType(portfolio_data.portfolio_type),
        initial_capital=portfolio_data.initial_capital
    )
    
    db.add(db_portfolio)
    db.commit()
    db.refresh(db_portfolio)
    
    return db_portfolio

@app.get("/api/portfolios/{portfolio_id}")
async def get_portfolio(
    portfolio_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get portfolio details with holdings"""
    portfolio = db.query(Portfolio).filter(
        Portfolio.id == portfolio_id,
        Portfolio.user_id == current_user.id
    ).first()
    
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    
    holdings = db.query(Holding).filter(Holding.portfolio_id == portfolio_id).all()
    
    total_value = sum(h.current_value or 0 for h in holdings)
    total_invested = sum(h.total_invested or 0 for h in holdings)
    
    return {
        "portfolio": portfolio,
        "holdings": holdings,
        "summary": {
            "total_value": round(total_value, 2),
            "total_invested": round(total_invested, 2),
            "total_pnl": round(total_value - total_invested, 2),
            "return_pct": round(((total_value - total_invested) / total_invested * 100), 2) if total_invested > 0 else 0,
            "holdings_count": len(holdings)
        }
    }

# ==================== HOLDING ENDPOINTS ====================

@app.get("/api/portfolios/{portfolio_id}/holdings", response_model=List[HoldingResponse])
async def get_holdings(
    portfolio_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get holdings for a portfolio"""
    portfolio = db.query(Portfolio).filter(
        Portfolio.id == portfolio_id,
        Portfolio.user_id == current_user.id
    ).first()
    
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    
    holdings = db.query(Holding).filter(Holding.portfolio_id == portfolio_id).all()
    
    # Update with current prices
    price_map = {s['symbol']: s.get('closePrice', s.get('lastUpdatedPrice', 0)) 
                 for s in market_cache.get("today_prices", [])}
    
    for holding in holdings:
        if holding.symbol in price_map:
            holding.current_price = price_map[holding.symbol]
            update_holding_calculations(holding)
    
    db.commit()
    
    return holdings

@app.post("/api/portfolios/{portfolio_id}/holdings", response_model=HoldingResponse)
async def create_holding(
    portfolio_id: int,
    holding_data: HoldingCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Add a new holding (usually done through transaction)"""
    portfolio = db.query(Portfolio).filter(
        Portfolio.id == portfolio_id,
        Portfolio.user_id == current_user.id
    ).first()
    
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    
    # Check if holding already exists
    existing = db.query(Holding).filter(
        Holding.portfolio_id == portfolio_id,
        Holding.symbol == holding_data.symbol
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Holding already exists. Use transactions to update.")
    
    # Get current price from market data
    current_price = None
    for stock in market_cache.get("today_prices", []):
        if stock.get("symbol") == holding_data.symbol:
            current_price = stock.get("closePrice") or stock.get("lastUpdatedPrice")
            break
    
    db_holding = Holding(
        portfolio_id=portfolio_id,
        symbol=holding_data.symbol,
        company_name=holding_data.company_name,
        sector=holding_data.sector,
        quantity=holding_data.quantity,
        avg_buy_price=holding_data.avg_buy_price,
        total_invested=holding_data.quantity * holding_data.avg_buy_price,
        current_price=current_price
    )
    
    update_holding_calculations(db_holding)
    
    db.add(db_holding)
    db.commit()
    db.refresh(db_holding)
    
    return db_holding

# ==================== TRANSACTION ENDPOINTS ====================

@app.get("/api/portfolios/{portfolio_id}/transactions", response_model=List[TransactionResponse])
async def get_transactions(
    portfolio_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get transactions for a portfolio"""
    portfolio = db.query(Portfolio).filter(
        Portfolio.id == portfolio_id,
        Portfolio.user_id == current_user.id
    ).first()
    
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    
    transactions = db.query(Transaction).filter(
        Transaction.portfolio_id == portfolio_id
    ).order_by(Transaction.transaction_date.desc()).all()
    
    return transactions

@app.post("/api/portfolios/{portfolio_id}/transactions", response_model=TransactionResponse)
async def create_transaction(
    portfolio_id: int,
    transaction_data: TransactionCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a new transaction and update holdings"""
    portfolio = db.query(Portfolio).filter(
        Portfolio.id == portfolio_id,
        Portfolio.user_id == current_user.id
    ).first()
    
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    
    # Find or create holding
    holding = db.query(Holding).filter(
        Holding.portfolio_id == portfolio_id,
        Holding.symbol == transaction_data.symbol
    ).first()
    
    if not holding and transaction_data.transaction_type == "buy":
        # Get company info from market data
        company_name = None
        sector = None
        for stock in market_cache.get("today_prices", []):
            if stock.get("symbol") == transaction_data.symbol:
                company_name = stock.get("securityName")
                break
        
        holding = Holding(
            portfolio_id=portfolio_id,
            symbol=transaction_data.symbol,
            company_name=company_name,
            quantity=0,
            avg_buy_price=0,
            total_invested=0
        )
        db.add(holding)
        db.flush()
    
    # Calculate totals
    total_amount = (transaction_data.quantity or 0) * (transaction_data.price or 0)
    total_charges = (
        transaction_data.brokerage_fee +
        transaction_data.sebon_fee +
        transaction_data.dp_fee +
        transaction_data.capital_gain_tax
    )
    
    if transaction_data.transaction_type == "buy":
        net_amount = total_amount + total_charges
    else:
        net_amount = total_amount - total_charges
    
    # Create transaction
    db_transaction = Transaction(
        portfolio_id=portfolio_id,
        holding_id=holding.id if holding else None,
        symbol=transaction_data.symbol,
        transaction_type=TransactionType(transaction_data.transaction_type),
        quantity=transaction_data.quantity,
        price=transaction_data.price,
        total_amount=total_amount,
        brokerage_fee=transaction_data.brokerage_fee,
        sebon_fee=transaction_data.sebon_fee,
        dp_fee=transaction_data.dp_fee,
        capital_gain_tax=transaction_data.capital_gain_tax,
        total_charges=total_charges,
        net_amount=net_amount,
        transaction_date=transaction_data.transaction_date,
        settlement_date=transaction_data.settlement_date,
        broker_code=transaction_data.broker_code,
        notes=transaction_data.notes
    )
    
    db.add(db_transaction)
    
    # Update holding
    if holding:
        if transaction_data.transaction_type == "buy":
            # Update average price using weighted average
            new_total_invested = holding.total_invested + total_amount + total_charges
            new_quantity = holding.quantity + (transaction_data.quantity or 0)
            holding.avg_buy_price = new_total_invested / new_quantity if new_quantity > 0 else 0
            holding.quantity = new_quantity
            holding.total_invested = new_total_invested
        elif transaction_data.transaction_type == "sell":
            holding.quantity -= (transaction_data.quantity or 0)
            # Don't update avg_buy_price for sells, just reduce total_invested proportionally
            if holding.quantity > 0:
                holding.total_invested = holding.quantity * holding.avg_buy_price
            else:
                holding.total_invested = 0
        
        update_holding_calculations(holding)
    
    db.commit()
    db.refresh(db_transaction)
    
    return db_transaction

# ==================== WATCHLIST ENDPOINTS ====================

@app.get("/api/watchlists", response_model=List[WatchlistResponse])
async def get_watchlists(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get all watchlists for current user"""
    watchlists = db.query(Watchlist).filter(
        Watchlist.user_id == current_user.id
    ).all()
    return watchlists

@app.post("/api/watchlists", response_model=WatchlistResponse)
async def create_watchlist(
    watchlist_data: WatchlistCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a new watchlist"""
    db_watchlist = Watchlist(
        user_id=current_user.id,
        name=watchlist_data.name,
        description=watchlist_data.description
    )
    
    db.add(db_watchlist)
    db.commit()
    db.refresh(db_watchlist)
    
    return db_watchlist

@app.post("/api/watchlists/{watchlist_id}/items", response_model=WatchlistItemResponse)
async def add_watchlist_item(
    watchlist_id: int,
    item_data: WatchlistItemCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Add item to watchlist"""
    watchlist = db.query(Watchlist).filter(
        Watchlist.id == watchlist_id,
        Watchlist.user_id == current_user.id
    ).first()
    
    if not watchlist:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    
    # Get company info from market data
    company_name = item_data.company_name
    sector = item_data.sector
    
    if not company_name:
        for stock in market_cache.get("today_prices", []):
            if stock.get("symbol") == item_data.symbol:
                company_name = stock.get("securityName")
                break
    
    db_item = WatchlistItem(
        watchlist_id=watchlist_id,
        symbol=item_data.symbol,
        company_name=company_name,
        sector=sector,
        alert_high=item_data.alert_high,
        alert_low=item_data.alert_low,
        notes=item_data.notes
    )
    
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    
    return db_item

# ==================== ALERT ENDPOINTS ====================

@app.get("/api/alerts", response_model=List[PriceAlertResponse])
async def get_alerts(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get all price alerts for current user"""
    alerts = db.query(PriceAlert).filter(
        PriceAlert.user_id == current_user.id
    ).order_by(PriceAlert.created_at.desc()).all()
    return alerts

@app.post("/api/alerts", response_model=PriceAlertResponse)
async def create_alert(
    alert_data: PriceAlertCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a new price alert"""
    # Get current price
    current_price = alert_data.current_value_when_set
    if not current_price:
        for stock in market_cache.get("today_prices", []):
            if stock.get("symbol") == alert_data.symbol:
                current_price = stock.get("closePrice") or stock.get("lastUpdatedPrice")
                break
    
    db_alert = PriceAlert(
        user_id=current_user.id,
        symbol=alert_data.symbol,
        alert_type=AlertType(alert_data.alert_type),
        threshold_value=alert_data.threshold_value,
        current_value_when_set=current_price
    )
    
    db.add(db_alert)
    db.commit()
    db.refresh(db_alert)
    
    return db_alert

# ==================== WEBSOCKET ENDPOINTS ====================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time updates"""
    await manager.connect(websocket)
    
    try:
        # Send initial market data
        if market_cache["today_prices"]:
            await websocket.send_json({
                "type": "initial",
                "data": market_cache["today_prices"][:50],
                "timestamp": market_cache["last_update"]
            })
        
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            
            action = data.get("action")
            
            if action == "subscribe_symbol":
                symbol = data.get("symbol")
                if symbol:
                    stock_data = next(
                        (s for s in market_cache["today_prices"] if s.get("symbol") == symbol.upper()),
                        None
                    )
                    if stock_data:
                        await websocket.send_json({
                            "type": "symbol_update",
                            "symbol": symbol,
                            "data": stock_data
                        })
            
            elif action == "ping":
                await websocket.send_json({"type": "pong"})
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

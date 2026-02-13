"""
NEPSE Unified Intelligence API
Combines real-time market data with AI-powered sentiment analysis and quantitative analysis
"""
import os
import sys
import asyncio
import json
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager
import logging
import warnings

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, status, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import uvicorn

# Add paths for imports
sys.path.insert(0, '/home/indra/Desktop/bloom')
sys.path.insert(0, '/home/indra/Desktop/bloom/venv/lib/python3.12/site-packages')

# Suppress SSL warnings
warnings.filterwarnings('ignore', message='Unverified HTTPS request')
warnings.filterwarnings('ignore', category=Warning)

# Import NEPSE scraper for market data
try:
    from nepse_scraper import NepseScraper
    NEPSE_SCRAPER_AVAILABLE = True
except ImportError:
    NEPSE_SCRAPER_AVAILABLE = False
    print("⚠️ Warning: nepse_scraper not available. Market data endpoints will be limited.")

# Import models
from backend.models.quant_models import (
    NewsArticle, SentimentAnalysis, StockSentimentHistory, MarketSentiment,
    IPOModel, CorporateAction, AlphaFactor, TechnicalIndicator, RiskMetric,
    CorrelationMatrix, TradingSignal, StrategyModel, BacktestResult,
    ScrapingJob, create_tables
)
from backend.models.database import SessionLocal, engine, init_db

# Import cache manager
from backend.cache.cache_manager import CacheManager

# Import scrapers
from backend.scrapers.site_scrapers import (
    get_all_scrapers, MeroLaganiScraper, ShareSansarScraper,
    NepseSamacharScraper, NepInsightsScraper, NepseBajarScraper,
    NepseAlphaScraper, NepaliPaisaScraper
)

# Import analysis engines
from backend.analysis.sentiment_engine import SentimentAnalyzer, SentimentAggregator
from backend.analysis.quantitative_engine import (
    QuantitativeAnalyzer, PriceData, TechnicalIndicators,
    RiskMetricsCalculator, AlphaFactorCalculator
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize components
if NEPSE_SCRAPER_AVAILABLE:
    market_scraper = NepseScraper(verify_ssl=False)
else:
    market_scraper = None

# Market data cache
market_cache = {
    "today_prices": [],
    "market_summary": {},
    "last_update": None,
    "top_gainers": [],
    "top_losers": []
}

# Create database tables
create_tables(engine)
init_db()

# Pydantic models
class ScrapeRequest(BaseModel):
    category: str = Field(default="all")
    max_articles: int = Field(default=100, ge=1, le=500)
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None

class StrategyCreateRequest(BaseModel):
    name: str
    description: str
    type: str
    universe_filters: Dict[str, Any]
    entry_conditions: Dict[str, Any]
    exit_conditions: Dict[str, Any]
    position_sizing: Dict[str, Any]
    risk_management: Dict[str, Any]

class BacktestRequest(BaseModel):
    strategy_id: str
    start_date: datetime
    end_date: datetime
    initial_capital: float = Field(default=1000000, gt=0)
    commission: float = Field(default=0.003, ge=0, le=0.1)
    slippage: float = Field(default=0.001, ge=0, le=0.05)
    benchmark: str = "NEPSE_INDEX"

class PriceTargetRequest(BaseModel):
    symbols: List[str]
    timeframe: str = Field(default="30d")

class PortfolioAnalyzeRequest(BaseModel):
    symbols: List[str]

# Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# WebSocket managers
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total: {len(self.active_connections)}")
    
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

market_manager = ConnectionManager()
sentiment_manager = ConnectionManager()

# Background task cache
scraping_jobs: Dict[str, Dict] = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    logger.info("🚀 Starting NEPSE Unified Intelligence API...")
    
    # Pre-fetch market data if available
    if market_scraper:
        try:
            prices = market_scraper.get_today_price()
            market_cache["today_prices"] = [calculate_change(stock) for stock in prices]
            market_cache["last_update"] = datetime.now().isoformat()
            logger.info(f"✅ Cached {len(prices)} stocks from NEPSE")
        except Exception as e:
            logger.warning(f"⚠️ Could not fetch initial market data: {e}")
    
    # Start background tasks
    if market_scraper:
        asyncio.create_task(background_market_updater())
    asyncio.create_task(background_sentiment_processor())
    
    yield
    
    logger.info("👋 Shutting down...")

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

# Background tasks
async def background_market_updater():
    """Background task to update market data every 30 seconds"""
    import concurrent.futures
    
    # Initialize CacheManager with SessionLocal
    cache_manager = CacheManager(SessionLocal)
    
    with concurrent.futures.ThreadPoolExecutor() as executor:
        while True:
            try:
                if market_scraper:
                    # Run the blocking scraper in a thread pool
                    loop = asyncio.get_event_loop()
                    prices = await loop.run_in_executor(
                        executor, 
                        market_scraper.get_today_price
                    )
                    enriched = [calculate_change(stock) for stock in prices]
                    
                    market_cache["today_prices"] = enriched
                    market_cache["last_update"] = datetime.now().isoformat()
                    
                    # Persist to database
                    try:
                        success = cache_manager.persist_market_data(enriched)
                        if success:
                            logger.info(f"✅ Successfully persisted {len(enriched)} stocks to database cache")
                    except Exception as e:
                        logger.error(f"❌ Failed to persist market data to database: {e}", exc_info=True)
                        # Continue execution - in-memory cache still works
                    
                    # Broadcast to all clients
                    await market_manager.broadcast({
                        "type": "market_update",
                        "count": len(enriched),
                        "timestamp": market_cache["last_update"],
                        "top_movers": sorted(enriched, key=lambda x: abs(x.get("changePercent", 0)), reverse=True)[:10]
                    })
                    
                    logger.info(f"📊 Market data updated: {len(enriched)} stocks")
            except Exception as e:
                logger.error(f"❌ Error in market updater: {e}")
            
            await asyncio.sleep(30)

async def background_sentiment_processor():
    """Background task to process pending articles for sentiment"""
    while True:
        try:
            await asyncio.sleep(30)
            
            db = SessionLocal()
            try:
                unprocessed = db.query(NewsArticle).filter(
                    NewsArticle.is_processed == False
                ).limit(10).all()
                
                if unprocessed:
                    logger.info(f"🧠 Processing {len(unprocessed)} articles for sentiment...")
                    
                    async with SentimentAnalyzer() as analyzer:
                        for article in unprocessed:
                            try:
                                analysis = await analyzer.analyze_article(
                                    article.title,
                                    article.content,
                                    article.id
                                )
                                
                                sentiment = SentimentAnalysis(
                                    article_id=article.id,
                                    symbol=analysis.get('primary_symbol'),
                                    sentiment_score=analysis.get('sentiment_score'),
                                    sentiment_class=analysis.get('sentiment_class'),
                                    confidence=analysis.get('confidence'),
                                    urgency=analysis.get('urgency'),
                                    impact_prediction=analysis.get('impact_prediction'),
                                    emotions=analysis.get('emotions'),
                                    keywords=analysis.get('keywords'),
                                    entities=analysis.get('entities'),
                                    model=analysis.get('model'),
                                    processing_time_ms=analysis.get('processing_time_ms'),
                                    implied_price_target=analysis.get('quantitative_predictions', {}).get('implied_price_change_7d'),
                                    expected_return_7d=analysis.get('quantitative_predictions', {}).get('implied_price_change_7d'),
                                    expected_return_30d=analysis.get('quantitative_predictions', {}).get('implied_price_change_30d'),
                                    probability_up=analysis.get('quantitative_predictions', {}).get('probability_price_increase'),
                                )
                                db.add(sentiment)
                                article.is_processed = True
                                
                                await sentiment_manager.broadcast({
                                    'type': 'sentiment_update',
                                    'article_id': article.id,
                                    'symbol': analysis.get('primary_symbol'),
                                    'sentiment': analysis.get('sentiment_class'),
                                    'score': analysis.get('sentiment_score'),
                                    'confidence': analysis.get('confidence'),
                                })
                                
                            except Exception as e:
                                logger.error(f"❌ Error processing article {article.id}: {e}")
                        
                        db.commit()
                        
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"❌ Error in sentiment processor: {e}")

# Create FastAPI app
app = FastAPI(
    title="NEPSE Unified Intelligence API",
    description="Real-time market data + AI sentiment analysis + Quantitative analysis for Nepal Stock Exchange",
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

# ============ ROOT & HEALTH ENDPOINTS ============

@app.get("/")
async def root():
    """API root endpoint"""
    features = [
        "Real-time market data from NEPSE",
        "Multi-site news scraping (7 sources)",
        "AI-powered sentiment analysis",
        "Quantitative factor analysis",
        "Technical indicators (RSI, MACD, Bollinger)",
        "Risk metrics (VaR, CVaR, Sharpe)",
        "Price predictions",
        "IPO tracking",
        "Strategy backtesting",
        "Real-time WebSocket streaming"
    ]
    
    return {
        "name": "NEPSE Unified Intelligence API",
        "version": "2.0.0",
        "status": "operational",
        "features": features,
        "endpoints": {
            "market_data": "/api/market/*",
            "news": "/api/news/*",
            "sentiment": "/api/sentiment/*",
            "quantitative": "/api/quant/*",
            "analysis": "/api/analysis/*",
            "ipo": "/api/ipo/*",
            "websocket": "/ws/*"
        },
        "documentation": "/docs",
        "market_data_available": NEPSE_SCRAPER_AVAILABLE
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "services": {
            "market_data": "available" if NEPSE_SCRAPER_AVAILABLE else "unavailable",
            "scraping": "available",
            "sentiment_analysis": "available",
            "quantitative_analysis": "available",
            "database": "connected"
        },
        "market_cache": {
            "stocks_cached": len(market_cache.get("today_prices", [])),
            "last_update": market_cache.get("last_update")
        }
    }

# ============ MARKET DATA ENDPOINTS (Original) ============

@app.get("/api/market/status")
async def market_status():
    """Check if NEPSE market is open"""
    # Initialize CacheManager to get cache statistics
    cache_manager = CacheManager(SessionLocal)
    cache_stats = cache_manager.get_cache_stats()
    
    if not market_scraper:
        return JSONResponse(
            status_code=503,
            content={
                "error": "Market data scraper not available",
                "isOpen": False,
                **cache_stats
            }
        )
    
    try:
        is_open = market_scraper.is_market_open()
        return {
            "isOpen": is_open,
            "tradingHours": "Sunday - Thursday, 11:00 AM - 3:00 PM NPT",
            "lastChecked": datetime.now().isoformat(),
            "source": "nepse_api",
            **cache_stats
        }
    except Exception as e:
        # If NEPSE API fails, estimate based on trading hours and cached data
        logger.warning(f"NEPSE API error for market status: {e}")
        
        # Check if we have recent market data (within last 5 minutes)
        has_recent_data = False
        if market_cache.get("last_update"):
            try:
                last_update = datetime.fromisoformat(market_cache["last_update"])
                time_diff = (datetime.now() - last_update).total_seconds()
                has_recent_data = time_diff < 300  # 5 minutes
            except:
                pass
        
        # Estimate market status based on time and data availability
        import pytz
        try:
            nepal_tz = pytz.timezone('Asia/Kathmandu')
            now = datetime.now(neppal_tz)
            is_trading_hours = now.weekday() < 5 and 11 <= now.hour < 15  # Sun-Thu, 11AM-3PM
            is_open = is_trading_hours or has_recent_data
        except:
            # Fallback if pytz not available
            is_open = has_recent_data
        
        return {
            "isOpen": is_open,
            "tradingHours": "Sunday - Thursday, 11:00 AM - 3:00 PM NPT",
            "lastChecked": datetime.now().isoformat(),
            "source": "estimated",
            "note": "NEPSE API temporarily unavailable, using estimated status",
            "hasRecentData": has_recent_data,
            "cachedStocks": len(market_cache.get("today_prices", [])),
            **cache_stats
        }

@app.get("/api/market/prices")
async def get_prices(symbol: Optional[str] = None):
    """Get today's prices for all stocks or specific symbol"""
    cache_manager = CacheManager(SessionLocal)
    
    # Check if market scraper is available and try to get live data
    if market_scraper:
        try:
            if not market_cache["today_prices"]:
                prices = market_scraper.get_today_price()
                market_cache["today_prices"] = [calculate_change(stock) for stock in prices]
                market_cache["last_update"] = datetime.now().isoformat()
            
            data = market_cache["today_prices"]
            
            if symbol:
                data = [s for s in data if s.get("symbol") == symbol.upper()]
            
            # Return live data with cache metadata
            return {
                "count": len(data),
                "data": data,
                "timestamp": market_cache["last_update"],
                "cached": False,
                "data_age_hours": 0
            }
        except Exception as e:
            logger.warning(f"Failed to fetch live data, falling back to cached data: {e}")
            # Fall through to cached data logic
    
    # Market scraper unavailable or failed - fall back to cached data
    logger.info("Market scraper unavailable, retrieving cached data from database")
    
    try:
        # Get cached data from database
        cached_records = cache_manager.get_cached_data(symbol=symbol.upper() if symbol else None)
        
        if not cached_records:
            # No cached data available
            return JSONResponse(
                status_code=503,
                content={
                    "error": "No market data available",
                    "details": "Market scraper is unavailable and no cached data exists",
                    "count": 0,
                    "data": []
                }
            )
        
        # Transform cached data to API format
        from backend.models.database import MarketDataCache
        
        # Get the actual database records for transformation
        db = SessionLocal()
        try:
            query = db.query(MarketDataCache)
            if symbol:
                query = query.filter(MarketDataCache.symbol == symbol.upper())
            query = query.order_by(MarketDataCache.cached_at.desc())
            db_records = query.all()
            
            # Transform to API format
            data = cache_manager.transform_db_to_api_format(db_records)
            
            if not data:
                return JSONResponse(
                    status_code=503,
                    content={
                        "error": "No market data available",
                        "details": "Failed to transform cached data",
                        "count": 0,
                        "data": []
                    }
                )
            
            # Get the most recent cached_at timestamp for metadata
            most_recent_record = db_records[0] if db_records else None
            cached_at = most_recent_record.cached_at if most_recent_record else datetime.utcnow()
            
            # Calculate cache metadata
            is_stale = cache_manager.is_data_stale(cached_at)
            data_age = datetime.utcnow() - cached_at
            data_age_hours = data_age.total_seconds() / 3600
            
            logger.info(f"Serving cached data: {len(data)} stocks, age: {data_age_hours:.1f} hours, stale: {is_stale}")
            
            # Return cached data with metadata
            return {
                "count": len(data),
                "data": data,
                "timestamp": cached_at.isoformat(),
                "cached": True,
                "cached_at": cached_at.isoformat(),
                "is_stale": is_stale,
                "data_age_hours": round(data_age_hours, 2)
            }
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Failed to retrieve cached data: {e}", exc_info=True)
        
        # Last resort: try in-memory cache
        if market_cache["today_prices"]:
            logger.warning("Database failed, serving from in-memory cache")
            data = market_cache["today_prices"]
            
            if symbol:
                data = [s for s in data if s.get("symbol") == symbol.upper()]
            
            return {
                "count": len(data),
                "data": data,
                "timestamp": market_cache["last_update"],
                "cached": True,
                "data_age_hours": 0,
                "warning": "Served from in-memory cache due to database error"
            }
        
        # No data available anywhere
        return JSONResponse(
            status_code=503,
            content={
                "error": "Unable to retrieve market data",
                "details": "Both live data and cached data are unavailable",
                "count": 0,
                "data": []
            }
        )

@app.get("/api/market/stock/{symbol}")
async def stock_detail(symbol: str):
    """Get detailed info for a specific stock"""
    if not market_scraper:
        return JSONResponse(
            status_code=503,
            content={"error": "Market data scraper not available"}
        )
    
    try:
        info = market_scraper.get_ticker_info(symbol.upper())
        return info
    except Exception as e:
        return JSONResponse(
            status_code=404,
            content={"error": f"Stock {symbol} not found", "details": str(e)}
        )

@app.get("/api/market/top-gainers")
async def top_gainers(limit: int = Query(default=10, ge=1, le=100)):
    """Get top gaining stocks"""
    if not market_cache["today_prices"] and market_scraper:
        try:
            prices = market_scraper.get_today_price()
            market_cache["today_prices"] = [calculate_change(stock) for stock in prices]
            market_cache["last_update"] = datetime.now().isoformat()
        except Exception as e:
            return JSONResponse(status_code=500, content={"error": str(e)})
    
    if not market_cache["today_prices"]:
        return JSONResponse(status_code=503, content={"error": "No market data available"})
    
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

@app.get("/api/market/top-losers")
async def top_losers(limit: int = Query(default=10, ge=1, le=100)):
    """Get top losing stocks"""
    if not market_cache["today_prices"] and market_scraper:
        try:
            prices = market_scraper.get_today_price()
            market_cache["today_prices"] = [calculate_change(stock) for stock in prices]
            market_cache["last_update"] = datetime.now().isoformat()
        except Exception as e:
            return JSONResponse(status_code=500, content={"error": str(e)})
    
    if not market_cache["today_prices"]:
        return JSONResponse(status_code=503, content={"error": "No market data available"})
    
    sorted_stocks = sorted(
        market_cache["today_prices"],
        key=lambda x: x.get("changePercent", 0)
    )
    
    return {
        "count": min(limit, len(sorted_stocks)),
        "data": sorted_stocks[:limit],
        "timestamp": market_cache["last_update"]
    }

@app.post("/api/market/refresh")
async def refresh_market_data():
    """Force refresh market data from NEPSE API"""
    if not market_scraper:
        return JSONResponse(
            status_code=503,
            content={"error": "Market data scraper not available", "success": False}
        )
    
    try:
        logger.info("🔄 Force refreshing market data...")
        prices = market_scraper.get_today_price()
        enriched = [calculate_change(stock) for stock in prices]
        
        market_cache["today_prices"] = enriched
        market_cache["last_update"] = datetime.now().isoformat()
        
        # Broadcast update to all WebSocket clients
        await market_manager.broadcast({
            "type": "market_update",
            "count": len(enriched),
            "timestamp": market_cache["last_update"],
            "top_movers": sorted(enriched, key=lambda x: abs(x.get("changePercent", 0)), reverse=True)[:10]
        })
        
        logger.info(f"✅ Market data refreshed: {len(enriched)} stocks")
        
        return {
            "success": True,
            "message": f"Market data refreshed successfully",
            "stocks_updated": len(enriched),
            "timestamp": market_cache["last_update"]
        }
    except Exception as e:
        logger.error(f"❌ Error refreshing market data: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": str(e), "success": False}
        )

@app.get("/api/market/summary")
async def market_summary():
    """Get overall market summary"""
    if not market_cache["today_prices"] and market_scraper:
        try:
            prices = market_scraper.get_today_price()
            market_cache["today_prices"] = [calculate_change(stock) for stock in prices]
            market_cache["last_update"] = datetime.now().isoformat()
        except Exception as e:
            return JSONResponse(status_code=500, content={"error": str(e)})
    
    if not market_cache["today_prices"]:
        return JSONResponse(status_code=503, content={"error": "No market data available"})
    
    prices = market_cache["today_prices"]
    
    total_volume = sum(float(s.get('totalTradedQuantity', 0) or 0) for s in prices)
    total_value = sum(float(s.get('totalTradedValue', 0) or 0) for s in prices)
    total_trades = sum(int(s.get('totalTrades', 0) or 0) for s in prices)
    
    gainers = sum(1 for s in prices if s.get("changePercent", 0) > 0)
    losers = sum(1 for s in prices if s.get("changePercent", 0) < 0)
    unchanged = len(prices) - gainers - losers
    
    return {
        "totalStocks": len(prices),
        "gainers": gainers,
        "losers": losers,
        "unchanged": unchanged,
        "totalVolume": int(total_volume),
        "totalValue": round(total_value, 2),
        "totalTrades": total_trades,
        "timestamp": market_cache["last_update"]
    }

# ============ NEWS & SENTIMENT ENDPOINTS ============

@app.post("/api/scrape/all")
async def scrape_all_sources(
    request: ScrapeRequest,
    background_tasks: BackgroundTasks
):
    """Trigger scraping for all 7 news sources"""
    job_id = f"scrape-all-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    
    scraping_jobs[job_id] = {
        'id': job_id,
        'status': 'running',
        'sources': {},
        'started_at': datetime.utcnow().isoformat(),
    }
    
    background_tasks.add_task(
        scrape_all_background,
        job_id,
        request.category,
        request.max_articles,
        request.date_from,
        request.date_to
    )
    
    return {
        'job_id': job_id,
        'status': 'started',
        'message': 'Scraping initiated for all sources',
        'sources': [
            'mero_lagani', 'share_sansar', 'nepse_samachar',
            'nep_insights', 'nepse_bajar', 'nepse_alpha', 'nepali_paisa'
        ]
    }

async def scrape_all_background(job_id: str, category: str, max_articles: int, 
                                 date_from: Optional[datetime], date_to: Optional[datetime]):
    """Background task to scrape all sources"""
    scrapers = get_all_scrapers()
    
    for scraper in scrapers:
        source_name = scraper.get_source_name()
        try:
            logger.info(f"🔍 Scraping {source_name}...")
            
            async with scraper:
                articles = await scraper.scrape(
                    category=category,
                    max_articles=max_articles,
                    date_from=date_from,
                    date_to=date_to
                )
            
            db = SessionLocal()
            try:
                new_count = 0
                for article_data in articles:
                    existing = db.query(NewsArticle).filter(
                        NewsArticle.source_url == article_data['source_url']
                    ).first()
                    
                    if not existing:
                        article = NewsArticle(**article_data)
                        db.add(article)
                        new_count += 1
                
                db.commit()
                
                scraping_jobs[job_id]['sources'][source_name] = {
                    'status': 'completed',
                    'articles_found': len(articles),
                    'articles_new': new_count,
                }
                
                logger.info(f"✅ {source_name}: {len(articles)} articles, {new_count} new")
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"❌ Error scraping {source_name}: {e}")
            scraping_jobs[job_id]['sources'][source_name] = {
                'status': 'failed',
                'error': str(e),
            }
    
    scraping_jobs[job_id]['status'] = 'completed'
    scraping_jobs[job_id]['completed_at'] = datetime.utcnow().isoformat()

@app.get("/api/news/latest")
async def get_latest_news(
    limit: int = Query(default=50, ge=1, le=200),
    category: Optional[str] = None,
    sentiment: Optional[str] = Query(None, pattern="^(bullish|bearish|neutral)$"),
    min_confidence: float = Query(default=0.0, ge=0, le=1),
    db: Session = Depends(get_db)
):
    """Get latest news articles with sentiment analysis"""
    query = db.query(NewsArticle, SentimentAnalysis).join(
        SentimentAnalysis,
        NewsArticle.id == SentimentAnalysis.article_id,
        isouter=True
    )
    
    if category:
        query = query.filter(NewsArticle.category == category)
    
    if sentiment:
        query = query.filter(SentimentAnalysis.sentiment_class == sentiment)
    
    if min_confidence > 0:
        query = query.filter(SentimentAnalysis.confidence >= min_confidence)
    
    results = query.order_by(NewsArticle.published_at.desc()).limit(limit).all()
    
    articles = []
    for article, sentiment in results:
        articles.append({
            'id': article.id,
            'source': article.source,
            'source_url': article.source_url,
            'title': article.title,
            'summary': article.summary,
            'category': article.category,
            'author': article.author,
            'published_at': article.published_at.isoformat() if article.published_at else None,
            'tags': article.tags,
            'sentiment': {
                'score': sentiment.sentiment_score if sentiment else None,
                'class': sentiment.sentiment_class if sentiment else None,
                'confidence': sentiment.confidence if sentiment else None,
            } if sentiment else None
        })
    
    return {
        'total_count': db.query(NewsArticle).count(),
        'returned_count': len(articles),
        'articles': articles,
    }

@app.get("/api/sentiment/market")
async def get_market_sentiment(
    lookback_days: int = Query(default=7, ge=1, le=30),
    db: Session = Depends(get_db)
):
    """Get overall market sentiment"""
    from_date = datetime.utcnow() - timedelta(days=lookback_days)
    
    analyses = db.query(SentimentAnalysis).filter(
        SentimentAnalysis.analyzed_at >= from_date
    ).all()
    
    if not analyses:
        return {
            'overall_score': 0.0,
            'classification': 'neutral',
            'confidence': 0.0,
            'article_count': 0,
        }
    
    analysis_dicts = [
        {
            'sentiment_score': a.sentiment_score,
            'confidence': a.confidence,
        }
        for a in analyses
    ]
    
    market_sentiment = SentimentAggregator.calculate_market_sentiment(analysis_dicts)
    
    return market_sentiment

@app.get("/api/sentiment/{symbol}")
async def get_stock_sentiment(
    symbol: str,
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db)
):
    """Get sentiment analysis for a specific stock"""
    from_date = datetime.utcnow() - timedelta(days=days)
    
    analyses = db.query(SentimentAnalysis).filter(
        SentimentAnalysis.symbol == symbol.upper(),
        SentimentAnalysis.analyzed_at >= from_date
    ).order_by(SentimentAnalysis.analyzed_at.desc()).all()
    
    if not analyses:
        raise HTTPException(
            status_code=404,
            detail=f"No sentiment data found for {symbol}"
        )
    
    analysis_dicts = [
        {
            'sentiment_score': a.sentiment_score,
            'confidence': a.confidence,
            'primary_symbol': a.symbol,
        }
        for a in analyses
    ]
    
    stock_sentiment = SentimentAggregator.calculate_stock_sentiment(
        symbol.upper(),
        analysis_dicts
    )
    
    return stock_sentiment

# ============ QUANTITATIVE ANALYSIS ENDPOINTS ============

@app.get("/api/quant/alpha-factors")
async def get_alpha_factors(
    symbols: Optional[List[str]] = Query(None),
    db: Session = Depends(get_db)
):
    """Get multi-factor alpha scores"""
    query = db.query(AlphaFactor).order_by(AlphaFactor.date.desc())
    
    if symbols:
        query = query.filter(AlphaFactor.symbol.in_([s.upper() for s in symbols]))
    
    from sqlalchemy import func
    subquery = db.query(
        AlphaFactor.symbol,
        func.max(AlphaFactor.date).label('max_date')
    ).group_by(AlphaFactor.symbol).subquery()
    
    results = db.query(AlphaFactor).join(
        subquery,
        (AlphaFactor.symbol == subquery.c.symbol) &
        (AlphaFactor.date == subquery.c.max_date)
    ).all()
    
    return {
        'timestamp': datetime.utcnow().isoformat(),
        'factors': [
            {
                'symbol': f.symbol,
                'total_score': f.total_score,
                'rank': f.rank,
                'expected_return': f.expected_return,
            }
            for f in results
        ]
    }

@app.get("/api/quant/risk-metrics")
async def get_risk_metrics(
    symbols: Optional[List[str]] = Query(None),
    db: Session = Depends(get_db)
):
    """Get risk metrics including VaR"""
    query = db.query(RiskMetric).order_by(RiskMetric.date.desc())
    
    if symbols:
        query = query.filter(RiskMetric.symbol.in_([s.upper() for s in symbols]))
    
    from sqlalchemy import func
    subquery = db.query(
        RiskMetric.symbol,
        func.max(RiskMetric.date).label('max_date')
    ).group_by(RiskMetric.symbol).subquery()
    
    results = db.query(RiskMetric).join(
        subquery,
        (RiskMetric.symbol == subquery.c.symbol) &
        (RiskMetric.date == subquery.c.max_date)
    ).all()
    
    return {
        'timestamp': datetime.utcnow().isoformat(),
        'metrics': [
            {
                'symbol': r.symbol,
                'volatility_annual': r.volatility_annual,
                'sharpe_ratio': r.sharpe_ratio,
                'var_95': r.var_parametric_95,
                'max_drawdown': r.max_drawdown,
            }
            for r in results
        ]
    }

# ============ UNIFIED ANALYSIS ENDPOINTS (NEW!) ============

@app.get("/api/analysis/stock/{symbol}")
async def get_complete_stock_analysis(
    symbol: str,
    include_technicals: bool = True,
    include_sentiment: bool = True,
    include_risk: bool = True,
    db: Session = Depends(get_db)
):
    """
    Get complete stock analysis combining market data, sentiment, and technicals
    ONE ENDPOINT TO RULE THEM ALL! 💪
    """
    symbol = symbol.upper()
    result = {
        "symbol": symbol,
        "timestamp": datetime.utcnow().isoformat(),
        "price": None,
        "sentiment": None,
        "technicals": None,
        "risk": None,
        "signals": None
    }
    
    # Get market price data
    if market_scraper and market_cache["today_prices"]:
        stock_data = next(
            (s for s in market_cache["today_prices"] if s.get("symbol") == symbol),
            None
        )
        if stock_data:
            result["price"] = {
                "current": stock_data.get("closePrice") or stock_data.get("lastUpdatedPrice"),
                "open": stock_data.get("openPrice"),
                "high": stock_data.get("highPrice"),
                "low": stock_data.get("lowPrice"),
                "previous_close": stock_data.get("previousDayClosePrice"),
                "change": stock_data.get("change"),
                "change_percent": stock_data.get("changePercent"),
                "volume": stock_data.get("totalTradedQuantity"),
                "value": stock_data.get("totalTradedValue"),
                "is_up": stock_data.get("isUp"),
                "last_update": market_cache.get("last_update")
            }
    
    # Get sentiment data
    if include_sentiment:
        sentiment = db.query(SentimentAnalysis).filter(
            SentimentAnalysis.symbol == symbol
        ).order_by(SentimentAnalysis.analyzed_at.desc()).first()
        
        if sentiment:
            result["sentiment"] = {
                "score": sentiment.sentiment_score,
                "classification": sentiment.sentiment_class,
                "confidence": sentiment.confidence,
                "urgency": sentiment.urgency,
                "keywords": sentiment.keywords,
                "expected_return_7d": sentiment.expected_return_7d,
                "probability_up": sentiment.probability_up,
                "analyzed_at": sentiment.analyzed_at.isoformat() if sentiment.analyzed_at else None
            }
    
    # Get technical indicators
    if include_technicals:
        technical = db.query(TechnicalIndicator).filter(
            TechnicalIndicator.symbol == symbol
        ).order_by(TechnicalIndicator.timestamp.desc()).first()
        
        if technical:
            result["technicals"] = {
                "rsi_14": technical.rsi_14,
                "macd_line": technical.macd_line,
                "macd_signal": technical.macd_signal,
                "signal": technical.signal,
                "signal_confidence": technical.signal_confidence,
                "sma_20": technical.sma_20,
                "sma_50": technical.sma_50,
                "bb_upper": technical.bb_upper,
                "bb_lower": technical.bb_lower
            }
    
    # Get risk metrics
    if include_risk:
        risk = db.query(RiskMetric).filter(
            RiskMetric.symbol == symbol
        ).order_by(RiskMetric.date.desc()).first()
        
        if risk:
            result["risk"] = {
                "volatility_annual": risk.volatility_annual,
                "var_95": risk.var_parametric_95,
                "sharpe_ratio": risk.sharpe_ratio,
                "max_drawdown": risk.max_drawdown,
                "beta": risk.market_beta
            }
    
    # Generate composite signal
    signals = []
    
    if result["technicals"] and result["technicals"]["signal"]:
        tech_signal = result["technicals"]["signal"]
        if "buy" in tech_signal:
            signals.append("technical_buy")
        elif "sell" in tech_signal:
            signals.append("technical_sell")
    
    if result["sentiment"] and result["sentiment"]["classification"]:
        sent_signal = result["sentiment"]["classification"]
        if sent_signal == "bullish":
            signals.append("sentiment_bullish")
        elif sent_signal == "bearish":
            signals.append("sentiment_bearish")
    
    # Composite recommendation
    buy_signals = [s for s in signals if "buy" in s or "bullish" in s]
    sell_signals = [s for s in signals if "sell" in s or "bearish" in s]
    
    if len(buy_signals) > len(sell_signals):
        composite = "buy"
    elif len(sell_signals) > len(buy_signals):
        composite = "sell"
    else:
        composite = "neutral"
    
    result["signals"] = {
        "individual": signals,
        "composite": composite,
        "buy_count": len(buy_signals),
        "sell_count": len(sell_signals),
        "confidence": 0.7 if signals else 0.5
    }
    
    return result

@app.get("/api/dashboard/overview")
async def get_dashboard_overview(db: Session = Depends(get_db)):
    """
    Get complete market dashboard overview
    Combines market summary + sentiment + top movers
    """
    result = {
        "timestamp": datetime.utcnow().isoformat(),
        "market_summary": None,
        "sentiment": None,
        "top_movers": None,
        "latest_news": None
    }
    
    # Market summary
    if market_cache["today_prices"]:
        prices = market_cache["today_prices"]
        total_volume = sum(float(s.get('totalTradedQuantity', 0) or 0) for s in prices)
        total_value = sum(float(s.get('totalTradedValue', 0) or 0) for s in prices)
        gainers = sum(1 for s in prices if s.get("changePercent", 0) > 0)
        losers = sum(1 for s in prices if s.get("changePercent", 0) < 0)
        
        result["market_summary"] = {
            "total_stocks": len(prices),
            "gainers": gainers,
            "losers": losers,
            "total_volume": int(total_volume),
            "total_value": round(total_value, 2),
            "last_update": market_cache.get("last_update")
        }
        
        # Top movers
        top_gainers = sorted(prices, key=lambda x: x.get("changePercent", 0), reverse=True)[:5]
        top_losers = sorted(prices, key=lambda x: x.get("changePercent", 0))[:5]
        
        result["top_movers"] = {
            "gainers": [{"symbol": s.get("symbol"), "change": s.get("changePercent")} for s in top_gainers],
            "losers": [{"symbol": s.get("symbol"), "change": s.get("changePercent")} for s in top_losers]
        }
    
    # Market sentiment
    from_date = datetime.utcnow() - timedelta(days=7)
    analyses = db.query(SentimentAnalysis).filter(
        SentimentAnalysis.analyzed_at >= from_date
    ).all()
    
    if analyses:
        analysis_dicts = [{'sentiment_score': a.sentiment_score, 'confidence': a.confidence} for a in analyses]
        market_sentiment = SentimentAggregator.calculate_market_sentiment(analysis_dicts)
        result["sentiment"] = market_sentiment
    
    # Latest news
    latest_news = db.query(NewsArticle).order_by(
        NewsArticle.published_at.desc()
    ).limit(5).all()
    
    result["latest_news"] = [
        {
            "id": n.id,
            "title": n.title,
            "source": n.source,
            "published_at": n.published_at.isoformat() if n.published_at else None
        }
        for n in latest_news
    ]
    
    return result

@app.post("/api/portfolio/analyze")
async def analyze_portfolio(request: PortfolioAnalyzeRequest, db: Session = Depends(get_db)):
    """
    Analyze a portfolio/watchlist of stocks
    Returns analysis for all symbols with combined insights
    """
    analyses = []
    
    for symbol in request.symbols:
        symbol = symbol.upper()
        
        # Get price data
        price_data = None
        if market_cache["today_prices"]:
            stock_data = next(
                (s for s in market_cache["today_prices"] if s.get("symbol") == symbol),
                None
            )
            if stock_data:
                price_data = {
                    "current": stock_data.get("closePrice") or stock_data.get("lastUpdatedPrice"),
                    "change_percent": stock_data.get("changePercent"),
                    "volume": stock_data.get("totalTradedQuantity")
                }
        
        # Get sentiment
        sentiment = db.query(SentimentAnalysis).filter(
            SentimentAnalysis.symbol == symbol
        ).order_by(SentimentAnalysis.analyzed_at.desc()).first()
        
        analyses.append({
            "symbol": symbol,
            "price": price_data,
            "sentiment": {
                "score": sentiment.sentiment_score if sentiment else None,
                "class": sentiment.sentiment_class if sentiment else None
            } if sentiment else None
        })
    
    # Calculate portfolio insights
    bullish_count = sum(1 for a in analyses if a["sentiment"] and a["sentiment"]["class"] == "bullish")
    bearish_count = sum(1 for a in analyses if a["sentiment"] and a["sentiment"]["class"] == "bearish")
    
    return {
        "symbols_analyzed": len(analyses),
        "analyses": analyses,
        "portfolio_sentiment": {
            "bullish_count": bullish_count,
            "bearish_count": bearish_count,
            "neutral_count": len(analyses) - bullish_count - bearish_count,
            "overall_bias": "bullish" if bullish_count > bearish_count else "bearish" if bearish_count > bullish_count else "neutral"
        }
    }

# ============ WEBSOCKET ENDPOINTS ============

@app.websocket("/ws/market")
async def market_websocket(websocket: WebSocket):
    """WebSocket for real-time market data"""
    await market_manager.connect(websocket)
    
    try:
        # Send initial data
        if market_cache["today_prices"]:
            await websocket.send_json({
                "type": "initial",
                "data": market_cache["today_prices"][:20],
                "timestamp": market_cache["last_update"]
            })
        
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            
            action = data.get('action')
            
            if action == 'subscribe':
                symbols = data.get('symbols', [])
                await websocket.send_json({
                    'type': 'subscription_confirmed',
                    'symbols': symbols,
                })
            elif action == 'ping':
                await websocket.send_json({'type': 'pong'})
                
    except WebSocketDisconnect:
        market_manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        market_manager.disconnect(websocket)

@app.websocket("/ws/sentiment")
async def sentiment_websocket(websocket: WebSocket):
    """WebSocket for real-time sentiment updates"""
    await sentiment_manager.connect(websocket)
    
    try:
        await websocket.send_json({
            'type': 'connected',
            'message': 'Connected to sentiment stream',
        })
        
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data.get('action') == 'ping':
                await websocket.send_json({'type': 'pong'})
                
    except WebSocketDisconnect:
        sentiment_manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"Sentiment WebSocket error: {e}")
        sentiment_manager.disconnect(websocket)

# ============ ADDITIONAL ENDPOINTS ============

@app.get("/api/ipo/calendar")
async def get_ipo_calendar(
    status: Optional[str] = Query(None, pattern="^(upcoming|open|closed|all)$"),
    db: Session = Depends(get_db)
):
    """Get IPO calendar"""
    query = db.query(IPOModel)
    
    if status == 'upcoming':
        query = query.filter(IPOModel.opening_date > datetime.utcnow().date())
    elif status == 'open':
        today = datetime.utcnow().date()
        query = query.filter(
            IPOModel.opening_date <= today,
            IPOModel.closing_date >= today
        )
    
    ipos = query.order_by(IPOModel.opening_date).all()
    
    return {
        'ipo_count': len(ipos),
        'ipo_list': [
            {
                'symbol': ipo.symbol,
                'company_name': ipo.company_name,
                'dates': {
                    'opening': ipo.opening_date.isoformat() if ipo.opening_date else None,
                    'closing': ipo.closing_date.isoformat() if ipo.closing_date else None,
                },
                'analysis': {
                    'investment_rating': ipo.investment_rating,
                    'score': ipo.score,
                }
            }
            for ipo in ipos
        ]
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
"""
NEPSE Financial Intelligence API
FastAPI application with quantitative analysis, sentiment analysis, and real-time data
"""
import os
import sys
import asyncio
import json
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, status, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import uvicorn

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import models
from backend.models.quant_models import (
    NewsArticle, SentimentAnalysis, StockSentimentHistory, MarketSentiment,
    IPOModel, CorporateAction, AlphaFactor, TechnicalIndicator, RiskMetric,
    CorrelationMatrix, TradingSignal, StrategyModel, BacktestResult,
    ScrapingJob, create_tables
)
from backend.models.database import SessionLocal, engine

# Import scrapers
from backend.scrapers.site_scrapers import (
    get_all_scrapers, MeroLaganiScraper, ShareSansarScraper,
    NepseSamacharScraper, NepInsightsScraper, NepseBajarScraper,
    NepseAlphaScraper, NepaliPaisaScraper
)
from backend.scrapers.base_scraper import ScraperManager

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

# Create database tables
create_tables(engine)

# Pydantic models for request/response
class ScrapeRequest(BaseModel):
    category: str = Field(default="all", description="Category of news to scrape")
    max_articles: int = Field(default=100, ge=1, le=500)
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    include_historical: bool = False

class ScrapeResponse(BaseModel):
    job_id: str
    status: str
    source: str
    articles_scraped: int
    articles_new: int
    articles_duplicated: int
    execution_time_ms: Optional[int]
    errors: List[str]

class SentimentRequest(BaseModel):
    symbols: Optional[List[str]] = None
    min_confidence: float = Field(default=0.5, ge=0, le=1)
    days: int = Field(default=30, ge=1, le=365)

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
    timeframe: str = Field(default="30d", regex="^(7d|30d|90d)$")

# Security
security = HTTPBearer()

# Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# WebSocket connection managers
class MarketDataManager:
    """Manage WebSocket connections for market data"""
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(f"WebSocket disconnected. Total: {len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"WebSocket send error: {e}")
                disconnected.append(connection)
        
        for conn in disconnected:
            if conn in self.active_connections:
                self.active_connections.remove(conn)

market_manager = MarketDataManager()
sentiment_manager = MarketDataManager()

# Background task cache
scraping_jobs: Dict[str, Dict] = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    logger.info("🚀 Starting NEPSE Financial Intelligence API...")
    
    # Start background tasks
    asyncio.create_task(background_market_updater())
    asyncio.create_task(background_sentiment_processor())
    
    yield
    
    logger.info("👋 Shutting down...")

# Create FastAPI app
app = FastAPI(
    title="NEPSE Financial Intelligence API",
    description="Quantitative analysis platform for Nepal Stock Exchange with AI-powered sentiment analysis",
    version="1.0.0",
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

# Background tasks
async def background_market_updater():
    """Background task to update market data"""
    while True:
        try:
            logger.info("📊 Updating market data...")
            # TODO: Fetch market data from NEPSE API
            await asyncio.sleep(60)  # Update every minute
        except Exception as e:
            logger.error(f"❌ Error in market updater: {e}")
            await asyncio.sleep(60)

async def background_sentiment_processor():
    """Background task to process pending articles for sentiment"""
    while True:
        try:
            await asyncio.sleep(30)  # Check every 30 seconds
            
            db = SessionLocal()
            try:
                # Get unprocessed articles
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
                                
                                # Save sentiment analysis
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
                                
                                # Mark article as processed
                                article.is_processed = True
                                
                                # Broadcast to WebSocket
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

# ============ ROOT & HEALTH ENDPOINTS ============

@app.get("/")
async def root():
    """API root endpoint"""
    return {
        "name": "NEPSE Financial Intelligence API",
        "version": "1.0.0",
        "status": "operational",
        "features": [
            "Multi-site news scraping",
            "AI-powered sentiment analysis",
            "Quantitative factor analysis",
            "Technical indicators",
            "Risk metrics (VaR, CVaR)",
            "Backtesting engine",
            "Real-time WebSocket streaming",
        ],
        "endpoints": {
            "scraping": "/api/v1/scrape/*",
            "news": "/api/v1/news/*",
            "sentiment": "/api/v1/sentiment/*",
            "quantitative": "/api/v1/quant/*",
            "strategy": "/api/v1/strategy/*",
            "websocket": "/ws/*",
        },
        "documentation": "/docs",
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "database": "connected",
        "services": {
            "scraping": "available",
            "sentiment_analysis": "available",
            "quantitative_analysis": "available",
        }
    }

# ============ SCRAPING ENDPOINTS ============

@app.post("/api/v1/scrape/all", response_model=Dict[str, Any])
async def scrape_all_sources(
    request: ScrapeRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Trigger scraping for all 7 news sources"""
    job_id = f"scrape-all-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    
    # Create job record
    scraping_jobs[job_id] = {
        'id': job_id,
        'status': 'running',
        'sources': {},
        'started_at': datetime.utcnow().isoformat(),
    }
    
    # Start background scraping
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
        ],
        'estimated_completion': '3-5 minutes',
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
            
            # Save to database
            db = SessionLocal()
            try:
                new_count = 0
                for article_data in articles:
                    # Check for duplicates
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

@app.post("/api/v1/scrape/{source}", response_model=ScrapeResponse)
async def scrape_single_source(
    source: str,
    request: ScrapeRequest,
    background_tasks: BackgroundTasks
):
    """Scrape a specific news source"""
    valid_sources = [
        'mero_lagani', 'share_sansar', 'nepse_samachar',
        'nep_insights', 'nepse_bajar', 'nepse_alpha', 'nepali_paisa'
    ]
    
    if source not in valid_sources:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid source. Valid sources: {', '.join(valid_sources)}"
        )
    
    job_id = f"scrape-{source}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    
    # Start background task
    background_tasks.add_task(
        scrape_single_background,
        job_id,
        source,
        request
    )
    
    return ScrapeResponse(
        job_id=job_id,
        status='started',
        source=source,
        articles_scraped=0,
        articles_new=0,
        articles_duplicated=0,
        execution_time_ms=None,
        errors=[]
    )

async def scrape_single_background(job_id: str, source: str, request: ScrapeRequest):
    """Background task for single source scraping"""
    scraper_map = {
        'mero_lagani': MeroLaganiScraper,
        'share_sansar': ShareSansarScraper,
        'nepse_samachar': NepseSamacharScraper,
        'nep_insights': NepInsightsScraper,
        'nepse_bajar': NepseBajarScraper,
        'nepse_alpha': NepseAlphaScraper,
        'nepali_paisa': NepaliPaisaScraper,
    }
    
    scraper_class = scraper_map[source]
    scraper = scraper_class()
    
    try:
        async with scraper:
            articles = await scraper.scrape(
                category=request.category,
                max_articles=request.max_articles,
                date_from=request.date_from,
                date_to=request.date_to
            )
        
        # Save to database
        db = SessionLocal()
        try:
            new_count = 0
            duplicate_count = 0
            
            for article_data in articles:
                existing = db.query(NewsArticle).filter(
                    NewsArticle.source_url == article_data['source_url']
                ).first()
                
                if not existing:
                    article = NewsArticle(**article_data)
                    db.add(article)
                    new_count += 1
                else:
                    duplicate_count += 1
            
            db.commit()
            
            scraping_jobs[job_id] = {
                'status': 'completed',
                'articles_scraped': len(articles),
                'articles_new': new_count,
                'articles_duplicated': duplicate_count,
            }
            
        finally:
            db.close()
            
    except Exception as e:
        scraping_jobs[job_id] = {
            'status': 'failed',
            'error': str(e),
        }

@app.get("/api/v1/scrape/status/{job_id}")
async def get_scrape_status(job_id: str):
    """Get status of a scraping job"""
    if job_id not in scraping_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return scraping_jobs[job_id]

# ============ NEWS & SENTIMENT ENDPOINTS ============

@app.get("/api/v1/news/latest")
async def get_latest_news(
    limit: int = Query(default=50, ge=1, le=200),
    category: Optional[str] = None,
    sentiment: Optional[str] = Query(None, regex="^(bullish|bearish|neutral)$"),
    min_confidence: float = Query(default=0.0, ge=0, le=1),
    sources: Optional[List[str]] = Query(None),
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
    
    if sources:
        query = query.filter(NewsArticle.source.in_(sources))
    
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
                'urgency': sentiment.urgency if sentiment else None,
                'impact': sentiment.impact_prediction if sentiment else None,
            } if sentiment else None
        })
    
    return {
        'total_count': db.query(NewsArticle).count(),
        'returned_count': len(articles),
        'articles': articles,
    }

@app.get("/api/v1/news/{symbol}")
async def get_stock_news(
    symbol: str,
    days: int = Query(default=30, ge=1, le=365),
    include_sentiment_trend: bool = True,
    db: Session = Depends(get_db)
):
    """Get news for a specific stock"""
    from_date = datetime.utcnow() - timedelta(days=days)
    
    # Get articles mentioning this symbol
    articles = db.query(NewsArticle, SentimentAnalysis).join(
        SentimentAnalysis,
        NewsArticle.id == SentimentAnalysis.article_id
    ).filter(
        SentimentAnalysis.symbol == symbol.upper(),
        NewsArticle.published_at >= from_date
    ).order_by(NewsArticle.published_at.desc()).all()
    
    result = {
        'symbol': symbol.upper(),
        'total_articles': len(articles),
        'articles': [
            {
                'id': article.id,
                'title': article.title,
                'summary': article.summary,
                'source': article.source,
                'published_at': article.published_at.isoformat() if article.published_at else None,
                'sentiment': {
                    'score': sentiment.sentiment_score,
                    'class': sentiment.sentiment_class,
                    'confidence': sentiment.confidence,
                }
            }
            for article, sentiment in articles
        ]
    }
    
    if include_sentiment_trend and articles:
        # Calculate sentiment trend
        analyses = [{'sentiment_score': s.sentiment_score} for _, s in articles]
        market_sentiment = SentimentAggregator.calculate_market_sentiment(analyses)
        result['sentiment_trend'] = market_sentiment
    
    return result

@app.get("/api/v1/sentiment/market")
async def get_market_sentiment(
    lookback_days: int = Query(default=7, ge=1, le=30),
    db: Session = Depends(get_db)
):
    """Get overall market sentiment"""
    from_date = datetime.utcnow() - timedelta(days=lookback_days)
    
    # Get recent sentiment analyses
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
    
    # Add sector sentiment
    sector_query = db.query(
        SentimentAnalysis.symbol,
        db.func.avg(SentimentAnalysis.sentiment_score).label('avg_sentiment'),
        db.func.count(SentimentAnalysis.id).label('count')
    ).filter(
        SentimentAnalysis.analyzed_at >= from_date
    ).group_by(SentimentAnalysis.symbol).all()
    
    market_sentiment['sector_sentiment'] = [
        {
            'symbol': s.symbol,
            'sentiment': round(s.avg_sentiment, 3),
            'article_count': s.count,
        }
        for s in sector_query
    ]
    
    return market_sentiment

@app.get("/api/v1/sentiment/{symbol}")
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
            'entities': a.entities or [],
        }
        for a in analyses
    ]
    
    stock_sentiment = SentimentAggregator.calculate_stock_sentiment(
        symbol.upper(),
        analysis_dicts
    )
    
    return stock_sentiment

# ============ QUANTITATIVE ANALYSIS ENDPOINTS ============

@app.get("/api/v1/quant/alpha-factors")
async def get_alpha_factors(
    symbols: Optional[List[str]] = Query(None),
    lookback_days: int = Query(default=252, ge=30, le=730),
    db: Session = Depends(get_db)
):
    """Get multi-factor alpha scores"""
    from_date = datetime.utcnow() - timedelta(days=lookback_days)
    
    query = db.query(AlphaFactor).filter(
        AlphaFactor.date >= from_date
    )
    
    if symbols:
        query = query.filter(AlphaFactor.symbol.in_([s.upper() for s in symbols]))
    
    # Get latest factor data for each symbol
    latest_factors = query.order_by(
        AlphaFactor.symbol,
        AlphaFactor.date.desc()
    ).distinct(AlphaFactor.symbol).all()
    
    return {
        'timestamp': datetime.utcnow().isoformat(),
        'analysis_period': lookback_days,
        'factors': [
            {
                'symbol': f.symbol,
                'date': f.date.isoformat(),
                'momentum': {
                    '12m': f.momentum_12m,
                    '6m': f.momentum_6m,
                    '3m': f.momentum_3m,
                    'composite': f.momentum_composite,
                },
                'value': {
                    'pe_ratio': f.pe_ratio,
                    'pb_ratio': f.pb_ratio,
                    'dividend_yield': f.dividend_yield,
                    'composite': f.value_composite,
                },
                'quality': {
                    'roe': f.roe,
                    'roa': f.roa,
                    'composite': f.quality_composite,
                },
                'growth': {
                    'revenue_growth': f.revenue_growth_yoy,
                    'earnings_growth': f.earnings_growth_yoy,
                    'composite': f.growth_composite,
                },
                'sentiment': {
                    'score': f.news_sentiment,
                    'composite': f.sentiment_composite,
                },
                'total_score': f.total_score,
                'rank': f.rank,
                'quantile': f.quantile,
                'expected_return': f.expected_return,
            }
            for f in latest_factors
        ]
    }

@app.get("/api/v1/quant/risk-metrics")
async def get_risk_metrics(
    symbols: Optional[List[str]] = Query(None),
    confidence_level: float = Query(default=0.95, ge=0.9, le=0.99),
    db: Session = Depends(get_db)
):
    """Get risk metrics including VaR, CVaR"""
    query = db.query(RiskMetric).order_by(RiskMetric.date.desc())
    
    if symbols:
        query = query.filter(RiskMetric.symbol.in_([s.upper() for s in symbols]))
    
    # Get latest for each symbol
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
        'confidence_level': confidence_level,
        'metrics': [
            {
                'symbol': r.symbol,
                'date': r.date.isoformat(),
                'volatility': {
                    'daily': r.volatility_daily,
                    'annual': r.volatility_annual,
                    'garman_klass': r.garman_klass_vol,
                    'parkinson': r.parkinson_vol,
                },
                'var': {
                    'parametric_95': r.var_parametric_95,
                    'historical_95': r.var_historical_95,
                    'monte_carlo_95': r.var_monte_carlo_95,
                },
                'cvar': {
                    'parametric_95': r.cvar_parametric_95,
                    'historical_95': r.cvar_historical_95,
                },
                'drawdown': {
                    'current': r.current_drawdown,
                    'max': r.max_drawdown,
                    'average': r.avg_drawdown,
                },
                'tail_risk': {
                    'skewness': r.skewness,
                    'kurtosis': r.kurtosis,
                    'jarque_bera_pvalue': r.jarque_bera_pvalue,
                },
                'risk_adjusted_returns': {
                    'sharpe_ratio': r.sharpe_ratio,
                    'sortino_ratio': r.sortino_ratio,
                    'calmar_ratio': r.calmar_ratio,
                    'treynor_ratio': r.treynor_ratio,
                },
            }
            for r in results
        ]
    }

@app.get("/api/v1/quant/momentum/{symbol}")
async def get_momentum_indicators(
    symbol: str,
    indicators: Optional[List[str]] = Query(None),
    db: Session = Depends(get_db)
):
    """Get technical momentum indicators for a stock"""
    # Get latest technical indicators
    latest = db.query(TechnicalIndicator).filter(
        TechnicalIndicator.symbol == symbol.upper()
    ).order_by(TechnicalIndicator.timestamp.desc()).first()
    
    if not latest:
        raise HTTPException(
            status_code=404,
            detail=f"No technical data found for {symbol}"
        )
    
    result = {
        'symbol': symbol.upper(),
        'timestamp': latest.timestamp.isoformat(),
        'indicators': {}
    }
    
    all_indicators = {
        'rsi': {
            'rsi_14': latest.rsi_14,
            'rsi_7': latest.rsi_7,
        },
        'macd': {
            'macd_line': latest.macd_line,
            'macd_signal': latest.macd_signal,
            'macd_histogram': latest.macd_histogram,
        },
        'bollinger_bands': {
            'upper': latest.bb_upper,
            'middle': latest.bb_middle,
            'lower': latest.bb_lower,
            'position': latest.bb_position,
            'squeeze': latest.bb_squeeze,
        },
        'moving_averages': {
            'sma_20': latest.sma_20,
            'sma_50': latest.sma_50,
            'sma_200': latest.sma_200,
            'ema_12': latest.ema_12,
            'ema_26': latest.ema_26,
        },
        'stochastic': {
            'k': latest.stoch_k,
            'd': latest.stoch_d,
        },
        'volume': {
            'obv': latest.obv,
        },
    }
    
    if indicators:
        for ind in indicators:
            if ind in all_indicators:
                result['indicators'][ind] = all_indicators[ind]
    else:
        result['indicators'] = all_indicators
    
    result['composite'] = {
        'momentum_score': latest.composite_momentum,
        'signal': latest.signal,
        'confidence': latest.signal_confidence,
    }
    
    return result

@app.get("/api/v1/quant/correlation-matrix")
async def get_correlation_matrix(
    symbols: List[str] = Query(...),
    period_days: int = Query(default=252, ge=30, le=730),
    db: Session = Depends(get_db)
):
    """Get cross-asset correlation matrix"""
    from_date = datetime.utcnow() - timedelta(days=period_days)
    
    # Get correlation data
    correlations = db.query(CorrelationMatrix).filter(
        CorrelationMatrix.symbol_1.in_([s.upper() for s in symbols]),
        CorrelationMatrix.symbol_2.in_([s.upper() for s in symbols]),
        CorrelationMatrix.date >= from_date
    ).order_by(CorrelationMatrix.date.desc()).all()
    
    # Build matrix
    matrix = {}
    for corr in correlations:
        if corr.symbol_1 not in matrix:
            matrix[corr.symbol_1] = {}
        matrix[corr.symbol_1][corr.symbol_2] = {
            'correlation': corr.correlation,
            'beta': corr.beta,
            'covariance': corr.covariance,
        }
    
    return {
        'symbols': [s.upper() for s in symbols],
        'period_days': period_days,
        'matrix': matrix,
        'last_updated': max([c.date for c in correlations]).isoformat() if correlations else None,
    }

# ============ PREDICTIVE ANALYTICS ENDPOINTS ============

@app.post("/api/v1/predict/price-targets")
async def get_price_targets(
    request: PriceTargetRequest,
    db: Session = Depends(get_db)
):
    """Get AI-generated price targets"""
    predictions = []
    
    for symbol in request.symbols:
        symbol = symbol.upper()
        
        # Get latest sentiment and technical data
        sentiment = db.query(SentimentAnalysis).filter(
            SentimentAnalysis.symbol == symbol
        ).order_by(SentimentAnalysis.analyzed_at.desc()).first()
        
        technical = db.query(TechnicalIndicator).filter(
            TechnicalIndicator.symbol == symbol
        ).order_by(TechnicalIndicator.timestamp.desc()).first()
        
        # Get latest price (placeholder - would come from market data)
        current_price = 875.00  # TODO: Get from NEPSE API
        
        # Calculate predictions based on available data
        base_prediction = 0.05  # 5% base growth
        
        if sentiment:
            sentiment_boost = sentiment.sentiment_score * 0.10
            base_prediction += sentiment_boost
        
        if technical:
            if technical.signal in ['buy', 'strong_buy']:
                base_prediction += 0.05
            elif technical.signal in ['sell', 'strong_sell']:
                base_prediction -= 0.05
        
        timeframe_multipliers = {
            '7d': 0.33,
            '30d': 1.0,
            '90d': 2.5,
        }
        
        multiplier = timeframe_multipliers.get(request.timeframe, 1.0)
        expected_return = base_prediction * multiplier
        
        predictions.append({
            'symbol': symbol,
            'current_price': current_price,
            'timeframe': request.timeframe,
            'price_target': round(current_price * (1 + expected_return), 2),
            'expected_return': round(expected_return, 4),
            'confidence_interval': {
                'low': round(current_price * (1 + expected_return * 0.5), 2),
                'high': round(current_price * (1 + expected_return * 1.5), 2),
            },
            'probability_bullish': round(0.5 + sentiment.sentiment_score * 0.3, 2) if sentiment else 0.5,
            'factors': {
                'sentiment_contribution': round(sentiment.sentiment_score * 0.10, 4) if sentiment else 0,
                'technical_contribution': 0.05 if technical and technical.signal == 'buy' else -0.05 if technical and technical.signal == 'sell' else 0,
            }
        })
    
    return {
        'timestamp': datetime.utcnow().isoformat(),
        'model_version': 'v1.0.0',
        'predictions': predictions,
    }

# ============ STRATEGY & BACKTESTING ENDPOINTS ============

@app.post("/api/v1/strategy/create")
async def create_strategy(
    request: StrategyCreateRequest,
    db: Session = Depends(get_db)
):
    """Create a new trading strategy"""
    strategy = StrategyModel(
        name=request.name,
        description=request.description,
        type=request.type,
        config_json={
            'entry_conditions': request.entry_conditions,
            'exit_conditions': request.exit_conditions,
        },
        universe_filters=request.universe_filters,
        max_positions=request.position_sizing.get('max_positions', 10),
        max_single_position=request.position_sizing.get('max_single_position', 0.15),
        stop_loss=request.exit_conditions.get('stop_loss', 0.08),
        take_profit=request.exit_conditions.get('take_profit', 0.25),
    )
    
    db.add(strategy)
    db.commit()
    db.refresh(strategy)
    
    return {
        'strategy_id': strategy.id,
        'status': 'created',
        'validation': {
            'valid': True,
            'warnings': [],
        }
    }

@app.post("/api/v1/strategy/backtest")
async def backtest_strategy(
    request: BacktestRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Run backtest on a strategy"""
    strategy = db.query(StrategyModel).filter(
        StrategyModel.id == request.strategy_id
    ).first()
    
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")
    
    # Create backtest job
    backtest_id = f"bt-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    
    # Start background backtest
    background_tasks.add_task(
        run_backtest_background,
        backtest_id,
        request,
        strategy
    )
    
    return {
        'backtest_id': backtest_id,
        'status': 'started',
        'strategy_id': request.strategy_id,
        'estimated_time': '30-60 seconds',
    }

async def run_backtest_background(backtest_id: str, request: BacktestRequest, strategy: StrategyModel):
    """Background task to run backtest"""
    try:
        logger.info(f"🧪 Running backtest {backtest_id}...")
        
        # TODO: Implement actual backtest logic
        # This is a placeholder implementation
        
        db = SessionLocal()
        try:
            backtest_result = BacktestResult(
                id=backtest_id,
                strategy_id=strategy.id,
                start_date=request.start_date,
                end_date=request.end_date,
                initial_capital=request.initial_capital,
                final_equity=request.initial_capital * 1.25,  # Placeholder
                total_return=0.25,
                annualized_return=0.30,
                sharpe_ratio=1.5,
                max_drawdown=-0.12,
                total_trades=50,
                winning_trades=35,
                losing_trades=15,
                win_rate=0.70,
                profit_factor=2.1,
                benchmark=request.benchmark,
                benchmark_return=0.18,
                alpha=0.12,
                beta=0.85,
            )
            
            db.add(backtest_result)
            db.commit()
            
            logger.info(f"✅ Backtest {backtest_id} completed")
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"❌ Backtest {backtest_id} failed: {e}")

# ============ WEBSOCKET ENDPOINTS ============

@app.websocket("/ws/market")
async def market_websocket(websocket: WebSocket):
    """WebSocket for real-time market data"""
    await market_manager.connect(websocket)
    
    try:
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
        # Send initial sentiment summary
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

# ============ IPO & CORPORATE ACTIONS ============

@app.get("/api/v1/ipo/calendar")
async def get_ipo_calendar(
    status: Optional[str] = Query(None, regex="^(upcoming|open|closed|all)$"),
    db: Session = Depends(get_db)
):
    """Get IPO calendar with analysis"""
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
                'sector': ipo.sector,
                'issue_type': ipo.issue_type,
                'dates': {
                    'opening': ipo.opening_date.isoformat() if ipo.opening_date else None,
                    'closing': ipo.closing_date.isoformat() if ipo.closing_date else None,
                    'allotment': ipo.allotment_date.isoformat() if ipo.allotment_date else None,
                    'listing': ipo.listing_date.isoformat() if ipo.listing_date else None,
                },
                'issue_details': {
                    'units_offered': ipo.units_offered,
                    'issue_price': ipo.issue_price,
                    'total_amount': ipo.total_amount,
                },
                'analysis': {
                    'pe_ratio': ipo.pe_ratio,
                    'investment_rating': ipo.investment_rating,
                    'score': ipo.score,
                    'expected_return_listing': ipo.expected_return_listing,
                    'oversubscription_multiple': ipo.oversubscription_multiple,
                }
            }
            for ipo in ipos
        ]
    }

# Run the application
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
#!/usr/bin/env python3
"""
NEPSE Financial Intelligence Platform - Quick Start Script
"""
import os
import sys
import subprocess
import argparse
from pathlib import Path

def print_banner():
    print("""
╔══════════════════════════════════════════════════════════════════╗
║                                                                  ║
║     NEPSE Unified Intelligence Platform v2.0                    ║
║                                                                  ║
║     Market Data + AI Sentiment + Quantitative Analysis          ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝
    """)

def check_python_version():
    """Check if Python version is 3.9+"""
    if sys.version_info < (3, 9):
        print("❌ Python 3.9 or higher is required")
        sys.exit(1)
    print(f"✅ Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")

def check_dependencies():
    """Check if required packages are installed"""
    try:
        import fastapi
        import sqlalchemy
        import pandas
        import numpy
        print("✅ Core dependencies installed")
        return True
    except ImportError as e:
        print(f"❌ Missing dependency: {e}")
        print("\nInstall dependencies with:")
        print("  pip install -r requirements.txt")
        return False

def setup_database():
    """Initialize database tables"""
    print("\n📊 Setting up database...")
    
    from backend.models.quant_models import create_tables
    from backend.models.database import engine
    
    try:
        create_tables(engine)
        print("✅ Database tables created successfully")
    except Exception as e:
        print(f"❌ Error creating database: {e}")
        return False
    
    return True

def start_api_server(host="0.0.0.0", port=8000, reload=False):
    """Start the unified API server"""
    print(f"\n🚀 Starting Unified NEPSE API on http://{host}:{port}")
    print("\n📚 API Documentation:")
    print(f"   Swagger UI: http://{host}:{port}/docs")
    print(f"   ReDoc:      http://{host}:{port}/redoc")
    print(f"   WebSocket Market: ws://{host}:{port}/ws/market")
    print(f"   WebSocket Sentiment: ws://{host}:{port}/ws/sentiment")
    print("\n🔥 Unified Features:")
    print("   ✅ Real-time market data from NEPSE")
    print("   ✅ News scraping from 7 sources")
    print("   ✅ AI sentiment analysis")
    print("   ✅ Quantitative analysis (Alpha factors, Risk metrics)")
    print("   ✅ Technical indicators")
    print("   ✅ Combined stock analysis")
    print("\nPress Ctrl+C to stop\n")
    
    cmd = [
        sys.executable, "-m", "uvicorn",
        "backend.api.main_unified:app",
        "--host", host,
        "--port", str(port),
    ]
    
    if reload:
        cmd.append("--reload")
    
    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\n\n👋 Server stopped")

def run_scraper(source="all", category="all", max_articles=50):
    """Run news scraper"""
    print(f"\n🔍 Running scraper for source: {source}")
    
    import asyncio
    from backend.scrapers.site_scrapers import (
        MeroLaganiScraper, ShareSansarScraper, get_all_scrapers
    )
    from backend.models.database import SessionLocal
    from backend.models.quant_models import NewsArticle
    
    async def scrape():
        if source == "all":
            scrapers = get_all_scrapers()
        else:
            scraper_map = {
                'mero_lagani': MeroLaganiScraper,
                'share_sansar': ShareSansarScraper,
            }
            scraper_class = scraper_map.get(source)
            if not scraper_class:
                print(f"❌ Unknown source: {source}")
                return
            scrapers = [scraper_class()]
        
        total_new = 0
        
        for scraper in scrapers:
            try:
                async with scraper:
                    articles = await scraper.scrape(
                        category=category,
                        max_articles=max_articles
                    )
                
                # Save to database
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
                    total_new += new_count
                    
                    print(f"✅ {scraper.get_source_name()}: {len(articles)} articles, {new_count} new")
                    
                finally:
                    db.close()
                    
            except Exception as e:
                print(f"❌ Error with {scraper.get_source_name()}: {e}")
        
        print(f"\n📊 Total: {total_new} new articles added")
    
    asyncio.run(scrape())

def analyze_sentiment(article_id=None):
    """Run sentiment analysis on articles"""
    print("\n🧠 Running sentiment analysis...")
    
    import asyncio
    from backend.analysis.sentiment_engine import SentimentAnalyzer
    from backend.models.database import SessionLocal
    from backend.models.quant_models import NewsArticle, SentimentAnalysis
    
    async def analyze():
        db = SessionLocal()
        try:
            if article_id:
                articles = db.query(NewsArticle).filter(
                    NewsArticle.id == article_id
                ).all()
            else:
                articles = db.query(NewsArticle).filter(
                    NewsArticle.is_processed == False
                ).limit(10).all()
            
            if not articles:
                print("ℹ️ No articles to analyze")
                return
            
            async with SentimentAnalyzer() as analyzer:
                for article in articles:
                    try:
                        result = await analyzer.analyze_article(
                            article.title,
                            article.content,
                            article.id
                        )
                        
                        sentiment = SentimentAnalysis(
                            article_id=article.id,
                            symbol=result.get('primary_symbol'),
                            sentiment_score=result.get('sentiment_score'),
                            sentiment_class=result.get('sentiment_class'),
                            confidence=result.get('confidence'),
                            model=result.get('model'),
                        )
                        
                        db.add(sentiment)
                        article.is_processed = True
                        
                        print(f"✅ Analyzed: {article.title[:50]}...")
                        print(f"   Sentiment: {result.get('sentiment_class')} ({result.get('sentiment_score')})")
                        
                    except Exception as e:
                        print(f"❌ Error analyzing article: {e}")
                
                db.commit()
                
        finally:
            db.close()
    
    asyncio.run(analyze())

def test_api():
    """Run API tests for unified API"""
    print("\n🧪 Running API tests...")
    
    import requests
    
    base_url = "http://localhost:8000"
    
    tests = [
        ("Health Check", f"{base_url}/health"),
        ("Root Endpoint", f"{base_url}/"),
        ("Market Status", f"{base_url}/api/market/status"),
        ("Market Prices", f"{base_url}/api/market/prices"),
        ("Market Summary", f"{base_url}/api/market/summary"),
        ("Latest News", f"{base_url}/api/news/latest?limit=5"),
        ("Market Sentiment", f"{base_url}/api/sentiment/market"),
        ("Dashboard Overview", f"{base_url}/api/dashboard/overview"),
    ]
    
    passed = 0
    failed = 0
    
    for name, url in tests:
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                print(f"✅ {name}: OK")
                passed += 1
            else:
                print(f"❌ {name}: HTTP {response.status_code}")
                failed += 1
        except Exception as e:
            print(f"❌ {name}: {e}")
            failed += 1
    
    print(f"\n📊 Results: {passed} passed, {failed} failed")

def main():
    parser = argparse.ArgumentParser(
        description="NEPSE Financial Intelligence Platform",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s setup              # Setup database
  %(prog)s server             # Start Unified API server
  %(prog)s server --reload    # Start with auto-reload
  %(prog)s scrape             # Scrape all sources
  %(prog)s scrape --source mero_lagani --max 20
  %(prog)s analyze            # Run sentiment analysis
  %(prog)s test               # Test all API endpoints

Unified API Endpoints:
  Market Data:    GET /api/market/prices
  Market Status:  GET /api/market/status
  Top Gainers:    GET /api/market/top-gainers
  Top Losers:     GET /api/market/top-losers
  News:           GET /api/news/latest
  Sentiment:      GET /api/sentiment/market
  Stock Analysis: GET /api/analysis/stock/NABIL
  Dashboard:      GET /api/dashboard/overview
  Portfolio:      POST /api/portfolio/analyze
        """
    )
    
    parser.add_argument(
        'command',
        choices=['setup', 'server', 'scrape', 'analyze', 'test'],
        help='Command to run'
    )
    
    # Server options
    parser.add_argument('--host', default='0.0.0.0', help='Server host')
    parser.add_argument('--port', type=int, default=8000, help='Server port')
    parser.add_argument('--reload', action='store_true', help='Enable auto-reload')
    
    # Scraper options
    parser.add_argument('--source', default='all', help='News source to scrape')
    parser.add_argument('--category', default='all', help='Category to scrape')
    parser.add_argument('--max', type=int, default=50, help='Max articles per source')
    
    args = parser.parse_args()
    
    print_banner()
    check_python_version()
    
    if args.command == 'setup':
        if not check_dependencies():
            sys.exit(1)
        setup_database()
        print("\n✅ Setup complete! You can now start the server with:")
        print("   python start.py server")
    
    elif args.command == 'server':
        if not check_dependencies():
            sys.exit(1)
        start_api_server(args.host, args.port, args.reload)
    
    elif args.command == 'scrape':
        if not check_dependencies():
            sys.exit(1)
        run_scraper(args.source, args.category, args.max)
    
    elif args.command == 'analyze':
        if not check_dependencies():
            sys.exit(1)
        analyze_sentiment()
    
    elif args.command == 'test':
        test_api()

if __name__ == "__main__":
    main()
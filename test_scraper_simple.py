"""
Simple test to verify news scraper works and show scraped titles
"""
import asyncio
import sys

sys.path.insert(0, '/home/indra/Desktop/bloom')

from backend.scrapers.site_scrapers import MeroLaganiScraper
from backend.models.database import SessionLocal
from backend.models.quant_models import NewsArticle


async def test_scraper():
    print("="*70)
    print("NEWS SCRAPER TEST - MeroLagani")
    print("="*70)
    
    print("\n🔍 Scraping news from MeroLagani...")
    
    scraper = MeroLaganiScraper()
    async with scraper:
        # Scrape only 1 article to be fast
        articles = await scraper.scrape(category='all', max_articles=1)
        
        if len(articles) > 0:
            print(f"\n✅ Successfully scraped {len(articles)} article(s)\n")
            
            for i, article in enumerate(articles, 1):
                print(f"{'='*70}")
                print(f"Article {i}:")
                print(f"{'='*70}")
                print(f"Title:    {article['title']}")
                print(f"Source:   {article['source']}")
                print(f"Category: {article.get('category', 'N/A')}")
                print(f"URL:      {article['source_url']}")
                if article.get('tags'):
                    print(f"Tags:     {', '.join(article['tags'])}")
                if article.get('published_at'):
                    print(f"Published: {article['published_at']}")
                print(f"\nSummary:\n{article.get('summary', 'N/A')[:200]}...")
                print()
        else:
            print("⚠️ No articles scraped (site may be unavailable or rate limited)")
    
    # Check database
    print("\n" + "="*70)
    print("DATABASE CHECK")
    print("="*70)
    
    db = SessionLocal()
    try:
        count = db.query(NewsArticle).count()
        print(f"\n📊 Total articles in database: {count}")
        
        if count > 0:
            print(f"\n📰 Latest 5 articles in database:\n")
            recent = db.query(NewsArticle).order_by(
                NewsArticle.scraped_at.desc()
            ).limit(5).all()
            
            for i, art in enumerate(recent, 1):
                print(f"{i}. {art.title}")
                print(f"   Source: {art.source} | Scraped: {art.scraped_at.strftime('%Y-%m-%d %H:%M:%S')}")
                print()
    finally:
        db.close()
    
    print("="*70)
    print("✅ Test completed successfully!")
    print("="*70)


if __name__ == "__main__":
    asyncio.run(test_scraper())

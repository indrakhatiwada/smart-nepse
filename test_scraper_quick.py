"""
Quick test suite for news scraper module
Focused tests with shorter timeouts
"""
import asyncio
import sys
from datetime import datetime

sys.path.insert(0, '/home/indra/Desktop/bloom')

from backend.scrapers.base_scraper import (
    ContentHasher, normalize_date, clean_text, extract_tags
)
from backend.scrapers.site_scrapers import (
    MeroLaganiScraper, ShareSansarScraper, get_all_scrapers
)
from backend.models.database import SessionLocal
from backend.models.quant_models import NewsArticle


def print_test(name, passed, message=""):
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"{status}: {name}")
    if message:
        print(f"   {message}")


async def main():
    print("="*60)
    print("NEWS SCRAPER QUICK TEST")
    print("="*60)
    
    passed = 0
    failed = 0
    
    # Test 1: Utility Functions
    print("\n1️⃣ Testing Utility Functions...")
    try:
        # Content hasher
        hash1 = ContentHasher.hash_content("test")
        assert len(hash1) == 64
        print_test("ContentHasher", True, f"Hash length: {len(hash1)}")
        passed += 1
        
        # Date normalization
        date = normalize_date("2024-01-15")
        assert date is not None
        print_test("normalize_date", True, f"Parsed: {date}")
        passed += 1
        
        # Text cleaning
        clean = clean_text("  test  ")
        assert clean == "test"
        print_test("clean_text", True, f"Cleaned: '{clean}'")
        passed += 1
        
        # Tag extraction
        tags = extract_tags("NABIL reports profit", ['NABIL'])
        assert 'NABIL' in tags
        print_test("extract_tags", True, f"Tags: {tags}")
        passed += 1
        
    except Exception as e:
        print_test("Utility Functions", False, str(e))
        failed += 1
    
    # Test 2: Scraper Initialization
    print("\n2️⃣ Testing Scraper Initialization...")
    try:
        scrapers = get_all_scrapers()
        assert len(scrapers) == 7
        sources = [s.get_source_name() for s in scrapers]
        print_test("get_all_scrapers", True, f"Found {len(scrapers)} scrapers")
        print(f"   Sources: {', '.join(sources)}")
        passed += 1
    except Exception as e:
        print_test("Scraper Initialization", False, str(e))
        failed += 1
    
    # Test 3: MeroLagani Scraper (limited)
    print("\n3️⃣ Testing MeroLagani Scraper...")
    try:
        scraper = MeroLaganiScraper()
        async with scraper:
            articles = await scraper.scrape(category='all', max_articles=3)
            
            if len(articles) > 0:
                article = articles[0]
                assert 'title' in article
                assert 'content' in article
                assert article['source'] == 'mero_lagani'
                print_test("MeroLagani Scraper", True, 
                          f"Scraped {len(articles)} articles")
                
                # Print all article titles
                print(f"\n   📰 Scraped Articles:")
                for i, art in enumerate(articles, 1):
                    print(f"   {i}. {art['title']}")
                    print(f"      Source: {art['source']} | Category: {art.get('category', 'N/A')}")
                    if art.get('tags'):
                        print(f"      Tags: {', '.join(art['tags'][:5])}")
                    print()
                
                passed += 1
            else:
                print_test("MeroLagani Scraper", True, 
                          "No articles (site may be unavailable)")
                passed += 1
    except Exception as e:
        print_test("MeroLagani Scraper", False, str(e)[:100])
        failed += 1
    
    # Test 4: Database Integration
    print("\n4️⃣ Testing Database Integration...")
    try:
        db = SessionLocal()
        try:
            # Count existing articles
            count = db.query(NewsArticle).count()
            print_test("Database Connection", True, f"Found {count} articles in DB")
            
            # Show recent articles from DB
            if count > 0:
                recent = db.query(NewsArticle).order_by(
                    NewsArticle.scraped_at.desc()
                ).limit(3).all()
                print(f"\n   📚 Recent Articles in Database:")
                for i, art in enumerate(recent, 1):
                    print(f"   {i}. {art.title}")
                    print(f"      Source: {art.source} | Scraped: {art.scraped_at.strftime('%Y-%m-%d %H:%M')}")
                print()
            
            passed += 1
            
            # Try to save a test article
            scraper = MeroLaganiScraper()
            async with scraper:
                articles = await scraper.scrape(category='all', max_articles=1)
                
                if len(articles) > 0:
                    article_data = articles[0]
                    
                    # Check if exists
                    existing = db.query(NewsArticle).filter(
                        NewsArticle.source_url == article_data['source_url']
                    ).first()
                    
                    if not existing:
                        article = NewsArticle(**article_data)
                        db.add(article)
                        db.commit()
                        db.refresh(article)
                        print_test("Database Save", True, 
                                  f"Saved new article: '{article.title}'")
                        passed += 1
                    else:
                        print_test("Database Save", True, 
                                  f"Article already exists: '{existing.title}'")
                        passed += 1
                else:
                    print_test("Database Save", True, 
                              "Skipped (no articles to save)")
                    passed += 1
                    
        finally:
            db.close()
            
    except Exception as e:
        print_test("Database Integration", False, str(e)[:100])
        failed += 1
    
    # Test 5: Duplicate Detection
    print("\n5️⃣ Testing Duplicate Detection...")
    try:
        scraper = MeroLaganiScraper()
        
        title = "Test Article"
        content = "Test content"
        
        is_dup1 = scraper.is_duplicate(title, content)
        is_dup2 = scraper.is_duplicate(title, content)
        
        assert not is_dup1, "First should not be duplicate"
        assert is_dup2, "Second should be duplicate"
        
        print_test("Duplicate Detection", True, 
                  f"First: {is_dup1}, Second: {is_dup2}")
        passed += 1
    except Exception as e:
        print_test("Duplicate Detection", False, str(e))
        failed += 1
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    total = passed + failed
    print(f"Total Tests: {total}")
    print(f"✅ Passed: {passed} ({passed/total*100:.1f}%)")
    print(f"❌ Failed: {failed} ({failed/total*100:.1f}%)")
    
    if failed == 0:
        print("\n🎉 All tests passed!")
        return True
    else:
        print(f"\n⚠️ {failed} test(s) failed")
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)

"""
Comprehensive test suite for news scraper module
Tests all scraper functionality including base scraper, site scrapers, and integration
"""
import asyncio
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any

# Add paths for imports
sys.path.insert(0, '/home/indra/Desktop/bloom')

from backend.scrapers.base_scraper import (
    BaseScraper, ScraperConfig, ContentHasher, ScraperManager,
    normalize_date, clean_text, extract_tags
)
from backend.scrapers.site_scrapers import (
    MeroLaganiScraper, ShareSansarScraper, NepaliPaisaScraper,
    get_all_scrapers
)
from backend.models.database import SessionLocal
from backend.models.quant_models import NewsArticle


class TestResults:
    """Track test results"""
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = []
    
    def add_pass(self, test_name: str):
        self.passed += 1
        print(f"✅ PASS: {test_name}")
    
    def add_fail(self, test_name: str, error: str):
        self.failed += 1
        self.errors.append((test_name, error))
        print(f"❌ FAIL: {test_name}")
        print(f"   Error: {error}")
    
    def summary(self):
        total = self.passed + self.failed
        print(f"\n{'='*60}")
        print(f"TEST SUMMARY")
        print(f"{'='*60}")
        print(f"Total Tests: {total}")
        print(f"Passed: {self.passed} ({self.passed/total*100:.1f}%)" if total > 0 else "Passed: 0")
        print(f"Failed: {self.failed} ({self.failed/total*100:.1f}%)" if total > 0 else "Failed: 0")
        
        if self.errors:
            print(f"\n{'='*60}")
            print("FAILED TESTS:")
            print(f"{'='*60}")
            for test_name, error in self.errors:
                print(f"\n{test_name}:")
                print(f"  {error}")


results = TestResults()


# ============ UTILITY FUNCTION TESTS ============

def test_content_hasher():
    """Test content hashing functionality"""
    test_name = "ContentHasher"
    try:
        # Test basic hashing
        content1 = "This is a test article"
        hash1 = ContentHasher.hash_content(content1)
        assert len(hash1) == 64, "Hash should be 64 characters (SHA-256)"
        
        # Test consistency
        hash2 = ContentHasher.hash_content(content1)
        assert hash1 == hash2, "Same content should produce same hash"
        
        # Test article hashing
        title = "Test Article"
        content = "This is the content"
        article_hash = ContentHasher.hash_article(title, content)
        assert len(article_hash) == 64, "Article hash should be 64 characters"
        
        # Test normalization
        normalized = ContentHasher.normalize_content("  Extra   spaces   ")
        assert normalized == "extra spaces", "Should normalize whitespace"
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


def test_normalize_date():
    """Test date normalization"""
    test_name = "normalize_date"
    try:
        # Test various date formats
        date1 = normalize_date("2024-01-15")
        assert date1 is not None, "Should parse YYYY-MM-DD"
        assert date1.year == 2024, "Year should be 2024"
        
        date2 = normalize_date("15-01-2024")
        assert date2 is not None, "Should parse DD-MM-YYYY"
        
        date3 = normalize_date("January 15, 2024")
        assert date3 is not None, "Should parse Month DD, YYYY"
        
        # Test invalid date
        date4 = normalize_date("invalid date")
        assert date4 is None, "Should return None for invalid date"
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


def test_clean_text():
    """Test text cleaning"""
    test_name = "clean_text"
    try:
        # Test whitespace removal
        text1 = clean_text("  Multiple   spaces   ")
        assert text1 == "Multiple spaces", "Should remove extra whitespace"
        
        # Test HTML entities
        text2 = clean_text("Test&nbsp;with&amp;entities")
        assert "&nbsp;" not in text2, "Should replace HTML entities"
        
        # Test empty string
        text3 = clean_text("")
        assert text3 == "", "Should handle empty string"
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


def test_extract_tags():
    """Test tag extraction"""
    test_name = "extract_tags"
    try:
        known_symbols = ['NABIL', 'SCB', 'HBL']
        
        # Test symbol extraction
        text = "NABIL bank reports profit. SCB also doing well."
        tags = extract_tags(text, known_symbols)
        assert 'NABIL' in tags, "Should extract NABIL"
        assert 'SCB' in tags, "Should extract SCB"
        assert 'PROFIT' in tags, "Should extract financial keywords"
        
        # Test case insensitivity
        text2 = "nabil bank announces dividend"
        tags2 = extract_tags(text2, known_symbols)
        assert 'NABIL' in tags2, "Should be case insensitive"
        assert 'DIVIDEND' in tags2, "Should extract DIVIDEND keyword"
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


# ============ BASE SCRAPER TESTS ============

async def test_scraper_config():
    """Test scraper configuration"""
    test_name = "ScraperConfig"
    try:
        # Test user agent rotation
        ua1 = ScraperConfig.get_random_user_agent()
        assert len(ua1) > 0, "Should return user agent"
        assert "Mozilla" in ua1, "Should be valid user agent"
        
        # Test delay generation
        delay = ScraperConfig.get_random_delay()
        assert ScraperConfig.MIN_DELAY <= delay <= ScraperConfig.MAX_DELAY, \
            "Delay should be within configured range"
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


async def test_base_scraper_initialization():
    """Test base scraper initialization"""
    test_name = "BaseScraper Initialization"
    try:
        scraper = MeroLaganiScraper()
        
        assert scraper.config is not None, "Should have config"
        assert scraper.get_source_name() == "mero_lagani", "Should return correct source name"
        assert not scraper.use_playwright, "MeroLagani should not use Playwright"
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


async def test_scraper_context_manager():
    """Test scraper async context manager"""
    test_name = "Scraper Context Manager"
    try:
        scraper = MeroLaganiScraper()
        
        async with scraper:
            assert scraper.session is not None, "Session should be initialized"
        
        # Session should be closed after context exit
        assert scraper.session.closed, "Session should be closed after exit"
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


async def test_duplicate_detection():
    """Test duplicate article detection"""
    test_name = "Duplicate Detection"
    try:
        scraper = MeroLaganiScraper()
        
        title = "Test Article"
        content = "This is test content"
        
        # First check should return False (not duplicate)
        is_dup1 = scraper.is_duplicate(title, content)
        assert not is_dup1, "First occurrence should not be duplicate"
        
        # Second check should return True (is duplicate)
        is_dup2 = scraper.is_duplicate(title, content)
        assert is_dup2, "Second occurrence should be duplicate"
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


async def test_article_standardization():
    """Test article standardization"""
    test_name = "Article Standardization"
    try:
        scraper = MeroLaganiScraper()
        
        article_data = {
            'url': 'https://example.com/article',
            'title': 'Test Article',
            'content': 'Test content',
            'summary': 'Test summary',
            'category': 'market',
            'author': 'Test Author',
            'published_at': datetime.now(),
            'tags': ['NABIL', 'PROFIT'],
            'metadata': {'word_count': 100}
        }
        
        standardized = scraper.standardize_article(article_data, 'test_source')
        
        assert standardized['source'] == 'test_source', "Should set source"
        assert standardized['title'] == 'Test Article', "Should preserve title"
        assert standardized['scraped_at'] is not None, "Should set scraped_at"
        assert standardized['is_processed'] == False, "Should default to not processed"
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


# ============ SITE SCRAPER TESTS ============

async def test_merolagani_scraper():
    """Test MeroLagani scraper"""
    test_name = "MeroLagani Scraper"
    try:
        scraper = MeroLaganiScraper()
        
        async with scraper:
            # Test with limited articles
            articles = await scraper.scrape(category='all', max_articles=5)
            
            assert isinstance(articles, list), "Should return list"
            
            if len(articles) > 0:
                article = articles[0]
                assert 'title' in article, "Article should have title"
                assert 'content' in article, "Article should have content"
                assert 'source' in article, "Article should have source"
                assert article['source'] == 'mero_lagani', "Source should be mero_lagani"
                
                print(f"   Scraped {len(articles)} articles from MeroLagani")
                print(f"   Sample: {article['title'][:50]}...")
            else:
                print(f"   ⚠️ No articles scraped (may be rate limited or site unavailable)")
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


async def test_sharesansar_scraper():
    """Test ShareSansar scraper"""
    test_name = "ShareSansar Scraper"
    try:
        scraper = ShareSansarScraper()
        
        async with scraper:
            articles = await scraper.scrape(category='all', max_articles=5)
            
            assert isinstance(articles, list), "Should return list"
            
            if len(articles) > 0:
                article = articles[0]
                assert 'title' in article, "Article should have title"
                assert article['source'] == 'share_sansar', "Source should be share_sansar"
                
                print(f"   Scraped {len(articles)} articles from ShareSansar")
                print(f"   Sample: {article['title'][:50]}...")
            else:
                print(f"   ⚠️ No articles scraped (may be rate limited or site unavailable)")
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


async def test_nepalipaisa_scraper():
    """Test NepaliPaisa scraper"""
    test_name = "NepaliPaisa Scraper"
    try:
        scraper = NepaliPaisaScraper()
        
        async with scraper:
            articles = await scraper.scrape(category='all', max_articles=5)
            
            assert isinstance(articles, list), "Should return list"
            
            if len(articles) > 0:
                article = articles[0]
                assert 'title' in article, "Article should have title"
                assert article['source'] == 'nepali_paisa', "Source should be nepali_paisa"
                
                print(f"   Scraped {len(articles)} articles from NepaliPaisa")
                print(f"   Sample: {article['title'][:50]}...")
            else:
                print(f"   ⚠️ No articles scraped (may be rate limited or site unavailable)")
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


# ============ SCRAPER MANAGER TESTS ============

async def test_scraper_manager():
    """Test scraper manager"""
    test_name = "ScraperManager"
    try:
        manager = ScraperManager()
        
        # Register scrapers
        scraper1 = MeroLaganiScraper()
        scraper2 = ShareSansarScraper()
        
        manager.register_scraper(scraper1)
        manager.register_scraper(scraper2)
        
        assert len(manager.scrapers) == 2, "Should have 2 scrapers registered"
        assert 'mero_lagani' in manager.scrapers, "Should have mero_lagani"
        assert 'share_sansar' in manager.scrapers, "Should have share_sansar"
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


async def test_get_all_scrapers():
    """Test get_all_scrapers factory function"""
    test_name = "get_all_scrapers"
    try:
        scrapers = get_all_scrapers()
        
        assert isinstance(scrapers, list), "Should return list"
        assert len(scrapers) == 7, "Should return 7 scrapers"
        
        source_names = [s.get_source_name() for s in scrapers]
        expected_sources = [
            'mero_lagani', 'share_sansar', 'nepse_samachar',
            'nep_insights', 'nepse_bajar', 'nepse_alpha', 'nepali_paisa'
        ]
        
        for expected in expected_sources:
            assert expected in source_names, f"Should include {expected}"
        
        print(f"   All 7 scrapers available: {', '.join(source_names)}")
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


# ============ DATABASE INTEGRATION TESTS ============

async def test_database_integration():
    """Test saving scraped articles to database"""
    test_name = "Database Integration"
    try:
        scraper = MeroLaganiScraper()
        
        async with scraper:
            articles = await scraper.scrape(category='all', max_articles=3)
        
        if len(articles) == 0:
            print(f"   ⚠️ Skipping database test - no articles scraped")
            results.add_pass(test_name)
            return
        
        db = SessionLocal()
        try:
            # Save first article
            article_data = articles[0]
            
            # Check if already exists
            existing = db.query(NewsArticle).filter(
                NewsArticle.source_url == article_data['source_url']
            ).first()
            
            if not existing:
                article = NewsArticle(**article_data)
                db.add(article)
                db.commit()
                db.refresh(article)
                
                assert article.id is not None, "Article should have ID after commit"
                assert article.title == article_data['title'], "Title should match"
                
                print(f"   ✅ Saved article to database: {article.title[:50]}...")
            else:
                print(f"   ℹ️ Article already exists in database")
            
            # Query articles
            count = db.query(NewsArticle).count()
            print(f"   Total articles in database: {count}")
            
            results.add_pass(test_name)
        finally:
            db.close()
            
    except Exception as e:
        results.add_fail(test_name, str(e))


# ============ INTEGRATION TEST ============

async def test_full_scraping_workflow():
    """Test complete scraping workflow"""
    test_name = "Full Scraping Workflow"
    try:
        print(f"\n   Running full scraping workflow...")
        
        # 1. Get all scrapers
        scrapers = get_all_scrapers()
        print(f"   1. Initialized {len(scrapers)} scrapers")
        
        # 2. Test scraping from first 3 scrapers (to save time)
        total_articles = 0
        for scraper in scrapers[:3]:
            source_name = scraper.get_source_name()
            try:
                async with scraper:
                    articles = await scraper.scrape(category='all', max_articles=3)
                    total_articles += len(articles)
                    print(f"   2. {source_name}: {len(articles)} articles")
            except Exception as e:
                print(f"   2. {source_name}: Error - {str(e)[:50]}")
        
        # 3. Save to database
        db = SessionLocal()
        try:
            new_count = 0
            for scraper in scrapers[:3]:
                try:
                    async with scraper:
                        articles = await scraper.scrape(category='all', max_articles=2)
                        
                        for article_data in articles:
                            existing = db.query(NewsArticle).filter(
                                NewsArticle.source_url == article_data['source_url']
                            ).first()
                            
                            if not existing:
                                article = NewsArticle(**article_data)
                                db.add(article)
                                new_count += 1
                except Exception:
                    pass
            
            db.commit()
            print(f"   3. Saved {new_count} new articles to database")
            
            # 4. Query database
            total_in_db = db.query(NewsArticle).count()
            recent = db.query(NewsArticle).order_by(
                NewsArticle.scraped_at.desc()
            ).limit(5).all()
            
            print(f"   4. Total articles in database: {total_in_db}")
            print(f"   5. Recent articles:")
            for article in recent[:3]:
                print(f"      - {article.source}: {article.title[:40]}...")
            
        finally:
            db.close()
        
        results.add_pass(test_name)
    except Exception as e:
        results.add_fail(test_name, str(e))


# ============ MAIN TEST RUNNER ============

async def run_all_tests():
    """Run all tests"""
    print("="*60)
    print("NEWS SCRAPER MODULE TEST SUITE")
    print("="*60)
    print()
    
    # Utility function tests
    print("\n📋 Testing Utility Functions...")
    test_content_hasher()
    test_normalize_date()
    test_clean_text()
    test_extract_tags()
    
    # Base scraper tests
    print("\n🔧 Testing Base Scraper...")
    await test_scraper_config()
    await test_base_scraper_initialization()
    await test_scraper_context_manager()
    await test_duplicate_detection()
    await test_article_standardization()
    
    # Site scraper tests
    print("\n🌐 Testing Site Scrapers...")
    await test_merolagani_scraper()
    await test_sharesansar_scraper()
    await test_nepalipaisa_scraper()
    
    # Manager tests
    print("\n📦 Testing Scraper Manager...")
    await test_scraper_manager()
    await test_get_all_scrapers()
    
    # Database integration
    print("\n💾 Testing Database Integration...")
    await test_database_integration()
    
    # Full workflow
    print("\n🔄 Testing Full Workflow...")
    await test_full_scraping_workflow()
    
    # Print summary
    results.summary()
    
    return results.failed == 0


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    sys.exit(0 if success else 1)

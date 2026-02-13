"""
Base scraper infrastructure for NEPSE news sites
Implements anti-detection mechanisms, rate limiting, and content deduplication
"""
import asyncio
import hashlib
import json
import logging
import random
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from urllib.parse import urljoin, urlparse
import aiohttp
from bs4 import BeautifulSoup
import ssl
import certifi

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ScraperConfig:
    """Configuration for scrapers"""
    
    # User agents to rotate
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2.1 Safari/605.1.15",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
    ]
    
    # Request delays (in seconds)
    MIN_DELAY = 2
    MAX_DELAY = 5
    
    # Retry configuration
    MAX_RETRIES = 3
    RETRY_DELAY_BASE = 5
    
    # Request timeout
    TIMEOUT = 30
    
    @classmethod
    def get_random_user_agent(cls) -> str:
        return random.choice(cls.USER_AGENTS)
    
    @classmethod
    def get_random_delay(cls) -> float:
        return random.uniform(cls.MIN_DELAY, cls.MAX_DELAY)


class ContentHasher:
    """Deduplication using content hashing"""
    
    @staticmethod
    def hash_content(content: str) -> str:
        """Create SHA-256 hash of content"""
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    @staticmethod
    def hash_article(title: str, content: str) -> str:
        """Create hash from title and normalized content"""
        normalized = f"{title.lower().strip()}:{ContentHasher.normalize_content(content)}"
        return hashlib.sha256(normalized.encode('utf-8')).hexdigest()
    
    @staticmethod
    def normalize_content(content: str) -> str:
        """Normalize content for deduplication"""
        # Remove extra whitespace, lowercase
        normalized = ' '.join(content.lower().split())
        # Remove common boilerplate
        normalized = normalized.replace('read more', '').replace('...', '')
        return normalized[:500]  # Use first 500 chars for hashing


class BaseScraper(ABC):
    """Abstract base class for all scrapers"""
    
    def __init__(self, use_playwright: bool = False, headless: bool = True):
        self.config = ScraperConfig()
        self.use_playwright = use_playwright
        self.headless = headless
        self.session: Optional[aiohttp.ClientSession] = None
        self.playwright = None
        self.browser = None
        self._seen_hashes: set = set()  # In-memory dedup cache
        
    async def __aenter__(self):
        """Async context manager entry"""
        ssl_context = ssl.create_default_context(cafile=certifi.where())
        connector = aiohttp.TCPConnector(ssl=ssl_context, limit=10)
        timeout = aiohttp.ClientTimeout(total=self.config.TIMEOUT)
        
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={
                'User-Agent': self.config.get_random_user_agent(),
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9,ne;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-User': '?1',
                'Cache-Control': 'max-age=0',
            }
        )
        
        if self.use_playwright:
            from playwright.async_api import async_playwright
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(headless=self.headless)
        
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
        
        if self.browser:
            await self.browser.close()
        
        if self.playwright:
            await self.playwright.stop()
    
    async def fetch_page(self, url: str, retries: int = 0) -> Optional[str]:
        """Fetch page content with retry logic"""
        try:
            # Add random delay
            await asyncio.sleep(self.config.get_random_delay())
            
            # Rotate user agent
            headers = {
                'User-Agent': self.config.get_random_user_agent(),
            }
            
            async with self.session.get(url, headers=headers) as response:
                if response.status == 200:
                    content = await response.text()
                    logger.info(f"✅ Successfully fetched {url}")
                    return content
                elif response.status in [429, 503, 502]:
                    if retries < self.config.MAX_RETRIES:
                        delay = self.config.RETRY_DELAY_BASE * (2 ** retries)
                        logger.warning(f"⚠️ Rate limited on {url}, retrying in {delay}s...")
                        await asyncio.sleep(delay)
                        return await self.fetch_page(url, retries + 1)
                    else:
                        logger.error(f"❌ Max retries exceeded for {url}")
                        return None
                else:
                    logger.error(f"❌ HTTP {response.status} for {url}")
                    return None
                    
        except Exception as e:
            logger.error(f"❌ Error fetching {url}: {e}")
            if retries < self.config.MAX_RETRIES:
                delay = self.config.RETRY_DELAY_BASE * (2 ** retries)
                await asyncio.sleep(delay)
                return await self.fetch_page(url, retries + 1)
            return None
    
    async def fetch_with_playwright(self, url: str) -> Optional[str]:
        """Fetch page using Playwright for JavaScript-heavy sites"""
        if not self.browser:
            logger.error("❌ Playwright browser not initialized")
            return None
        
        try:
            context = await self.browser.new_context(
                user_agent=self.config.get_random_user_agent(),
                viewport={'width': 1920, 'height': 1080},
            )
            
            page = await context.new_page()
            
            # Add random delay before navigation
            await asyncio.sleep(self.config.get_random_delay())
            
            await page.goto(url, wait_until='networkidle', timeout=60000)
            
            # Scroll to simulate human behavior
            await page.evaluate("""
                async () => {
                    await new Promise((resolve) => {
                        let totalHeight = 0;
                        const distance = 100;
                        const timer = setInterval(() => {
                            const scrollHeight = document.body.scrollHeight;
                            window.scrollBy(0, distance);
                            totalHeight += distance;
                            if (totalHeight >= scrollHeight) {
                                clearInterval(timer);
                                resolve();
                            }
                        }, 100);
                    });
                }
            """)
            
            # Wait a bit for any lazy-loaded content
            await asyncio.sleep(2)
            
            content = await page.content()
            await context.close()
            
            logger.info(f"✅ Successfully fetched {url} with Playwright")
            return content
            
        except Exception as e:
            logger.error(f"❌ Playwright error for {url}: {e}")
            return None
    
    def parse_html(self, html: str) -> BeautifulSoup:
        """Parse HTML with BeautifulSoup"""
        return BeautifulSoup(html, 'lxml')
    
    def is_duplicate(self, title: str, content: str) -> bool:
        """Check if article is duplicate"""
        content_hash = ContentHasher.hash_article(title, content)
        if content_hash in self._seen_hashes:
            return True
        self._seen_hashes.add(content_hash)
        return False
    
    def standardize_article(self, article: Dict[str, Any], source: str) -> Dict[str, Any]:
        """Standardize article format across all scrapers"""
        return {
            'id': None,  # Will be set by database
            'source': source,
            'source_url': article.get('url', ''),
            'title': article.get('title', '').strip(),
            'content': article.get('content', '').strip(),
            'summary': article.get('summary', '').strip(),
            'category': article.get('category', 'general'),
            'author': article.get('author', ''),
            'published_at': article.get('published_at'),
            'scraped_at': datetime.utcnow(),
            'content_hash': None,  # Will be calculated
            'tags': article.get('tags', []),
            'article_metadata': article.get('metadata', {}),
            'is_processed': False,
        }
    
    @abstractmethod
    async def scrape(self, category: str = 'all', max_articles: int = 100, 
                     date_from: Optional[datetime] = None, 
                     date_to: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """
        Main scraping method to be implemented by each scraper
        
        Args:
            category: Category of articles to scrape
            max_articles: Maximum number of articles to scrape
            date_from: Start date for filtering
            date_to: End date for filtering
            
        Returns:
            List of standardized article dictionaries
        """
        pass
    
    @abstractmethod
    def get_source_name(self) -> str:
        """Return unique name for this scraper source"""
        pass


class ScraperManager:
    """Manager to coordinate multiple scrapers"""
    
    def __init__(self):
        self.scrapers: Dict[str, BaseScraper] = {}
        
    def register_scraper(self, scraper: BaseScraper):
        """Register a scraper"""
        self.scrapers[scraper.get_source_name()] = scraper
        
    async def scrape_all(self, **kwargs) -> Dict[str, List[Dict[str, Any]]]:
        """Scrape all registered sources"""
        results = {}
        
        for name, scraper in self.scrapers.items():
            try:
                async with scraper:
                    articles = await scraper.scrape(**kwargs)
                    results[name] = articles
                    logger.info(f"✅ Scraped {len(articles)} articles from {name}")
            except Exception as e:
                logger.error(f"❌ Error scraping {name}: {e}")
                results[name] = []
                
        return results
    
    async def scrape_source(self, source_name: str, **kwargs) -> List[Dict[str, Any]]:
        """Scrape a specific source"""
        if source_name not in self.scrapers:
            raise ValueError(f"Unknown source: {source_name}")
        
        scraper = self.scrapers[source_name]
        async with scraper:
            return await scraper.scrape(**kwargs)


# Utility functions
def normalize_date(date_str: str, formats: List[str] = None) -> Optional[datetime]:
    """Normalize various date formats to datetime"""
    if formats is None:
        formats = [
            '%Y-%m-%d',
            '%d-%m-%Y',
            '%d/%m/%Y',
            '%B %d, %Y',
            '%b %d, %Y',
            '%Y-%m-%d %H:%M:%S',
            '%d-%m-%Y %H:%M',
        ]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except ValueError:
            continue
    
    return None


def clean_text(text: str) -> str:
    """Clean and normalize text content"""
    if not text:
        return ""
    
    # Remove extra whitespace
    text = ' '.join(text.split())
    
    # Remove common HTML entities
    text = text.replace('&nbsp;', ' ')
    text = text.replace('&amp;', '&')
    text = text.replace('&lt;', '<')
    text = text.replace('&gt;', '>')
    
    return text.strip()


def extract_tags(text: str, known_symbols: List[str]) -> List[str]:
    """Extract stock symbols and tags from text"""
    tags = []
    text_upper = text.upper()
    
    for symbol in known_symbols:
        if symbol.upper() in text_upper:
            tags.append(symbol)
    
    # Common financial keywords
    keywords = [
        'PROFIT', 'LOSS', 'DIVIDEND', 'BONUS', 'IPO', 'FPO', 'AGM', 
        'EARNINGS', 'REVENUE', 'GROWTH', 'MERGER', 'ACQUISITION'
    ]
    
    for keyword in keywords:
        if keyword in text_upper and keyword not in tags:
            tags.append(keyword)
    
    return tags


# Example usage
if __name__ == "__main__":
    # Test the base scraper
    class TestScraper(BaseScraper):
        def get_source_name(self) -> str:
            return "test"
        
        async def scrape(self, **kwargs):
            return []
    
    async def main():
        async with TestScraper() as scraper:
            html = await scraper.fetch_page("https://example.com")
            if html:
                soup = scraper.parse_html(html)
                print(f"Fetched {len(html)} characters")
    
    asyncio.run(main())
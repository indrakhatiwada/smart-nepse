"""
MeroLagani Scraper - merolagani.com
One of the oldest and most comprehensive NEPSE data portals
"""
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from urllib.parse import urljoin
import re
from backend.scrapers.base_scraper import BaseScraper, normalize_date, clean_text, extract_tags


class MeroLaganiScraper(BaseScraper):
    """Scraper for MeroLagani website"""
    
    BASE_URL = "https://merolagani.com"
    
    # URL patterns for different categories
    CATEGORY_URLS = {
        'all': "/NewsList.aspx",
        'market': "/NewsList.aspx?type=market",
        'corporate': "/NewsList.aspx?type=corporate",
        'economy': "/NewsList.aspx?type=economy",
        'ipo': "/IPO.aspx",
        'dividend': "/NewsList.aspx?type=dividend",
    }
    
    KNOWN_SYMBOLS = [
        'NABIL', 'SCB', 'HBL', 'NICA', 'EBL', 'NIB', 'SBI', 'SANIMA', 'PCBL',
        'ADBL', 'CZBIL', 'KBL', 'LBL', 'MEGA', 'NBL', 'PRVU', 'RBB', 'SBL',
        'SHINE', 'SRBL', 'NIFRA', 'NRN', 'HIDCL', 'NHPC', 'UPPER', 'API',
        'BPCL', 'CHCL', 'DHPL', 'GHL', 'GLH', 'HPPL', 'KKHC', 'MBJC', 'MHL',
        'MHLB', 'NHDL', 'RADHI', 'RHPL', 'SHEL', 'SHPC', 'SJCL', 'SSHL',
        'UNHPL', 'NGPL', 'BPC', 'HHL', 'NFS', 'NLO', 'NMB', 'NRIC', 'PRIN',
        'RURU', 'SBI', 'SHIVM', 'SIL', 'SINDHU', 'SMATA', 'SONA', 'UNL',
    ]
    
    def __init__(self):
        super().__init__(use_playwright=False)
    
    def get_source_name(self) -> str:
        return "mero_lagani"
    
    async def scrape(self, category: str = 'all', max_articles: int = 100,
                     date_from: Optional[datetime] = None,
                     date_to: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """Scrape MeroLagani for articles"""
        articles = []
        
        url_path = self.CATEGORY_URLS.get(category, self.CATEGORY_URLS['all'])
        url = urljoin(self.BASE_URL, url_path)
        
        # Scrape multiple pages
        page = 1
        while len(articles) < max_articles and page <= 10:
            page_url = f"{url}&page={page}" if page > 1 else url
            
            html = await self.fetch_page(page_url)
            if not html:
                break
            
            soup = self.parse_html(html)
            
            # Find article listings
            article_links = soup.find_all('a', href=re.compile(r'/NewsDetail.aspx\?newsID='))
            
            if not article_links:
                break
            
            for link in article_links:
                if len(articles) >= max_articles:
                    break
                
                article_url = urljoin(self.BASE_URL, link.get('href', ''))
                
                try:
                    article = await self.scrape_article(article_url)
                    if article and not self.is_duplicate(article['title'], article['content']):
                        # Date filtering
                        if date_from and article.get('published_at'):
                            if article['published_at'] < date_from:
                                continue
                        if date_to and article.get('published_at'):
                            if article['published_at'] > date_to:
                                continue
                        
                        articles.append(article)
                except Exception as e:
                    print(f"Error scraping article {article_url}: {e}")
                    continue
            
            page += 1
        
        return articles
    
    async def scrape_article(self, url: str) -> Optional[Dict[str, Any]]:
        """Scrape individual article"""
        html = await self.fetch_page(url)
        if not html:
            return None
        
        soup = self.parse_html(html)
        
        # Extract title - try multiple methods
        title = ""
        # Try og:title meta tag first
        og_title = soup.find('meta', property='og:title')
        if og_title:
            title = og_title.get('content', '').strip()
        
        # Fallback to page title
        if not title:
            page_title = soup.find('title')
            if page_title:
                title_text = page_title.get_text(strip=True)
                # Remove "merolagani - " prefix if present
                if title_text.startswith('merolagani - '):
                    title = title_text.replace('merolagani - ', '', 1)
                else:
                    title = title_text
        
        # Fallback to h1/h2 tags
        if not title:
            title_elem = soup.find('h1', class_='news-title') or soup.find('h1') or soup.find('h2')
            title = title_elem.get_text(strip=True) if title_elem else ""
        
        # Extract content - try multiple selectors
        content = ""
        # Try og:description first
        og_desc = soup.find('meta', property='og:description')
        if og_desc:
            content = og_desc.get('content', '').strip()
        
        # Try to find content div
        if not content:
            content_elem = (soup.find('div', class_='news-content') or 
                           soup.find('div', class_='content') or
                           soup.find('div', class_='media-content'))
            if content_elem:
                # Remove unwanted elements
                for elem in content_elem.find_all(['script', 'style', 'nav', 'aside']):
                    elem.decompose()
                content = clean_text(content_elem.get_text(separator=' ', strip=True))
        
        # If still no content, use page text (filtered)
        if not content:
            # Get all paragraph tags
            paragraphs = soup.find_all('p')
            if paragraphs:
                content = ' '.join([p.get_text(strip=True) for p in paragraphs])
                content = clean_text(content)
        
        # Extract date
        date_elem = soup.find('span', class_='date') or soup.find('time')
        published_at = None
        if date_elem:
            date_text = date_elem.get_text(strip=True)
            published_at = normalize_date(date_text)
        
        # Extract author
        author_elem = soup.find('span', class_='author') or soup.find('a', href=re.compile(r'/Author/'))
        author = author_elem.get_text(strip=True) if author_elem else ""
        
        # Extract category
        category_elem = soup.find('span', class_='category') or soup.find('a', href=re.compile(r'/NewsList.aspx\?type='))
        category = category_elem.get_text(strip=True) if category_elem else "general"
        
        # Extract tags
        tags = extract_tags(title + " " + content, self.KNOWN_SYMBOLS)
        
        # Create summary (first 200 chars)
        summary = content[:200] + "..." if len(content) > 200 else content
        
        return self.standardize_article({
            'url': url,
            'title': title,
            'content': content,
            'summary': summary,
            'category': category.lower(),
            'author': author,
            'published_at': published_at,
            'tags': tags,
            'article_metadata': {
                'word_count': len(content.split()),
                'has_financial_data': bool(re.search(r'\d+\.?\d*\s*(Rs|NPR|crore|lakh)', content, re.IGNORECASE)),
            }
        }, self.get_source_name())


# ShareSansar Scraper
class ShareSansarScraper(BaseScraper):
    """Scraper for ShareSansar website"""
    
    BASE_URL = "https://www.sharesansar.com"
    
    CATEGORY_URLS = {
        'all': "/news",
        'market': "/news/category/share-market",
        'corporate': "/news/category/corporate",
        'economy': "/news/category/economy",
        'ipo': "/ipo",
        'announcement': "/announcements",
    }
    
    KNOWN_SYMBOLS = [
        'NABIL', 'SCB', 'HBL', 'NICA', 'EBL', 'NIB', 'SBI', 'SANIMA', 'PCBL',
        'ADBL', 'CZBIL', 'KBL', 'LBL', 'MEGA', 'NBL', 'PRVU', 'RBB', 'SBL',
        'SHINE', 'SRBL', 'NIFRA', 'NRN', 'HIDCL', 'NHPC', 'UPPER', 'API',
        'BPCL', 'CHCL', 'DHPL', 'GHL', 'GLH', 'HPPL', 'KKHC', 'MBJC', 'MHL',
        'MHLB', 'NHDL', 'RADHI', 'RHPL', 'SHEL', 'SHPC', 'SJCL', 'SSHL',
    ]
    
    def __init__(self):
        super().__init__(use_playwright=False)
    
    def get_source_name(self) -> str:
        return "share_sansar"
    
    async def scrape(self, category: str = 'all', max_articles: int = 100,
                     date_from: Optional[datetime] = None,
                     date_to: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """Scrape ShareSansar"""
        articles = []
        
        url_path = self.CATEGORY_URLS.get(category, self.CATEGORY_URLS['all'])
        url = urljoin(self.BASE_URL, url_path)
        
        page = 1
        while len(articles) < max_articles and page <= 10:
            page_url = f"{url}?page={page}" if page > 1 else url
            
            html = await self.fetch_page(page_url)
            if not html:
                break
            
            soup = self.parse_html(html)
            
            # Find article cards
            article_cards = soup.find_all('div', class_='card-news')
            
            if not article_cards:
                # Try alternative selectors
                article_cards = soup.find_all('article') or soup.find_all('div', class_=re.compile('news'))
            
            for card in article_cards:
                if len(articles) >= max_articles:
                    break
                
                link_elem = card.find('a', href=re.compile(r'/news/'))
                if not link_elem:
                    continue
                
                article_url = urljoin(self.BASE_URL, link_elem.get('href', ''))
                
                try:
                    article = await self.scrape_article(article_url)
                    if article and not self.is_duplicate(article['title'], article['content']):
                        if date_from and article.get('published_at'):
                            if article['published_at'] < date_from:
                                continue
                        if date_to and article.get('published_at'):
                            if article['published_at'] > date_to:
                                continue
                        
                        articles.append(article)
                except Exception as e:
                    print(f"Error scraping article {article_url}: {e}")
                    continue
            
            page += 1
        
        return articles
    
    async def scrape_article(self, url: str) -> Optional[Dict[str, Any]]:
        """Scrape individual article from ShareSansar"""
        html = await self.fetch_page(url)
        if not html:
            return None
        
        soup = self.parse_html(html)
        
        # Extract title
        title_elem = soup.find('h1', class_='news-title') or soup.find('h1')
        title = title_elem.get_text(strip=True) if title_elem else ""
        
        # Extract content
        content_elem = soup.find('div', class_='news-detail') or soup.find('div', class_='content')
        if content_elem:
            for elem in content_elem.find_all(['script', 'style']):
                elem.decompose()
            content = clean_text(content_elem.get_text(separator=' ', strip=True))
        else:
            content = ""
        
        # Extract date
        date_elem = soup.find('span', class_='date') or soup.find('time')
        published_at = None
        if date_elem:
            date_text = date_elem.get_text(strip=True)
            published_at = normalize_date(date_text)
        
        # Extract author
        author_elem = soup.find('span', class_='author') or soup.find('a', href=re.compile(r'/author/'))
        author = author_elem.get_text(strip=True) if author_elem else ""
        
        # Extract category
        category_elem = soup.find('a', href=re.compile(r'/news/category/'))
        category = category_elem.get_text(strip=True) if category_elem else "general"
        
        tags = extract_tags(title + " " + content, self.KNOWN_SYMBOLS)
        summary = content[:200] + "..." if len(content) > 200 else content
        
        return self.standardize_article({
            'url': url,
            'title': title,
            'content': content,
            'summary': summary,
            'category': category.lower(),
            'author': author,
            'published_at': published_at,
            'tags': tags,
            'article_metadata': {}
        }, self.get_source_name())


# NepseSamachar Scraper
class NepseSamacharScraper(BaseScraper):
    """Scraper for NepseSamachar - focused specifically on NEPSE news"""
    
    BASE_URL = "https://nepseSamachar.com"
    
    def __init__(self):
        super().__init__(use_playwright=True)  # May need Playwright
    
    def get_source_name(self) -> str:
        return "nepse_samachar"
    
    async def scrape(self, category: str = 'all', max_articles: int = 100,
                     date_from: Optional[datetime] = None,
                     date_to: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """Scrape NepseSamachar"""
        articles = []
        # Implementation similar to others
        # This site is focused specifically on NEPSE
        return articles


# NepInsights Scraper
class NepInsightsScraper(BaseScraper):
    """Scraper for NepInsights - provides NEPSE trends and insights"""
    
    BASE_URL = "https://nepinsights.com"
    
    def __init__(self):
        super().__init__(use_playwright=False)
    
    def get_source_name(self) -> str:
        return "nep_insights"
    
    async def scrape(self, category: str = 'all', max_articles: int = 100,
                     date_from: Optional[datetime] = None,
                     date_to: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """Scrape NepInsights"""
        articles = []
        # Implementation
        return articles


# NepseBajar Scraper
class NepseBajarScraper(BaseScraper):
    """Scraper for NepseBajar - market summaries and indices"""
    
    BASE_URL = "https://nepsebajar.com"
    
    def __init__(self):
        super().__init__(use_playwright=False)
    
    def get_source_name(self) -> str:
        return "nepse_bajar"
    
    async def scrape(self, category: str = 'all', max_articles: int = 100,
                     date_from: Optional[datetime] = None,
                     date_to: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """Scrape NepseBajar"""
        articles = []
        # Implementation
        return articles


# NepseAlpha Scraper
class NepseAlphaScraper(BaseScraper):
    """Scraper for NepseAlpha - stock portal with charts and analysis"""
    
    BASE_URL = "https://nepsealpha.com"
    
    def __init__(self):
        super().__init__(use_playwright=True)  # Likely JavaScript-heavy
    
    def get_source_name(self) -> str:
        return "nepse_alpha"
    
    async def scrape(self, category: str = 'all', max_articles: int = 100,
                     date_from: Optional[datetime] = None,
                     date_to: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """Scrape NepseAlpha"""
        articles = []
        # Implementation
        return articles


# Nepali Paisa Scraper
class NepaliPaisaScraper(BaseScraper):
    """Scraper for Nepali Paisa - comprehensive financial market news"""
    
    BASE_URL = "https://nepalipaisa.com"
    
    CATEGORY_URLS = {
        'all': "/news",
        'share-market': "/news/share-market",
        'ipo-fpo': "/news/ipo-fpo",
        'corporate': "/news/corporate",
        'economy': "/news/economy",
        'dividend': "/news/dividend",
    }
    
    KNOWN_SYMBOLS = [
        'NABIL', 'SCB', 'HBL', 'NICA', 'EBL', 'NIB', 'SBI', 'SANIMA', 'PCBL',
        'ADBL', 'CZBIL', 'KBL', 'LBL', 'MEGA', 'NBL', 'PRVU', 'RBB', 'SBL',
        'SHINE', 'SRBL', 'NIFRA', 'NRN', 'HIDCL', 'NHPC', 'UPPER', 'API',
    ]
    
    def __init__(self):
        super().__init__(use_playwright=False)
    
    def get_source_name(self) -> str:
        return "nepali_paisa"
    
    async def scrape(self, category: str = 'all', max_articles: int = 100,
                     date_from: Optional[datetime] = None,
                     date_to: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """Scrape Nepali Paisa"""
        articles = []
        
        url_path = self.CATEGORY_URLS.get(category, self.CATEGORY_URLS['all'])
        url = urljoin(self.BASE_URL, url_path)
        
        page = 1
        while len(articles) < max_articles and page <= 10:
            page_url = f"{url}?page={page}" if page > 1 else url
            
            html = await self.fetch_page(page_url)
            if not html:
                break
            
            soup = self.parse_html(html)
            
            # Find article elements
            article_elements = soup.find_all('div', class_=re.compile('news-item|article'))
            
            for elem in article_elements:
                if len(articles) >= max_articles:
                    break
                
                link = elem.find('a', href=True)
                if not link:
                    continue
                
                article_url = urljoin(self.BASE_URL, link['href'])
                
                try:
                    article = await self.scrape_article(article_url)
                    if article and not self.is_duplicate(article['title'], article['content']):
                        if date_from and article.get('published_at'):
                            if article['published_at'] < date_from:
                                continue
                        if date_to and article.get('published_at'):
                            if article['published_at'] > date_to:
                                continue
                        
                        articles.append(article)
                except Exception as e:
                    print(f"Error scraping article {article_url}: {e}")
                    continue
            
            page += 1
        
        return articles
    
    async def scrape_article(self, url: str) -> Optional[Dict[str, Any]]:
        """Scrape individual article from Nepali Paisa"""
        html = await self.fetch_page(url)
        if not html:
            return None
        
        soup = self.parse_html(html)
        
        title_elem = soup.find('h1') or soup.find('h2')
        title = title_elem.get_text(strip=True) if title_elem else ""
        
        content_elem = soup.find('div', class_=re.compile('content|article-body'))
        if content_elem:
            for elem in content_elem.find_all(['script', 'style']):
                elem.decompose()
            content = clean_text(content_elem.get_text(separator=' ', strip=True))
        else:
            content = ""
        
        date_elem = soup.find('time') or soup.find('span', class_=re.compile('date|time'))
        published_at = None
        if date_elem:
            date_text = date_elem.get_text(strip=True)
            published_at = normalize_date(date_text)
        
        author_elem = soup.find('span', class_=re.compile('author'))
        author = author_elem.get_text(strip=True) if author_elem else ""
        
        category_elem = soup.find('a', href=re.compile(r'/news/'))
        category = category_elem.get_text(strip=True) if category_elem else "general"
        
        tags = extract_tags(title + " " + content, self.KNOWN_SYMBOLS)
        summary = content[:200] + "..." if len(content) > 200 else content
        
        return self.standardize_article({
            'url': url,
            'title': title,
            'content': content,
            'summary': summary,
            'category': category.lower(),
            'author': author,
            'published_at': published_at,
            'tags': tags,
            'article_metadata': {}
        }, self.get_source_name())


# Factory function to get all scrapers
def get_all_scrapers() -> List[BaseScraper]:
    """Get instances of all scrapers"""
    return [
        MeroLaganiScraper(),
        ShareSansarScraper(),
        NepseSamacharScraper(),
        NepInsightsScraper(),
        NepseBajarScraper(),
        NepseAlphaScraper(),
        NepaliPaisaScraper(),
    ]
"""
Debug script to inspect MeroLagani HTML structure
"""
import asyncio
import sys

sys.path.insert(0, '/home/indra/Desktop/bloom')

from backend.scrapers.site_scrapers import MeroLaganiScraper


async def debug():
    print("Debugging MeroLagani scraper...\n")
    
    scraper = MeroLaganiScraper()
    async with scraper:
        # Fetch the news list page
        html = await scraper.fetch_page("https://merolagani.com/NewsList.aspx")
        
        if html:
            soup = scraper.parse_html(html)
            
            # Find all h1 tags
            h1_tags = soup.find_all('h1')
            print(f"Found {len(h1_tags)} h1 tags")
            for i, h1 in enumerate(h1_tags[:3], 1):
                print(f"{i}. {h1.get_text(strip=True)[:100]}")
            
            # Find all h2 tags
            h2_tags = soup.find_all('h2')
            print(f"\nFound {len(h2_tags)} h2 tags")
            for i, h2 in enumerate(h2_tags[:5], 1):
                print(f"{i}. {h2.get_text(strip=True)[:100]}")
            
            # Find all links with NewsDetail
            import re
            links = soup.find_all('a', href=re.compile(r'/NewsDetail.aspx\?newsID='))
            print(f"\nFound {len(links)} article links")
            
            if links:
                # Get first article URL
                first_url = "https://merolagani.com" + links[0].get('href')
                print(f"\nFetching first article: {first_url}")
                
                article_html = await scraper.fetch_page(first_url)
                if article_html:
                    article_soup = scraper.parse_html(article_html)
                    
                    # Try different selectors
                    print("\n" + "="*70)
                    print("ARTICLE PAGE ANALYSIS")
                    print("="*70)
                    
                    # Check for title
                    title1 = article_soup.find('h1', class_='news-title')
                    print(f"\nh1.news-title: {title1.get_text(strip=True) if title1 else 'NOT FOUND'}")
                    
                    title2 = article_soup.find('h1')
                    print(f"h1 (any): {title2.get_text(strip=True)[:100] if title2 else 'NOT FOUND'}")
                    
                    title3 = article_soup.find('h2')
                    print(f"h2 (any): {title3.get_text(strip=True)[:100] if title3 else 'NOT FOUND'}")
                    
                    # Check for content divs
                    content1 = article_soup.find('div', class_='news-content')
                    print(f"\ndiv.news-content: {'FOUND' if content1 else 'NOT FOUND'}")
                    
                    content2 = article_soup.find('div', class_='content')
                    print(f"div.content: {'FOUND' if content2 else 'NOT FOUND'}")
                    
                    # Find all divs with class containing 'news' or 'article'
                    news_divs = article_soup.find_all('div', class_=re.compile(r'(news|article|content)', re.I))
                    print(f"\nDivs with news/article/content in class: {len(news_divs)}")
                    for div in news_divs[:5]:
                        classes = div.get('class', [])
                        print(f"  - {' '.join(classes)}")
                    
                    # Try to find the actual title
                    print("\n" + "="*70)
                    print("SEARCHING FOR TITLE...")
                    print("="*70)
                    
                    # Check page title
                    page_title = article_soup.find('title')
                    if page_title:
                        print(f"Page <title>: {page_title.get_text(strip=True)}")
                    
                    # Check meta tags
                    og_title = article_soup.find('meta', property='og:title')
                    if og_title:
                        print(f"og:title: {og_title.get('content', '')}")
                    
                    # Find all text in the page (first 500 chars)
                    all_text = article_soup.get_text(separator=' ', strip=True)
                    print(f"\nFirst 500 chars of page text:\n{all_text[:500]}")


if __name__ == "__main__":
    asyncio.run(debug())

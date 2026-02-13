"""
Example usage of NEPSE Financial Intelligence API
Quick reference for common API operations
"""
import requests
import json
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000"

# Helper function for pretty printing
def pprint(data):
    print(json.dumps(data, indent=2, default=str))

class NepseAPI:
    """Simple client for NEPSE Financial Intelligence API"""
    
    def __init__(self, base_url=BASE_URL):
        self.base_url = base_url
    
    def health_check(self):
        """Check API health"""
        response = requests.get(f"{self.base_url}/health")
        return response.json()
    
    # ========== Scraping ==========
    def scrape_all(self, category="all", max_articles=50):
        """Scrape all news sources"""
        response = requests.post(
            f"{self.base_url}/api/v1/scrape/all",
            json={
                "category": category,
                "max_articles": max_articles
            }
        )
        return response.json()
    
    def scrape_source(self, source, category="all", max_articles=50):
        """Scrape specific source"""
        response = requests.post(
            f"{self.base_url}/api/v1/scrape/{source}",
            json={
                "category": category,
                "max_articles": max_articles
            }
        )
        return response.json()
    
    # ========== News ==========
    def get_latest_news(self, limit=50, category=None, sentiment=None):
        """Get latest news with sentiment"""
        params = {"limit": limit}
        if category:
            params["category"] = category
        if sentiment:
            params["sentiment"] = sentiment
        
        response = requests.get(
            f"{self.base_url}/api/v1/news/latest",
            params=params
        )
        return response.json()
    
    def get_stock_news(self, symbol, days=30):
        """Get news for specific stock"""
        response = requests.get(
            f"{self.base_url}/api/v1/news/{symbol}",
            params={"days": days}
        )
        return response.json()
    
    # ========== Sentiment ==========
    def get_market_sentiment(self, lookback_days=7):
        """Get overall market sentiment"""
        response = requests.get(
            f"{self.base_url}/api/v1/sentiment/market",
            params={"lookback_days": lookback_days}
        )
        return response.json()
    
    def get_stock_sentiment(self, symbol, days=30):
        """Get sentiment for specific stock"""
        response = requests.get(
            f"{self.base_url}/api/v1/sentiment/{symbol}",
            params={"days": days}
        )
        return response.json()
    
    # ========== Quantitative ==========
    def get_alpha_factors(self, symbols=None, lookback_days=252):
        """Get multi-factor alpha scores"""
        params = {"lookback_days": lookback_days}
        if symbols:
            params["symbols"] = symbols
        
        response = requests.get(
            f"{self.base_url}/api/v1/quant/alpha-factors",
            params=params
        )
        return response.json()
    
    def get_risk_metrics(self, symbols=None, confidence_level=0.95):
        """Get risk metrics including VaR"""
        params = {"confidence_level": confidence_level}
        if symbols:
            params["symbols"] = symbols
        
        response = requests.get(
            f"{self.base_url}/api/v1/quant/risk-metrics",
            params=params
        )
        return response.json()
    
    def get_technical_indicators(self, symbol, indicators=None):
        """Get technical momentum indicators"""
        params = {}
        if indicators:
            params["indicators"] = indicators
        
        response = requests.get(
            f"{self.base_url}/api/v1/quant/momentum/{symbol}",
            params=params
        )
        return response.json()
    
    def get_correlation_matrix(self, symbols, period_days=252):
        """Get correlation matrix"""
        response = requests.get(
            f"{self.base_url}/api/v1/quant/correlation-matrix",
            params={
                "symbols": symbols,
                "period_days": period_days
            }
        )
        return response.json()
    
    # ========== Predictions ==========
    def get_price_targets(self, symbols, timeframe="30d"):
        """Get AI-generated price targets"""
        response = requests.post(
            f"{self.base_url}/api/v1/predict/price-targets",
            json={
                "symbols": symbols,
                "timeframe": timeframe
            }
        )
        return response.json()
    
    # ========== IPO & Corporate Actions ==========
    def get_ipo_calendar(self, status=None):
        """Get IPO calendar with analysis"""
        params = {}
        if status:
            params["status"] = status
        
        response = requests.get(
            f"{self.base_url}/api/v1/ipo/calendar",
            params=params
        )
        return response.json()
    
    # ========== Strategy ==========
    def create_strategy(self, name, description, strategy_type, 
                       entry_conditions, exit_conditions,
                       position_sizing, risk_management):
        """Create trading strategy"""
        response = requests.post(
            f"{self.base_url}/api/v1/strategy/create",
            json={
                "name": name,
                "description": description,
                "type": strategy_type,
                "entry_conditions": entry_conditions,
                "exit_conditions": exit_conditions,
                "position_sizing": position_sizing,
                "risk_management": risk_management
            }
        )
        return response.json()
    
    def backtest_strategy(self, strategy_id, start_date, end_date, 
                         initial_capital=1000000):
        """Backtest a strategy"""
        response = requests.post(
            f"{self.base_url}/api/v1/strategy/backtest",
            json={
                "strategy_id": strategy_id,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "initial_capital": initial_capital
            }
        )
        return response.json()


# Example usage
if __name__ == "__main__":
    api = NepseAPI()
    
    print("=" * 60)
    print("NEPSE Financial Intelligence API - Examples")
    print("=" * 60)
    
    # 1. Health check
    print("\n1. Health Check:")
    try:
        health = api.health_check()
        pprint(health)
    except Exception as e:
        print(f"❌ API not available: {e}")
        print("Make sure to start the server with: python start.py server")
        exit(1)
    
    # 2. Get latest news
    print("\n2. Latest News (Bullish):")
    try:
        news = api.get_latest_news(limit=3, sentiment="bullish")
        for article in news.get('articles', []):
            print(f"\n  📰 {article['title']}")
            print(f"     Source: {article['source']}")
            print(f"     Sentiment: {article['sentiment']['class']} ({article['sentiment']['score']})")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 3. Market sentiment
    print("\n3. Market Sentiment:")
    try:
        sentiment = api.get_market_sentiment(lookback_days=7)
        print(f"  Overall: {sentiment['classification']} ({sentiment['overall_score']})")
        print(f"  Fear/Greed Index: {sentiment['fear_greed_index']} ({sentiment['fear_greed_classification']})")
        print(f"  Bullish %: {sentiment['bullish_percentage']}%")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 4. Stock sentiment
    print("\n4. Stock Sentiment (NABIL):")
    try:
        stock_sentiment = api.get_stock_sentiment("NABIL", days=30)
        print(f"  Symbol: {stock_sentiment['symbol']}")
        print(f"  Sentiment Score: {stock_sentiment.get('overall_score', 0)}")
        print(f"  Article Count: {stock_sentiment.get('article_count', 0)}")
        if 'price_predictions' in stock_sentiment:
            preds = stock_sentiment['price_predictions']
            print(f"  Expected 7d Return: {preds.get('expected_return_7d', 0):.2%}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 5. Alpha factors
    print("\n5. Alpha Factors:")
    try:
        factors = api.get_alpha_factors(symbols=["NABIL", "SCB"], lookback_days=252)
        for factor in factors.get('factors', []):
            print(f"\n  📊 {factor['symbol']}")
            print(f"     Total Score: {factor['total_score']}")
            print(f"     Rank: {factor['rank']}")
            print(f"     Expected Return: {factor['expected_return']:.2%}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 6. Risk metrics
    print("\n6. Risk Metrics (NABIL):")
    try:
        risk = api.get_risk_metrics(symbols=["NABIL"])
        for metric in risk.get('metrics', []):
            print(f"  Symbol: {metric['symbol']}")
            print(f"  Volatility (Annual): {metric['volatility']['annual']:.2%}")
            print(f"  VaR 95%: {metric['var']['parametric_95']:.2%}")
            print(f"  Max Drawdown: {metric['drawdown']['max']:.2%}")
            print(f"  Sharpe Ratio: {metric['risk_adjusted_returns']['sharpe_ratio']:.2f}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 7. Technical indicators
    print("\n7. Technical Indicators (NABIL):")
    try:
        technical = api.get_technical_indicators("NABIL")
        print(f"  Signal: {technical['composite']['signal']}")
        print(f"  Momentum Score: {technical['composite']['momentum_score']}")
        print(f"  Confidence: {technical['composite']['confidence']}")
        
        if 'indicators' in technical:
            ind = technical['indicators']
            if 'rsi' in ind:
                print(f"  RSI (14): {ind['rsi'].get('rsi_14', 'N/A')}")
            if 'macd' in ind:
                print(f"  MACD Trend: {ind['macd'].get('trend', 'N/A')}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 8. Price predictions
    print("\n8. Price Predictions:")
    try:
        predictions = api.get_price_targets(["NABIL", "SCB"], timeframe="30d")
        for pred in predictions.get('predictions', []):
            print(f"\n  📈 {pred['symbol']}")
            print(f"     Current: Rs. {pred['current_price']}")
            print(f"     Target: Rs. {pred['price_target']}")
            print(f"     Expected Return: {pred['expected_return']:.2%}")
            print(f"     Probability Up: {pred['probability_bullish']:.0%}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 9. IPO Calendar
    print("\n9. IPO Calendar:")
    try:
        ipos = api.get_ipo_calendar(status="upcoming")
        print(f"  Total IPOs: {ipos.get('ipo_count', 0)}")
        for ipo in ipos.get('ipo_list', [])[:3]:
            print(f"\n  📝 {ipo['symbol']} - {ipo['company_name']}")
            print(f"     Opening: {ipo['dates']['opening']}")
            print(f"     Rating: {ipo['analysis']['investment_rating']}")
            print(f"     Expected Return: {ipo['analysis']['expected_return_listing']:.1%}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    print("\n" + "=" * 60)
    print("Examples completed!")
    print("=" * 60)
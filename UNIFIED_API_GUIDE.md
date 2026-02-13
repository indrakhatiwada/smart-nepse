# NEPSE Unified API - Quick Reference

## ✅ UNIFIED API IS READY!

I've successfully created a **single unified API** that combines:
- ✅ Real-time market data from NEPSE (original)
- ✅ News scraping from 7 sources
- ✅ AI sentiment analysis
- ✅ Quantitative analysis (alpha factors, risk metrics)
- ✅ Technical indicators
- ✅ Combined analysis endpoints (NEW!)

## 🚀 How to Start

```bash
# 1. Setup database (one time)
python start.py setup

# 2. Start the unified API server
python start.py server

# 3. Access the API
# Swagger UI: http://localhost:8000/docs
# API Base: http://localhost:8000
```

## 📊 All Available Endpoints

### Market Data (Original)
```
GET  /api/market/status          # Market open/close
GET  /api/market/prices          # All stock prices
GET  /api/market/prices?symbol=NABIL  # Specific stock
GET  /api/market/stock/{symbol}  # Detailed stock info
GET  /api/market/top-gainers     # Top gaining stocks
GET  /api/market/top-losers      # Top losing stocks
GET  /api/market/summary         # Market overview (volume, gainers, etc.)
```

### News & Sentiment
```
POST /api/scrape/all             # Scrape all news sources
GET  /api/news/latest            # Latest news with sentiment
GET  /api/sentiment/market       # Overall market sentiment
GET  /api/sentiment/{symbol}     # Stock-specific sentiment
```

### Quantitative Analysis
```
GET  /api/quant/alpha-factors    # Multi-factor scores
GET  /api/quant/risk-metrics     # VaR, Sharpe ratio, etc.
```

### 🎯 NEW: Unified Analysis Endpoints

#### Complete Stock Analysis (ONE endpoint!)
```http
GET /api/analysis/stock/{symbol}
```

**Returns everything in one call:**
```json
{
  "symbol": "NABIL",
  "timestamp": "2024-02-11T10:00:00Z",
  "price": {
    "current": 875.00,
    "change": 15.00,
    "change_percent": 1.75,
    "volume": 125000
  },
  "sentiment": {
    "score": 0.74,
    "classification": "bullish",
    "confidence": 0.88
  },
  "technicals": {
    "rsi_14": 68.5,
    "macd": "bullish",
    "signal": "buy"
  },
  "risk": {
    "sharpe_ratio": 1.24,
    "var_95": -0.025
  },
  "signals": {
    "composite": "buy",
    "confidence": 0.85
  }
}
```

#### Dashboard Overview
```http
GET /api/dashboard/overview
```

**Returns:**
- Market summary (gainers, losers, volume)
- Market sentiment
- Top movers
- Latest news

#### Portfolio Analysis
```http
POST /api/portfolio/analyze
Content-Type: application/json

{
  "symbols": ["NABIL", "SCB", "NIFRA"]
}
```

**Returns:**
```json
{
  "symbols_analyzed": 3,
  "analyses": [
    {"symbol": "NABIL", "price": {...}, "sentiment": {...}},
    {"symbol": "SCB", "price": {...}, "sentiment": {...}},
    {"symbol": "NIFRA", "price": {...}, "sentiment": {...}}
  ],
  "portfolio_sentiment": {
    "bullish_count": 2,
    "bearish_count": 0,
    "overall_bias": "bullish"
  }
}
```

## 🔌 WebSocket Endpoints

### Market Data Stream
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/market');

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  // Receive real-time price updates every 30 seconds
};
```

### Sentiment Stream
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/sentiment');

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  // Receive sentiment updates when new articles are analyzed
};
```

## 🎯 Key Features

### 1. **No More Multiple Servers!**
- Single server on port 8000
- All data in one place
- One WebSocket connection per stream type

### 2. **Combined Analysis**
- Get price + sentiment + technicals in ONE call
- Perfect for stock detail pages
- Reduces API calls from 3 to 1

### 3. **Real-Time Updates**
- Market data refreshes every 30 seconds
- Sentiment updates when new articles scraped
- WebSocket broadcasts to all connected clients

### 4. **Background Processing**
- Sentiment analysis runs automatically
- No manual triggering needed
- Processes up to 10 articles every 30 seconds

## 📱 Frontend Usage Examples

### React Hook for Complete Stock Analysis
```javascript
const useStockAnalysis = (symbol) => {
  const [analysis, setAnalysis] = useState(null);
  
  useEffect(() => {
    const fetchAnalysis = async () => {
      const response = await fetch(
        `http://localhost:8000/api/analysis/stock/${symbol}`
      );
      const data = await response.json();
      setAnalysis(data);
    };
    
    fetchAnalysis();
    // Refresh every 60 seconds
    const interval = setInterval(fetchAnalysis, 60000);
    return () => clearInterval(interval);
  }, [symbol]);
  
  return analysis;
};

// Usage
const StockPage = ({ symbol }) => {
  const analysis = useStockAnalysis(symbol);
  
  if (!analysis) return <Loading />;
  
  return (
    <div>
      <PriceCard price={analysis.price} />
      <SentimentBadge sentiment={analysis.sentiment} />
      <TechnicalIndicators data={analysis.technicals} />
      <RiskMetrics data={analysis.risk} />
      <SignalBadge signal={analysis.signals.composite} />
    </div>
  );
};
```

### Dashboard Component
```javascript
const Dashboard = () => {
  const [overview, setOverview] = useState(null);
  
  useEffect(() => {
    fetch('http://localhost:8000/api/dashboard/overview')
      .then(r => r.json())
      .then(setOverview);
  }, []);
  
  if (!overview) return <Loading />;
  
  return (
    <div className="dashboard">
      <MarketSummary data={overview.market_summary} />
      <SentimentGauge value={overview.sentiment.overall_score} />
      <TopMovers 
        gainers={overview.top_movers.gainers}
        losers={overview.top_movers.losers}
      />
      <NewsFeed articles={overview.latest_news} />
    </div>
  );
};
```

## 🔄 Data Flow

```
1. Server starts
   ↓
2. Fetches market data from NEPSE
   ↓
3. Caches data in memory
   ↓
4. Refreshes every 30 seconds
   ↓
5. Broadcasts updates via WebSocket
   ↓
6. Frontend receives real-time updates
```

## 📁 File Structure

```
backend/api/
├── main_unified.py       # ← THIS IS THE MAIN FILE
├── main_api.py           # Analysis-only (backup)
└── ...

start.py                  # Updated to use unified API
```

## ⚠️ Important Notes

1. **Port 8000**: The unified API runs on the same port as the original
2. **Backward Compatible**: Original market data endpoints still work
3. **Database**: Uses the same SQLite database
4. **WebSocket**: Separate streams for market and sentiment
5. **Auto-refresh**: Market data updates every 30 seconds automatically

## 🧪 Testing

```bash
# Test all endpoints
python start.py test
```

This will test:
- Health check
- Root endpoint
- Market status
- Market prices
- Market summary
- Latest news
- Market sentiment
- Dashboard overview

## 🚀 Next Steps

1. Start the server: `python start.py server`
2. Open browser: `http://localhost:8000/docs`
3. Test the unified endpoints
4. Build your frontend using the combined analysis endpoints
5. Connect to WebSockets for real-time updates

---

**🎉 The Unified API is ready to use!**

No more running multiple servers. Everything is in one place on port 8000!

Questions? Check the API docs at `http://localhost:8000/docs`
# NEPSE Financial Intelligence Platform 🚀

**Quantitative Analysis & AI-Powered Sentiment Analysis for Nepal Stock Exchange**

[![Python](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [API Documentation](#api-documentation)
- [Quantitative Analysis](#quantitative-analysis)
- [Sentiment Analysis](#sentiment-analysis)
- [WebSocket Streams](#websocket-streams)
- [Configuration](#configuration)
- [Deployment](#deployment)

## 🎯 Overview

The NEPSE Financial Intelligence Platform is a comprehensive quantitative analysis system designed for the Nepal Stock Exchange. It combines:

- **Multi-source news scraping** from 7 major financial portals
- **AI-powered sentiment analysis** using OpenRouter LLMs (GPT-4, Claude, Llama)
- **Institutional-grade quantitative analysis** with alpha factors, risk metrics, and technical indicators
- **Real-time WebSocket streaming** for market data and sentiment updates
- **Backtesting engine** for strategy development and optimization

### Supported Data Sources

1. **Nepse Samachar** - NEPSE-focused news and analysis
2. **MeroLagani** - Oldest and most comprehensive NEPSE portal
3. **ShareSansar** - Full market data, IPOs, corporate actions
4. **NepInsights** - Market trends and investor insights
5. **NepseBajar** - Market summaries and indices
6. **NepseAlpha** - Charts and technical analysis
7. **Nepali Paisa** - IPOs, dividends, corporate actions

## ✨ Features

### 📊 Quantitative Analysis
- **Multi-Factor Alpha Model**: Momentum, Value, Quality, Growth, Sentiment
- **Technical Indicators**: RSI, MACD, Bollinger Bands, Stochastic, Moving Averages
- **Risk Metrics**: VaR (Parametric, Historical, Monte Carlo), CVaR, Sharpe/Sortino ratios
- **Market Microstructure**: Order flow, liquidity metrics, VWAP analysis
- **Correlation Analysis**: Cross-asset correlation matrices

### 🧠 Sentiment Analysis
- **AI-Powered Analysis** using OpenRouter (GPT-4, Claude, Llama)
- **Entity Extraction**: Automatic stock symbol detection
- **Multi-dimensional Scoring**: Bullish/Bearish/Neutral with confidence
- **Emotion Detection**: Optimism, Fear, Uncertainty, Excitement
- **Price Predictions**: Implied price targets with confidence intervals
- **Market Sentiment Index**: Fear/Greed index calculation

### 📰 Data Collection
- **7 News Sources** with custom parsers
- **Anti-Detection**: Proxy rotation, user-agent spoofing, rate limiting
- **Real-time Scraping**: During market hours (Sun-Thu, 11AM-3PM NPT)
- **Content Deduplication**: SHA-256 hashing for duplicate detection
- **Categories**: Market news, IPO updates, corporate actions, analysis

### 🔄 Real-time Streaming
- **WebSocket Endpoints** for live updates
- **Market Data Stream**: Price ticks, order book changes
- **Sentiment Stream**: New articles with sentiment scores
- **Alert Notifications**: Price targets, sentiment shifts

### 📈 Backtesting & Strategy
- **Custom Strategy Builder**: Multi-factor entry/exit conditions
- **Comprehensive Backtesting**: Including transaction costs, slippage
- **Monte Carlo Simulation**: 10,000+ iterations for robustness
- **Performance Metrics**: Sharpe, Sortino, Max Drawdown, Alpha, Beta

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                    DATA SOURCES (7 Websites)                        │
├─────────────────────────────────────────────────────────────────────┤
│  NepseSamachar │ MeroLagani │ ShareSansar │ NepInsights │           │
│  NepseBajar    │ NepseAlpha │ NepaliPaisa │ NEPSE API   │           │
└──────────────────┬──────────────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    SCRAPING LAYER                                   │
├─────────────────────────────────────────────────────────────────────┤
│  • Playwright/Selenium for JavaScript sites                         │
│  • aiohttp + BeautifulSoup for static sites                         │
│  • Proxy rotation & user-agent spoofing                             │
│  • Rate limiting & polite crawling                                  │
│  • Content deduplication (SHA-256 hash)                             │
└──────────────────┬──────────────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    ANALYSIS ENGINE                                  │
├─────────────────────────────────────────────────────────────────────┤
│  ┌──────────────────┐  ┌──────────────────┐                        │
│  │ QUANTITATIVE     │  │ SENTIMENT        │                        │
│  │ • Alpha factors  │  │ • OpenRouter LLM │                        │
│  │ • Risk metrics   │  │ • Entity extract │                        │
│  │ • Technical ind  │  │ • Price targets  │                        │
│  └──────────────────┘  └──────────────────┘                        │
└──────────────────┬──────────────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    API LAYER (FastAPI)                              │
├─────────────────────────────────────────────────────────────────────┤
│  REST Endpoints  │  WebSocket  │  Background Tasks                  │
└──────────────────┴─────────────┴────────────────────────────────────┘
```

## 🚀 Installation

### Prerequisites
- Python 3.9+
- pip or poetry
- Git

### Step 1: Clone Repository
```bash
git clone <repository-url>
cd nepse-intelligence-platform
```

### Step 2: Create Virtual Environment
```bash
# Using venv
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Or using conda
conda create -n nepse python=3.11
conda activate nepse
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt

# Install Playwright browsers (for JavaScript-heavy sites)
playwright install chromium
```

### Step 4: Configure Environment
Create a `.env` file:
```env
# OpenRouter API Key (Required for sentiment analysis)
OPENROUTER_API_KEY=your_api_key_here

# Optional: Database URL (defaults to SQLite)
DATABASE_URL=sqlite:///nepse_finance.db

# Optional: Redis for caching
REDIS_URL=redis://localhost:6379/0

# API Settings
API_HOST=0.0.0.0
API_PORT=8000
DEBUG=false
```

Get your OpenRouter API key from: https://openrouter.ai/

### Step 5: Setup Database
```bash
python start.py setup
```

## ⚡ Quick Start

### 1. Start the API Server
```bash
# Production mode
python start.py server

# Development mode with auto-reload
python start.py server --reload
```

Access the API at:
- **API Documentation**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **Health Check**: http://localhost:8000/health

### 2. Scrape News Articles
```bash
# Scrape all sources
python start.py scrape

# Scrape specific source
python start.py scrape --source mero_lagani --max 50

# Scrape specific category
python start.py scrape --category ipo --max 20
```

### 3. Run Sentiment Analysis
```bash
# Analyze unprocessed articles
python start.py analyze
```

### 4. Test API
```bash
python start.py test
```

## 📖 API Documentation

### Scraping Endpoints

#### Trigger All Scrapers
```http
POST /api/v1/scrape/all
Content-Type: application/json

{
  "category": "all",
  "max_articles": 100,
  "date_from": "2024-02-01T00:00:00",
  "date_to": "2024-02-11T23:59:59"
}
```

**Response:**
```json
{
  "job_id": "scrape-all-20240211120000",
  "status": "started",
  "message": "Scraping initiated for all sources",
  "sources": ["mero_lagani", "share_sansar", "nepse_samachar", ...],
  "estimated_completion": "3-5 minutes"
}
```

### News Endpoints

#### Get Latest News
```http
GET /api/v1/news/latest?limit=50&category=market&sentiment=bullish&min_confidence=0.7
```

**Response:**
```json
{
  "total_count": 1247,
  "returned_count": 50,
  "articles": [
    {
      "id": "news-001",
      "source": "mero_lagani",
      "title": "NABIL Bank Reports 22% Profit Growth",
      "category": "corporate_earnings",
      "published_at": "2024-02-11T08:30:00Z",
      "sentiment": {
        "score": 0.78,
        "class": "bullish",
        "confidence": 0.92,
        "urgency": "high"
      }
    }
  ]
}
```

### Sentiment Endpoints

#### Market-Wide Sentiment
```http
GET /api/v1/sentiment/market?lookback_days=7
```

**Response:**
```json
{
  "overall_score": 0.62,
  "classification": "bullish",
  "confidence": 0.88,
  "article_count": 342,
  "bullish_percentage": 56.0,
  "fear_greed_index": 72,
  "fear_greed_classification": "greed",
  "sector_sentiment": [
    {
      "symbol": "NABIL",
      "sentiment": 0.71,
      "article_count": 23
    }
  ]
}
```

### Quantitative Endpoints

#### Alpha Factors
```http
GET /api/v1/quant/alpha-factors?symbols=NABIL,SCB,NIFRA&lookback_days=252
```

**Response:**
```json
{
  "timestamp": "2024-02-11T10:00:00Z",
  "factors": [
    {
      "symbol": "NABIL",
      "momentum": {
        "12m": 0.34,
        "composite": 0.78
      },
      "value": {
        "pe_ratio": 14.2,
        "composite": 0.65
      },
      "total_score": 0.74,
      "rank": 8,
      "expected_return": 0.22
    }
  ]
}
```

#### Risk Metrics
```http
GET /api/v1/quant/risk-metrics?symbols=NABIL,SCB&confidence_level=0.95
```

**Response:**
```json
{
  "metrics": [
    {
      "symbol": "NABIL",
      "volatility": {
        "annual": 0.248
      },
      "var": {
        "parametric_95": -0.0256,
        "historical_95": -0.0289
      },
      "sharpe_ratio": 1.24,
      "max_drawdown": -0.128
    }
  ]
}
```

#### Technical Indicators
```http
GET /api/v1/quant/momentum/NABIL?indicators=rsi,macd,bollinger_bands
```

**Response:**
```json
{
  "symbol": "NABIL",
  "indicators": {
    "rsi": {
      "rsi_14": 68.5,
      "signal": "neutral"
    },
    "macd": {
      "macd_line": 12.5,
      "signal_line": 8.3,
      "trend": "bullish"
    },
    "bollinger_bands": {
      "upper": 895.00,
      "middle": 845.00,
      "lower": 795.00
    }
  },
  "composite": {
    "momentum_score": 0.76,
    "signal": "strong_buy"
  }
}
```

### Predictive Analytics

#### Price Targets
```http
POST /api/v1/predict/price-targets
Content-Type: application/json

{
  "symbols": ["NABIL", "SCB"],
  "timeframe": "30d"
}
```

**Response:**
```json
{
  "predictions": [
    {
      "symbol": "NABIL",
      "current_price": 875.00,
      "price_target": 945.00,
      "expected_return": 0.08,
      "confidence_interval": {
        "low": 895.00,
        "high": 1005.00
      },
      "probability_bullish": 0.72
    }
  ]
}
```

## 📊 Quantitative Analysis

### Multi-Factor Alpha Model

The platform calculates five factor groups:

1. **Momentum (25% weight)**
   - 12-month return
   - 6-month return
   - 3-month return
   - Composite momentum score

2. **Value (20% weight)**
   - P/E ratio
   - P/B ratio
   - Dividend yield
   - EV/EBITDA

3. **Quality (20% weight)**
   - ROE
   - ROA
   - Debt-to-equity
   - Earnings quality

4. **Growth (20% weight)**
   - Revenue growth YoY
   - Earnings growth YoY
   - 3-year CAGR

5. **Sentiment (15% weight)**
   - News sentiment score
   - Sentiment momentum
   - Sentiment volatility

### Risk Metrics

- **VaR (Value at Risk)**: Parametric, Historical, Monte Carlo
- **CVaR**: Conditional VaR / Expected Shortfall
- **Volatility**: Daily, Annualized, Garman-Klass, Parkinson
- **Drawdown**: Current, Maximum, Average
- **Tail Risk**: Skewness, Kurtosis, Jarque-Bera test
- **Risk-Adjusted Returns**: Sharpe, Sortino, Calmar, Treynor ratios

### Technical Indicators

- **RSI**: 7, 14, 21 periods
- **MACD**: With signal line and histogram
- **Bollinger Bands**: 20-period with standard deviation
- **Moving Averages**: SMA (20, 50, 200), EMA (12, 26)
- **Stochastic Oscillator**: %K and %D
- **Volume**: OBV, A/D Line

## 🧠 Sentiment Analysis

### AI Models Supported

- **GPT-4o**: Best accuracy, higher cost
- **GPT-4o-mini**: Balanced performance
- **Claude 3.5 Sonnet**: Excellent for financial analysis
- **Llama 3.1 70B**: Cost-effective, good performance

### Sentiment Dimensions

- **Overall Sentiment**: -1.0 (bearish) to +1.0 (bullish)
- **Confidence Score**: 0.0 to 1.0
- **Urgency Level**: low, medium, high, breaking
- **Impact Prediction**: low, medium, high
- **Emotions**: Optimism, Fear, Uncertainty, Excitement, Concern

### Price Predictions

Each sentiment analysis includes:
- Implied 7-day price change
- Implied 30-day price change
- Probability of price increase
- Confidence intervals

## 🔌 WebSocket Streams

### Market Data Stream
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/market');

ws.onopen = () => {
  ws.send(JSON.stringify({
    action: 'subscribe',
    symbols: ['NABIL', 'SCB']
  }));
};

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log(data);
};
```

### Sentiment Stream
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/sentiment');

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.type === 'sentiment_update') {
    console.log('New sentiment:', data);
  }
};
```

## ⚙️ Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENROUTER_API_KEY` | OpenRouter API key for sentiment analysis | Required |
| `DATABASE_URL` | Database connection URL | `sqlite:///nepse_finance.db` |
| `REDIS_URL` | Redis URL for caching | Optional |
| `API_HOST` | API server host | `0.0.0.0` |
| `API_PORT` | API server port | `8000` |
| `DEBUG` | Debug mode | `false` |

### Scraper Configuration

Edit `backend/scrapers/base_scraper.py`:

```python
class ScraperConfig:
    MIN_DELAY = 2  # Minimum seconds between requests
    MAX_DELAY = 5  # Maximum seconds between requests
    MAX_RETRIES = 3
    TIMEOUT = 30
```

### Sentiment Analysis Configuration

```python
# Choose model
MODELS = {
    'gpt-4o': 'openai/gpt-4o',
    'claude-3.5-sonnet': 'anthropic/claude-3.5-sonnet',
    'llama-3.1-70b': 'meta-llama/llama-3.1-70b-instruct',
}
```

## 🚢 Deployment

### Docker Deployment

```bash
# Build image
docker build -t nepse-intelligence .

# Run container
docker run -d \
  -p 8000:8000 \
  -e OPENROUTER_API_KEY=your_key \
  -v $(pwd)/data:/app/data \
  nepse-intelligence
```

### Production Deployment

1. **Use PostgreSQL** instead of SQLite
2. **Configure Redis** for caching
3. **Set up Celery** for background tasks
4. **Use Gunicorn** with Uvicorn workers
5. **Configure Nginx** as reverse proxy

```bash
# Production server command
gunicorn backend.api.main_api:app \
  -w 4 \
  -k uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000
```

## 📈 Performance Metrics

- **API Response Time**: < 100ms for cached data
- **Sentiment Processing**: ~500ms per article (GPT-4o-mini)
- **Scraping Rate**: ~30 articles/minute per source
- **Database**: 10,000+ articles with sub-second queries
- **WebSocket Latency**: < 50ms

## 🛣️ Roadmap

### Phase 1 ✅ (Completed)
- [x] Multi-site scraping infrastructure
- [x] Sentiment analysis with OpenRouter
- [x] Quantitative analysis engine
- [x] REST API endpoints
- [x] WebSocket streaming

### Phase 2 (In Progress)
- [ ] Machine learning price prediction models
- [ ] Advanced backtesting with walk-forward analysis
- [ ] Portfolio optimization (Markowitz, Black-Litterman)
- [ ] Real-time market data integration

### Phase 3 (Planned)
- [ ] Mobile app companion
- [ ] Social sentiment (Twitter/Facebook integration)
- [ ] Options and derivatives analysis
- [ ] Automated trading signals

## 🤝 Contributing

Contributions are welcome! Please read our [Contributing Guide](CONTRIBUTING.md) for details.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- OpenRouter for providing LLM API access
- FastAPI for the excellent web framework
- NEPSE for market data (unofficial)
- All the news sources for financial journalism

## 📞 Support

For support, please:
1. Check the [API Documentation](API_DOCUMENTATION.md)
2. Review [Issues](https://github.com/your-repo/issues)
3. Contact: your-email@example.com

## ⚠️ Disclaimer

**This platform is for educational and research purposes only. Not financial advice.**

- Past performance does not guarantee future results
- Sentiment analysis is probabilistic and not always accurate
- Trading involves significant risk of loss
- Always do your own research before making investment decisions

---

**Built with ❤️ for the NEPSE trading community**

May your trades be green and your analysis sharp! 📈💰
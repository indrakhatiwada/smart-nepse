# NEPSE Financial Intelligence API
## Quantitative Analysis Platform v1.0

### Base URL
```
http://localhost:8000
```

### Authentication
All endpoints require JWT token in Authorization header:
```
Authorization: Bearer <your_jwt_token>
```

---

## 📊 API ENDPOINTS OVERVIEW

### 1. DATA COLLECTION ENDPOINTS
- `/api/v1/scrape/all` - Trigger scraping for all 7 sites
- `/api/v1/scrape/{source}` - Scrape specific source
- `/api/v1/scrape/status` - Get scraping job status

### 2. NEWS & SENTIMENT ENDPOINTS
- `/api/v1/news/latest` - Get latest news with sentiment
- `/api/v1/news/{symbol}` - News for specific stock
- `/api/v1/sentiment/market` - Overall market sentiment
- `/api/v1/sentiment/{symbol}` - Stock-specific sentiment
- `/api/v1/sentiment/sectors` - Sector-wise sentiment analysis

### 3. QUANTITATIVE ANALYSIS ENDPOINTS
- `/api/v1/quant/alpha-factors` - Multi-factor alpha scores
- `/api/v1/quant/risk-metrics` - VaR, CVaR, volatility metrics
- `/api/v1/quant/momentum` - Momentum indicators (RSI, MACD, etc.)
- `/api/v1/quant/mean-reversion` - Mean reversion signals
- `/api/v1/quant/correlation-matrix` - Cross-asset correlations
- `/api/v1/quant/factor-exposure` - Factor exposure analysis

### 4. MARKET MICROSTRUCTURE ENDPOINTS
- `/api/v1/microstructure/order-flow` - Order flow analysis
- `/api/v1/microstructure/liquidity` - Liquidity metrics
- `/api/v1/microstructure/volume-profile` - Volume profile analysis
- `/api/v1/microstructure/vwap` - VWAP analysis

### 5. IPO & CORPORATE ACTIONS ENDPOINTS
- `/api/v1/ipo/calendar` - IPO calendar with analysis
- `/api/v1/ipo/{symbol}/analysis` - IPO investment analysis
- `/api/v1/corporate/dividends` - Dividend history & prediction
- `/api/v1/corporate/bonuses` - Bonus share analysis

### 6. PREDICTIVE ANALYTICS ENDPOINTS
- `/api/v1/predict/price-targets` - AI-generated price targets
- `/api/v1/predict/sentiment-momentum` - Sentiment momentum signals
- `/api/v1/predict/breakout` - Breakout pattern detection
- `/api/v1/predict/earnings-surprise` - Earnings surprise prediction

### 7. STRATEGY & BACKTESTING ENDPOINTS
- `/api/v1/strategy/create` - Create custom strategy
- `/api/v1/strategy/backtest` - Backtest strategy
- `/api/v1/strategy/optimize` - Optimize strategy parameters
- `/api/v1/strategy/live-signals` - Get live strategy signals

### 8. REAL-TIME WEBSOCKET EVENTS
- `ws://localhost:8000/ws/market` - Real-time market data
- `ws://localhost:8000/ws/sentiment` - Real-time sentiment updates
- `ws://localhost:8000/ws/alerts` - Real-time alert notifications

---

## 📡 DETAILED ENDPOINT DOCUMENTATION

### 1. DATA COLLECTION

#### Trigger All Scrapers
```http
POST /api/v1/scrape/all
```

**Response:**
```json
{
  "job_id": "scrape-20240211-001",
  "status": "started",
  "sources": [
    {
      "name": "nepse_samachar",
      "status": "queued",
      "estimated_time": "30s"
    },
    {
      "name": "mero_lagani",
      "status": "queued",
      "estimated_time": "45s"
    },
    {
      "name": "share_sansar",
      "status": "queued",
      "estimated_time": "60s"
    },
    {
      "name": "nep_insights",
      "status": "queued",
      "estimated_time": "25s"
    },
    {
      "name": "nepse_bajar",
      "status": "queued",
      "estimated_time": "35s"
    },
    {
      "name": "nepse_alpha",
      "status": "queued",
      "estimated_time": "40s"
    },
    {
      "name": "nepali_paisa",
      "status": "queued",
      "estimated_time": "50s"
    }
  ],
  "total_estimated_time": "285s",
  "webhook_url": null
}
```

#### Scrape Specific Source
```http
POST /api/v1/scrape/{source}
```

**Path Parameters:**
- `source`: One of `nepse_samachar`, `mero_lagani`, `share_sansar`, `nep_insights`, `nepse_bajar`, `nepse_alpha`, `nepali_paisa`

**Request Body:**
```json
{
  "category": "all",
  "date_range": {
    "from": "2024-02-01",
    "to": "2024-02-11"
  },
  "max_articles": 100,
  "include_historical": false
}
```

**Response:**
```json
{
  "job_id": "scrape-mero_lagani-001",
  "source": "mero_lagani",
  "status": "completed",
  "articles_scraped": 47,
  "articles_new": 12,
  "articles_duplicated": 35,
  "categories": {
    "market_news": 18,
    "ipo_updates": 8,
    "corporate_actions": 12,
    "analysis": 9
  },
  "errors": [],
  "execution_time_ms": 42350,
  "next_scheduled": "2024-02-11T14:30:00Z"
}
```

---

### 2. NEWS & SENTIMENT

#### Get Latest News
```http
GET /api/v1/news/latest
```

**Query Parameters:**
- `limit` (int): Number of articles (default: 50, max: 200)
- `category` (string): Filter by category
- `sentiment` (string): Filter by sentiment (`bullish`, `bearish`, `neutral`)
- `min_confidence` (float): Minimum confidence score (0.0-1.0)
- `sources` (array): Filter by sources

**Response:**
```json
{
  "total_count": 1247,
  "returned_count": 50,
  "filters_applied": {
    "limit": 50,
    "min_confidence": 0.7
  },
  "articles": [
    {
      "id": "news-001",
      "source": "mero_lagani",
      "source_url": "https://merolagani.com/...",
      "title": "NABIL Bank Reports 22% Profit Growth",
      "content": "NABIL Bank has reported a 22% year-on-year profit growth...",
      "summary": "NABIL Bank's Q4 profits surge 22% driven by increased lending...",
      "category": "corporate_earnings",
      "published_at": "2024-02-11T08:30:00Z",
      "scraped_at": "2024-02-11T09:15:23Z",
      "author": "Financial Desk",
      "tags": ["NABIL", "banking", "earnings", "profit"],
      "sentiment": {
        "overall": "bullish",
        "score": 0.78,
        "confidence": 0.92,
        "urgency": "high",
        "impact_prediction": "high",
        "emotions": {
          "optimism": 0.82,
          "fear": 0.05,
          "uncertainty": 0.13
        },
        "keywords": [
          {"word": "profit growth", "weight": 0.95, "sentiment": "positive"},
          {"word": "lending", "weight": 0.72, "sentiment": "positive"},
          {"word": "expansion", "weight": 0.68, "sentiment": "positive"}
        ],
        "entities": [
          {
            "symbol": "NABIL",
            "name": "Nabil Bank Limited",
            "type": "company",
            "sentiment": "bullish",
            "mentions": 5
          }
        ],
        "model": "gpt-4",
        "analyzed_at": "2024-02-11T09:16:45Z"
      },
      "quantitative_signals": {
        "price_target_implied": 950.00,
        "confidence_interval": [890.00, 1010.00],
        "expected_return_7d": 4.5,
        "expected_return_30d": 8.2,
        "probability_up": 0.73,
        "risk_score": 0.28
      }
    }
  ],
  "aggregated_sentiment": {
    "bullish_count": 28,
    "bearish_count": 12,
    "neutral_count": 10,
    "bullish_percentage": 56.0,
    "sentiment_shift_24h": 0.15
  },
  "timestamp": "2024-02-11T10:00:00Z"
}
```

#### Get Stock-Specific News
```http
GET /api/v1/news/{symbol}
```

**Path Parameters:**
- `symbol` (string): Stock symbol (e.g., `NABIL`, `SCB`)

**Query Parameters:**
- `days` (int): Number of days to look back (default: 30)
- `include_sentiment_trend` (bool): Include sentiment trend analysis

**Response:**
```json
{
  "symbol": "NABIL",
  "company_name": "Nabil Bank Limited",
  "total_articles": 156,
  "articles": [...],
  "sentiment_trend": {
    "time_series": [
      {
        "date": "2024-01-12",
        "avg_sentiment": 0.45,
        "article_count": 3,
        "bullish_ratio": 0.67
      },
      {
        "date": "2024-02-11",
        "avg_sentiment": 0.78,
        "article_count": 8,
        "bullish_ratio": 0.88
      }
    ],
    "trend_direction": "strongly_bullish",
    "trend_strength": 0.85,
    "momentum_score": 0.72,
    "volatility": 0.23
  },
  "key_topics": [
    {"topic": "profit growth", "frequency": 42, "sentiment": 0.82},
    {"topic": "dividend", "frequency": 28, "sentiment": 0.76},
    {"topic": "expansion", "frequency": 19, "sentiment": 0.71}
  ],
  "price_correlation": {
    "sentiment_price_correlation": 0.73,
    "lag_days": 2,
    "significance": 0.95
  }
}
```

#### Market-Wide Sentiment
```http
GET /api/v1/sentiment/market
```

**Response:**
```json
{
  "timestamp": "2024-02-11T10:00:00Z",
  "market_sentiment": {
    "score": 0.62,
    "classification": "bullish",
    "confidence": 0.88,
    "previous_day": 0.58,
    "change": 0.04
  },
  "breadth_indicators": {
    "advancing_stocks": 127,
    "declining_stocks": 89,
    "unchanged": 34,
    "advance_decline_ratio": 1.43,
    "bullish_stocks_pct": 51.2
  },
  "sentiment_distribution": {
    "strongly_bullish": 23,
    "bullish": 89,
    "neutral": 78,
    "bearish": 45,
    "strongly_bearish": 15
  },
  "sector_sentiment": [
    {
      "sector": "Banking",
      "sentiment_score": 0.71,
      "bullish_pct": 68.5,
      "article_count": 234,
      "momentum": "accelerating"
    },
    {
      "sector": "Hydropower",
      "sentiment_score": 0.43,
      "bullish_pct": 38.2,
      "article_count": 189,
      "momentum": "decelerating"
    }
  ],
  "fear_greed_index": {
    "value": 72,
    "classification": "greed",
    "components": {
      "price_momentum": 75,
      "market_volatility": 45,
      "junk_bond_demand": 68,
      "put_call_ratio": 71,
      "safe_haven_demand": 58
    }
  },
  "smart_money_signals": {
    "institutional_flow": "positive",
    "insider_buying": "elevated",
    "short_interest": "declining",
    "composite_score": 0.69
  }
}
```

---

### 3. QUANTITATIVE ANALYSIS

#### Alpha Factors
```http
GET /api/v1/quant/alpha-factors
```

**Query Parameters:**
- `symbols` (array): Specific symbols to analyze
- `factors` (array): Specific factors to calculate
- `lookback_days` (int): Analysis period (default: 252)

**Response:**
```json
{
  "timestamp": "2024-02-11T10:00:00Z",
  "analysis_period": 252,
  "universe_size": 250,
  "factors": {
    "momentum": {
      "12m_return": {
        "NABIL": {"score": 0.82, "percentile": 92, "raw_value": 0.34},
        "SCB": {"score": 0.76, "percentile": 87, "raw_value": 0.28}
      },
      "6m_return": {...},
      "3m_return": {...},
      "composite": {
        "NABIL": {"score": 0.78, "rank": 15, "zscore": 1.24}
      }
    },
    "value": {
      "pe_ratio": {
        "NABIL": {"score": 0.65, "percentile": 72, "value": 14.2}
      },
      "pb_ratio": {...},
      "dividend_yield": {...},
      "composite": {...}
    },
    "quality": {
      "roe": {...},
      "roa": {...},
      "earnings_quality": {...},
      "composite": {...}
    },
    "growth": {
      "revenue_growth": {...},
      "earnings_growth": {...},
      "composite": {...}
    },
    "sentiment": {
      "news_sentiment": {...},
      "social_sentiment": {...},
      "composite": {...}
    }
  },
  "multi_factor_scores": {
    "NABIL": {
      "total_score": 0.74,
      "rank": 8,
      "quantile": 0.97,
      "factor_contributions": {
        "momentum": 0.25,
        "value": 0.18,
        "quality": 0.21,
        "growth": 0.19,
        "sentiment": 0.17
      },
      "expected_return_annual": 0.22,
      "information_coefficient": 0.12
    }
  },
  "factor_correlations": [
    ["momentum", "value", -0.23],
    ["momentum", "quality", 0.45],
    ["value", "quality", 0.12]
  ],
  "factor_performance": {
    "momentum": {"return": 0.18, "sharpe": 0.94, "max_drawdown": -0.12},
    "value": {"return": 0.14, "sharpe": 0.82, "max_drawdown": -0.15}
  }
}
```

#### Risk Metrics
```http
GET /api/v1/quant/risk-metrics
```

**Query Parameters:**
- `symbols` (array): Stock symbols
- `confidence_level` (float): VaR confidence (default: 0.95)
- `time_horizon` (string): `1d`, `1w`, `1m`, `1y`

**Response:**
```json
{
  "timestamp": "2024-02-11T10:00:00Z",
  "risk_metrics": {
    "NABIL": {
      "volatility": {
        "daily": 0.0156,
        "annualized": 0.248,
        "garman_klass": 0.231,
        "parkinson": 0.229
      },
      "var": {
        "parametric_95": -0.0256,
        "historical_95": -0.0289,
        "monte_carlo_95": -0.0271,
        "parametric_99": -0.0363
      },
      "cvar": {
        "parametric_95": -0.0334,
        "historical_95": -0.0387
      },
      "drawdown": {
        "current": -0.05,
        "max": -0.23,
        "avg": -0.08,
        "duration_avg": 18
      },
      "tail_risk": {
        "skewness": -0.34,
        "kurtosis": 3.89,
        "jarque_bera_pvalue": 0.001,
        "extreme_loss_prob": 0.023
      },
      "beta": {
        "market_beta": 0.87,
        "adjusted_beta": 0.91,
        "r_squared": 0.56
      },
      "sharpe_ratio": 1.24,
      "sortino_ratio": 1.89,
      "calmar_ratio": 0.96,
      "treynor_ratio": 0.34
    }
  },
  "portfolio_risk": {
    "total_variance": 0.0456,
    "systematic_variance": 0.0289,
    "idiosyncratic_variance": 0.0167,
    "diversification_ratio": 1.73,
    "concentration_risk": 0.12
  }
}
```

#### Momentum Analysis
```http
GET /api/v1/quant/momentum
```

**Query Parameters:**
- `symbol` (string): Single symbol
- `indicators` (array): `rsi`, `macd`, `sma`, `ema`, `bb`, `stochastic`

**Response:**
```json
{
  "symbol": "NABIL",
  "timestamp": "2024-02-11T10:00:00Z",
  "indicators": {
    "rsi": {
      "period": 14,
      "value": 68.5,
      "signal": "neutral",
      "overbought": false,
      "oversold": false,
      "divergence": "bullish_hidden",
      "strength": 0.72
    },
    "macd": {
      "macd_line": 12.5,
      "signal_line": 8.3,
      "histogram": 4.2,
      "trend": "bullish",
      "crossover": "golden_cross",
      "momentum": "accelerating",
      "strength": 0.81
    },
    "bollinger_bands": {
      "upper": 895.00,
      "middle": 845.00,
      "lower": 795.00,
      "position": 0.72,
      "squeeze": false,
      "breakout": null,
      "volatility_regime": "expanding"
    },
    "sma": {
      "sma_20": 842.50,
      "sma_50": 821.30,
      "sma_200": 765.80,
      "trend_alignment": "bullish_all",
      "golden_cross": true,
      "death_cross": false
    },
    "volume_profile": {
      "poc": 850.00,
      "value_area_high": 875.00,
      "value_area_low": 825.00,
      "current_position": "upper_value_area",
      "breakout_probability": 0.67
    }
  },
  "composite_momentum": {
    "score": 0.76,
    "signal": "strong_buy",
    "confidence": 0.88,
    "timeframe": "medium_term",
    "confluence": 0.82
  }
}
```

---

### 4. MARKET MICROSTRUCTURE

#### Order Flow Analysis
```http
GET /api/v1/microstructure/order-flow
```

**Response:**
```json
{
  "symbol": "NABIL",
  "timestamp": "2024-02-11T10:00:00Z",
  "order_flow": {
    "buy_pressure": 0.62,
    "sell_pressure": 0.38,
    "imbalance": 0.24,
    "tick_data": {
      "upticks": 156,
      "downticks": 89,
      "unchanged": 23,
      "tick_ratio": 1.75
    },
    "trade_classification": {
      "buyer_initiated": 145,
      "seller_initiated": 89,
      "neutral": 34,
      "buyer_seller_ratio": 1.63
    },
    "order_book_imbalance": {
      "bid_volume": 45600,
      "ask_volume": 28900,
      "imbalance": 0.37,
      "signal": "bullish"
    }
  },
  "liquidity_metrics": {
    "bid_ask_spread": 0.12,
    "spread_pct": 0.014,
    "depth_bid": 125000,
    "depth_ask": 98000,
    "amihud_illiquidity": 0.00023,
    "price_impact": {
      "buy_1000": 0.08,
      "sell_1000": 0.09
    }
  }
}
```

---

### 5. IPO & CORPORATE ACTIONS

#### IPO Calendar with Quant Analysis
```http
GET /api/v1/ipo/calendar
```

**Response:**
```json
{
  "ipo_count": 12,
  "ipo_list": [
    {
      "symbol": "NEWCOMP",
      "company_name": "New Company Ltd",
      "sector": "Manufacturing",
      "issue_type": "IPO",
      "dates": {
        "opening": "2024-02-15",
        "closing": "2024-02-18",
        "allotment": "2024-02-25",
        "listing": "2024-03-01"
      },
      "issue_details": {
        "units_offered": 5000000,
        "issue_price": 100.00,
        "total_amount": 500000000.00,
        "min_units": 10,
        "max_units": 1000
      },
      "quantitative_analysis": {
        "valuation_metrics": {
          "pe_ratio": 12.5,
          "pb_ratio": 1.8,
          "ev_ebitda": 8.2,
          "sector_avg_pe": 15.3,
          "valuation_discount": 18.3
        },
        "growth_projections": {
          "revenue_cagr_3y": 0.22,
          "earnings_cagr_3y": 0.28,
          "roce_projected": 0.18
        },
        "success_probability": {
          "oversubscription_expected": true,
          "oversubscription_multiple": 8.5,
          "allotment_probability": 0.12
        },
        "listing_gains_prediction": {
          "expected_return": 0.35,
          "confidence_interval": [0.25, 0.45],
          "probability_positive": 0.87
        },
        "investment_rating": "strong_buy",
        "score": 8.5
      },
      "sector_sentiment": {
        "current_sentiment": 0.72,
        "trend": "improving",
        "peer_performance": 0.18
      }
    }
  ],
  "aggregated_stats": {
    "avg_expected_return": 0.28,
    "total_capital_to_raise": 6500000000.00,
    "hottest_sector": "Technology"
  }
}
```

---

### 6. PREDICTIVE ANALYTICS

#### AI Price Targets
```http
GET /api/v1/predict/price-targets
```

**Query Parameters:**
- `symbols` (array): Stock symbols to analyze

**Response:**
```json
{
  "timestamp": "2024-02-11T10:00:00Z",
  "model_version": "v2.1.0",
  "predictions": {
    "NABIL": {
      "current_price": 875.00,
      "price_targets": {
        "7d": {
          "target": 912.00,
          "low": 890.00,
          "high": 935.00,
          "confidence": 0.72
        },
        "30d": {
          "target": 945.00,
          "low": 895.00,
          "high": 1005.00,
          "confidence": 0.65
        },
        "90d": {
          "target": 1020.00,
          "low": 940.00,
          "high": 1100.00,
          "confidence": 0.58
        }
      },
      "expected_returns": {
        "7d": 0.042,
        "30d": 0.080,
        "90d": 0.166
      },
      "probability_bullish": {
        "7d": 0.68,
        "30d": 0.72,
        "90d": 0.65
      },
      "feature_importance": {
        "sentiment_momentum": 0.28,
        "technical_indicators": 0.24,
        "fundamentals": 0.22,
        "market_regime": 0.15,
        "sector_rotation": 0.11
      },
      "prediction_rationale": [
        "Strong bullish sentiment trend (+24% vs 30d avg)",
        "Golden cross formation on daily chart",
        "Earnings momentum accelerating",
        "Sector rotation favoring banking"
      ],
      "model_accuracy": {
        "directional_accuracy_7d": 0.74,
        "directional_accuracy_30d": 0.68,
        "rmse": 42.5
      }
    }
  }
}
```

---

### 7. STRATEGY & BACKTESTING

#### Create Strategy
```http
POST /api/v1/strategy/create
```

**Request:**
```json
{
  "name": "Sentiment Momentum Strategy",
  "description": "Combines news sentiment with technical momentum",
  "type": "multi_factor",
  "universe": {
    "min_market_cap": 1000000000,
    "sectors": ["all"],
    "exclude_symbols": []
  },
  "entry_conditions": {
    "sentiment": {
      "min_score": 0.65,
      "momentum": "improving",
      "lookback_days": 7
    },
    "technical": {
      "rsi_range": [45, 70],
      "sma_20_above_50": true,
      "volume_surge": 1.5
    },
    "fundamental": {
      "min_roe": 0.12,
      "pe_max": 20
    }
  },
  "exit_conditions": {
    "sentiment": {
      "score_drop": -0.15,
      "deterioration_days": 3
    },
    "technical": {
      "rsi_above": 75,
      "death_cross": true
    },
    "stop_loss": 0.08,
    "take_profit": 0.25
  },
  "position_sizing": {
    "max_positions": 10,
    "max_single_position": 0.15,
    "rebalance_frequency": "weekly"
  },
  "risk_management": {
    "max_portfolio_var": 0.03,
    "max_sector_exposure": 0.30,
    "correlation_threshold": 0.75
  }
}
```

**Response:**
```json
{
  "strategy_id": "strat-sent-mom-001",
  "status": "created",
  "validation": {
    "valid": true,
    "warnings": [
      "High turnover expected due to weekly rebalancing"
    ]
  },
  "estimated_complexity": "medium",
  "estimated_backtest_time": "45s"
}
```

#### Backtest Strategy
```http
POST /api/v1/strategy/backtest
```

**Request:**
```json
{
  "strategy_id": "strat-sent-mom-001",
  "date_range": {
    "from": "2023-01-01",
    "to": "2024-02-11"
  },
  "initial_capital": 1000000,
  "commission": 0.003,
  "slippage": 0.001,
  "benchmark": "NEPSE_INDEX"
}
```

**Response:**
```json
{
  "backtest_id": "bt-001",
  "strategy_id": "strat-sent-mom-001",
  "period": {
    "start": "2023-01-01",
    "end": "2024-02-11",
    "trading_days": 278
  },
  "performance": {
    "total_return": 0.456,
    "annualized_return": 0.384,
    "cagr": 0.372,
    "volatility_annual": 0.182,
    "sharpe_ratio": 1.89,
    "sortino_ratio": 2.34,
    "max_drawdown": -0.128,
    "calmar_ratio": 2.91,
    "win_rate": 0.68,
    "profit_factor": 2.12,
    "avg_trade_return": 0.024,
    "avg_winning_trade": 0.068,
    "avg_losing_trade": -0.032
  },
  "benchmark_comparison": {
    "benchmark_return": 0.18,
    "alpha": 0.19,
    "beta": 0.84,
    "information_ratio": 1.24,
    "tracking_error": 0.12,
    "up_capture": 1.12,
    "down_capture": 0.78
  },
  "risk_metrics": {
    "var_95": -0.028,
    "cvar_95": -0.041,
    "tail_ratio": 1.23,
    "skewness": 0.45,
    "kurtosis": 3.12
  },
  "trade_statistics": {
    "total_trades": 156,
    "winning_trades": 106,
    "losing_trades": 50,
    "avg_holding_period": 23,
    "max_consecutive_wins": 12,
    "max_consecutive_losses": 4,
    "turnover_annual": 4.2
  },
  "equity_curve": [
    {"date": "2023-01-01", "equity": 1000000, "drawdown": 0},
    {"date": "2024-02-11", "equity": 1456000, "drawdown": 0}
  ],
  "monthly_returns": [...],
  "trade_log": [...],
  "underwater_chart": [...],
  "monte_carlo_simulation": {
    "iterations": 10000,
    "prob_profit": 0.89,
    "prob_max_dd_under_20": 0.76,
    "median_cagr": 0.35
  }
}
```

---

## 🔌 WEBSOCKET EVENTS

### Market Data Stream
```javascript
// Connect to: ws://localhost:8000/ws/market

// Subscribe to symbols
{
  "action": "subscribe",
  "symbols": ["NABIL", "SCB", "NIFRA"]
}

// Real-time tick data
{
  "type": "tick",
  "symbol": "NABIL",
  "timestamp": "2024-02-11T10:15:30Z",
  "price": 876.50,
  "change": 1.50,
  "change_percent": 0.17,
  "volume": 1500,
  "bid": 876.00,
  "ask": 877.00,
  "order_imbalance": 0.15,
  "liquidity_score": 8.5
}
```

### Sentiment Stream
```javascript
// Connect to: ws://localhost:8000/ws/sentiment

// New article with sentiment
{
  "type": "sentiment_update",
  "timestamp": "2024-02-11T10:16:00Z",
  "article": {
    "id": "news-002",
    "title": "Market sentiment shifts positive",
    "sentiment": {
      "score": 0.78,
      "classification": "bullish",
      "entities": ["NABIL", "SCB"]
    }
  },
  "market_impact": {
    "affected_symbols": ["NABIL", "SCB"],
    "expected_price_move": 0.015,
    "confidence": 0.72
  }
}
```

---

## 📊 DATABASE SCHEMA

### Core Tables

```sql
-- News articles
CREATE TABLE news_articles (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    url TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    content TEXT,
    summary TEXT,
    category TEXT,
    author TEXT,
    published_at TIMESTAMP,
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    content_hash TEXT UNIQUE,
    tags JSON,
    metadata JSON
);

-- Sentiment analysis
CREATE TABLE sentiment_analysis (
    id TEXT PRIMARY KEY,
    article_id TEXT REFERENCES news_articles(id),
    symbol TEXT,
    sentiment_score REAL,
    sentiment_class TEXT,
    confidence REAL,
    urgency TEXT,
    impact_prediction TEXT,
    emotions JSON,
    keywords JSON,
    entities JSON,
    model TEXT,
    analyzed_at TIMESTAMP
);

-- Quantitative factors
CREATE TABLE alpha_factors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    date DATE NOT NULL,
    momentum_12m REAL,
    momentum_6m REAL,
    momentum_3m REAL,
    pe_ratio REAL,
    pb_ratio REAL,
    dividend_yield REAL,
    roe REAL,
    roa REAL,
    revenue_growth REAL,
    earnings_growth REAL,
    composite_score REAL,
    rank INTEGER,
    UNIQUE(symbol, date)
);

-- Technical indicators
CREATE TABLE technical_indicators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    rsi_14 REAL,
    macd_line REAL,
    macd_signal REAL,
    macd_histogram REAL,
    sma_20 REAL,
    sma_50 REAL,
    sma_200 REAL,
    bb_upper REAL,
    bb_middle REAL,
    bb_lower REAL,
    UNIQUE(symbol, timestamp)
);

-- Risk metrics
CREATE TABLE risk_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    date DATE NOT NULL,
    volatility_daily REAL,
    volatility_annual REAL,
    var_95 REAL,
    cvar_95 REAL,
    beta REAL,
    sharpe_ratio REAL,
    max_drawdown REAL,
    UNIQUE(symbol, date)
);

-- Strategy backtests
CREATE TABLE strategy_backtests (
    id TEXT PRIMARY KEY,
    strategy_id TEXT NOT NULL,
    start_date DATE,
    end_date DATE,
    initial_capital REAL,
    final_equity REAL,
    total_return REAL,
    sharpe_ratio REAL,
    max_drawdown REAL,
    win_rate REAL,
    total_trades INTEGER,
    results_json JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Real-time signals
CREATE TABLE trading_signals (
    id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    direction TEXT NOT NULL,
    strength REAL,
    confidence REAL,
    entry_price REAL,
    stop_loss REAL,
    take_profit REAL,
    rationale JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expired_at TIMESTAMP,
    status TEXT DEFAULT 'active'
);
```

---

## 🚀 IMPLEMENTATION PLAN

### Phase 1: Core Infrastructure (Week 1)
1. Set up database schema
2. Build base scraper architecture with Playwright
3. Implement rate limiting and anti-detection
4. Create sentiment analysis engine with OpenRouter

### Phase 2: Quantitative Analysis (Week 2)
1. Implement all technical indicators
2. Build alpha factor calculation engine
3. Create risk metrics calculations
4. Develop correlation analysis

### Phase 3: API Development (Week 2-3)
1. Build all REST endpoints
2. Implement WebSocket servers
3. Create authentication middleware
4. Add caching layer (Redis)

### Phase 4: Scrapers (Week 3)
1. Nepse Samachar scraper
2. Mero Lagani scraper
3. Share Sansar scraper
4. NepInsights scraper
5. NepseBajar scraper
6. NepseAlpha scraper
7. Nepali Paisa scraper

### Phase 5: Strategy Engine (Week 4)
1. Build strategy parser
2. Implement backtesting engine
3. Create optimization algorithms
4. Add live signal generation

### Phase 6: Testing & Deployment (Week 4-5)
1. Comprehensive testing
2. Performance optimization
3. Documentation
4. Deployment setup

---

## 💡 USAGE EXAMPLES

### Get Trading Signals
```bash
curl -X GET "http://localhost:8000/api/v1/quant/alpha-factors?symbols=NABIL,SCB,NIFRA" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Backtest a Strategy
```bash
curl -X POST "http://localhost:8000/api/v1/strategy/backtest" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "strategy_id": "strat-001",
    "date_range": {"from": "2023-01-01", "to": "2024-02-11"},
    "initial_capital": 1000000
  }'
```

### Real-time WebSocket Connection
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
  console.log('Market update:', data);
};
```

---

## 📈 SUCCESS METRICS

This platform aims to provide institutional-grade quantitative analysis with:
- **85%+ directional accuracy** on 7-day price predictions
- **Sharpe ratio > 1.5** for multi-factor strategies
- **Real-time sentiment** processing within 30 seconds of article publication
- **Sub-100ms API response times** for all endpoints
- **99.9% uptime** during market hours

---

**Ready to implement! 🚀**

Which component would you like me to start building first?
1. Multi-site scraper infrastructure
2. Quantitative analysis engine
3. REST API endpoints
4. Sentiment analysis with OpenRouter
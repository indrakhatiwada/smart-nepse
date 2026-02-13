"""
Quantitative Analysis Engine
Provides institutional-grade financial analysis including:
- Multi-factor alpha models
- Technical indicators
- Risk metrics (VaR, CVaR, etc.)
- Market microstructure analysis
- Factor exposure and correlation analysis
"""
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
from scipy import stats
import logging

logger = logging.getLogger(__name__)


@dataclass
class PriceData:
    """Standardized price data structure"""
    symbol: str
    timestamps: List[datetime]
    open_prices: List[float]
    high_prices: List[float]
    low_prices: List[float]
    close_prices: List[float]
    volumes: List[int]
    
    def to_dataframe(self) -> pd.DataFrame:
        """Convert to pandas DataFrame"""
        return pd.DataFrame({
            'timestamp': self.timestamps,
            'open': self.open_prices,
            'high': self.high_prices,
            'low': self.low_prices,
            'close': self.close_prices,
            'volume': self.volumes,
        }).set_index('timestamp')


class TechnicalIndicators:
    """Calculate technical indicators for stock analysis"""
    
    @staticmethod
    def rsi(prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate Relative Strength Index"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    @staticmethod
    def macd(prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate MACD (Moving Average Convergence Divergence)"""
        exp1 = prices.ewm(span=fast, adjust=False).mean()
        exp2 = prices.ewm(span=slow, adjust=False).mean()
        macd_line = exp1 - exp2
        signal_line = macd_line.ewm(span=signal, adjust=False).mean()
        histogram = macd_line - signal_line
        return macd_line, signal_line, histogram
    
    @staticmethod
    def bollinger_bands(prices: pd.Series, period: int = 20, std_dev: int = 2) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate Bollinger Bands"""
        middle = prices.rolling(window=period).mean()
        std = prices.rolling(window=period).std()
        upper = middle + (std * std_dev)
        lower = middle - (std * std_dev)
        return upper, middle, lower
    
    @staticmethod
    def stochastic(high: pd.Series, low: pd.Series, close: pd.Series, 
                   k_period: int = 14, d_period: int = 3) -> Tuple[pd.Series, pd.Series]:
        """Calculate Stochastic Oscillator"""
        lowest_low = low.rolling(window=k_period).min()
        highest_high = high.rolling(window=k_period).max()
        k = 100 * ((close - lowest_low) / (highest_high - lowest_low))
        d = k.rolling(window=d_period).mean()
        return k, d
    
    @staticmethod
    def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """Calculate Average True Range"""
        high_low = high - low
        high_close = np.abs(high - close.shift())
        low_close = np.abs(low - close.shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)
        atr = true_range.rolling(period).mean()
        return atr
    
    @staticmethod
    def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
        """Calculate On Balance Volume"""
        obv = (np.sign(close.diff()) * volume).cumsum()
        return obv
    
    @staticmethod
    def calculate_all(df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate all technical indicators"""
        close = df['close']
        high = df['high']
        low = df['low']
        volume = df['volume']
        
        # RSI
        rsi_14 = TechnicalIndicators.rsi(close, 14)
        rsi_7 = TechnicalIndicators.rsi(close, 7)
        
        # MACD
        macd_line, signal_line, histogram = TechnicalIndicators.macd(close)
        
        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = TechnicalIndicators.bollinger_bands(close)
        bb_position = (close - bb_lower) / (bb_upper - bb_lower)
        bb_squeeze = (bb_upper - bb_lower) / bb_middle < 0.05
        
        # Moving Averages
        sma_20 = close.rolling(20).mean()
        sma_50 = close.rolling(50).mean()
        sma_200 = close.rolling(200).mean()
        ema_12 = close.ewm(span=12).mean()
        ema_26 = close.ewm(span=26).mean()
        
        # Stochastic
        stoch_k, stoch_d = TechnicalIndicators.stochastic(high, low, close)
        
        # OBV
        obv = TechnicalIndicators.obv(close, volume)
        
        # Composite Momentum Signal
        momentum_score = TechnicalIndicators._calculate_momentum_score(
            rsi_14.iloc[-1], macd_line.iloc[-1], signal_line.iloc[-1],
            close.iloc[-1], sma_20.iloc[-1], sma_50.iloc[-1]
        )
        
        signal = TechnicalIndicators._classify_signal(momentum_score)
        
        return {
            'rsi_14': rsi_14.iloc[-1] if not pd.isna(rsi_14.iloc[-1]) else None,
            'rsi_7': rsi_7.iloc[-1] if not pd.isna(rsi_7.iloc[-1]) else None,
            'macd_line': macd_line.iloc[-1] if not pd.isna(macd_line.iloc[-1]) else None,
            'macd_signal': signal_line.iloc[-1] if not pd.isna(signal_line.iloc[-1]) else None,
            'macd_histogram': histogram.iloc[-1] if not pd.isna(histogram.iloc[-1]) else None,
            'bb_upper': bb_upper.iloc[-1] if not pd.isna(bb_upper.iloc[-1]) else None,
            'bb_middle': bb_middle.iloc[-1] if not pd.isna(bb_middle.iloc[-1]) else None,
            'bb_lower': bb_lower.iloc[-1] if not pd.isna(bb_lower.iloc[-1]) else None,
            'bb_position': bb_position.iloc[-1] if not pd.isna(bb_position.iloc[-1]) else None,
            'bb_squeeze': bool(bb_squeeze.iloc[-1]) if not pd.isna(bb_squeeze.iloc[-1]) else False,
            'sma_20': sma_20.iloc[-1] if not pd.isna(sma_20.iloc[-1]) else None,
            'sma_50': sma_50.iloc[-1] if not pd.isna(sma_50.iloc[-1]) else None,
            'sma_200': sma_200.iloc[-1] if not pd.isna(sma_200.iloc[-1]) else None,
            'ema_12': ema_12.iloc[-1] if not pd.isna(ema_12.iloc[-1]) else None,
            'ema_26': ema_26.iloc[-1] if not pd.isna(ema_26.iloc[-1]) else None,
            'stoch_k': stoch_k.iloc[-1] if not pd.isna(stoch_k.iloc[-1]) else None,
            'stoch_d': stoch_d.iloc[-1] if not pd.isna(stoch_d.iloc[-1]) else None,
            'obv': obv.iloc[-1] if not pd.isna(obv.iloc[-1]) else None,
            'composite_momentum': momentum_score,
            'signal': signal['signal'],
            'signal_confidence': signal['confidence'],
        }
    
    @staticmethod
    def _calculate_momentum_score(rsi: float, macd: float, macd_signal: float,
                                   price: float, sma20: float, sma50: float) -> float:
        """Calculate composite momentum score"""
        score = 0.0
        
        # RSI contribution
        if rsi > 70:
            score += 0.2
        elif rsi > 50:
            score += 0.1
        elif rsi < 30:
            score -= 0.2
        elif rsi < 50:
            score -= 0.1
        
        # MACD contribution
        if macd > macd_signal:
            score += 0.2
        else:
            score -= 0.2
        
        # Price vs Moving Averages
        if price > sma20 > sma50:
            score += 0.3
        elif price < sma20 < sma50:
            score -= 0.3
        elif price > sma20:
            score += 0.1
        elif price < sma20:
            score -= 0.1
        
        return round(score, 2)
    
    @staticmethod
    def _classify_signal(momentum_score: float) -> Dict[str, Any]:
        """Classify momentum score into signal"""
        if momentum_score >= 0.5:
            return {'signal': 'strong_buy', 'confidence': min(momentum_score * 1.5, 1.0)}
        elif momentum_score >= 0.2:
            return {'signal': 'buy', 'confidence': momentum_score * 2}
        elif momentum_score <= -0.5:
            return {'signal': 'strong_sell', 'confidence': min(abs(momentum_score) * 1.5, 1.0)}
        elif momentum_score <= -0.2:
            return {'signal': 'sell', 'confidence': abs(momentum_score) * 2}
        else:
            return {'signal': 'neutral', 'confidence': 0.5}


class RiskMetricsCalculator:
    """Calculate risk metrics and VaR"""
    
    @staticmethod
    def calculate_returns(prices: pd.Series) -> pd.Series:
        """Calculate log returns"""
        return np.log(prices / prices.shift(1)).dropna()
    
    @staticmethod
    def volatility(returns: pd.Series, annualize: bool = True) -> float:
        """Calculate volatility"""
        vol = returns.std()
        if annualize:
            vol *= np.sqrt(252)  # Annualize assuming 252 trading days
        return vol
    
    @staticmethod
    def garman_klass_volatility(high: pd.Series, low: pd.Series, 
                                 open_price: pd.Series, close: pd.Series) -> float:
        """Calculate Garman-Klass volatility (more efficient)"""
        log_hl = np.log(high / low) ** 2
        log_co = np.log(close / open_price) ** 2
        
        gk = 0.5 * log_hl - (2 * np.log(2) - 1) * log_co
        return np.sqrt(gk.mean() * 252)  # Annualized
    
    @staticmethod
    def parkinson_volatility(high: pd.Series, low: pd.Series) -> float:
        """Calculate Parkinson volatility (uses high-low range)"""
        log_hl = np.log(high / low) ** 2
        return np.sqrt(log_hl.mean() * 252 / (4 * np.log(2)))
    
    @staticmethod
    def var_parametric(returns: pd.Series, confidence: float = 0.95) -> float:
        """Calculate parametric VaR (Value at Risk)"""
        mean = returns.mean()
        std = returns.std()
        z_score = stats.norm.ppf(1 - confidence)
        var = mean + z_score * std
        return var
    
    @staticmethod
    def var_historical(returns: pd.Series, confidence: float = 0.95) -> float:
        """Calculate historical VaR"""
        return np.percentile(returns, (1 - confidence) * 100)
    
    @staticmethod
    def var_monte_carlo(returns: pd.Series, confidence: float = 0.95, 
                        simulations: int = 10000) -> float:
        """Calculate Monte Carlo VaR"""
        mean = returns.mean()
        std = returns.std()
        simulated_returns = np.random.normal(mean, std, simulations)
        return np.percentile(simulated_returns, (1 - confidence) * 100)
    
    @staticmethod
    def cvar(returns: pd.Series, var: float) -> float:
        """Calculate CVaR (Conditional VaR / Expected Shortfall)"""
        return returns[returns <= var].mean()
    
    @staticmethod
    def max_drawdown(prices: pd.Series) -> float:
        """Calculate maximum drawdown"""
        peak = prices.expanding().max()
        drawdown = (prices - peak) / peak
        return drawdown.min()
    
    @staticmethod
    def drawdown_series(prices: pd.Series) -> pd.Series:
        """Calculate drawdown series"""
        peak = prices.expanding().max()
        drawdown = (prices - peak) / peak
        return drawdown
    
    @staticmethod
    def beta(returns: pd.Series, market_returns: pd.Series) -> float:
        """Calculate beta relative to market"""
        covariance = returns.cov(market_returns)
        market_variance = market_returns.var()
        return covariance / market_variance if market_variance != 0 else 0
    
    @staticmethod
    def calculate_all(prices: pd.DataFrame, market_prices: Optional[pd.Series] = None) -> Dict[str, Any]:
        """Calculate all risk metrics"""
        close = prices['close']
        returns = RiskMetricsCalculator.calculate_returns(close)
        
        if len(returns) < 30:
            logger.warning("Insufficient data for risk calculations")
            return {}
        
        # Volatility metrics
        daily_vol = returns.std()
        annual_vol = RiskMetricsCalculator.volatility(returns, annualize=True)
        
        if 'high' in prices.columns and 'low' in prices.columns:
            gk_vol = RiskMetricsCalculator.garman_klass_volatility(
                prices['high'], prices['low'], prices['open'], prices['close']
            )
            parkinson_vol = RiskMetricsCalculator.parkinson_volatility(
                prices['high'], prices['low']
            )
        else:
            gk_vol = parkinson_vol = annual_vol
        
        # VaR calculations
        var_95_param = RiskMetricsCalculator.var_parametric(returns, 0.95)
        var_99_param = RiskMetricsCalculator.var_parametric(returns, 0.99)
        var_95_hist = RiskMetricsCalculator.var_historical(returns, 0.95)
        var_99_hist = RiskMetricsCalculator.var_historical(returns, 0.99)
        var_95_mc = RiskMetricsCalculator.var_monte_carlo(returns, 0.95)
        
        # CVaR
        cvar_95_param = RiskMetricsCalculator.cvar(returns, var_95_param)
        cvar_95_hist = RiskMetricsCalculator.cvar(returns, var_95_hist)
        
        # Drawdown
        max_dd = RiskMetricsCalculator.max_drawdown(close)
        dd_series = RiskMetricsCalculator.drawdown_series(close)
        current_dd = dd_series.iloc[-1]
        avg_dd = dd_series[dd_series < 0].mean()
        
        # Tail risk
        skewness = returns.skew()
        kurtosis = returns.kurtosis()
        
        # Jarque-Bera test for normality
        jb_stat = len(returns) * (skewness**2 / 6 + kurtosis**2 / 24)
        jb_pvalue = 1 - stats.chi2.cdf(jb_stat, 2)
        
        # Beta and correlation
        beta = 1.0
        r_squared = 0.0
        if market_prices is not None:
            market_returns = RiskMetricsCalculator.calculate_returns(market_prices)
            beta = RiskMetricsCalculator.beta(returns, market_returns)
            r_squared = returns.corr(market_returns) ** 2
        
        # Adjusted beta (Blume's adjustment)
        adjusted_beta = (2/3) * beta + (1/3) * 1.0
        
        # Risk-adjusted returns (need to calculate total return first)
        total_return = (close.iloc[-1] / close.iloc[0]) - 1
        trading_days = len(returns)
        annual_return = (1 + total_return) ** (252 / trading_days) - 1
        
        sharpe = (annual_return - 0.04) / annual_vol if annual_vol > 0 else 0  # Assuming 4% risk-free
        
        # Sortino ratio (downside deviation)
        downside_returns = returns[returns < 0]
        downside_dev = downside_returns.std() * np.sqrt(252) if len(downside_returns) > 0 else 0
        sortino = (annual_return - 0.04) / downside_dev if downside_dev > 0 else 0
        
        calmar = annual_return / abs(max_dd) if max_dd != 0 else 0
        treynor = (annual_return - 0.04) / beta if beta != 0 else 0
        
        return {
            'volatility_daily': round(daily_vol, 6),
            'volatility_annual': round(annual_vol, 4),
            'garman_klass_vol': round(gk_vol, 4),
            'parkinson_vol': round(parkinson_vol, 4),
            'var_parametric_95': round(var_95_param, 4),
            'var_parametric_99': round(var_99_param, 4),
            'var_historical_95': round(var_95_hist, 4),
            'var_historical_99': round(var_99_hist, 4),
            'var_monte_carlo_95': round(var_95_mc, 4),
            'cvar_parametric_95': round(cvar_95_param, 4),
            'cvar_historical_95': round(cvar_95_hist, 4),
            'current_drawdown': round(current_dd, 4),
            'max_drawdown': round(max_dd, 4),
            'avg_drawdown': round(avg_dd, 4),
            'skewness': round(skewness, 4),
            'kurtosis': round(kurtosis, 4),
            'jarque_bera_pvalue': round(jb_pvalue, 4),
            'extreme_loss_prob': round(len(returns[returns < var_95_hist]) / len(returns), 4),
            'market_beta': round(beta, 4),
            'adjusted_beta': round(adjusted_beta, 4),
            'r_squared': round(r_squared, 4),
            'sharpe_ratio': round(sharpe, 4),
            'sortino_ratio': round(sortino, 4),
            'calmar_ratio': round(calmar, 4),
            'treynor_ratio': round(treynor, 4),
        }


class AlphaFactorCalculator:
    """Calculate multi-factor alpha scores"""
    
    @staticmethod
    def momentum(prices: pd.Series, lookback: int = 252) -> float:
        """Calculate price momentum"""
        if len(prices) < lookback:
            return 0.0
        return (prices.iloc[-1] / prices.iloc[-lookback]) - 1
    
    @staticmethod
    def value_score(pe_ratio: float, pb_ratio: float, ps_ratio: float,
                    dividend_yield: float, sector_pe: float) -> float:
        """Calculate composite value score"""
        score = 0.0
        
        # Lower P/E is better (value)
        if pe_ratio > 0:
            score += max(0, 1 - (pe_ratio / sector_pe if sector_pe > 0 else 1))
        
        # Lower P/B is better
        if pb_ratio > 0:
            score += max(0, 1 - min(pb_ratio / 3, 1))
        
        # Higher dividend yield is better
        score += min(dividend_yield * 10, 1)  # Cap at 10% yield
        
        return score / 3  # Normalize to 0-1
    
    @staticmethod
    def quality_score(roe: float, roa: float, debt_to_equity: float,
                      earnings_quality: float) -> float:
        """Calculate composite quality score"""
        score = 0.0
        
        # Higher ROE is better
        score += min(roe / 0.20, 1)  # Cap at 20% ROE
        
        # Higher ROA is better
        score += min(roa / 0.10, 1)  # Cap at 10% ROA
        
        # Lower debt/equity is better
        score += max(0, 1 - min(debt_to_equity / 2, 1))
        
        # Higher earnings quality is better
        score += earnings_quality
        
        return score / 4
    
    @staticmethod
    def growth_score(revenue_growth: float, earnings_growth: float,
                     revenue_cagr: float, earnings_cagr: float) -> float:
        """Calculate composite growth score"""
        score = 0.0
        
        # Recent growth
        score += min(max(revenue_growth, 0) / 0.30, 1)
        score += min(max(earnings_growth, 0) / 0.30, 1)
        
        # Long-term CAGR
        score += min(max(revenue_cagr, 0) / 0.25, 1)
        score += min(max(earnings_cagr, 0) / 0.25, 1)
        
        return score / 4
    
    @staticmethod
    def sentiment_score(news_sentiment: float, sentiment_momentum: float,
                        sentiment_volatility: float) -> float:
        """Calculate composite sentiment score"""
        score = 0.0
        
        # Current sentiment
        score += (news_sentiment + 1) / 2  # Normalize -1,1 to 0,1
        
        # Momentum of sentiment
        score += (sentiment_momentum + 0.5)  # Assuming -0.5 to 0.5 range
        
        # Lower volatility is better (more consistent sentiment)
        score += max(0, 1 - sentiment_volatility * 5)
        
        return score / 3
    
    @staticmethod
    def calculate_multi_factor_score(momentum: float, value: float, quality: float,
                                     growth: float, sentiment: float,
                                     weights: Dict[str, float] = None) -> float:
        """Calculate weighted multi-factor score"""
        if weights is None:
            weights = {
                'momentum': 0.25,
                'value': 0.20,
                'quality': 0.20,
                'growth': 0.20,
                'sentiment': 0.15,
            }
        
        score = (
            momentum * weights['momentum'] +
            value * weights['value'] +
            quality * weights['quality'] +
            growth * weights['growth'] +
            sentiment * weights['sentiment']
        )
        
        return score


class QuantitativeAnalyzer:
    """Main class for quantitative analysis"""
    
    def __init__(self):
        self.technical = TechnicalIndicators()
        self.risk = RiskMetricsCalculator()
        self.alpha = AlphaFactorCalculator()
    
    def analyze_stock(self, price_data: PriceData, 
                     fundamentals: Optional[Dict] = None,
                     sentiment_data: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Comprehensive stock analysis
        
        Args:
            price_data: Historical price data
            fundamentals: Fundamental data (PE, PB, ROE, etc.)
            sentiment_data: Sentiment analysis data
            
        Returns:
            Complete quantitative analysis
        """
        df = price_data.to_dataframe()
        
        if len(df) < 50:
            logger.warning(f"Insufficient data for {price_data.symbol}")
            return {'error': 'Insufficient price data'}
        
        # Technical analysis
        technical_indicators = self.technical.calculate_all(df)
        
        # Risk metrics
        risk_metrics = self.risk.calculate_all(df)
        
        # Alpha factors
        momentum_12m = self.alpha.momentum(df['close'], 252)
        momentum_6m = self.alpha.momentum(df['close'], 126)
        momentum_3m = self.alpha.momentum(df['close'], 63)
        momentum_1m = self.alpha.momentum(df['close'], 21)
        
        momentum_composite = (momentum_12m * 0.4 + momentum_6m * 0.3 + 
                             momentum_3m * 0.2 + momentum_1m * 0.1)
        
        # Calculate other factors if data available
        value_score = 0.5
        quality_score = 0.5
        growth_score = 0.5
        sentiment_score = 0.5
        
        if fundamentals:
            value_score = self.alpha.value_score(
                fundamentals.get('pe_ratio', 15),
                fundamentals.get('pb_ratio', 2),
                fundamentals.get('ps_ratio', 3),
                fundamentals.get('dividend_yield', 0.03),
                fundamentals.get('sector_pe', 15)
            )
            quality_score = self.alpha.quality_score(
                fundamentals.get('roe', 0.12),
                fundamentals.get('roa', 0.08),
                fundamentals.get('debt_to_equity', 0.5),
                fundamentals.get('earnings_quality', 0.7)
            )
            growth_score = self.alpha.growth_score(
                fundamentals.get('revenue_growth', 0.15),
                fundamentals.get('earnings_growth', 0.18),
                fundamentals.get('revenue_cagr_3y', 0.12),
                fundamentals.get('earnings_cagr_3y', 0.15)
            )
        
        if sentiment_data:
            sentiment_score = self.alpha.sentiment_score(
                sentiment_data.get('score', 0),
                sentiment_data.get('momentum', 0),
                sentiment_data.get('volatility', 0.3)
            )
        
        total_score = self.alpha.calculate_multi_factor_score(
            momentum_composite, value_score, quality_score, growth_score, sentiment_score
        )
        
        return {
            'symbol': price_data.symbol,
            'analysis_date': datetime.utcnow().isoformat(),
            'data_points': len(df),
            'technical_indicators': technical_indicators,
            'risk_metrics': risk_metrics,
            'alpha_factors': {
                'momentum_12m': round(momentum_12m, 4),
                'momentum_6m': round(momentum_6m, 4),
                'momentum_3m': round(momentum_3m, 4),
                'momentum_1m': round(momentum_1m, 4),
                'momentum_composite': round(momentum_composite, 4),
                'value_score': round(value_score, 4),
                'quality_score': round(quality_score, 4),
                'growth_score': round(growth_score, 4),
                'sentiment_score': round(sentiment_score, 4),
                'total_score': round(total_score, 4),
            },
            'signals': {
                'technical': technical_indicators.get('signal'),
                'momentum': 'bullish' if momentum_composite > 0.1 else 'bearish' if momentum_composite < -0.1 else 'neutral',
                'composite': 'buy' if total_score > 0.6 else 'sell' if total_score < 0.4 else 'hold',
            },
            'expected_return_annual': round(total_score * 0.20, 4),  # Simplified model
        }


# Utility functions for quick analysis
def calculate_correlation_matrix(returns_df: pd.DataFrame) -> pd.DataFrame:
    """Calculate correlation matrix for multiple assets"""
    return returns_df.corr()


def calculate_portfolio_metrics(weights: Dict[str, float], 
                                returns_df: pd.DataFrame) -> Dict[str, float]:
    """Calculate portfolio-level risk metrics"""
    weight_array = np.array([weights.get(col, 0) for col in returns_df.columns])
    
    portfolio_return = np.sum(returns_df.mean() * weight_array) * 252
    portfolio_vol = np.sqrt(np.dot(weight_array.T, np.dot(returns_df.cov() * 252, weight_array)))
    
    return {
        'expected_return': round(portfolio_return, 4),
        'volatility': round(portfolio_vol, 4),
        'sharpe_ratio': round((portfolio_return - 0.04) / portfolio_vol, 4) if portfolio_vol > 0 else 0,
    }
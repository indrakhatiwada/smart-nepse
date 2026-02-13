"""
Sentiment Analysis Engine with OpenRouter Integration
Provides quantitative sentiment analysis using multiple LLM models
"""
import os
import json
import asyncio
import aiohttp
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class SentimentAnalyzer:
    """Advanced sentiment analysis using OpenRouter API"""
    
    OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
    
    # Available models on OpenRouter
    MODELS = {
        'gpt-4o': 'openai/gpt-4o',
        'gpt-4o-mini': 'openai/gpt-4o-mini',
        'claude-3.5-sonnet': 'anthropic/claude-3.5-sonnet',
        'claude-3-haiku': 'anthropic/claude-3-haiku',
        'llama-3.1-70b': 'meta-llama/llama-3.1-70b-instruct',
        'llama-3.1-8b': 'meta-llama/llama-3.1-8b-instruct',
        'gemini-pro': 'google/gemini-pro',
        'deepseek-chat': 'deepseek/deepseek-chat',
    }
    
    # NEPSE stock symbols for entity extraction
    NEPSE_SYMBOLS = [
        'NABIL', 'SCB', 'HBL', 'NICA', 'EBL', 'NIB', 'SBI', 'SANIMA', 'PCBL',
        'ADBL', 'CZBIL', 'KBL', 'LBL', 'MEGA', 'NBL', 'PRVU', 'RBB', 'SBL',
        'SHINE', 'SRBL', 'NIFRA', 'NRN', 'HIDCL', 'NHPC', 'UPPER', 'API',
        'BPCL', 'CHCL', 'DHPL', 'GHL', 'GLH', 'HPPL', 'KKHC', 'MBJC', 'MHL',
        'MHLB', 'NHDL', 'RADHI', 'RHPL', 'SHEL', 'SHPC', 'SJCL', 'SSHL',
        'UNHPL', 'NGPL', 'BPC', 'HHL', 'NFS', 'NLO', 'NMB', 'NRIC', 'PRIN',
        'RURU', 'SHIVM', 'SIL', 'SINDHU', 'SMATA', 'SONA', 'UNL',
    ]
    
    def __init__(self, api_key: Optional[str] = None, model: str = 'gpt-4o-mini'):
        self.api_key = api_key or os.getenv('OPENROUTER_API_KEY')
        self.model = self.MODELS.get(model, model)
        self.session: Optional[aiohttp.ClientSession] = None
        
    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
    
    def _create_sentiment_prompt(self, title: str, content: str) -> str:
        """Create structured prompt for sentiment analysis"""
        return f"""Analyze the following financial news article about NEPSE (Nepal Stock Exchange) and provide detailed sentiment analysis.

TITLE: {title}

CONTENT: {content[:3000]}  # Truncate to avoid token limits

Please analyze this article and provide a JSON response with the following structure:

{{
    "sentiment_score": <float between -1.0 (very bearish) and 1.0 (very bullish)>,
    "sentiment_class": "<bullish|bearish|neutral>",
    "confidence": <float between 0 and 1>,
    "urgency": "<low|medium|high|breaking>",
    "impact_prediction": "<low|medium|high>",
    "emotions": {{
        "optimism": <float 0-1>,
        "fear": <float 0-1>,
        "uncertainty": <float 0-1>,
        "excitement": <float 0-1>,
        "concern": <float 0-1>
    }},
    "keywords": [
        {{"word": "<keyword>", "weight": <float 0-1>, "sentiment": "<positive|negative|neutral>"}}
    ],
    "entities": [
        {{"name": "<company/stock name>", "symbol": "<stock symbol if known>", "type": "<company|person|sector|indicator>", "sentiment": "<bullish|bearish|neutral>", "mentions": <int>}}
    ],
    "summary": "<2-3 sentence summary of the article>",
    "key_insights": [
        "<insight 1>",
        "<insight 2>"
    ],
    "quantitative_predictions": {{
        "implied_price_change_7d": <float percentage like 0.05 for 5%>,
        "implied_price_change_30d": <float percentage>,
        "probability_price_increase": <float 0-1>,
        "confidence_interval_low": <float percentage>,
        "confidence_interval_high": <float percentage>
    }},
    "market_signals": [
        "<signal description>"
    ],
    "risk_factors": [
        "<risk description>"
    ]
}}

Provide ONLY the JSON response, no additional text."""

    async def analyze_article(self, title: str, content: str, 
                              article_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Analyze a single article for sentiment
        
        Returns:
            Dict containing comprehensive sentiment analysis
        """
        if not self.api_key:
            logger.error("❌ OpenRouter API key not configured")
            return self._get_fallback_analysis(title, content)
        
        prompt = self._create_sentiment_prompt(title, content)
        
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
            'HTTP-Referer': 'https://nepse-analysis.local',
            'X-Title': 'NEPSE Sentiment Analysis',
        }
        
        payload = {
            'model': self.model,
            'messages': [
                {'role': 'system', 'content': 'You are a financial analyst specializing in NEPSE (Nepal Stock Exchange). Provide accurate sentiment analysis for financial news.'},
                {'role': 'user', 'content': prompt}
            ],
            'temperature': 0.1,  # Low temperature for consistency
            'max_tokens': 2000,
            'response_format': {'type': 'json_object'}
        }
        
        try:
            start_time = datetime.utcnow()
            
            async with self.session.post(
                self.OPENROUTER_API_URL,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=60)
            ) as response:
                
                processing_time = (datetime.utcnow() - start_time).total_seconds() * 1000
                
                if response.status == 200:
                    data = await response.json()
                    content = data['choices'][0]['message']['content']
                    
                    # Parse JSON response
                    try:
                        analysis = json.loads(content)
                    except json.JSONDecodeError:
                        # Try to extract JSON from markdown
                        import re
                        json_match = re.search(r'```json\n(.*?)\n```', content, re.DOTALL)
                        if json_match:
                            analysis = json.loads(json_match.group(1))
                        else:
                            raise
                    
                    # Add metadata
                    analysis['model'] = self.model
                    analysis['analyzed_at'] = datetime.utcnow().isoformat()
                    analysis['processing_time_ms'] = int(processing_time)
                    analysis['article_id'] = article_id
                    
                    # Extract primary symbol if mentioned
                    analysis['primary_symbol'] = self._extract_primary_symbol(
                        title, content, analysis.get('entities', [])
                    )
                    
                    logger.info(f"✅ Analyzed article in {processing_time:.0f}ms")
                    return analysis
                    
                else:
                    error_text = await response.text()
                    logger.error(f"❌ OpenRouter API error: {response.status} - {error_text}")
                    return self._get_fallback_analysis(title, content)
                    
        except Exception as e:
            logger.error(f"❌ Error analyzing article: {e}")
            return self._get_fallback_analysis(title, content)
    
    async def analyze_batch(self, articles: List[Dict[str, Any]], 
                           max_concurrent: int = 5) -> List[Dict[str, Any]]:
        """
        Analyze multiple articles in parallel
        
        Args:
            articles: List of article dicts with 'title', 'content', 'id'
            max_concurrent: Maximum concurrent API calls
            
        Returns:
            List of analysis results
        """
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def analyze_with_limit(article):
            async with semaphore:
                return await self.analyze_article(
                    article['title'],
                    article['content'],
                    article.get('id')
                )
        
        tasks = [analyze_with_limit(article) for article in articles]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions
        valid_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"❌ Error analyzing article {articles[i].get('id')}: {result}")
                # Add fallback analysis
                valid_results.append(self._get_fallback_analysis(
                    articles[i]['title'], articles[i]['content']
                ))
            else:
                valid_results.append(result)
        
        return valid_results
    
    def _extract_primary_symbol(self, title: str, content: str, 
                                entities: List[Dict]) -> Optional[str]:
        """Extract the primary stock symbol mentioned in the article"""
        text = (title + " " + content).upper()
        
        # Check entities first
        for entity in entities:
            symbol = entity.get('symbol')
            if symbol and symbol.upper() in self.NEPSE_SYMBOLS:
                return symbol.upper()
        
        # Check title for symbols
        for symbol in self.NEPSE_SYMBOLS:
            if symbol in title.upper():
                return symbol
        
        # Check content for most frequent symbol
        symbol_counts = {}
        for symbol in self.NEPSE_SYMBOLS:
            count = text.count(symbol)
            if count > 0:
                symbol_counts[symbol] = count
        
        if symbol_counts:
            return max(symbol_counts.items(), key=lambda x: x[1])[0]
        
        return None
    
    def _get_fallback_analysis(self, title: str, content: str) -> Dict[str, Any]:
        """Provide basic fallback analysis when API fails"""
        text = (title + " " + content).lower()
        
        # Simple keyword-based sentiment
        positive_words = ['profit', 'growth', 'increase', 'rise', 'gain', 'up', 'high', 
                         'positive', 'strong', 'bullish', 'dividend', 'bonus', 'good']
        negative_words = ['loss', 'decrease', 'fall', 'drop', 'down', 'low', 'negative',
                         'weak', 'bearish', 'bad', 'crisis', 'risk', 'concern']
        
        pos_count = sum(1 for word in positive_words if word in text)
        neg_count = sum(1 for word in negative_words if word in text)
        
        if pos_count > neg_count:
            sentiment_score = min(0.3 + (pos_count - neg_count) * 0.1, 0.8)
            sentiment_class = 'bullish'
        elif neg_count > pos_count:
            sentiment_score = max(-0.3 - (neg_count - pos_count) * 0.1, -0.8)
            sentiment_class = 'bearish'
        else:
            sentiment_score = 0.0
            sentiment_class = 'neutral'
        
        # Extract entities
        entities = []
        text_upper = (title + " " + content).upper()
        for symbol in self.NEPSE_SYMBOLS:
            if symbol in text_upper:
                entities.append({
                    'name': symbol,
                    'symbol': symbol,
                    'type': 'company',
                    'sentiment': sentiment_class,
                    'mentions': text_upper.count(symbol)
                })
        
        return {
            'sentiment_score': round(sentiment_score, 2),
            'sentiment_class': sentiment_class,
            'confidence': 0.4,
            'urgency': 'medium',
            'impact_prediction': 'medium',
            'emotions': {
                'optimism': 0.5 if sentiment_score > 0 else 0.3,
                'fear': 0.3 if sentiment_score < 0 else 0.2,
                'uncertainty': 0.3,
                'excitement': 0.2 if sentiment_score > 0.5 else 0.1,
                'concern': 0.3 if sentiment_score < -0.5 else 0.2,
            },
            'keywords': [],
            'entities': entities[:5],  # Top 5 entities
            'summary': content[:200] + "..." if len(content) > 200 else content,
            'key_insights': ['Fallback analysis - API unavailable'],
            'quantitative_predictions': {
                'implied_price_change_7d': sentiment_score * 0.05,
                'implied_price_change_30d': sentiment_score * 0.08,
                'probability_price_increase': 0.5 + sentiment_score * 0.3,
                'confidence_interval_low': -0.05,
                'confidence_interval_high': 0.05,
            },
            'market_signals': [],
            'risk_factors': [],
            'model': 'fallback',
            'analyzed_at': datetime.utcnow().isoformat(),
            'processing_time_ms': 0,
            'article_id': None,
            'primary_symbol': self._extract_primary_symbol(title, content, entities),
        }


class SentimentAggregator:
    """Aggregate sentiment across multiple articles and time periods"""
    
    @staticmethod
    def calculate_market_sentiment(sentiment_analyses: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculate overall market sentiment from multiple analyses
        
        Args:
            sentiment_analyses: List of sentiment analysis results
            
        Returns:
            Aggregated market sentiment metrics
        """
        if not sentiment_analyses:
            return {
                'overall_score': 0.0,
                'classification': 'neutral',
                'confidence': 0.0,
            }
        
        scores = [s.get('sentiment_score', 0) for s in sentiment_analyses]
        confidences = [s.get('confidence', 0.5) for s in sentiment_analyses]
        
        # Weighted average by confidence
        weighted_scores = [s * c for s, c in zip(scores, confidences)]
        overall_score = sum(weighted_scores) / sum(confidences) if sum(confidences) > 0 else 0
        
        # Classification
        if overall_score > 0.3:
            classification = 'strongly_bullish'
        elif overall_score > 0.1:
            classification = 'bullish'
        elif overall_score < -0.3:
            classification = 'strongly_bearish'
        elif overall_score < -0.1:
            classification = 'bearish'
        else:
            classification = 'neutral'
        
        # Count classifications
        bullish_count = sum(1 for s in scores if s > 0.1)
        bearish_count = sum(1 for s in scores if s < -0.1)
        neutral_count = len(scores) - bullish_count - bearish_count
        
        # Calculate fear/greed index (0-100)
        fear_greed = 50 + (overall_score * 50)
        fear_greed = max(0, min(100, fear_greed))
        
        # Sentiment trend (if we have enough data)
        trend = 'stable'
        if len(scores) >= 10:
            recent = scores[-5:]
            older = scores[:-5]
            if recent and older:
                recent_avg = sum(recent) / len(recent)
                older_avg = sum(older) / len(older)
                if recent_avg > older_avg + 0.1:
                    trend = 'improving'
                elif recent_avg < older_avg - 0.1:
                    trend = 'deteriorating'
        
        return {
            'overall_score': round(overall_score, 3),
            'classification': classification,
            'confidence': round(sum(confidences) / len(confidences), 2),
            'article_count': len(sentiment_analyses),
            'distribution': {
                'bullish': bullish_count,
                'bearish': bearish_count,
                'neutral': neutral_count,
            },
            'bullish_percentage': round(bullish_count / len(scores) * 100, 1),
            'fear_greed_index': round(fear_greed),
            'fear_greed_classification': SentimentAggregator._classify_fear_greed(fear_greed),
            'trend': trend,
            'sentiment_momentum': round(overall_score - (sum(scores[:-1]) / len(scores[:-1]) if len(scores) > 1 else 0), 3),
        }
    
    @staticmethod
    def _classify_fear_greed(index: float) -> str:
        """Classify fear/greed index value"""
        if index >= 75:
            return 'extreme_greed'
        elif index >= 55:
            return 'greed'
        elif index >= 45:
            return 'neutral'
        elif index >= 25:
            return 'fear'
        else:
            return 'extreme_fear'
    
    @staticmethod
    def calculate_stock_sentiment(symbol: str, 
                                   analyses: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate sentiment for a specific stock"""
        # Filter analyses mentioning this symbol
        symbol_analyses = [
            a for a in analyses 
            if a.get('primary_symbol') == symbol or any(
                e.get('symbol') == symbol for e in a.get('entities', [])
            )
        ]
        
        if not symbol_analyses:
            return {
                'symbol': symbol,
                'sentiment_score': 0.0,
                'article_count': 0,
                'data_available': False,
            }
        
        market_sentiment = SentimentAggregator.calculate_market_sentiment(symbol_analyses)
        
        # Calculate sentiment momentum (7-day vs 30-day)
        recent = symbol_analyses[-7:] if len(symbol_analyses) >= 7 else symbol_analyses
        older = symbol_analyses[:-7] if len(symbol_analyses) > 7 else []
        
        momentum = 0.0
        if recent and older:
            recent_avg = sum(r.get('sentiment_score', 0) for r in recent) / len(recent)
            older_avg = sum(o.get('sentiment_score', 0) for o in older) / len(older)
            momentum = recent_avg - older_avg
        
        # Extract key topics
        all_keywords = []
        for analysis in symbol_analyses:
            keywords = analysis.get('keywords', [])
            all_keywords.extend([k.get('word') for k in keywords if k.get('weight', 0) > 0.5])
        
        from collections import Counter
        top_topics = Counter(all_keywords).most_common(10)
        
        # Get price predictions
        predictions = [a.get('quantitative_predictions', {}) for a in symbol_analyses]
        avg_7d = sum(p.get('implied_price_change_7d', 0) for p in predictions) / len(predictions) if predictions else 0
        avg_30d = sum(p.get('implied_price_change_30d', 0) for p in predictions) / len(predictions) if predictions else 0
        avg_prob = sum(p.get('probability_price_increase', 0.5) for p in predictions) / len(predictions) if predictions else 0.5
        
        return {
            'symbol': symbol,
            'company_name': symbol_analyses[0].get('entities', [{}])[0].get('name', symbol),
            **market_sentiment,
            'sentiment_momentum': round(momentum, 3),
            'sentiment_volatility': round(
                (sum((s.get('sentiment_score', 0) - market_sentiment['overall_score']) ** 2 
                     for s in symbol_analyses) / len(symbol_analyses)) ** 0.5, 3
            ) if symbol_analyses else 0,
            'top_topics': [{'topic': t[0], 'frequency': t[1]} for t in top_topics],
            'price_predictions': {
                'expected_return_7d': round(avg_7d, 3),
                'expected_return_30d': round(avg_30d, 3),
                'probability_up': round(avg_prob, 2),
            },
            'recent_articles': [
                {
                    'id': a.get('article_id'),
                    'sentiment': a.get('sentiment_class'),
                    'score': a.get('sentiment_score'),
                    'headline': a.get('summary', '')[:100],
                }
                for a in symbol_analyses[-5:]
            ],
        }


# Utility function for quick analysis
async def quick_sentiment_analysis(title: str, content: str, 
                                   api_key: Optional[str] = None) -> Dict[str, Any]:
    """Quick sentiment analysis for a single article"""
    async with SentimentAnalyzer(api_key=api_key) as analyzer:
        return await analyzer.analyze_article(title, content)
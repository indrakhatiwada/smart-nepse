"""
CacheManager - Manages persistent caching of market data.
Coordinates between in-memory cache and database storage.
"""
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class CacheManager:
    """
    Manages persistent caching of market data.
    Coordinates between in-memory cache and database storage.
    """
    
    # Staleness threshold: data older than 24 hours is considered stale
    STALENESS_THRESHOLD_HOURS = 24
    
    def __init__(self, db_session_factory):
        """
        Initialize the cache manager.
        
        Args:
            db_session_factory: SQLAlchemy session factory for database access
        """
        self.db_session_factory = db_session_factory
        self.logger = logging.getLogger(__name__)
    
    def is_data_stale(self, cached_at: datetime) -> bool:
        """
        Check if cached data is stale (older than 24 hours).
        
        Args:
            cached_at: Timestamp when data was cached
            
        Returns:
            bool: True if data is stale, False otherwise
        """
        if cached_at is None:
            return True
        
        now = datetime.utcnow()
        age = now - cached_at
        return age > timedelta(hours=self.STALENESS_THRESHOLD_HOURS)
    
    def get_cache_stats(self) -> Dict:
        """
        Get statistics about cached data.
        
        Returns:
            Dictionary with cache statistics (count, last_update, etc.)
        """
        db = self.db_session_factory()
        try:
            from backend.models.database import MarketDataCache
            
            # Get total count of cached records
            count = db.query(MarketDataCache).count()
            
            if count == 0:
                return {
                    "cached_data_available": False,
                    "cached_stocks_count": 0,
                    "last_cache_update": None
                }
            
            # Get the most recent cached_at timestamp
            most_recent = db.query(MarketDataCache).order_by(
                MarketDataCache.cached_at.desc()
            ).first()
            
            return {
                "cached_data_available": True,
                "cached_stocks_count": count,
                "last_cache_update": most_recent.cached_at.isoformat() if most_recent else None
            }
            
        except Exception as e:
            self.logger.error(f"Failed to retrieve cache statistics: {e}", exc_info=True)
            return {
                "cached_data_available": False,
                "cached_stocks_count": 0,
                "last_cache_update": None
            }
        finally:
            db.close()
    def get_cached_data(self, symbol: Optional[str] = None) -> list:
        """
        Retrieve cached market data from the database.
        
        Args:
            symbol: Optional symbol to filter by
            
        Returns:
            List of stock data dictionaries with cache metadata
        """
        db = self.db_session_factory()
        try:
            from backend.models.database import MarketDataCache
            
            # Build query
            query = db.query(MarketDataCache)
            
            # Apply symbol filter if provided
            if symbol:
                query = query.filter(MarketDataCache.symbol == symbol)
            
            # Order by cached_at timestamp (most recent first)
            query = query.order_by(MarketDataCache.cached_at.desc())
            
            # Execute query
            records = query.all()
            
            # Handle empty database case
            if not records:
                self.logger.info(f"No cached data found{f' for symbol {symbol}' if symbol else ''}")
                return []
            
            # Transform database records to dictionary format
            result = []
            for record in records:
                result.append({
                    'symbol': record.symbol,
                    'date': record.date.isoformat() if record.date else None,
                    'openPrice': record.open_price,
                    'highPrice': record.high_price,
                    'lowPrice': record.low_price,
                    'closePrice': record.close_price,
                    'totalTradedQuantity': record.volume,
                    'totalTradedValue': record.turnover,
                    'totalTrades': record.trades_count,
                    'cached_at': record.cached_at.isoformat() if record.cached_at else None,
                    'data_source': record.data_source
                })
            
            self.logger.info(f"Retrieved {len(result)} cached records{f' for symbol {symbol}' if symbol else ''}")
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to retrieve cached data: {e}", exc_info=True)
            return []
        finally:
            db.close()
    
    def persist_market_data(self, market_data: list) -> bool:
        """
        Persist market data to the database.

        Args:
            market_data: List of stock data dictionaries from the scraper

        Returns:
            bool: True if persistence succeeded, False otherwise
        """
        if not market_data:
            self.logger.warning("No market data to persist")
            return True

        db = self.db_session_factory()
        try:
            from backend.models.database import MarketDataCache
            from sqlalchemy import and_

            current_date = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            cached_at = datetime.utcnow()

            # Process each stock record
            for stock_data in market_data:
                try:
                    symbol = stock_data.get('symbol')
                    if not symbol:
                        self.logger.warning(f"Skipping record without symbol: {stock_data}")
                        continue

                    # Transform scraper data format to database model format
                    # Use closePrice if available, fallback to lastUpdatedPrice
                    close_price = stock_data.get('closePrice') or stock_data.get('lastUpdatedPrice')

                    # Check if record already exists (upsert logic)
                    existing_record = db.query(MarketDataCache).filter(
                        and_(
                            MarketDataCache.symbol == symbol,
                            MarketDataCache.date == current_date
                        )
                    ).first()

                    if existing_record:
                        # Update existing record
                        existing_record.open_price = stock_data.get('openPrice')
                        existing_record.high_price = stock_data.get('highPrice')
                        existing_record.low_price = stock_data.get('lowPrice')
                        existing_record.close_price = close_price
                        existing_record.volume = stock_data.get('totalTradedQuantity')
                        existing_record.turnover = stock_data.get('totalTradedValue')
                        existing_record.trades_count = stock_data.get('totalTrades')
                        existing_record.cached_at = cached_at
                        existing_record.data_source = "nepse_api"
                    else:
                        # Insert new record
                        cache_record = MarketDataCache(
                            symbol=symbol,
                            date=current_date,
                            open_price=stock_data.get('openPrice'),
                            high_price=stock_data.get('highPrice'),
                            low_price=stock_data.get('lowPrice'),
                            close_price=close_price,
                            volume=stock_data.get('totalTradedQuantity'),
                            turnover=stock_data.get('totalTradedValue'),
                            trades_count=stock_data.get('totalTrades'),
                            cached_at=cached_at,
                            data_source="nepse_api"
                        )
                        db.add(cache_record)

                except Exception as e:
                    self.logger.error(f"Failed to process stock {stock_data.get('symbol', 'UNKNOWN')}: {e}")
                    # Continue processing other records
                    continue

            # Commit all changes atomically
            db.commit()
            self.logger.info(f"Persisted {len(market_data)} stocks to database cache")
            return True

        except Exception as e:
            db.rollback()
            self.logger.error(f"Failed to persist market data to database: {e}", exc_info=True)
            return False
        finally:
            db.close()
    def transform_db_to_api_format(self, db_records: list) -> list:
        """
        Transform database records to API response format.

        Args:
            db_records: List of MarketDataCache model instances

        Returns:
            List of dictionaries matching the API response format
        """
        if not db_records:
            return []

        result = []
        for record in db_records:
            try:
                # Map database fields to API fields
                close_price = record.close_price or 0
                open_price = record.open_price or 0
                high_price = record.high_price or 0
                low_price = record.low_price or 0

                # For cached data, we don't have previousDayClosePrice
                # So we'll use close_price as the previous day close (no change)
                # This is a limitation of cached data
                previous_day_close = close_price

                # Calculate derived fields
                if previous_day_close > 0:
                    change = close_price - previous_day_close
                    change_percent = (change / previous_day_close) * 100
                else:
                    change = 0
                    change_percent = 0

                # Build API response format
                stock_data = {
                    "symbol": record.symbol,
                    "closePrice": close_price,
                    "openPrice": open_price,
                    "highPrice": high_price,
                    "lowPrice": low_price,
                    "previousDayClosePrice": previous_day_close,
                    "totalTradedQuantity": record.volume or 0,
                    "totalTradedValue": record.turnover or 0,
                    "totalTrades": record.trades_count or 0,
                    "change": round(change, 2),
                    "changePercent": round(change_percent, 2),
                    "isUp": change >= 0
                }

                result.append(stock_data)

            except Exception as e:
                self.logger.error(f"Failed to transform record for symbol {record.symbol}: {e}")
                # Continue processing other records
                continue

        return result



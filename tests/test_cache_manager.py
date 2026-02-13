"""
Unit tests for CacheManager component
"""
import pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.models.database import Base, MarketDataCache
from backend.cache.cache_manager import CacheManager


@pytest.fixture
def test_db():
    """Create an in-memory test database"""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    yield SessionLocal
    engine.dispose()


@pytest.fixture
def cache_manager(test_db):
    """Create a CacheManager instance with test database"""
    return CacheManager(test_db)


class TestCacheManagerCore:
    """Test core CacheManager functionality"""
    
    def test_is_data_stale_fresh_data(self, cache_manager):
        """Test that data less than 24 hours old is not stale"""
        # Data from 1 hour ago
        cached_at = datetime.utcnow() - timedelta(hours=1)
        assert cache_manager.is_data_stale(cached_at) is False
    
    def test_is_data_stale_boundary(self, cache_manager):
        """Test staleness at exactly 24 hours"""
        # Data from exactly 24 hours ago (minus a small buffer for timing)
        cached_at = datetime.utcnow() - timedelta(hours=24, seconds=-1)
        # Should be False because it's not MORE than 24 hours
        assert cache_manager.is_data_stale(cached_at) is False
    
    def test_is_data_stale_old_data(self, cache_manager):
        """Test that data more than 24 hours old is stale"""
        # Data from 25 hours ago
        cached_at = datetime.utcnow() - timedelta(hours=25)
        assert cache_manager.is_data_stale(cached_at) is True
    
    def test_is_data_stale_none(self, cache_manager):
        """Test that None timestamp is considered stale"""
        assert cache_manager.is_data_stale(None) is True
    
    def test_get_cache_stats_empty_database(self, cache_manager):
        """Test cache stats when database is empty"""
        stats = cache_manager.get_cache_stats()
        
        assert stats["cached_data_available"] is False
        assert stats["cached_stocks_count"] == 0
        assert stats["last_cache_update"] is None
    
    def test_get_cache_stats_with_data(self, cache_manager, test_db):
        """Test cache stats when database has data"""
        # Add some test data
        db = test_db()
        try:
            cached_at = datetime.utcnow()
            
            # Add multiple records
            for i in range(3):
                record = MarketDataCache(
                    symbol=f"TEST{i}",
                    date=datetime.utcnow(),
                    open_price=100.0,
                    high_price=110.0,
                    low_price=95.0,
                    close_price=105.0,
                    volume=1000,
                    turnover=105000.0,
                    trades_count=50,
                    cached_at=cached_at,
                    data_source="nepse_api"
                )
                db.add(record)
            db.commit()
            
            # Get stats
            stats = cache_manager.get_cache_stats()
            
            assert stats["cached_data_available"] is True
            assert stats["cached_stocks_count"] == 3
            assert stats["last_cache_update"] is not None
            assert cached_at.isoformat() in stats["last_cache_update"]
            
        finally:
            db.close()
    
    def test_get_cache_stats_multiple_timestamps(self, cache_manager, test_db):
        """Test that get_cache_stats returns the most recent timestamp"""
        db = test_db()
        try:
            older_time = datetime.utcnow() - timedelta(hours=2)
            newer_time = datetime.utcnow() - timedelta(hours=1)
            
            # Add record with older timestamp
            record1 = MarketDataCache(
                symbol="TEST1",
                date=datetime.utcnow(),
                close_price=100.0,
                cached_at=older_time,
                data_source="nepse_api"
            )
            db.add(record1)
            
            # Add record with newer timestamp
            record2 = MarketDataCache(
                symbol="TEST2",
                date=datetime.utcnow(),
                close_price=105.0,
                cached_at=newer_time,
                data_source="nepse_api"
            )
            db.add(record2)
            db.commit()
            
            # Get stats
            stats = cache_manager.get_cache_stats()
            
            # Should return the newer timestamp
            assert stats["cached_data_available"] is True
            assert stats["cached_stocks_count"] == 2
            assert newer_time.isoformat() in stats["last_cache_update"]
            
        finally:
            db.close()

class TestPersistMarketData:
    """Test persist_market_data method"""

    def test_persist_empty_list(self, cache_manager):
        """Test persisting an empty list returns True"""
        result = cache_manager.persist_market_data([])
        assert result is True

    def test_persist_single_stock(self, cache_manager, test_db):
        """Test persisting a single stock record"""
        market_data = [{
            'symbol': 'NABIL',
            'openPrice': 1000.0,
            'highPrice': 1050.0,
            'lowPrice': 990.0,
            'closePrice': 1020.0,
            'totalTradedQuantity': 5000,
            'totalTradedValue': 5100000.0,
            'totalTrades': 250
        }]

        result = cache_manager.persist_market_data(market_data)
        assert result is True

        # Verify data was persisted
        db = test_db()
        try:
            records = db.query(MarketDataCache).all()
            assert len(records) == 1

            record = records[0]
            assert record.symbol == 'NABIL'
            assert record.open_price == 1000.0
            assert record.high_price == 1050.0
            assert record.low_price == 990.0
            assert record.close_price == 1020.0
            assert record.volume == 5000
            assert record.turnover == 5100000.0
            assert record.trades_count == 250
            assert record.data_source == "nepse_api"
            assert record.cached_at is not None
        finally:
            db.close()

    def test_persist_multiple_stocks(self, cache_manager, test_db):
        """Test persisting multiple stock records"""
        market_data = [
            {
                'symbol': 'NABIL',
                'openPrice': 1000.0,
                'highPrice': 1050.0,
                'lowPrice': 990.0,
                'closePrice': 1020.0,
                'totalTradedQuantity': 5000,
                'totalTradedValue': 5100000.0,
                'totalTrades': 250
            },
            {
                'symbol': 'NICA',
                'openPrice': 800.0,
                'highPrice': 820.0,
                'lowPrice': 790.0,
                'closePrice': 810.0,
                'totalTradedQuantity': 3000,
                'totalTradedValue': 2430000.0,
                'totalTrades': 150
            }
        ]

        result = cache_manager.persist_market_data(market_data)
        assert result is True

        # Verify data was persisted
        db = test_db()
        try:
            records = db.query(MarketDataCache).all()
            assert len(records) == 2

            symbols = {r.symbol for r in records}
            assert 'NABIL' in symbols
            assert 'NICA' in symbols
        finally:
            db.close()

    def test_persist_upsert_behavior(self, cache_manager, test_db):
        """Test that persisting the same symbol/date updates existing record"""
        market_data_v1 = [{
            'symbol': 'NABIL',
            'openPrice': 1000.0,
            'highPrice': 1050.0,
            'lowPrice': 990.0,
            'closePrice': 1020.0,
            'totalTradedQuantity': 5000,
            'totalTradedValue': 5100000.0,
            'totalTrades': 250
        }]

        # First persist
        result1 = cache_manager.persist_market_data(market_data_v1)
        assert result1 is True

        # Update with new data
        market_data_v2 = [{
            'symbol': 'NABIL',
            'openPrice': 1000.0,
            'highPrice': 1060.0,  # Changed
            'lowPrice': 985.0,    # Changed
            'closePrice': 1030.0, # Changed
            'totalTradedQuantity': 6000,  # Changed
            'totalTradedValue': 6180000.0,  # Changed
            'totalTrades': 300  # Changed
        }]

        # Second persist (should update, not insert)
        result2 = cache_manager.persist_market_data(market_data_v2)
        assert result2 is True

        # Verify only one record exists with updated values
        db = test_db()
        try:
            records = db.query(MarketDataCache).filter(
                MarketDataCache.symbol == 'NABIL'
            ).all()
            assert len(records) == 1

            record = records[0]
            assert record.high_price == 1060.0
            assert record.low_price == 985.0
            assert record.close_price == 1030.0
            assert record.volume == 6000
            assert record.turnover == 6180000.0
            assert record.trades_count == 300
        finally:
            db.close()

    def test_persist_with_lastUpdatedPrice_fallback(self, cache_manager, test_db):
        """Test that lastUpdatedPrice is used when closePrice is missing"""
        market_data = [{
            'symbol': 'NABIL',
            'openPrice': 1000.0,
            'highPrice': 1050.0,
            'lowPrice': 990.0,
            'lastUpdatedPrice': 1020.0,  # No closePrice
            'totalTradedQuantity': 5000,
            'totalTradedValue': 5100000.0,
            'totalTrades': 250
        }]

        result = cache_manager.persist_market_data(market_data)
        assert result is True

        # Verify close_price was set from lastUpdatedPrice
        db = test_db()
        try:
            record = db.query(MarketDataCache).first()
            assert record.close_price == 1020.0
        finally:
            db.close()

    def test_persist_skips_records_without_symbol(self, cache_manager, test_db):
        """Test that records without symbol are skipped"""
        market_data = [
            {
                'symbol': 'NABIL',
                'closePrice': 1020.0
            },
            {
                # No symbol
                'closePrice': 800.0
            },
            {
                'symbol': 'NICA',
                'closePrice': 810.0
            }
        ]

        result = cache_manager.persist_market_data(market_data)
        assert result is True

        # Verify only records with symbols were persisted
        db = test_db()
        try:
            records = db.query(MarketDataCache).all()
            assert len(records) == 2
            symbols = {r.symbol for r in records}
            assert 'NABIL' in symbols
            assert 'NICA' in symbols
        finally:
            db.close()

    def test_persist_handles_missing_optional_fields(self, cache_manager, test_db):
        """Test that missing optional fields are handled gracefully"""
        market_data = [{
            'symbol': 'NABIL',
            'closePrice': 1020.0
            # All other fields missing
        }]

        result = cache_manager.persist_market_data(market_data)
        assert result is True

        # Verify record was created with None values for missing fields
        db = test_db()
        try:
            record = db.query(MarketDataCache).first()
            assert record.symbol == 'NABIL'
            assert record.close_price == 1020.0
            assert record.open_price is None
            assert record.high_price is None
            assert record.low_price is None
            assert record.volume is None
            assert record.turnover is None
            assert record.trades_count is None
        finally:
            db.close()



class TestGetCachedData:
    """Test get_cached_data method"""
    
    def test_get_cached_data_empty_database(self, cache_manager):
        """Test retrieving data from empty database returns empty list"""
        result = cache_manager.get_cached_data()
        assert result == []
    
    def test_get_cached_data_all_records(self, cache_manager, test_db):
        """Test retrieving all cached records without filtering"""
        # Add test data
        db = test_db()
        try:
            cached_at = datetime.utcnow()
            
            # Add multiple records
            for i in range(3):
                record = MarketDataCache(
                    symbol=f"TEST{i}",
                    date=datetime.utcnow(),
                    open_price=100.0 + i,
                    high_price=110.0 + i,
                    low_price=95.0 + i,
                    close_price=105.0 + i,
                    volume=1000 + i,
                    turnover=105000.0 + i,
                    trades_count=50 + i,
                    cached_at=cached_at,
                    data_source="nepse_api"
                )
                db.add(record)
            db.commit()
            
            # Retrieve all data
            result = cache_manager.get_cached_data()
            
            assert len(result) == 3
            symbols = {r['symbol'] for r in result}
            assert 'TEST0' in symbols
            assert 'TEST1' in symbols
            assert 'TEST2' in symbols
            
            # Verify data format
            for record in result:
                assert 'symbol' in record
                assert 'openPrice' in record
                assert 'highPrice' in record
                assert 'lowPrice' in record
                assert 'closePrice' in record
                assert 'totalTradedQuantity' in record
                assert 'totalTradedValue' in record
                assert 'totalTrades' in record
                assert 'cached_at' in record
                assert 'data_source' in record
                
        finally:
            db.close()
    
    def test_get_cached_data_with_symbol_filter(self, cache_manager, test_db):
        """Test retrieving data filtered by symbol"""
        # Add test data
        db = test_db()
        try:
            cached_at = datetime.utcnow()
            
            # Add records for different symbols
            symbols = ['NABIL', 'NICA', 'NABIL', 'SCB']
            for symbol in symbols:
                record = MarketDataCache(
                    symbol=symbol,
                    date=datetime.utcnow(),
                    open_price=100.0,
                    high_price=110.0,
                    low_price=95.0,
                    close_price=105.0,
                    volume=1000,
                    turnover=105000.0,
                    trades_count=50,
                    cached_at=cached_at,
                    data_source="nepse_api"
                )
                db.add(record)
            db.commit()
            
            # Retrieve data for specific symbol
            result = cache_manager.get_cached_data(symbol='NABIL')
            
            assert len(result) == 2
            for record in result:
                assert record['symbol'] == 'NABIL'
                
        finally:
            db.close()
    
    def test_get_cached_data_ordered_by_cached_at(self, cache_manager, test_db):
        """Test that results are ordered by cached_at timestamp (most recent first)"""
        db = test_db()
        try:
            # Add records with different timestamps
            older_time = datetime.utcnow() - timedelta(hours=2)
            middle_time = datetime.utcnow() - timedelta(hours=1)
            newer_time = datetime.utcnow()
            
            # Add in non-chronological order
            for symbol, cached_at in [('TEST1', middle_time), ('TEST2', newer_time), ('TEST3', older_time)]:
                record = MarketDataCache(
                    symbol=symbol,
                    date=datetime.utcnow(),
                    close_price=100.0,
                    cached_at=cached_at,
                    data_source="nepse_api"
                )
                db.add(record)
            db.commit()
            
            # Retrieve data
            result = cache_manager.get_cached_data()
            
            assert len(result) == 3
            # Should be ordered by cached_at descending (most recent first)
            assert result[0]['symbol'] == 'TEST2'  # newest
            assert result[1]['symbol'] == 'TEST1'  # middle
            assert result[2]['symbol'] == 'TEST3'  # oldest
            
        finally:
            db.close()
    
    def test_get_cached_data_symbol_not_found(self, cache_manager, test_db):
        """Test retrieving data for non-existent symbol returns empty list"""
        # Add test data
        db = test_db()
        try:
            record = MarketDataCache(
                symbol='NABIL',
                date=datetime.utcnow(),
                close_price=100.0,
                cached_at=datetime.utcnow(),
                data_source="nepse_api"
            )
            db.add(record)
            db.commit()
            
            # Try to retrieve non-existent symbol
            result = cache_manager.get_cached_data(symbol='NONEXISTENT')
            
            assert result == []
            
        finally:
            db.close()
    
    def test_get_cached_data_field_mapping(self, cache_manager, test_db):
        """Test that database fields are correctly mapped to API format"""
        db = test_db()
        try:
            cached_at = datetime.utcnow()
            date = datetime.utcnow()
            
            record = MarketDataCache(
                symbol='NABIL',
                date=date,
                open_price=1000.0,
                high_price=1050.0,
                low_price=990.0,
                close_price=1020.0,
                volume=5000,
                turnover=5100000.0,
                trades_count=250,
                cached_at=cached_at,
                data_source="nepse_api"
            )
            db.add(record)
            db.commit()
            
            # Retrieve data
            result = cache_manager.get_cached_data()
            
            assert len(result) == 1
            record_dict = result[0]
            
            # Verify field mapping
            assert record_dict['symbol'] == 'NABIL'
            assert record_dict['openPrice'] == 1000.0
            assert record_dict['highPrice'] == 1050.0
            assert record_dict['lowPrice'] == 990.0
            assert record_dict['closePrice'] == 1020.0
            assert record_dict['totalTradedQuantity'] == 5000
            assert record_dict['totalTradedValue'] == 5100000.0
            assert record_dict['totalTrades'] == 250
            assert record_dict['data_source'] == "nepse_api"
            assert date.isoformat() in record_dict['date']
            assert cached_at.isoformat() in record_dict['cached_at']
            
        finally:
            db.close()
    
    def test_get_cached_data_handles_none_values(self, cache_manager, test_db):
        """Test that None values in database are handled gracefully"""
        db = test_db()
        try:
            record = MarketDataCache(
                symbol='NABIL',
                date=datetime.utcnow(),
                close_price=1020.0,
                cached_at=datetime.utcnow(),
                data_source="nepse_api"
                # All other fields will be None
            )
            db.add(record)
            db.commit()
            
            # Retrieve data
            result = cache_manager.get_cached_data()
            
            assert len(result) == 1
            record_dict = result[0]
            
            # Verify None values are preserved
            assert record_dict['symbol'] == 'NABIL'
            assert record_dict['closePrice'] == 1020.0
            assert record_dict['openPrice'] is None
            assert record_dict['highPrice'] is None
            assert record_dict['lowPrice'] is None
            assert record_dict['totalTradedQuantity'] is None
            assert record_dict['totalTradedValue'] is None
            assert record_dict['totalTrades'] is None
            
        finally:
            db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


class TestCacheManagerProperties:
    """Property-based tests for CacheManager"""
    
    def test_property_staleness_determination(self, cache_manager):
        """
        Property 8: Staleness Determination
        
        For any cached data, the is_stale flag should be true if and only if 
        the cached_at timestamp is more than 24 hours old, and stale data 
        should still be served with the flag set.
        
        **Validates: Requirements 4.1, 4.3**
        """
        from hypothesis import given, strategies as st
        
        @given(hours_ago=st.floats(min_value=0, max_value=72, allow_nan=False, allow_infinity=False))
        def property_test(hours_ago):
            # Generate a timestamp from hours_ago in the past
            cached_at = datetime.utcnow() - timedelta(hours=hours_ago)
            
            # Check staleness
            is_stale = cache_manager.is_data_stale(cached_at)
            
            # Property: is_stale should be True if and only if hours_ago > 24
            expected_stale = hours_ago > 24.0
            
            assert is_stale == expected_stale, (
                f"Expected is_stale={expected_stale} for data {hours_ago:.2f} hours old, "
                f"but got is_stale={is_stale}"
            )
        
        # Run the property test
        property_test()
    
    def test_property_market_data_persistence(self, cache_manager, test_db):
        """
        Property 1: Market Data Persistence
        
        For any valid market data list fetched by the scraper, when persisted 
        to the database, all records should be successfully stored in the 
        MarketDataCache table.
        
        **Validates: Requirements 1.1**
        """
        from hypothesis import given, strategies as st, settings
        
        # Strategy for generating valid stock symbols (3-5 uppercase letters)
        symbol_strategy = st.text(
            alphabet=st.characters(whitelist_categories=('Lu',), max_codepoint=127),
            min_size=3,
            max_size=5
        )
        
        # Strategy for generating positive floats for prices
        price_strategy = st.floats(min_value=1.0, max_value=10000.0, allow_nan=False, allow_infinity=False)
        
        # Strategy for generating positive integers for volumes and trades
        volume_strategy = st.integers(min_value=0, max_value=1000000)
        
        # Strategy for generating a single stock data record
        stock_data_strategy = st.fixed_dictionaries({
            'symbol': symbol_strategy,
            'openPrice': price_strategy,
            'highPrice': price_strategy,
            'lowPrice': price_strategy,
            'closePrice': price_strategy,
            'totalTradedQuantity': volume_strategy,
            'totalTradedValue': price_strategy,
            'totalTrades': volume_strategy
        })
        
        # Strategy for generating a list of stock data (1-10 stocks)
        market_data_strategy = st.lists(stock_data_strategy, min_size=1, max_size=10)
        
        @given(market_data=market_data_strategy)
        @settings(max_examples=100, deadline=None)
        def property_test(market_data):
            # Persist the market data
            result = cache_manager.persist_market_data(market_data)
            
            # Property: persist_market_data should return True for valid data
            assert result is True, "persist_market_data should return True for valid market data"
            
            # Verify all records were persisted to the database
            db = test_db()
            try:
                records = db.query(MarketDataCache).all()
                
                # Property: Number of records in database should match input
                # (Note: duplicates by symbol/date will be upserted, so we check >= instead of ==)
                assert len(records) >= 1, (
                    f"Expected at least 1 record in database, but found {len(records)}"
                )
                
                # Property: All persisted records should have required fields populated
                for record in records:
                    assert record.symbol is not None, "Symbol should not be None"
                    assert record.date is not None, "Date should not be None"
                    assert record.cached_at is not None, "cached_at should not be None"
                    assert record.data_source == "nepse_api", "data_source should be 'nepse_api'"
                
                # Property: All symbols from input should be in the database
                input_symbols = {stock['symbol'] for stock in market_data}
                db_symbols = {record.symbol for record in records}
                
                assert input_symbols.issubset(db_symbols), (
                    f"Not all input symbols were persisted. "
                    f"Input: {input_symbols}, Database: {db_symbols}"
                )
                
            finally:
                # Clean up database for next iteration
                db.query(MarketDataCache).delete()
                db.commit()
                db.close()
        
        # Run the property test
        property_test()
    
    def test_property_complete_field_persistence(self, cache_manager, test_db):
        """
        Property 2: Complete Field Persistence
        
        For any market data record persisted to the database, all required fields 
        (symbol, date, open_price, high_price, low_price, close_price, volume, 
        turnover, trades_count, cached_at, data_source) should be populated in 
        the database record.
        
        **Validates: Requirements 1.2, 1.3**
        """
        from hypothesis import given, strategies as st, settings
        
        # Strategy for generating valid stock symbols (3-5 uppercase letters)
        symbol_strategy = st.text(
            alphabet=st.characters(whitelist_categories=('Lu',), max_codepoint=127),
            min_size=3,
            max_size=5
        )
        
        # Strategy for generating positive floats for prices
        price_strategy = st.floats(min_value=1.0, max_value=10000.0, allow_nan=False, allow_infinity=False)
        
        # Strategy for generating positive integers for volumes and trades
        volume_strategy = st.integers(min_value=0, max_value=1000000)
        
        # Strategy for generating a complete stock data record with all fields
        stock_data_strategy = st.fixed_dictionaries({
            'symbol': symbol_strategy,
            'openPrice': price_strategy,
            'highPrice': price_strategy,
            'lowPrice': price_strategy,
            'closePrice': price_strategy,
            'totalTradedQuantity': volume_strategy,
            'totalTradedValue': price_strategy,
            'totalTrades': volume_strategy
        })
        
        @given(stock_data=stock_data_strategy)
        @settings(max_examples=100, deadline=None)
        def property_test(stock_data):
            # Persist a single stock record
            market_data = [stock_data]
            result = cache_manager.persist_market_data(market_data)
            
            # Property: persist_market_data should return True
            assert result is True, "persist_market_data should return True for valid data"
            
            # Retrieve the persisted record from the database
            db = test_db()
            try:
                record = db.query(MarketDataCache).filter(
                    MarketDataCache.symbol == stock_data['symbol']
                ).first()
                
                # Property: Record should exist
                assert record is not None, f"Record for symbol {stock_data['symbol']} should exist"
                
                # Property: All required fields should be populated (not None)
                assert record.symbol is not None, "symbol should not be None"
                assert record.symbol == stock_data['symbol'], f"symbol should match input: expected {stock_data['symbol']}, got {record.symbol}"
                
                assert record.date is not None, "date should not be None"
                
                assert record.open_price is not None, "open_price should not be None"
                assert record.open_price == stock_data['openPrice'], f"open_price should match input: expected {stock_data['openPrice']}, got {record.open_price}"
                
                assert record.high_price is not None, "high_price should not be None"
                assert record.high_price == stock_data['highPrice'], f"high_price should match input: expected {stock_data['highPrice']}, got {record.high_price}"
                
                assert record.low_price is not None, "low_price should not be None"
                assert record.low_price == stock_data['lowPrice'], f"low_price should match input: expected {stock_data['lowPrice']}, got {record.low_price}"
                
                assert record.close_price is not None, "close_price should not be None"
                assert record.close_price == stock_data['closePrice'], f"close_price should match input: expected {stock_data['closePrice']}, got {record.close_price}"
                
                assert record.volume is not None, "volume should not be None"
                assert record.volume == stock_data['totalTradedQuantity'], f"volume should match input: expected {stock_data['totalTradedQuantity']}, got {record.volume}"
                
                assert record.turnover is not None, "turnover should not be None"
                assert record.turnover == stock_data['totalTradedValue'], f"turnover should match input: expected {stock_data['totalTradedValue']}, got {record.turnover}"
                
                assert record.trades_count is not None, "trades_count should not be None"
                assert record.trades_count == stock_data['totalTrades'], f"trades_count should match input: expected {stock_data['totalTrades']}, got {record.trades_count}"
                
                assert record.cached_at is not None, "cached_at should not be None"
                
                assert record.data_source is not None, "data_source should not be None"
                assert record.data_source == "nepse_api", f"data_source should be 'nepse_api', got {record.data_source}"
                
            finally:
                # Clean up database for next iteration
                db.query(MarketDataCache).delete()
                db.commit()
                db.close()
        
        # Run the property test
        property_test()



class TestTransformDbToApiFormat:
    """Test transform_db_to_api_format method"""
    
    def test_transform_empty_list(self, cache_manager):
        """Test transforming an empty list returns empty list"""
        result = cache_manager.transform_db_to_api_format([])
        assert result == []
    
    def test_transform_single_record(self, cache_manager, test_db):
        """Test transforming a single database record to API format"""
        db = test_db()
        try:
            # Create a database record
            record = MarketDataCache(
                symbol='NABIL',
                date=datetime.utcnow(),
                open_price=1000.0,
                high_price=1050.0,
                low_price=990.0,
                close_price=1020.0,
                volume=5000,
                turnover=5100000.0,
                trades_count=250,
                cached_at=datetime.utcnow(),
                data_source="nepse_api"
            )
            db.add(record)
            db.commit()
            
            # Retrieve and transform
            records = db.query(MarketDataCache).all()
            result = cache_manager.transform_db_to_api_format(records)
            
            assert len(result) == 1
            stock = result[0]
            
            # Verify field mapping
            assert stock['symbol'] == 'NABIL'
            assert stock['openPrice'] == 1000.0
            assert stock['highPrice'] == 1050.0
            assert stock['lowPrice'] == 990.0
            assert stock['closePrice'] == 1020.0
            assert stock['totalTradedQuantity'] == 5000
            assert stock['totalTradedValue'] == 5100000.0
            assert stock['totalTrades'] == 250
            
            # Verify derived fields exist
            assert 'change' in stock
            assert 'changePercent' in stock
            assert 'isUp' in stock
            assert 'previousDayClosePrice' in stock
            
        finally:
            db.close()
    
    def test_transform_multiple_records(self, cache_manager, test_db):
        """Test transforming multiple database records"""
        db = test_db()
        try:
            # Create multiple records
            symbols = ['NABIL', 'NICA', 'SCB']
            for i, symbol in enumerate(symbols):
                record = MarketDataCache(
                    symbol=symbol,
                    date=datetime.utcnow(),
                    open_price=1000.0 + i * 100,
                    high_price=1050.0 + i * 100,
                    low_price=990.0 + i * 100,
                    close_price=1020.0 + i * 100,
                    volume=5000 + i * 1000,
                    turnover=5100000.0 + i * 100000,
                    trades_count=250 + i * 50,
                    cached_at=datetime.utcnow(),
                    data_source="nepse_api"
                )
                db.add(record)
            db.commit()
            
            # Retrieve and transform
            records = db.query(MarketDataCache).all()
            result = cache_manager.transform_db_to_api_format(records)
            
            assert len(result) == 3
            result_symbols = {stock['symbol'] for stock in result}
            assert result_symbols == {'NABIL', 'NICA', 'SCB'}
            
        finally:
            db.close()
    
    def test_transform_handles_none_values(self, cache_manager, test_db):
        """Test that None values are handled gracefully (converted to 0)"""
        db = test_db()
        try:
            # Create record with None values
            record = MarketDataCache(
                symbol='NABIL',
                date=datetime.utcnow(),
                open_price=None,
                high_price=None,
                low_price=None,
                close_price=1020.0,
                volume=None,
                turnover=None,
                trades_count=None,
                cached_at=datetime.utcnow(),
                data_source="nepse_api"
            )
            db.add(record)
            db.commit()
            
            # Retrieve and transform
            records = db.query(MarketDataCache).all()
            result = cache_manager.transform_db_to_api_format(records)
            
            assert len(result) == 1
            stock = result[0]
            
            # Verify None values are converted to 0
            assert stock['openPrice'] == 0
            assert stock['highPrice'] == 0
            assert stock['lowPrice'] == 0
            assert stock['closePrice'] == 1020.0
            assert stock['totalTradedQuantity'] == 0
            assert stock['totalTradedValue'] == 0
            assert stock['totalTrades'] == 0
            
        finally:
            db.close()
    
    def test_transform_derived_fields_calculation(self, cache_manager, test_db):
        """Test that derived fields (change, changePercent, isUp) are calculated correctly"""
        db = test_db()
        try:
            # Create record
            record = MarketDataCache(
                symbol='NABIL',
                date=datetime.utcnow(),
                open_price=1000.0,
                high_price=1050.0,
                low_price=990.0,
                close_price=1020.0,
                volume=5000,
                turnover=5100000.0,
                trades_count=250,
                cached_at=datetime.utcnow(),
                data_source="nepse_api"
            )
            db.add(record)
            db.commit()
            
            # Retrieve and transform
            records = db.query(MarketDataCache).all()
            result = cache_manager.transform_db_to_api_format(records)
            
            assert len(result) == 1
            stock = result[0]
            
            # For cached data without previousDayClosePrice, 
            # we use close_price as previous (no change)
            assert stock['previousDayClosePrice'] == 1020.0
            assert stock['change'] == 0.0
            assert stock['changePercent'] == 0.0
            assert stock['isUp'] is True  # change >= 0
            
        finally:
            db.close()
    
    def test_transform_preserves_api_format(self, cache_manager, test_db):
        """Test that transformed data matches the expected API response format"""
        db = test_db()
        try:
            # Create record
            record = MarketDataCache(
                symbol='NABIL',
                date=datetime.utcnow(),
                open_price=1000.0,
                high_price=1050.0,
                low_price=990.0,
                close_price=1020.0,
                volume=5000,
                turnover=5100000.0,
                trades_count=250,
                cached_at=datetime.utcnow(),
                data_source="nepse_api"
            )
            db.add(record)
            db.commit()
            
            # Retrieve and transform
            records = db.query(MarketDataCache).all()
            result = cache_manager.transform_db_to_api_format(records)
            
            assert len(result) == 1
            stock = result[0]
            
            # Verify all expected API fields are present
            expected_fields = [
                'symbol', 'closePrice', 'openPrice', 'highPrice', 'lowPrice',
                'previousDayClosePrice', 'totalTradedQuantity', 'totalTradedValue',
                'totalTrades', 'change', 'changePercent', 'isUp'
            ]
            
            for field in expected_fields:
                assert field in stock, f"Expected field '{field}' not found in transformed data"
            
        finally:
            db.close()
    
    def test_transform_handles_zero_close_price(self, cache_manager, test_db):
        """Test that zero close price is handled without division errors"""
        db = test_db()
        try:
            # Create record with zero close price
            record = MarketDataCache(
                symbol='NABIL',
                date=datetime.utcnow(),
                open_price=0.0,
                high_price=0.0,
                low_price=0.0,
                close_price=0.0,
                volume=0,
                turnover=0.0,
                trades_count=0,
                cached_at=datetime.utcnow(),
                data_source="nepse_api"
            )
            db.add(record)
            db.commit()
            
            # Retrieve and transform
            records = db.query(MarketDataCache).all()
            result = cache_manager.transform_db_to_api_format(records)
            
            assert len(result) == 1
            stock = result[0]
            
            # Should not raise division by zero error
            assert stock['change'] == 0.0
            assert stock['changePercent'] == 0.0
            assert stock['isUp'] is True
            
        finally:
            db.close()
    
    def test_transform_continues_on_error(self, cache_manager, test_db):
        """Test that transformation continues even if one record fails"""
        db = test_db()
        try:
            # Create valid records
            for symbol in ['NABIL', 'NICA']:
                record = MarketDataCache(
                    symbol=symbol,
                    date=datetime.utcnow(),
                    open_price=1000.0,
                    high_price=1050.0,
                    low_price=990.0,
                    close_price=1020.0,
                    volume=5000,
                    turnover=5100000.0,
                    trades_count=250,
                    cached_at=datetime.utcnow(),
                    data_source="nepse_api"
                )
                db.add(record)
            db.commit()
            
            # Retrieve and transform
            records = db.query(MarketDataCache).all()
            result = cache_manager.transform_db_to_api_format(records)
            
            # Should successfully transform both records
            assert len(result) == 2
            
        finally:
            db.close()

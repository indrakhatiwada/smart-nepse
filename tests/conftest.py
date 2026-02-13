"""
Pytest configuration and shared fixtures for market data caching tests.
"""
import pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.models.database import Base, MarketDataCache
from backend.cache.cache_manager import CacheManager
from hypothesis import settings, Verbosity


# Configure hypothesis settings for property-based testing
settings.register_profile("default", max_examples=100, deadline=None)
settings.register_profile("ci", max_examples=200, deadline=None)
settings.register_profile("dev", max_examples=10, deadline=None, verbosity=Verbosity.verbose)
settings.load_profile("default")


@pytest.fixture
def test_db():
    """
    Create an in-memory SQLite test database.
    
    This fixture creates a fresh database for each test, ensuring test isolation.
    The database is automatically cleaned up after the test completes.
    
    Yields:
        sessionmaker: SQLAlchemy session factory for the test database
    """
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    yield SessionLocal
    engine.dispose()


@pytest.fixture
def cache_manager(test_db):
    """
    Create a CacheManager instance with test database.
    
    Args:
        test_db: The test database session factory fixture
        
    Returns:
        CacheManager: Configured cache manager instance for testing
    """
    return CacheManager(test_db)


@pytest.fixture
def sample_market_data():
    """
    Provide sample market data for testing.
    
    Returns:
        list: List of stock data dictionaries in scraper format
    """
    return [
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
        },
        {
            'symbol': 'NLIC',
            'openPrice': 1200.0,
            'highPrice': 1250.0,
            'lowPrice': 1180.0,
            'closePrice': 1230.0,
            'totalTradedQuantity': 4000,
            'totalTradedValue': 4920000.0,
            'totalTrades': 200
        }
    ]


@pytest.fixture
def db_session(test_db):
    """
    Provide a database session for direct database operations in tests.
    
    Args:
        test_db: The test database session factory fixture
        
    Yields:
        Session: SQLAlchemy database session
    """
    session = test_db()
    try:
        yield session
    finally:
        session.close()

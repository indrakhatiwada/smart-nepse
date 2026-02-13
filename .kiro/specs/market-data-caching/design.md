# Design Document: Market Data Caching

## Overview

This design implements a persistent caching layer for NEPSE market data using the existing `MarketDataCache` database model. The solution adds a `CacheManager` component that sits between the market scraper and the API endpoints, automatically persisting data to the database and providing graceful fallback when live data is unavailable.

The design follows a write-through caching strategy where data is written to both the in-memory cache and the database simultaneously. Read operations first attempt to fetch live data, then fall back to the database cache if the scraper is unavailable or the market is closed.

Key design principles:
- **Graceful degradation**: Always serve data when possible, even if stale
- **Backward compatibility**: Maintain existing API response formats
- **Minimal disruption**: Leverage existing database model and API structure
- **Error resilience**: Handle database failures without breaking the API

## Architecture

### Component Overview

```
┌─────────────────┐
│  API Endpoints  │
│  (FastAPI)      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Cache Manager   │◄──────┐
│ (New Component) │       │
└────────┬────────┘       │
         │                │
    ┌────┴────┐          │
    ▼         ▼          │
┌────────┐ ┌──────────┐  │
│In-Mem  │ │ Database │  │
│Cache   │ │ (SQLite) │  │
└────────┘ └──────────┘  │
                         │
┌─────────────────┐      │
│ Market Scraper  │──────┘
│ (NepseScraper)  │
└─────────────────┘
```

### Data Flow

**Write Path (Data Persistence):**
1. Market scraper fetches live data from NEPSE API
2. Cache Manager receives the data
3. Cache Manager writes to in-memory cache (existing behavior)
4. Cache Manager persists to database asynchronously
5. API endpoints serve data from in-memory cache

**Read Path (Data Retrieval):**
1. API endpoint receives request
2. Check if market scraper is available
3. If available: Fetch live data → Update caches → Return data
4. If unavailable: Query database for most recent cached data → Return with metadata
5. If no cached data: Return error with appropriate status code

## Components and Interfaces

### CacheManager Class

The `CacheManager` is the central component responsible for coordinating between the in-memory cache, database, and market scraper.

```python
class CacheManager:
    """
    Manages persistent caching of market data.
    Coordinates between in-memory cache and database storage.
    """
    
    def __init__(self, db_session_factory):
        """
        Initialize the cache manager.
        
        Args:
            db_session_factory: SQLAlchemy session factory for database access
        """
        self.db_session_factory = db_session_factory
        self.logger = logging.getLogger(__name__)
    
    def persist_market_data(self, market_data: List[Dict]) -> bool:
        """
        Persist market data to the database.
        
        Args:
            market_data: List of stock data dictionaries from the scraper
            
        Returns:
            bool: True if persistence succeeded, False otherwise
        """
        pass
    
    def get_cached_data(self, symbol: Optional[str] = None) -> List[Dict]:
        """
        Retrieve cached market data from the database.
        
        Args:
            symbol: Optional symbol to filter by
            
        Returns:
            List of stock data dictionaries with cache metadata
        """
        pass
    
    def is_data_stale(self, cached_at: datetime) -> bool:
        """
        Check if cached data is stale (older than 24 hours).
        
        Args:
            cached_at: Timestamp when data was cached
            
        Returns:
            bool: True if data is stale, False otherwise
        """
        pass
    
    def get_cache_stats(self) -> Dict:
        """
        Get statistics about cached data.
        
        Returns:
            Dictionary with cache statistics (count, last_update, etc.)
        """
        pass
    
    def transform_db_to_api_format(self, db_records: List[MarketDataCache]) -> List[Dict]:
        """
        Transform database records to API response format.
        
        Args:
            db_records: List of MarketDataCache model instances
            
        Returns:
            List of dictionaries matching the API response format
        """
        pass
```

### Modified API Endpoints

#### /api/market/status

**Current Behavior:**
- Returns market open/closed status
- Returns error if scraper unavailable

**New Behavior:**
- Returns market open/closed status
- Includes cached data availability information
- Never returns error if cached data exists

**Response Schema:**
```python
{
    "isOpen": bool,
    "tradingHours": str,
    "lastChecked": str (ISO datetime),
    "source": str,  # "nepse_api" or "estimated"
    "cached_data_available": bool,  # NEW
    "cached_stocks_count": int,     # NEW
    "last_cache_update": str        # NEW (ISO datetime)
}
```

#### /api/market/prices

**Current Behavior:**
- Returns live market data if scraper available
- Returns error if scraper unavailable

**New Behavior:**
- Returns live market data if scraper available
- Falls back to cached data if scraper unavailable
- Includes cache metadata in response

**Response Schema:**
```python
{
    "count": int,
    "data": List[StockData],
    "timestamp": str (ISO datetime),
    "cached": bool,              # NEW
    "cached_at": str,            # NEW (ISO datetime, only if cached=true)
    "is_stale": bool,            # NEW
    "data_age_hours": float      # NEW
}
```

**StockData Schema (unchanged):**
```python
{
    "symbol": str,
    "closePrice": float,
    "openPrice": float,
    "highPrice": float,
    "lowPrice": float,
    "previousDayClosePrice": float,
    "totalTradedQuantity": int,
    "totalTradedValue": float,
    "totalTrades": int,
    "change": float,
    "changePercent": float,
    "isUp": bool
}
```

### Integration Points

#### Background Market Updater

The existing `background_market_updater()` function will be modified to call `CacheManager.persist_market_data()` after successfully fetching data:

```python
async def background_market_updater():
    """Background task to update market data every 30 seconds"""
    cache_manager = CacheManager(SessionLocal)
    
    with concurrent.futures.ThreadPoolExecutor() as executor:
        while True:
            try:
                if market_scraper:
                    loop = asyncio.get_event_loop()
                    prices = await loop.run_in_executor(
                        executor, 
                        market_scraper.get_today_price
                    )
                    enriched = [calculate_change(stock) for stock in prices]
                    
                    # Update in-memory cache (existing)
                    market_cache["today_prices"] = enriched
                    market_cache["last_update"] = datetime.now().isoformat()
                    
                    # NEW: Persist to database
                    cache_manager.persist_market_data(enriched)
                    
                    # Broadcast to WebSocket clients (existing)
                    await market_manager.broadcast({...})
                    
            except Exception as e:
                logger.error(f"Error in market updater: {e}")
            
            await asyncio.sleep(30)
```

## Data Models

### MarketDataCache (Existing Model)

The existing `MarketDataCache` model in `backend/models/database.py` will be used without modifications:

```python
class MarketDataCache(Base):
    __tablename__ = "market_data_cache"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, nullable=False, index=True)
    date = Column(DateTime, nullable=False)
    open_price = Column(Float)
    high_price = Column(Float)
    low_price = Column(Float)
    close_price = Column(Float)
    volume = Column(Integer)
    turnover = Column(Float)
    trades_count = Column(Integer)
    cached_at = Column(DateTime, default=datetime.utcnow)
    data_source = Column(String)
```

### Field Mapping

Mapping between scraper response and database model:

| Scraper Field | Database Field | Notes |
|---------------|----------------|-------|
| symbol | symbol | Direct mapping |
| openPrice | open_price | Direct mapping |
| highPrice | high_price | Direct mapping |
| lowPrice | low_price | Direct mapping |
| closePrice or lastUpdatedPrice | close_price | Use closePrice if available, fallback to lastUpdatedPrice |
| totalTradedQuantity | volume | Direct mapping |
| totalTradedValue | turnover | Direct mapping |
| totalTrades | trades_count | Direct mapping |
| (current date) | date | Use current date for intraday data |
| (current timestamp) | cached_at | Timestamp when data is persisted |
| "nepse_api" | data_source | Constant value |

### Database Indexes

The existing model already has indexes on:
- `id` (primary key)
- `symbol` (for fast symbol lookups)

Additional composite index recommended for performance:
```python
Index('idx_symbol_date', 'symbol', 'date')
```

This index will be added via a database migration to optimize queries that filter by symbol and sort by date.

## Error Handling

### Error Scenarios and Responses

#### 1. Database Write Failure

**Scenario:** Database is unavailable or write operation fails during persistence

**Handling:**
- Log error with full stack trace
- Continue serving data from in-memory cache
- Return success to API clients (they get data from in-memory cache)
- Retry persistence on next update cycle

**Code Pattern:**
```python
try:
    cache_manager.persist_market_data(enriched)
except Exception as e:
    logger.error(f"Failed to persist market data to database: {e}", exc_info=True)
    # Continue execution - in-memory cache still works
```

#### 2. Database Read Failure

**Scenario:** Database is unavailable when trying to retrieve cached data

**Handling:**
- Log error with full stack trace
- Check if in-memory cache has data
- If in-memory cache has data: Serve it with a warning
- If no data available: Return 503 error

**Response:**
```python
{
    "error": "Unable to retrieve market data",
    "details": "Both live data and cached data are unavailable",
    "status": 503
}
```

#### 3. No Cached Data Available

**Scenario:** Market is closed, scraper unavailable, and no data in database

**Handling:**
- Return 503 Service Unavailable
- Provide helpful error message

**Response:**
```python
{
    "error": "No market data available",
    "details": "Market is closed and no cached data exists",
    "isOpen": false,
    "cached_data_available": false,
    "status": 503
}
```

#### 4. Stale Data Served

**Scenario:** Cached data is older than 24 hours

**Handling:**
- Serve the data anyway (graceful degradation)
- Set `is_stale: true` in response
- Include `data_age_hours` field

**Response:**
```python
{
    "count": 250,
    "data": [...],
    "cached": true,
    "cached_at": "2024-01-15T15:00:00",
    "is_stale": true,
    "data_age_hours": 36.5,
    "timestamp": "2024-01-15T15:00:00"
}
```

#### 5. Partial Database Write

**Scenario:** Some records persist successfully, others fail

**Handling:**
- Use database transaction to ensure atomicity
- If any record fails, rollback entire batch
- Log which symbols failed
- Retry on next update cycle

**Code Pattern:**
```python
db = self.db_session_factory()
try:
    for stock_data in market_data:
        # Process each record
        db.add(cache_record)
    db.commit()  # All or nothing
except Exception as e:
    db.rollback()
    logger.error(f"Database transaction failed: {e}")
finally:
    db.close()
```

### Logging Strategy

**Log Levels:**
- `INFO`: Successful cache operations, data age warnings
- `WARNING`: Stale data served, fallback to cached data
- `ERROR`: Database failures, missing data scenarios
- `DEBUG`: Cache hits/misses, query performance

**Log Messages:**
```python
# Success
logger.info(f"Persisted {len(market_data)} stocks to database cache")

# Fallback
logger.warning(f"Market scraper unavailable, serving cached data from {cached_at}")

# Stale data
logger.info(f"Serving stale data (age: {age_hours:.1f} hours) for {symbol}")

# Error
logger.error(f"Failed to retrieve cached data: {e}", exc_info=True)
```

## Testing Strategy

### Unit Tests

Unit tests will verify specific behaviors and edge cases:

1. **CacheManager.persist_market_data()**
   - Test successful persistence of market data
   - Test handling of duplicate symbol/date combinations (upsert behavior)
   - Test handling of database write failures
   - Test handling of empty market data list
   - Test handling of malformed data

2. **CacheManager.get_cached_data()**
   - Test retrieval of all cached data
   - Test retrieval filtered by symbol
   - Test retrieval when no data exists
   - Test handling of database read failures
   - Test ordering by cached_at timestamp

3. **CacheManager.is_data_stale()**
   - Test with data less than 24 hours old (not stale)
   - Test with data exactly 24 hours old (boundary)
   - Test with data more than 24 hours old (stale)

4. **CacheManager.transform_db_to_api_format()**
   - Test transformation of database records to API format
   - Test handling of missing optional fields
   - Test preservation of all required fields

5. **API Endpoint /api/market/status**
   - Test response when market is open
   - Test response when market is closed with cached data
   - Test response when market is closed without cached data
   - Test cache statistics in response

6. **API Endpoint /api/market/prices**
   - Test serving live data when scraper available
   - Test fallback to cached data when scraper unavailable
   - Test symbol filtering with cached data
   - Test cache metadata in response
   - Test error response when no data available

### Property-Based Tests


Property-based tests validate universal properties across many generated inputs. Each property is a formal specification that should hold for all valid inputs.

## Correctness Properties

A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.

### Property 1: Market Data Persistence

*For any* valid market data list fetched by the scraper, when persisted to the database, all records should be successfully stored in the MarketDataCache table.

**Validates: Requirements 1.1**

### Property 2: Complete Field Persistence

*For any* market data record persisted to the database, all required fields (symbol, date, open_price, high_price, low_price, close_price, volume, turnover, trades_count, cached_at, data_source) should be populated in the database record.

**Validates: Requirements 1.2, 1.3**

### Property 3: Idempotent Persistence

*For any* market data record, persisting it multiple times with the same symbol and date should result in exactly one database record (upsert behavior), not multiple duplicate records.

**Validates: Requirements 1.4**

### Property 4: Fallback to Cached Data

*For any* API request when the market scraper is unavailable or the market is closed, the API should automatically retrieve and serve the most recent cached data from the database ordered by cached_at timestamp.

**Validates: Requirements 2.1, 2.2, 2.5, 6.1**

### Property 5: Format Preservation

*For any* cached data served by the API, the response structure should match the live data response format with all stock data fields (symbol, closePrice, openPrice, highPrice, lowPrice, volume, etc.) preserved.

**Validates: Requirements 2.3, 6.2, 7.1, 7.2, 7.5**

### Property 6: Cache Metadata Completeness

*For any* cached data response, all cache metadata fields (cached, cached_at, is_stale, data_age_hours) should be present and correctly calculated based on the cached_at timestamp.

**Validates: Requirements 3.1, 3.2, 3.3, 3.5, 6.4**

### Property 7: Live Data Metadata

*For any* live data response (when scraper is available), the cached field should be present and set to false for consistency.

**Validates: Requirements 3.4, 7.3**

### Property 8: Staleness Determination

*For any* cached data, the is_stale flag should be true if and only if the cached_at timestamp is more than 24 hours old, and stale data should still be served with the flag set.

**Validates: Requirements 4.1, 4.3**

### Property 9: Stale Data Persistence

*For any* cached data that becomes stale (older than 24 hours), the data should remain in the database and not be automatically deleted.

**Validates: Requirements 4.4**

### Property 10: Most Recent Record Selection

*For any* symbol with multiple cached records, the Cache_Manager should use the record with the most recent cached_at timestamp for staleness calculation and data retrieval.

**Validates: Requirements 4.5**

### Property 11: Market Status Cache Reporting

*For any* call to /api/market/status when cached data exists, the response should include cached_data_available=true, cached_stocks_count matching the database count, and last_cache_update matching the most recent cached_at timestamp.

**Validates: Requirements 5.1, 5.2, 5.3, 5.4**

### Property 12: Symbol Filtering

*For any* symbol parameter provided to /api/market/prices when serving cached data, only records matching that symbol should be returned in the response.

**Validates: Requirements 6.3**

### Property 13: HTTP Status Code Consistency

*For any* API request, the HTTP status codes should remain consistent with the original implementation (200 for success, 503 for service unavailable, etc.).

**Validates: Requirements 7.4**

### Example-Based Tests

The following scenarios require specific example-based tests rather than property-based tests:

1. **Database Write Failure Handling**: Simulate a database write failure and verify the system logs the error and continues serving from in-memory cache (Requirements 1.5, 8.2)

2. **Empty Database Error**: Test that when no cached data exists and scraper is unavailable, the API returns an appropriate error message (Requirements 2.4, 5.5, 6.5)

3. **Database Read Failure Handling**: Simulate a database read failure and verify appropriate error logging and fallback behavior (Requirements 8.1, 8.4)

4. **In-Memory Cache Fallback**: Simulate database failure with in-memory cache populated and verify data is served from memory with warning logs (Requirements 8.5)

## Testing Strategy

This feature will use a dual testing approach combining unit tests and property-based tests to ensure comprehensive coverage.

### Unit Tests

Unit tests will focus on specific examples, edge cases, and error conditions:

- **CacheManager persistence**: Test successful writes, duplicate handling, empty lists, malformed data
- **CacheManager retrieval**: Test with/without symbol filter, empty database, ordering
- **Staleness calculation**: Test boundary conditions (23h, 24h, 25h old data)
- **Data transformation**: Test database-to-API format conversion with various field combinations
- **API endpoints**: Test live data serving, cached data serving, error responses
- **Error handling**: Test database failures, connection issues, partial writes

### Property-Based Tests

Property-based tests will validate universal properties across randomized inputs. Each test will run a minimum of 100 iterations to ensure comprehensive coverage.

**Test Configuration:**
- Minimum 100 iterations per property test
- Use Python's `hypothesis` library for property-based testing
- Each test tagged with: `Feature: market-data-caching, Property {number}: {property_text}`

**Property Test Implementation:**

1. **Property 1-3 (Persistence)**: Generate random market data with various field combinations, persist to database, verify records exist with correct values

2. **Property 4 (Fallback)**: Generate random cached data, simulate scraper unavailability, verify API serves cached data

3. **Property 5 (Format)**: Generate random cached data, retrieve via API, verify structure matches live data format

4. **Property 6-7 (Metadata)**: Generate random cached data with various timestamps, verify metadata fields are correct

5. **Property 8-10 (Staleness)**: Generate cached data with timestamps ranging from 0-72 hours old, verify staleness calculation and data serving

6. **Property 11 (Status)**: Generate random cached data, call status endpoint, verify cache statistics

7. **Property 12 (Filtering)**: Generate cached data for multiple symbols, request specific symbol, verify filtering

8. **Property 13 (Status Codes)**: Make various API requests, verify HTTP status codes

**Generator Strategies:**

- **Market data**: Generate random stock symbols, prices (positive floats), volumes (positive integers), timestamps
- **Timestamps**: Generate timestamps from 0-72 hours in the past for staleness testing
- **Symbols**: Generate random 3-5 character uppercase strings
- **Edge cases**: Include empty strings, null values, boundary values in generators

### Integration Tests

Integration tests will verify end-to-end workflows:

1. **Full persistence cycle**: Scraper fetch → Cache persist → API retrieve
2. **Graceful degradation**: Live data → Scraper fails → Cached data served
3. **Background updater**: Verify background task persists data correctly
4. **WebSocket updates**: Verify cache updates trigger WebSocket broadcasts

### Test Database

All tests will use an in-memory SQLite database to ensure:
- Fast test execution
- Isolation between tests
- No side effects on production database
- Easy setup and teardown

**Setup pattern:**
```python
@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    yield SessionLocal
    engine.dispose()
```

### Coverage Goals

- **Line coverage**: Minimum 90% for CacheManager and modified API endpoints
- **Branch coverage**: Minimum 85% for error handling paths
- **Property coverage**: All 13 properties must have passing property-based tests
- **Edge case coverage**: All identified edge cases must have explicit unit tests

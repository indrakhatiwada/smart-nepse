# Implementation Plan: Market Data Caching

## Overview

This implementation adds persistent database caching to the NEPSE market data API. The approach uses a write-through caching strategy where data is written to both in-memory cache and database simultaneously. Read operations first attempt live data, then gracefully fall back to cached data when the scraper is unavailable or the market is closed.

Key implementation steps:
1. Create the CacheManager component for database operations
2. Integrate CacheManager with the background market updater
3. Modify API endpoints to support cached data fallback
4. Add cache metadata to API responses
5. Implement comprehensive testing (unit tests and property-based tests)

## Tasks

- [x] 1. Set up database migration and testing infrastructure
  - Create Alembic migration to add composite index on (symbol, date) for MarketDataCache table
  - Set up pytest fixtures for in-memory SQLite test database
  - Configure hypothesis library for property-based testing
  - _Requirements: Database optimization for query performance_

- [x] 2. Implement CacheManager core functionality
  - [x] 2.1 Create CacheManager class with initialization
    - Implement `__init__` method with db_session_factory parameter
    - Set up logger for the cache manager
    - Create file: `backend/cache/cache_manager.py` (or update existing)
    - _Requirements: 1.1, 1.2, 1.3_

  - [x] 2.2 Implement persist_market_data method
    - Write method to persist market data list to database
    - Implement upsert logic (update existing records for same symbol/date)
    - Map scraper fields to database fields (closePrice → close_price, etc.)
    - Add transaction handling with rollback on failure
    - Add error logging for database write failures
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

  - [ ]* 2.3 Write property tests for persistence (Properties 1-3)
    - **Property 1: Market Data Persistence** - For any valid market data list, all records should be stored in database
    - **Property 2: Complete Field Persistence** - For any record, all required fields should be populated
    - **Property 3: Idempotent Persistence** - For any record persisted multiple times, only one database record should exist
    - **Validates: Requirements 1.1, 1.2, 1.3, 1.4**

  - [x] 2.4 Implement get_cached_data method
    - Write method to retrieve cached data from database
    - Add optional symbol parameter for filtering
    - Order results by cached_at timestamp (most recent first)
    - Handle empty database case
    - Add error logging for database read failures
    - _Requirements: 2.1, 2.2, 2.5, 6.1, 6.3_

  - [ ]* 2.5 Write property test for cached data retrieval (Property 4)
    - **Property 4: Fallback to Cached Data** - For any API request when scraper unavailable, API should serve most recent cached data
    - **Validates: Requirements 2.1, 2.2, 2.5, 6.1**

  - [x] 2.6 Implement is_data_stale method
    - Write method to check if cached_at timestamp is older than 24 hours
    - Use current UTC time for comparison
    - Return boolean indicating staleness
    - _Requirements: 4.1, 4.2, 4.3_

  - [ ]* 2.7 Write property tests for staleness (Properties 8-10)
    - **Property 8: Staleness Determination** - For any cached data, is_stale should be true iff cached_at > 24 hours old
    - **Property 9: Stale Data Persistence** - For any stale data, it should remain in database (not deleted)
    - **Property 10: Most Recent Record Selection** - For any symbol with multiple records, use most recent cached_at
    - **Validates: Requirements 4.1, 4.3, 4.4, 4.5**

  - [x] 2.8 Implement transform_db_to_api_format method
    - Write method to convert MarketDataCache records to API response format
    - Map database fields to API fields (close_price → closePrice, etc.)
    - Calculate derived fields (change, changePercent, isUp)
    - Handle missing optional fields gracefully
    - _Requirements: 2.3, 6.2, 7.1, 7.5_

  - [ ]* 2.9 Write property test for format preservation (Property 5)
    - **Property 5: Format Preservation** - For any cached data, response structure should match live data format
    - **Validates: Requirements 2.3, 6.2, 7.1, 7.2, 7.5**

  - [x] 2.10 Implement get_cache_stats method
    - Write method to return cache statistics (count, last_update)
    - Query database for total cached stock count
    - Get most recent cached_at timestamp
    - Return dictionary with statistics
    - _Requirements: 5.2, 5.3, 5.4_

  - [ ]* 2.11 Write unit tests for CacheManager edge cases
    - Test handling of empty market data list
    - Test handling of malformed data (missing fields)
    - Test database write failure scenario
    - Test database read failure scenario
    - Test retrieval when no data exists
    - _Requirements: 1.5, 2.4, 8.1, 8.2, 8.4_

- [x] 3. Checkpoint - Ensure CacheManager tests pass
  - Run all CacheManager unit tests and property tests
  - Verify database operations work correctly
  - Ask the user if questions arise

- [x] 4. Integrate CacheManager with background market updater
  - [x] 4.1 Modify background_market_updater function
    - Import and initialize CacheManager with SessionLocal
    - Add call to cache_manager.persist_market_data() after successful scraper fetch
    - Wrap persistence call in try-except to handle failures gracefully
    - Add logging for successful persistence
    - File: `backend/api/main_api.py` or `backend/api/main_unified.py`
    - _Requirements: 1.1, 1.5, 8.2_

  - [ ]* 4.2 Write integration test for background updater
    - Test that background updater persists data to database
    - Test that persistence failures don't break the updater
    - Verify in-memory cache still works if database fails
    - _Requirements: 1.5, 8.2, 8.5_

- [x] 5. Update /api/market/status endpoint
  - [x] 5.1 Add cache statistics to status response
    - Initialize CacheManager in the endpoint
    - Call get_cache_stats() to retrieve cache information
    - Add cached_data_available, cached_stocks_count, last_cache_update fields to response
    - Handle case when no cached data exists (set cached_data_available=false)
    - Maintain backward compatibility with existing fields
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 7.2_

  - [ ]* 5.2 Write property test for market status cache reporting (Property 11)
    - **Property 11: Market Status Cache Reporting** - For any status call with cached data, response should include correct cache statistics
    - **Validates: Requirements 5.1, 5.2, 5.3, 5.4**

  - [ ]* 5.3 Write unit tests for status endpoint
    - Test response when market is open
    - Test response when market is closed with cached data
    - Test response when market is closed without cached data
    - Test cache statistics accuracy
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

- [x] 6. Update /api/market/prices endpoint with cached data fallback
  - [x] 6.1 Implement cached data fallback logic
    - Check if market_scraper is available and market is open
    - If unavailable/closed: call cache_manager.get_cached_data()
    - If symbol parameter provided: pass to get_cached_data for filtering
    - Transform cached data using transform_db_to_api_format
    - Add cache metadata fields (cached, cached_at, is_stale, data_age_hours)
    - Return 503 error if no cached data available
    - _Requirements: 2.1, 2.2, 2.4, 6.1, 6.3, 6.5_

  - [x] 6.2 Add cache metadata to all responses
    - For live data: add cached=false, data_age_hours=0
    - For cached data: add cached=true, cached_at, is_stale, data_age_hours
    - Calculate data_age_hours from cached_at timestamp
    - Ensure all fields present for consistency
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 6.4, 7.2, 7.3_

  - [ ]* 6.3 Write property tests for cache metadata (Properties 6-7)
    - **Property 6: Cache Metadata Completeness** - For any cached response, all metadata fields should be present and correct
    - **Property 7: Live Data Metadata** - For any live response, cached field should be false
    - **Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 6.4, 7.3**

  - [ ]* 6.4 Write property test for symbol filtering (Property 12)
    - **Property 12: Symbol Filtering** - For any symbol parameter with cached data, only matching records should be returned
    - **Validates: Requirements 6.3**

  - [ ]* 6.5 Write property test for HTTP status codes (Property 13)
    - **Property 13: HTTP Status Code Consistency** - For any API request, status codes should remain consistent (200 for success, 503 for unavailable)
    - **Validates: Requirements 7.4**

  - [ ]* 6.6 Write unit tests for prices endpoint
    - Test serving live data when scraper available
    - Test fallback to cached data when scraper unavailable
    - Test symbol filtering with cached data
    - Test error response when no data available (503)
    - Test cache metadata in responses
    - Test stale data served with is_stale=true
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3, 3.4, 3.5, 4.3, 6.1, 6.2, 6.3, 6.4, 6.5_

- [x] 7. Checkpoint - Ensure API endpoint tests pass
  - Run all API endpoint unit tests and property tests
  - Verify cached data fallback works correctly
  - Verify cache metadata is accurate
  - Ask the user if questions arise

- [x] 8. Implement error handling and logging
  - [x] 8.1 Add comprehensive error logging
    - Add INFO logs for successful cache operations
    - Add WARNING logs for stale data served and fallback scenarios
    - Add ERROR logs for database failures with full stack traces
    - Add DEBUG logs for cache hits/misses
    - _Requirements: 8.1, 8.2, 8.4_

  - [x] 8.2 Implement graceful degradation for database failures
    - Ensure database write failures don't break API
    - Implement fallback to in-memory cache when database unavailable
    - Add appropriate error messages for clients
    - Test database connection retry logic
    - _Requirements: 1.5, 8.2, 8.3, 8.5_

  - [ ]* 8.3 Write unit tests for error scenarios
    - Test database write failure handling
    - Test database read failure handling
    - Test in-memory cache fallback when database fails
    - Test error messages returned to clients
    - Test logging output for various error scenarios
    - _Requirements: 1.5, 8.1, 8.2, 8.4, 8.5_

- [ ] 9. Final integration and validation
  - [x] 9.1 Run full test suite
    - Execute all unit tests
    - Execute all property-based tests (minimum 100 iterations each)
    - Verify test coverage meets goals (90% line coverage, 85% branch coverage)
    - Fix any failing tests
    - _Requirements: All requirements_

  - [x] 9.2 Manual testing and validation
    - Start the application and verify background updater persists data
    - Test /api/market/status with and without cached data
    - Test /api/market/prices with live data
    - Simulate scraper failure and verify cached data fallback
    - Verify cache metadata accuracy in responses
    - Test with stale data (>24 hours old)
    - _Requirements: All requirements_

  - [-] 9.3 Update documentation
    - Add docstrings to all CacheManager methods
    - Document cache metadata fields in API documentation
    - Add comments explaining error handling logic
    - Update README if necessary
    - _Requirements: Documentation for maintainability_

- [~] 10. Final checkpoint - Complete implementation
  - Ensure all tests pass
  - Verify all requirements are met
  - Ask the user if questions arise or if ready for deployment

## Notes

- Tasks marked with `*` are optional test-related sub-tasks that can be skipped for faster MVP
- Each task references specific requirements for traceability
- Property-based tests use Python's `hypothesis` library with minimum 100 iterations
- All tests use in-memory SQLite database for fast execution and isolation
- CacheManager is the central component coordinating between in-memory cache and database
- Graceful degradation ensures API continues working even if database fails
- Cache metadata provides transparency about data freshness to API consumers

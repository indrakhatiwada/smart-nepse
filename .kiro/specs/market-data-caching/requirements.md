# Requirements Document

## Introduction

This feature implements persistent caching of market data for the NEPSE API to ensure continuous data availability even when the market is closed or the scraper is unavailable. Currently, market data is only stored in an in-memory dictionary that is lost on server restart, and the API returns errors when the market is closed instead of serving cached data. This feature will utilize the existing but unused `MarketDataCache` database model to provide persistent storage and graceful fallback to cached data.

## Glossary

- **Market_Data_API**: The NEPSE API endpoints that serve stock market data to clients
- **Market_Scraper**: The NepseScraper component that fetches live market data from NEPSE
- **Cache_Manager**: The component responsible for persisting and retrieving market data from the database
- **MarketDataCache_Table**: The database table defined in the MarketDataCache model for storing historical market data
- **Stale_Data**: Cached market data that is older than a defined threshold (24 hours)
- **Cache_Metadata**: Information about when data was cached and whether it is stale

## Requirements

### Requirement 1: Persist Market Data to Database

**User Story:** As a system administrator, I want market data to be automatically saved to the database whenever successfully fetched, so that the data persists across server restarts.

#### Acceptance Criteria

1. WHEN the Market_Scraper successfully fetches market data, THE Cache_Manager SHALL persist all stock records to the MarketDataCache_Table
2. WHEN persisting market data, THE Cache_Manager SHALL store symbol, date, open_price, high_price, low_price, close_price, volume, turnover, trades_count, and cached_at timestamp
3. WHEN persisting market data, THE Cache_Manager SHALL record the data_source as "nepse_api"
4. WHEN market data is persisted, THE Cache_Manager SHALL update existing records for the same symbol and date rather than creating duplicates
5. WHEN database persistence fails, THE Cache_Manager SHALL log the error and continue serving data from the in-memory cache

### Requirement 2: Serve Cached Data When Live Data Unavailable

**User Story:** As an API consumer, I want to receive cached market data when the market is closed or the scraper is unavailable, so that I can always access market information even if it's slightly stale.

#### Acceptance Criteria

1. WHEN the Market_Scraper is unavailable and a client requests market data, THE Market_Data_API SHALL retrieve the most recent cached data from the MarketDataCache_Table
2. WHEN the market is closed and a client requests market data, THE Market_Data_API SHALL serve cached data from the MarketDataCache_Table
3. WHEN serving cached data, THE Market_Data_API SHALL include all fields from the original market data response
4. WHEN no cached data exists in the database, THE Market_Data_API SHALL return an error message indicating no data is available
5. WHEN cached data is served, THE Market_Data_API SHALL prioritize the most recent data by cached_at timestamp

### Requirement 3: Include Cache Metadata in API Responses

**User Story:** As an API consumer, I want to know when the data was cached and whether it's stale, so that I can make informed decisions based on data freshness.

#### Acceptance Criteria

1. WHEN serving cached data, THE Market_Data_API SHALL include a "cached" boolean field set to true
2. WHEN serving cached data, THE Market_Data_API SHALL include a "cached_at" timestamp field showing when the data was stored
3. WHEN serving cached data, THE Market_Data_API SHALL include an "is_stale" boolean field indicating if data is older than 24 hours
4. WHEN serving live data, THE Market_Data_API SHALL include a "cached" boolean field set to false
5. WHEN serving any data, THE Market_Data_API SHALL include a "data_age_hours" field showing the age of the data in hours

### Requirement 4: Implement Cache Expiration Strategy

**User Story:** As a system administrator, I want a clear definition of when cached data is considered stale, so that users understand the freshness of the data they receive.

#### Acceptance Criteria

1. THE Cache_Manager SHALL define data as stale when the cached_at timestamp is older than 24 hours from the current time
2. WHEN calculating staleness, THE Cache_Manager SHALL use the cached_at field from the MarketDataCache_Table
3. WHEN data is marked as stale, THE Cache_Manager SHALL still serve the data but include the is_stale flag
4. THE Cache_Manager SHALL NOT automatically delete stale data from the database
5. WHEN multiple cached records exist for the same symbol, THE Cache_Manager SHALL use the most recent cached_at timestamp for staleness calculation

### Requirement 5: Update Market Status Endpoint

**User Story:** As an API consumer, I want the market status endpoint to indicate cached data availability, so that I know whether I can retrieve market data even when the market is closed.

#### Acceptance Criteria

1. WHEN the market is closed, THE Market_Data_API SHALL include a "cached_data_available" boolean field in the /api/market/status response
2. WHEN cached data exists in the MarketDataCache_Table, THE Market_Data_API SHALL set cached_data_available to true
3. WHEN cached data exists, THE Market_Data_API SHALL include a "cached_stocks_count" field showing the number of cached stock records
4. WHEN cached data exists, THE Market_Data_API SHALL include a "last_cache_update" timestamp field showing the most recent cached_at time
5. WHEN no cached data exists, THE Market_Data_API SHALL set cached_data_available to false

### Requirement 6: Update Market Prices Endpoint

**User Story:** As an API consumer, I want the prices endpoint to automatically serve cached data when live data is unavailable, so that I receive a seamless experience without manual fallback logic.

#### Acceptance Criteria

1. WHEN the /api/market/prices endpoint is called and live data is unavailable, THE Market_Data_API SHALL automatically query the MarketDataCache_Table
2. WHEN serving cached prices, THE Market_Data_API SHALL transform database records into the same response format as live data
3. WHEN a symbol parameter is provided and live data is unavailable, THE Market_Data_API SHALL filter cached data by the requested symbol
4. WHEN cached data is served, THE Market_Data_API SHALL include all Cache_Metadata fields in the response
5. WHEN both live data and cached data are unavailable, THE Market_Data_API SHALL return an error with status code 503

### Requirement 7: Maintain Backward Compatibility

**User Story:** As an API consumer, I want the API response format to remain consistent, so that my existing client code continues to work without modifications.

#### Acceptance Criteria

1. WHEN serving cached data, THE Market_Data_API SHALL maintain the same JSON structure as live data responses
2. WHEN adding Cache_Metadata fields, THE Market_Data_API SHALL add them as additional fields without removing existing fields
3. WHEN the "cached" field is false, THE Market_Data_API SHALL still include the field in the response for consistency
4. THE Market_Data_API SHALL continue to return the same HTTP status codes for success and error cases
5. WHEN serving cached data, THE Market_Data_API SHALL preserve all stock data fields (symbol, closePrice, openPrice, highPrice, lowPrice, volume, etc.)

### Requirement 8: Handle Database Errors Gracefully

**User Story:** As a system administrator, I want the system to handle database errors gracefully, so that temporary database issues don't cause complete API failures.

#### Acceptance Criteria

1. WHEN a database query fails while retrieving cached data, THE Cache_Manager SHALL log the error with full details
2. WHEN a database write fails while persisting data, THE Cache_Manager SHALL continue serving data from the in-memory cache
3. WHEN a database connection is unavailable, THE Cache_Manager SHALL attempt to reconnect on the next operation
4. WHEN database operations fail, THE Market_Data_API SHALL return appropriate error messages to clients
5. IF the in-memory cache has data and the database fails, THE Market_Data_API SHALL serve data from the in-memory cache with a warning in the logs

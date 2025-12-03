## ADDED Requirements
### Requirement: Weather Station Scraping
The system SHALL fetch recent observations from a configured public weather station endpoint, normalize them, and write the results to local storage for analysis.

#### Scenario: CLI run collects latest data
- **WHEN** the user runs the scraper with a station identifier, time window, and output file
- **THEN** the scraper fetches the latest window (default 24 hours), respects a 1 req/sec rate limit with a polite User-Agent, and writes CSV/Parquet with timestamps, temperature, humidity, wind, and station metadata columns

#### Scenario: Invalid station id errors fast
- **WHEN** the provided station identifier is missing or not supported by the source endpoint
- **THEN** the scraper exits with a clear validation error and avoids repeated requests

#### Scenario: Network failure is retried and logged
- **WHEN** a request fails with a transient HTTP error or timeout
- **THEN** the scraper retries with capped backoff, logs the failure, and returns a non-zero exit code if it cannot complete

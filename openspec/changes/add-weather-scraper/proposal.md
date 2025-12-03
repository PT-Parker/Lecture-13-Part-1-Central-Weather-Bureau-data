# Change: Add weather station scraper

## Why
We need a reliable, reproducible weather dataset to demonstrate IoT data acquisition, cleaning, and visualization without depending on unstable live endpoints during class.

## What Changes
- Add a CLI-driven scraper for a public weather station page with configurable station ID, time window, and output file path
- Normalize observations into pandas DataFrames and persist CSV/Parquet with metadata (timestamps, units, station info)
- Provide a sample notebook showing a full run (fetch, clean, quick plots) using cached/raw data to avoid repeated hits to the source

## Impact
- Affected specs: weather-collection
- Affected code: scrapers/weather.py, notebooks/weather-scraper.ipynb, data/weather/*.csv (new)

# Project Context

## Purpose
Lecture-sized IoT data acquisition exercises focused on teaching web scraping, cleaning, and preparing datasets for downstream analysis and visualization.

## Tech Stack
- Python 3.11.x
- Jupyter notebooks for exploration and demos
- requests + BeautifulSoup4 for HTTP fetch and HTML parsing
- pandas for cleaning/reshaping scraped tabular data
- matplotlib/seaborn for quick visual checks
- dotenv for local secrets and configuration

## Project Conventions

### Code Style
- PEP 8 style with snake_case naming; prefer type hints and docstrings on public functions
- Keep notebooks concise; move reusable logic into modules under `scrapers/` or `utils/`
- Use environment variables/config files for endpoints and keys instead of hardcoding

### Architecture Patterns
- Each scraper splits into fetch (network), parse (HTML/JSON to structured data), and normalize (clean to pandas DataFrame) functions
- Shared utilities handle retries, headers, rate limiting, and logging
- Notebooks import scraper modules rather than mixing networking and visualization cells

### Testing Strategy
- pytest for module-level logic (parsing/normalization); keep fixtures small and deterministic
- Smoke-test notebooks by running end-to-end with cached sample responses when possible
- Validate polite scraping: honor robots.txt, delays, and user-agent settings

### Git Workflow
- Feature branches named `feature/<short-topic>`; keep `main` stable and runnable
- Prefer small, reviewable PRs; rebase before merge to keep history linear
- Commit messages in present tense with concise scope (Conventional Commits optional, not required)

## Domain Context
- Focus on IoT-adjacent public data sources (e.g., weather, air quality, transport telemetry) to illustrate acquisition and preprocessing
- Target sites may serve Traditional Chinese content; watch for encoding differences and localized number/date formats

## Important Constraints
- Always respect robots.txt and published rate limits; default to 1–2 req/sec with jitter unless explicitly allowed faster
- Include a descriptive User-Agent and avoid scraping behind authentication unless permitted
- Prefer caching/sample payloads for instruction to avoid stressing upstream sites
- Keep outputs reproducible: pin dependencies and record data source URLs/timestamps in notebooks

## External Dependencies
- Public web pages and open-data APIs providing IoT-relevant datasets (weather stations, AQI dashboards, transport feeds)
- Optional proxy support for sites with regional access controls

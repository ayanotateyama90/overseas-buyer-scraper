# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the App

```bash
# Install dependencies (once)
pip install -r requirements.txt
playwright install chromium

# Start the Flask dev server
python run.py
# App runs at http://localhost:5000
```

The app uses SQLite by default (`buyer_scraper.db` in the project root). PostgreSQL is supported by setting `database_url` in `config.yaml` or the `DATABASE_URL` environment variable.

## Architecture

This is a Flask web app for scraping B2B buyer leads from directory sites.

**Request flow for a scrape job:**
1. Browser POSTs to `/scrape/start` → creates a `ScrapeRun` row, spawns a background `threading.Thread`
2. Thread runs `engine.run_scrape_job()` → iterates source adapters → inserts `StagingRecord` rows → pushes events to a `queue.Queue`
3. Browser opens `EventSource` at `/scrape/progress/<run_id>` → SSE stream reads from that queue and yields JSON events
4. After scraping, `pipeline.run_pipeline()` deduplicates, validates, and promotes staging records to `Result` rows
5. Results are browsable at `/results/<run_id>` and exportable as CSV/Excel

**Key modules:**
- `buyer_scraper/engine.py` — Playwright page fetching, adapter loading via `importlib`, per-run `queue.Queue` for SSE
- `buyer_scraper/pipeline.py` — dedup → email regex validate → URL HEAD check → promote to `Result`
- `buyer_scraper/adapter_gen.py` — calls Claude API (`claude-sonnet-4-6`) to generate a new adapter from page HTML; uses prompt caching on system prompt
- `buyer_scraper/db.py` — SQLAlchemy models: `ScrapeRun`, `StagingRecord`, `Result`
- `buyer_scraper/config.py` — load/save `config.yaml`; `get_database_url()` returns SQLite path when no PostgreSQL URL is configured
- `buyer_scraper/registry.py` — load/save `sources.yaml` source registry

**Adapters** live in `adapters/` as standalone `.py` files. Each must subclass `BaseAdapter` (`buyer_scraper/base_adapter.py`) and implement `build_url(keyword, country, page) -> str` and `parse(html) -> list[dict]`. The dict keys are `company`, `location`, `email`, `website_url`. `adapters/ec21.py` is the hand-written reference implementation.

Adapters are loaded dynamically at runtime via `engine.load_adapter(path)` using `importlib.util.spec_from_file_location`. New adapters generated via the Sources UI are written as `adapters/<slug>.candidate.py` until approved, then renamed to `adapters/<slug>.py`.

**Routes are blueprints** registered in `buyer_scraper/app.py`:
- `routes/dashboard.py` — `GET /`, `POST /scrape/start`, `GET /scrape/progress/<run_id>` (SSE)
- `routes/sources.py` — source CRUD + adapter generate/approve/reject
- `routes/results.py` — `/runs`, `/results/<run_id>`, `/results/<run_id>/export`
- `routes/config_routes.py` — `/config` GET/POST

**Frontend** is pure vanilla JS in `static/js/app.js` with no build step. SSE progress uses the browser's native `EventSource` API. All source management (add/approve/reject/test) uses `fetch()` AJAX with no page reloads.

**CSS layout:** sidebar is `position: fixed; width: 240px` and `.main` uses `margin-left: 240px`. Do not add `display: grid` to `body` — that conflicts with the fixed sidebar and breaks the layout.

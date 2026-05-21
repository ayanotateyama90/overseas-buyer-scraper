import asyncio
import importlib.util
import os
import queue
import random
import threading
import time
from datetime import datetime, timezone

from .base_adapter import BaseAdapter
from .db import db, ScrapeRun, StagingRecord
from .config import load_config

ADAPTERS_DIR = os.path.join(os.path.dirname(__file__), "..", "adapters")

_progress_queues: dict[str, queue.Queue] = {}
_progress_queues_lock = threading.Lock()


def get_progress_queue(run_id: str) -> queue.Queue:
    with _progress_queues_lock:
        if run_id not in _progress_queues:
            _progress_queues[run_id] = queue.Queue()
        return _progress_queues[run_id]


def remove_progress_queue(run_id: str) -> None:
    with _progress_queues_lock:
        _progress_queues.pop(run_id, None)


def load_adapter(adapter_path: str) -> BaseAdapter:
    abs_path = os.path.abspath(adapter_path)
    module_name = os.path.splitext(os.path.basename(abs_path))[0]
    spec = importlib.util.spec_from_file_location(module_name, abs_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for attr in dir(module):
        cls = getattr(module, attr)
        if (
            isinstance(cls, type)
            and issubclass(cls, BaseAdapter)
            and cls is not BaseAdapter
        ):
            return cls()
    raise ValueError(f"No BaseAdapter subclass found in {adapter_path}")


async def _fetch_page(url: str, proxy: str | None = None) -> str:
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        launch_kwargs = {}
        if proxy:
            launch_kwargs["proxy"] = {"server": proxy}
        browser = await pw.chromium.launch(headless=True, **launch_kwargs)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        )
        page = await context.new_page()
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        html = await page.content()
        await browser.close()
        return html


def fetch_page_sync(url: str, proxy: str | None = None) -> str:
    return asyncio.run(_fetch_page(url, proxy))


def _get_proxy(config: dict, counter: list[int]) -> str | None:
    proxy_file = config.get("proxy_file", "")
    if not proxy_file or not os.path.exists(proxy_file):
        return None
    with open(proxy_file) as f:
        proxies = [line.strip() for line in f if line.strip()]
    if not proxies:
        return None
    proxy = proxies[counter[0] % len(proxies)]
    counter[0] += 1
    return proxy


def run_scrape_job(
    app,
    run_id: str,
    keyword: str,
    country: str,
    sources: list[dict],
    max_results: int,
    filters: dict,
):
    pq = get_progress_queue(run_id)
    config = load_config()
    proxy_counter = [0]
    total = 0

    with app.app_context():
        try:
            for source in sources:
                adapter_path = source.get("adapter", "")
                try:
                    adapter = load_adapter(adapter_path)
                except Exception as e:
                    pq.put({"event": "error", "source": source["name"], "message": str(e)})
                    continue

                page = 1
                source_done = False
                while not source_done and total < max_results:
                    url = adapter.build_url(keyword, country, page)
                    proxy = _get_proxy(config, proxy_counter)
                    delay = random.uniform(2, 5)
                    time.sleep(delay)

                    try:
                        html = fetch_page_sync(url, proxy)
                    except Exception as e:
                        pq.put({"event": "error", "source": source["name"], "message": str(e)})
                        break

                    records = adapter.parse(html)
                    if not records:
                        break

                    for rec in records:
                        if total >= max_results:
                            source_done = True
                            break
                        staging = StagingRecord(
                            job_id=run_id,
                            source=source["name"],
                            company=rec.get("company", ""),
                            location=rec.get("location", ""),
                            email=rec.get("email", ""),
                            website_url=rec.get("website_url", ""),
                            raw_html_snippet=html[:500],
                            status="pending",
                        )
                        db.session.add(staging)
                        db.session.commit()
                        total += 1
                        pq.put({"event": "record", "data": rec, "total": total})

                    page += 1

            from .pipeline import run_pipeline
            promoted = run_pipeline(run_id, filters)

            run = db.session.get(ScrapeRun, run_id)
            if run:
                run.finished_at = datetime.now(timezone.utc)
                run.record_count = promoted
                run.status = "done"
                db.session.commit()

            pq.put({"event": "done", "run_id": run_id, "total": promoted})

        except Exception as e:
            run = db.session.get(ScrapeRun, run_id)
            if run:
                run.status = "failed"
                run.finished_at = datetime.now(timezone.utc)
                db.session.commit()
            pq.put({"event": "error", "message": str(e)})
        finally:
            pq.put(None)  # sentinel to close SSE stream

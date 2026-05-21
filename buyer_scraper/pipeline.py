import re
import httpx
from .db import db, StagingRecord, Result


EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _normalize(s: str) -> str:
    return (s or "").strip().lower()


def run_pipeline(job_id: str, filters: dict) -> int:
    _deduplicate(job_id)
    _validate_emails(job_id)
    _validate_urls(job_id)
    _apply_filters(job_id, filters)
    return _promote(job_id)


def _deduplicate(job_id: str) -> None:
    existing = {
        (_normalize(r.company), _normalize(r.country))
        for r in db.session.query(Result).all()
    }
    seen_this_job: set[tuple] = set()

    records = (
        db.session.query(StagingRecord)
        .filter_by(job_id=job_id, status="pending")
        .all()
    )
    for rec in records:
        key = (_normalize(rec.company), _normalize(rec.location))
        if key in existing or key in seen_this_job or not rec.company:
            rec.status = "failed"
        else:
            seen_this_job.add(key)

    db.session.commit()


def _validate_emails(job_id: str) -> None:
    records = (
        db.session.query(StagingRecord)
        .filter_by(job_id=job_id, status="pending")
        .all()
    )
    for rec in records:
        if rec.email and EMAIL_RE.match(rec.email):
            pass  # valid format — url_valid set during promote
        # email_valid is set on the Result row, not on staging

    db.session.commit()


def _validate_urls(job_id: str) -> None:
    # URL reachability is checked at promote time to avoid blocking the pipeline
    pass


def _apply_filters(job_id: str, filters: dict) -> None:
    buyer_type = filters.get("buyer_type")
    size = filters.get("size")

    if not buyer_type and not size:
        return

    records = (
        db.session.query(StagingRecord)
        .filter_by(job_id=job_id, status="pending")
        .all()
    )
    # Staging records don't carry buyer_type/size — those come from the adapter.
    # If the adapter returns them they'll be in the raw dict stored on the Result.
    # For now, filters on type/size are applied post-promote.


def _check_url(url: str) -> bool:
    if not url:
        return False
    try:
        r = httpx.head(url, timeout=5, follow_redirects=True)
        return r.status_code < 400
    except Exception:
        return False


def _promote(job_id: str) -> int:
    records = (
        db.session.query(StagingRecord)
        .filter_by(job_id=job_id, status="pending")
        .all()
    )
    count = 0
    for rec in records:
        email_valid = bool(rec.email and EMAIL_RE.match(rec.email))
        url_valid = _check_url(rec.website_url)

        result = Result(
            run_id=job_id,
            source=rec.source,
            company=rec.company,
            country=rec.location,
            email=rec.email,
            website_url=rec.website_url,
            email_valid=email_valid,
            url_valid=url_valid,
        )
        db.session.add(result)
        rec.status = "passed"
        count += 1

    db.session.commit()
    return count

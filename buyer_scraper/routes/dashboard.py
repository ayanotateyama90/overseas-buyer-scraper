import json
import threading

from flask import Blueprint, jsonify, render_template, request, Response, stream_with_context

from ..db import db, ScrapeRun
from ..engine import run_scrape_job, get_progress_queue, remove_progress_queue
from ..registry import load_registry

bp = Blueprint("dashboard", __name__)

COUNTRIES = [
    ("AF", "Afghanistan"), ("AL", "Albania"), ("DZ", "Algeria"), ("AR", "Argentina"),
    ("AU", "Australia"), ("AT", "Austria"), ("BD", "Bangladesh"), ("BE", "Belgium"),
    ("BR", "Brazil"), ("CA", "Canada"), ("CL", "Chile"), ("CN", "China"),
    ("CO", "Colombia"), ("HR", "Croatia"), ("CZ", "Czech Republic"), ("DK", "Denmark"),
    ("EG", "Egypt"), ("FI", "Finland"), ("FR", "France"), ("DE", "Germany"),
    ("GH", "Ghana"), ("GR", "Greece"), ("HK", "Hong Kong"), ("HU", "Hungary"),
    ("IN", "India"), ("ID", "Indonesia"), ("IR", "Iran"), ("IE", "Ireland"),
    ("IL", "Israel"), ("IT", "Italy"), ("JP", "Japan"), ("JO", "Jordan"),
    ("KE", "Kenya"), ("KR", "South Korea"), ("KW", "Kuwait"), ("LB", "Lebanon"),
    ("MY", "Malaysia"), ("MX", "Mexico"), ("MA", "Morocco"), ("NL", "Netherlands"),
    ("NZ", "New Zealand"), ("NG", "Nigeria"), ("NO", "Norway"), ("PK", "Pakistan"),
    ("PE", "Peru"), ("PH", "Philippines"), ("PL", "Poland"), ("PT", "Portugal"),
    ("QA", "Qatar"), ("RO", "Romania"), ("RU", "Russia"), ("SA", "Saudi Arabia"),
    ("SG", "Singapore"), ("ZA", "South Africa"), ("ES", "Spain"), ("LK", "Sri Lanka"),
    ("SE", "Sweden"), ("CH", "Switzerland"), ("TW", "Taiwan"), ("TH", "Thailand"),
    ("TN", "Tunisia"), ("TR", "Turkey"), ("AE", "UAE"), ("GB", "United Kingdom"),
    ("US", "United States"), ("VN", "Vietnam"),
]


@bp.route("/")
def index():
    sources = load_registry()
    return render_template("dashboard.html", countries=COUNTRIES, sources=sources)


@bp.route("/scrape/start", methods=["POST"])
def scrape_start():
    data = request.get_json() or request.form
    keyword = (data.get("keyword") or "").strip()
    country = (data.get("country") or "").strip()
    max_results = int(data.get("max_results") or 500)
    source_name = (data.get("source") or "").strip()
    buyer_type = (data.get("buyer_type") or "").strip()
    size = (data.get("size") or "").strip()
    hs_code = (data.get("hs_code") or "").strip()

    if not keyword or not country:
        return jsonify({"error": "keyword and country are required"}), 400

    all_sources = load_registry()
    if source_name:
        sources = [s for s in all_sources if s["name"] == source_name and s["status"] == "active"]
    else:
        sources = [s for s in all_sources if s["status"] == "active"]

    if not sources:
        return jsonify({"error": "No active sources available. Add a source first."}), 400

    run = ScrapeRun(keyword=keyword, country=country, hs_code=hs_code or None, status="running")
    db.session.add(run)
    db.session.commit()
    run_id = run.id

    filters = {"buyer_type": buyer_type, "size": size}

    from .. import app as _  # avoid circular — use current_app instead
    from flask import current_app
    app = current_app._get_current_object()

    t = threading.Thread(
        target=run_scrape_job,
        args=(app, run_id, keyword, country, sources, max_results, filters),
        daemon=True,
    )
    t.start()

    return jsonify({"run_id": run_id})


@bp.route("/scrape/progress/<run_id>")
def scrape_progress(run_id: str):
    pq = get_progress_queue(run_id)

    def generate():
        while True:
            item = pq.get()
            if item is None:
                yield "data: {\"event\": \"closed\"}\n\n"
                break
            yield f"data: {json.dumps(item)}\n\n"
        remove_progress_queue(run_id)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

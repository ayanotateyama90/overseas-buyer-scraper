import os
import importlib.util

from flask import Blueprint, jsonify, render_template, request

from ..adapter_gen import generate_adapter
from ..engine import fetch_page_sync, load_adapter
from ..registry import load_registry, register_source, remove_source, get_source

bp = Blueprint("sources", __name__)

ADAPTERS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "adapters")


@bp.route("/sources")
def sources_page():
    sources = load_registry()
    return render_template("sources.html", sources=sources)


@bp.route("/sources/add", methods=["POST"])
def add_source():
    data = request.get_json() or request.form
    url = (data.get("url") or "").strip()
    if not url:
        return jsonify({"error": "URL is required"}), 400

    try:
        html = fetch_page_sync(url)
    except Exception as e:
        return jsonify({"error": f"Failed to fetch page: {e}"}), 500

    try:
        slug, classname, code = generate_adapter(url, html)
    except Exception as e:
        return jsonify({"error": f"Adapter generation failed: {e}"}), 500

    candidate_path = os.path.join(ADAPTERS_DIR, f"{slug}_candidate.py")
    os.makedirs(ADAPTERS_DIR, exist_ok=True)
    with open(candidate_path, "w", encoding="utf-8") as f:
        f.write(code)

    try:
        adapter = load_adapter(candidate_path)
        from urllib.parse import urlparse
        parsed = urlparse(url)
        test_url = adapter.build_url("sample product", "US", 1)
        test_html = fetch_page_sync(test_url)
        sample_records = adapter.parse(test_html)[:5]
    except Exception as e:
        sample_records = []
        test_error = str(e)
    else:
        test_error = None

    return jsonify({
        "slug": slug,
        "candidate_path": candidate_path,
        "sample_records": sample_records,
        "test_error": test_error,
    })


@bp.route("/sources/approve", methods=["POST"])
def approve_source():
    data = request.get_json() or request.form
    slug = (data.get("slug") or "").strip()
    url = (data.get("url") or "").strip()
    candidate_path = (data.get("candidate_path") or "").strip()

    if not slug or not candidate_path:
        return jsonify({"error": "slug and candidate_path are required"}), 400

    approved_path = os.path.join(ADAPTERS_DIR, f"{slug}.py")
    if os.path.exists(candidate_path):
        os.rename(candidate_path, approved_path)
    else:
        return jsonify({"error": "Candidate file not found"}), 404

    register_source(slug, url, approved_path)
    return jsonify({"success": True, "name": slug, "adapter": approved_path})


@bp.route("/sources/reject", methods=["POST"])
def reject_source():
    data = request.get_json() or request.form
    candidate_path = (data.get("candidate_path") or "").strip()
    if candidate_path and os.path.exists(candidate_path):
        os.remove(candidate_path)
    return jsonify({"success": True})


@bp.route("/sources/remove", methods=["POST"])
def remove_source_route():
    data = request.get_json() or request.form
    name = (data.get("name") or "").strip()
    source = get_source(name)
    if source:
        adapter_path = source.get("adapter", "")
        if adapter_path and os.path.exists(adapter_path):
            os.remove(adapter_path)
    remove_source(name)
    return jsonify({"success": True})


@bp.route("/sources/test/<name>")
def test_source(name: str):
    source = get_source(name)
    if not source:
        return jsonify({"error": "Source not found"}), 404

    try:
        adapter = load_adapter(source["adapter"])
        test_url = adapter.build_url("sample product", "US", 1)
        html = fetch_page_sync(test_url)
        records = adapter.parse(html)[:5]
        return jsonify({"records": records, "test_url": test_url})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route("/sources/regen/<name>", methods=["POST"])
def regen_source(name: str):
    source = get_source(name)
    if not source:
        return jsonify({"error": "Source not found"}), 404

    url = source["url"]
    try:
        html = fetch_page_sync(url)
        slug, classname, code = generate_adapter(url, html)
        adapter_path = os.path.join(ADAPTERS_DIR, f"{slug}.py")
        with open(adapter_path, "w", encoding="utf-8") as f:
            f.write(code)
        register_source(slug, url, adapter_path)
        return jsonify({"success": True, "slug": slug})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

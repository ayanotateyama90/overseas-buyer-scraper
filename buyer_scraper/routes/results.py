from flask import Blueprint, render_template, request, send_file, jsonify

from ..db import db, ScrapeRun, Result
from ..exporter import export_csv, export_xlsx

bp = Blueprint("results", __name__)


@bp.route("/runs")
def runs_list():
    runs = db.session.query(ScrapeRun).order_by(ScrapeRun.started_at.desc()).all()
    return render_template("runs.html", runs=runs)


@bp.route("/results/<run_id>")
def results_page(run_id: str):
    run = db.session.get(ScrapeRun, run_id)
    if not run:
        return "Run not found", 404

    page = int(request.args.get("page", 1))
    per_page = 50
    query = db.session.query(Result).filter_by(run_id=run_id)
    total = query.count()
    records = query.offset((page - 1) * per_page).limit(per_page).all()
    total_pages = (total + per_page - 1) // per_page

    return render_template(
        "results.html",
        run=run,
        records=records,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@bp.route("/results/<run_id>/export")
def export_results(run_id: str):
    fmt = request.args.get("format", "csv").lower()
    run = db.session.get(ScrapeRun, run_id)
    if not run:
        return "Run not found", 404

    if fmt == "xlsx":
        buf = export_xlsx(run_id)
        filename = f"buyers_{run.keyword}_{run.country}.xlsx"
        mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        buf = export_csv(run_id)
        filename = f"buyers_{run.keyword}_{run.country}.csv"
        mimetype = "text/csv"

    return send_file(
        buf,
        mimetype=mimetype,
        as_attachment=True,
        download_name=filename,
    )

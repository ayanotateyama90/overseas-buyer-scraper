from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash

from ..config import load_config, save_config

bp = Blueprint("config", __name__)


@bp.route("/config")
def config_page():
    cfg = load_config()
    return render_template("config.html", config=cfg)


@bp.route("/config", methods=["POST"])
def config_save():
    cfg = load_config()
    data = request.form

    if data.get("api_key"):
        cfg["api_key"] = data["api_key"].strip()
    if "proxy_file" in data:
        cfg["proxy_file"] = data["proxy_file"].strip()
    if data.get("database_url"):
        cfg["database_url"] = data["database_url"].strip()

    save_config(cfg)
    flash("Configuration saved.", "success")
    return redirect(url_for("config.config_page"))

import os
import yaml

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.yaml")


def load_config() -> dict:
    path = os.path.abspath(CONFIG_PATH)
    if not os.path.exists(path):
        return {"api_key": "", "proxy_file": "", "database_url": ""}
    with open(path, "r") as f:
        return yaml.safe_load(f) or {}


def save_config(data: dict) -> None:
    path = os.path.abspath(CONFIG_PATH)
    with open(path, "w") as f:
        yaml.dump(data, f, default_flow_style=False)


def get_database_url() -> str:
    configured = os.environ.get("DATABASE_URL") or load_config().get("database_url", "")
    if configured and not configured.startswith("postgresql://postgres:postgres@localhost:5432/buyer_scraper"):
        return configured
    # Default: SQLite in the project root (no server required)
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "buyer_scraper.db"))
    return f"sqlite:///{db_path}"

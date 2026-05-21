import os
import yaml

REGISTRY_PATH = os.path.join(os.path.dirname(__file__), "..", "sources.yaml")


def load_registry() -> list[dict]:
    path = os.path.abspath(REGISTRY_PATH)
    if not os.path.exists(path):
        return []
    with open(path, "r") as f:
        data = yaml.safe_load(f) or {}
    return data.get("sources", [])


def save_registry(sources: list[dict]) -> None:
    path = os.path.abspath(REGISTRY_PATH)
    with open(path, "w") as f:
        yaml.dump({"sources": sources}, f, default_flow_style=False)


def register_source(name: str, url: str, adapter_path: str) -> None:
    sources = load_registry()
    sources = [s for s in sources if s["name"] != name]
    sources.append({"name": name, "url": url, "adapter": adapter_path, "status": "active"})
    save_registry(sources)


def remove_source(name: str) -> None:
    sources = [s for s in load_registry() if s["name"] != name]
    save_registry(sources)


def get_source(name: str) -> dict | None:
    return next((s for s in load_registry() if s["name"] == name), None)

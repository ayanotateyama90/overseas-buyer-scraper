import os
import re
from .config import load_config

SYSTEM_PROMPT = (
    "You are a Python code generator. "
    "Return ONLY valid Python source code — no markdown fences, no explanation, no comments outside the class."
)

PROMPT_TEMPLATE = """Given this HTML snippet from {url}:

{html_snippet}

Write a single Python class named {classname} that:
1. Inherits from BaseAdapter (already imported — do not redefine it)
2. Sets class attributes: name = "{slug}" and base_url = "{base_url}"
3. Implements build_url(self, keyword: str, country: str, page: int = 1) -> str
   that returns the correct paginated search URL for this site.
4. Implements parse(self, html: str) -> list[dict]
   using BeautifulSoup4 (bs4) that returns a list of dicts with keys:
   company, location, email, website_url (all strings, empty string if not found).

Imports needed: from bs4 import BeautifulSoup, from urllib.parse import urlencode, quote_plus
Also add at the top:
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from buyer_scraper.base_adapter import BaseAdapter

Return ONLY the Python source code. No markdown."""


def _slugify(url: str) -> str:
    from urllib.parse import urlparse
    host = urlparse(url).hostname or url
    slug = re.sub(r"[^a-z0-9]", "_", host.lower().replace("www.", ""))
    return slug.strip("_")


def _classname(slug: str) -> str:
    return "".join(part.title() for part in slug.split("_")) + "Adapter"


def generate_adapter(url: str, html_snippet: str) -> tuple[str, str, str]:
    """
    Returns (slug, classname, python_code).
    Raises on API error.
    """
    import anthropic

    config = load_config()
    api_key = config.get("api_key") or os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise ValueError("Claude API key not configured. Go to Config and set your key.")

    from urllib.parse import urlparse
    parsed = urlparse(url)
    base_url = f"{parsed.scheme}://{parsed.hostname}"
    slug = _slugify(url)
    classname = _classname(slug)

    prompt = PROMPT_TEMPLATE.format(
        url=url,
        html_snippet=html_snippet[:8000],
        classname=classname,
        slug=slug,
        base_url=base_url,
    )

    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": prompt}],
    )

    code = response.content[0].text.strip()
    # Strip markdown fences if the model included them despite instructions
    code = re.sub(r"^```(?:python)?\n?", "", code)
    code = re.sub(r"\n?```$", "", code)

    return slug, classname, code

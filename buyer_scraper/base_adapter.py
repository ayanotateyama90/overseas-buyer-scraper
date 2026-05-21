from abc import ABC, abstractmethod


class BaseAdapter(ABC):
    name: str
    base_url: str

    @abstractmethod
    def build_url(self, keyword: str, country: str, page: int = 1) -> str:
        """Return the full search URL for the given page number."""
        ...

    @abstractmethod
    def parse(self, html: str) -> list[dict]:
        """
        Parse HTML and return a list of buyer dicts.
        Each dict must contain: company, location, email, website_url.
        Missing fields should be empty strings, not None.
        """
        ...

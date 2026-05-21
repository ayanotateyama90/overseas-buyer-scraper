from urllib.parse import urlencode, quote_plus
from bs4 import BeautifulSoup
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from buyer_scraper.base_adapter import BaseAdapter


class EC21Adapter(BaseAdapter):
    name = "ec21"
    base_url = "https://www.ec21.com"

    def build_url(self, keyword: str, country: str, page: int = 1) -> str:
        params = urlencode({"cat": "buyer", "query": keyword, "country": country, "pg": page})
        return f"{self.base_url}/company/?{params}"

    def parse(self, html: str) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        results = []
        for card in soup.select("ul.company_list li.company_item"):
            company = card.select_one(".company_name a")
            location_el = card.select_one(".company_location")
            email_el = card.select_one("a[href^='mailto:']")
            link_el = card.select_one(".company_name a")

            results.append({
                "company": company.get_text(strip=True) if company else "",
                "location": location_el.get_text(strip=True) if location_el else "",
                "email": email_el["href"].replace("mailto:", "") if email_el else "",
                "website_url": link_el["href"] if link_el and link_el.get("href") else "",
            })
        return results

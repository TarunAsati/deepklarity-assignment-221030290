from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from app.config import get_settings


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


@dataclass
class ScrapedRecipePage:
    url: str
    domain: str
    page_title: str
    visible_text: str
    headings: list[str]
    paragraphs: list[str]
    recipe_json_ld: dict[str, Any] | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _extract_recipe_json_ld(blob: Any) -> dict[str, Any] | None:
    if isinstance(blob, dict):
        blob_type = blob.get("@type")
        if blob_type == "Recipe" or (isinstance(blob_type, list) and "Recipe" in blob_type):
            return blob

        for value in blob.values():
            found = _extract_recipe_json_ld(value)
            if found:
                return found

    if isinstance(blob, list):
        for item in blob:
            found = _extract_recipe_json_ld(item)
            if found:
                return found

    return None


def _clean_text(value: str) -> str:
    return " ".join(value.split())


def scrape_recipe_page(url: str) -> ScrapedRecipePage:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http and https URLs are supported.")

    settings = get_settings()
    response = requests.get(
        url,
        headers={"User-Agent": USER_AGENT},
        timeout=settings.request_timeout_seconds,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "lxml")
    for node in soup(["script", "style", "noscript"]):
        if node.name != "script" or node.get("type") != "application/ld+json":
            node.decompose()

    page_title = _clean_text(soup.title.get_text()) if soup.title else parsed.netloc

    json_ld_recipe = None
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        if not script.string:
            continue
        try:
            blob = json.loads(script.string)
        except json.JSONDecodeError:
            continue
        json_ld_recipe = _extract_recipe_json_ld(blob)
        if json_ld_recipe:
            break

    content_root = soup.find("main") or soup.find("article") or soup.body or soup
    headings = [_clean_text(node.get_text()) for node in content_root.find_all(["h1", "h2", "h3"])[:15]]
    paragraphs = [_clean_text(node.get_text()) for node in content_root.find_all("p") if _clean_text(node.get_text())]
    visible_text = "\n".join(paragraphs[:40])

    return ScrapedRecipePage(
        url=url,
        domain=parsed.netloc,
        page_title=page_title,
        visible_text=visible_text[:12000],
        headings=headings,
        paragraphs=paragraphs[:40],
        recipe_json_ld=json_ld_recipe,
    )

"""Load public scheme pages listed in data/sources.csv."""

import csv
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

from src.config import SOURCES_CSV

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# Site chrome and "similar funds" widgets. Scheme-name headers are kept.
CHROME_CLASS_PARTS = (
    "comparesimilar",
    "footer",
    "loggedout_nav",
    "header2025",
)

CHROME_LABELS = (
    "you may like",
    "more funds",
    "compare funds",
    "compare similar",
    "compare",
)


class LoaderError(Exception):
    """A source row or fetch failed. The message includes the URL when one was fetched."""


def load_sources(path=None):
    """Read the allow-list. Reject a row with a missing URL."""
    csv_path = path or SOURCES_CSV
    rows = []
    with csv_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for line_no, row in enumerate(reader, start=2):
            cleaned = {key: (value or "").strip() for key, value in row.items()}
            if not cleaned.get("url"):
                raise LoaderError(f"Missing URL in {csv_path} at row {line_no}")
            rows.append(cleaned)
    if not rows:
        raise LoaderError(f"No sources in {csv_path}")
    return rows


def fetch_document(row):
    """GET one allow-listed URL and return its visible scheme text plus metadata."""
    url = (row.get("url") or "").strip()
    if not url:
        raise LoaderError("Missing URL")

    try:
        response = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=30,
        )
    except requests.RequestException as exc:
        raise LoaderError(f"Failed to fetch {url}: {exc}") from exc

    if response.status_code != 200:
        raise LoaderError(f"Failed to fetch {url}: HTTP {response.status_code}")

    if not response.text or not response.text.strip():
        raise LoaderError(f"Empty body from {url}")

    text = _extract_text(response.text)
    if not text:
        raise LoaderError(f"Empty body from {url}")

    return {
        "text": text,
        "source_url": url,
        "scheme_name": (row.get("scheme_name") or "").strip(),
        "category": (row.get("category") or "").strip(),
        "fetched_at": datetime.now(timezone.utc).date().isoformat(),
    }


def load_corpus():
    """Fetch every CSV row. Stop on the first failure without returning a partial corpus."""
    documents = []
    for row in load_sources():
        documents.append(fetch_document(row))
    return documents


def _extract_text(html):
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(["script", "style", "nav", "footer", "noscript"]):
        tag.decompose()

    chrome = [
        tag
        for tag in soup.find_all(True)
        if _is_chrome_class(tag) or _is_chrome_label(tag)
    ]
    for tag in chrome:
        tag.decompose()

    lines = [line.strip() for line in soup.get_text("\n").splitlines()]
    return "\n".join(line for line in lines if line)


def _is_chrome_class(tag):
    classes = " ".join(tag.get("class") or []).lower()
    return any(part in classes for part in CHROME_CLASS_PARTS)


def _is_chrome_label(tag):
    text = " ".join(tag.get_text(" ", strip=True).lower().split())
    if not text or len(text) > 80:
        return False
    return text in CHROME_LABELS or any(text.startswith(label) for label in CHROME_LABELS if label != "compare")

"""Fetch full job descriptions for sources that only provide card-level data."""
import time
import requests
from bs4 import BeautifulSoup
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

# Seconds to wait between fetches to be polite
_FETCH_DELAY = 1.5

# Selectors tried in order for each source
_SELECTORS = {
    "linkedin": [
        "div.show-more-less-html__markup",
        "div.description__text",
        "section.description",
    ],
    "himalayas": [
        "div.prose",
        "div.job-description",
        "article",
    ],
}

# Sources that need description fetching (others already return descriptions)
NEEDS_FETCH = {"linkedin"}


def fetch_description(job: dict) -> str:
    """
    Fetch and return the full description for a job if its source needs it.
    Returns empty string if fetching fails or source doesn't need it.
    """
    source = job.get("source", "")
    url = job.get("url", "")

    if source not in NEEDS_FETCH or not url:
        return ""

    try:
        time.sleep(_FETCH_DELAY)
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            return ""

        soup = BeautifulSoup(resp.text, "lxml")
        selectors = _SELECTORS.get(source, [])

        for sel in selectors:
            el = soup.select_one(sel)
            if el:
                return el.get_text(separator="\n", strip=True)[:3000]

    except Exception as e:
        log.error(f"[DescFetcher] Failed for {url}: {e}")

    return ""

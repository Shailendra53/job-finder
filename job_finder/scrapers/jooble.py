import requests
from job_finder.config import JOOBLE_API_KEY, SEARCH_KEYWORDS
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

BASE_URL = "https://jooble.org/api"


def scrape_jooble(max_per_keyword: int = 20) -> list:
    if not JOOBLE_API_KEY:
        log.warning("[Jooble] Skipping — JOOBLE_API_KEY not set in .env")
        return []

    jobs = []
    seen_urls = set()

    for keyword in SEARCH_KEYWORDS:
        try:
            found = _fetch_keyword(keyword, max_per_keyword)
            for job in found:
                if job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    jobs.append(job)
        except Exception as e:
            log.error(f"[Jooble] Error fetching '{keyword}': {e}")

    log.info(f"[Jooble] Found {len(jobs)} unique jobs")
    return jobs


def _fetch_keyword(keyword: str, max_results: int) -> list:
    jobs = []
    page = 1

    while len(jobs) < max_results:
        payload = {
            "keywords": keyword,
            "location": "Hong Kong",
            "page": page,
            "ResultOnPage": min(20, max_results),
        }
        resp = requests.post(
            f"{BASE_URL}/{JOOBLE_API_KEY}",
            json=payload,
            timeout=15,
        )
        if resp.status_code != 200:
            log.warning(f"[Jooble] HTTP {resp.status_code} for '{keyword}'")
            break

        data = resp.json()
        results = data.get("jobs", [])
        if not results:
            break

        for item in results:
            job = _parse(item)
            if job:
                jobs.append(job)
            if len(jobs) >= max_results:
                break

        page += 1
        if len(results) < 20:
            break

    return jobs


def _parse(item: dict):
    try:
        return {
            "source": "jooble",
            "external_id": str(item.get("id", "")),
            "title": item.get("title", "").strip(),
            "company": item.get("company", "Unknown").strip(),
            "location": item.get("location", "Hong Kong").strip(),
            "url": item.get("link", ""),
            "description": item.get("snippet", "")[:3000],
            "posted_date": item.get("updated", "")[:10],
        }
    except Exception:
        return None

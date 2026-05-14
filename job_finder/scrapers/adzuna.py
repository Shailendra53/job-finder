import requests
from job_finder.config import ADZUNA_APP_ID, ADZUNA_APP_KEY, SEARCH_KEYWORDS
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

BASE_URL = "https://api.adzuna.com/v1/api/jobs/hk/search"


def scrape_adzuna(max_per_keyword: int = 20) -> list:
    if not ADZUNA_APP_ID or not ADZUNA_APP_KEY:
        log.warning("[Adzuna] Skipping — ADZUNA_APP_ID / ADZUNA_APP_KEY not set in .env")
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
            log.error(f"[Adzuna] Error fetching '{keyword}': {e}")

    log.info(f"[Adzuna] Found {len(jobs)} unique jobs")
    return jobs


def _fetch_keyword(keyword: str, max_results: int) -> list:
    jobs = []
    page = 1
    per_page = min(50, max_results)

    while len(jobs) < max_results:
        params = {
            "app_id": ADZUNA_APP_ID,
            "app_key": ADZUNA_APP_KEY,
            "what": keyword,
            "where": "Hong Kong",
            "results_per_page": per_page,
            "content-type": "application/json",
            "sort_by": "date",
        }
        resp = requests.get(f"{BASE_URL}/{page}", params=params, timeout=15)
        if resp.status_code != 200:
            log.warning(f"[Adzuna] HTTP {resp.status_code} for '{keyword}'")
            break

        data = resp.json()
        results = data.get("results", [])
        if not results:
            break

        for item in results:
            job = _parse(item)
            if job:
                jobs.append(job)
            if len(jobs) >= max_results:
                break

        page += 1
        if len(results) < per_page:
            break

    return jobs


def _parse(item: dict):
    try:
        return {
            "source": "adzuna",
            "external_id": str(item.get("id", "")),
            "title": item.get("title", "").strip(),
            "company": item.get("company", {}).get("display_name", "Unknown"),
            "location": item.get("location", {}).get("display_name", "Hong Kong"),
            "url": item.get("redirect_url", ""),
            "description": item.get("description", "")[:3000],
            "posted_date": item.get("created", "")[:10],
        }
    except Exception:
        return None

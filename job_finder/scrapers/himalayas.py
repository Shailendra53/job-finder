import requests
from job_finder.config import SEARCH_KEYWORDS
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

BASE_URL = "https://himalayas.app/jobs/api"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}


def scrape_himalayas(max_per_keyword: int = 20) -> list:
    jobs = []
    seen_urls = set()

    for keyword in SEARCH_KEYWORDS:
        try:
            resp = requests.get(BASE_URL, params={"q": keyword, "limit": max_per_keyword}, headers=HEADERS, timeout=15)
            if resp.status_code != 200:
                log.warning(f"[Himalayas] HTTP {resp.status_code} for '{keyword}'")
                continue

            data = resp.json()
            for item in data.get("jobs", []):
                job = _parse(item)
                if job and job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    jobs.append(job)
        except Exception as e:
            log.error(f"[Himalayas] Error fetching '{keyword}': {e}")

    log.info(f"[Himalayas] Found {len(jobs)} unique jobs")
    return jobs


def _parse(item: dict):
    try:
        company = item.get("company", {})
        url = item.get("applicationLink") or item.get("url", "")
        if not url:
            slug = item.get("slug", "")
            url = f"https://himalayas.app/jobs/{slug}" if slug else ""

        return {
            "source": "himalayas",
            "external_id": str(item.get("id", item.get("slug", ""))),
            "title": item.get("title", "").strip(),
            "company": company.get("name", "Unknown") if isinstance(company, dict) else str(company),
            "location": item.get("location", "Remote") or "Remote",
            "url": url,
            "description": item.get("description", "")[:3000],
            "posted_date": item.get("publishedAt", "")[:10],
        }
    except Exception:
        return None

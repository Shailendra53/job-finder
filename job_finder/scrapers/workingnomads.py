import requests
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

BASE_URL = "https://www.workingnomads.com/api/exposed_jobs/"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

RELEVANT_CATEGORIES = [
    "back-end-programming",
    "devops-sysadmin",
    "software-development",
    "data-science",
]

RELEVANT_KEYWORDS = {
    "engineer", "developer", "backend", "python", "golang", "go", "c++",
    "ai", "ml", "machine learning", "systems", "software", "data",
}


def scrape_workingnomads() -> list[dict]:
    jobs = []
    seen_urls = set()

    for category in RELEVANT_CATEGORIES:
        try:
            resp = requests.get(
                BASE_URL,
                params={"category": category},
                headers=HEADERS,
                timeout=15,
            )
            if resp.status_code != 200:
                log.warning(f"[WorkingNomads] HTTP {resp.status_code} for '{category}'")
                continue

            for item in resp.json():
                job = _parse(item)
                if job and job["url"] not in seen_urls and _is_relevant(job):
                    seen_urls.add(job["url"])
                    jobs.append(job)
        except Exception as e:
            log.error(f"[WorkingNomads] Error fetching '{category}': {e}")

    log.info(f"[WorkingNomads] Found {len(jobs)} unique jobs")
    return jobs


def _is_relevant(job: dict) -> bool:
    text = (job.get("title", "") + " " + job.get("description", "")).lower()
    return any(kw in text for kw in RELEVANT_KEYWORDS)


def _parse(item: dict):
    try:
        url = item.get("url") or item.get("apply_url", "")
        if not url:
            return None

        return {
            "source": "workingnomads",
            "external_id": str(item.get("id", "")),
            "title": item.get("title", "").strip(),
            "company": item.get("company_name", "Unknown").strip(),
            "location": item.get("region", "Remote") or "Remote",
            "url": url,
            "description": item.get("description", "")[:3000],
            "posted_date": item.get("pub_date", "")[:10],
        }
    except Exception:
        return None

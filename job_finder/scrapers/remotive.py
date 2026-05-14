import requests
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

BASE_URL = "https://remotive.com/api/remote-jobs"

# Tech categories relevant to the candidate's profile
CATEGORIES = [
    "software-dev",
    "devops-sysadmin",
    "data",
]

# Keywords to filter for relevant roles
RELEVANT_KEYWORDS = [
    "engineer", "developer", "backend", "python", "golang", "c++",
    "ai", "ml", "machine learning", "systems", "software",
]


def scrape_remotive(max_per_category: int = 50) -> list:
    jobs = []
    seen_urls = set()

    for category in CATEGORIES:
        try:
            resp = requests.get(BASE_URL, params={"category": category, "limit": max_per_category}, timeout=15)
            if resp.status_code != 200:
                log.warning(f"[Remotive] HTTP {resp.status_code} for category '{category}'")
                continue

            results = resp.json().get("jobs", [])
            for item in results:
                job = _parse(item)
                if job and job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    jobs.append(job)
        except Exception as e:
            log.error(f"[Remotive] Error fetching '{category}': {e}")

    filtered = [j for j in jobs if _is_relevant(j)]
    log.info(f"[Remotive] Found {len(filtered)} relevant remote jobs (from {len(jobs)} total)")
    return filtered


def _is_relevant(job: dict) -> bool:
    text = (job.get("title", "") + " " + job.get("description", "")).lower()
    return any(kw in text for kw in RELEVANT_KEYWORDS)


def _parse(item: dict):
    try:
        return {
            "source": "remotive",
            "external_id": str(item.get("id", "")),
            "title": item.get("title", "").strip(),
            "company": item.get("company_name", "Unknown").strip(),
            "location": item.get("candidate_required_location", "Remote") or "Remote",
            "url": item.get("url", ""),
            "description": item.get("description", "")[:3000],
            "posted_date": item.get("publication_date", "")[:10],
        }
    except Exception:
        return None

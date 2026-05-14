import requests
from job_finder.config import SEARCH_KEYWORDS
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

BASE_URL = "https://jobicy.com/api/v2/remote-jobs"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}


def scrape_jobicy(max_per_keyword: int = 50) -> list[dict]:
    jobs = []
    seen_urls = set()

    for keyword in SEARCH_KEYWORDS:
        try:
            resp = requests.get(
                BASE_URL,
                params={"count": max_per_keyword, "tag": keyword},
                headers=HEADERS,
                timeout=15,
            )
            if resp.status_code != 200:
                log.warning(f"[Jobicy] HTTP {resp.status_code} for '{keyword}'")
                continue

            for item in resp.json().get("jobs", []):
                job = _parse(item)
                if job and job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    jobs.append(job)
        except Exception as e:
            log.error(f"[Jobicy] Error fetching '{keyword}': {e}")

    log.info(f"[Jobicy] Found {len(jobs)} unique jobs")
    return jobs


def _parse(item: dict):
    try:
        url = item.get("url") or item.get("jobExcerpt", "")
        job_id = str(item.get("id", ""))
        if not url:
            url = f"https://jobicy.com/jobs/{job_id}" if job_id else ""
        if not url:
            return None

        return {
            "source": "jobicy",
            "external_id": job_id,
            "title": item.get("jobTitle", "").strip(),
            "company": item.get("companyName", "Unknown").strip(),
            "location": item.get("jobGeo", "Remote") or "Remote",
            "url": url,
            "description": item.get("jobDescription", "")[:3000],
            "posted_date": item.get("pubDate", "")[:10],
        }
    except Exception:
        return None

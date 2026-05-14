import requests
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

BASE_URL = "https://remoteok.com/api"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

RELEVANT_TAGS = {
    "python", "golang", "go", "c++", "backend", "engineer", "developer",
    "ai", "ml", "machine-learning", "devops", "systems", "software",
    "llm", "deep-learning", "api", "microservices", "distributed",
}


def scrape_remoteok() -> list:
    try:
        resp = requests.get(BASE_URL, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            log.warning(f"[RemoteOK] HTTP {resp.status_code}")
            return []

        data = resp.json()
        all_jobs = [j for j in data if isinstance(j, dict) and j.get("position")]
        filtered = [j for j in all_jobs if _is_relevant(j)]
        jobs = [_parse(j) for j in filtered]
        jobs = [j for j in jobs if j]
        log.info(f"[RemoteOK] Found {len(jobs)} relevant jobs (from {len(all_jobs)} total)")
        return jobs
    except Exception as e:
        log.error(f"[RemoteOK] Error: {e}")
        return []


def _is_relevant(item: dict) -> bool:
    tags = {t.lower() for t in item.get("tags", [])}
    title = item.get("position", "").lower()
    combined = tags | set(title.split())
    return bool(combined & RELEVANT_TAGS)


def _parse(item: dict):
    try:
        url = item.get("url", "")
        if url and not url.startswith("http"):
            url = "https://remoteok.com" + url
        return {
            "source": "remoteok",
            "external_id": str(item.get("id", "")),
            "title": item.get("position", "").strip(),
            "company": item.get("company", "Unknown").strip(),
            "location": item.get("location", "Remote") or "Remote",
            "url": url,
            "description": item.get("description", "")[:3000],
            "posted_date": item.get("date", "")[:10],
        }
    except Exception:
        return None

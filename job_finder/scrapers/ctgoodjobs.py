import requests
from bs4 import BeautifulSoup
from job_finder.config import SEARCH_KEYWORDS
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

BASE_URL = "https://www.ctgoodjobs.hk"


def scrape_ctgoodjobs(max_per_keyword: int = 20) -> list[dict]:
    jobs = []
    seen_urls = set()

    for keyword in SEARCH_KEYWORDS:
        try:
            found = _scrape_keyword(keyword, max_per_keyword)
            for job in found:
                if job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    jobs.append(job)
        except Exception as e:
            log.error(f"[CTgoodjobs] Error scraping '{keyword}': {e}")

    log.info(f"[CTgoodjobs] Found {len(jobs)} unique jobs")
    return jobs


def _scrape_keyword(keyword: str, max_results: int) -> list[dict]:
    jobs = []
    page = 1

    while len(jobs) < max_results:
        params = {"q": keyword, "p": page}
        resp = requests.get(f"{BASE_URL}/jobs", headers=HEADERS, params=params, timeout=15)
        if resp.status_code != 200:
            break

        soup = BeautifulSoup(resp.text, "lxml")
        listings = (
            soup.select("div.job-list-item")
            or soup.select("li.job-item")
            or soup.select("div[class*='job-card']")
        )
        if not listings:
            break

        for listing in listings:
            job = _parse_listing(listing)
            if job:
                jobs.append(job)
            if len(jobs) >= max_results:
                break

        page += 1
        if len(listings) < 10:
            break

    return jobs


def _parse_listing(listing):
    try:
        title_el = (
            listing.select_one("h3 a")
            or listing.select_one("a[class*='job-title']")
            or listing.select_one("a[class*='title']")
        )
        company_el = (
            listing.select_one("span[class*='company']")
            or listing.select_one("div[class*='company']")
            or listing.select_one("a[class*='company']")
        )
        location_el = listing.select_one("span[class*='location']") or listing.select_one("div[class*='location']")
        date_el = listing.select_one("span[class*='date']") or listing.select_one("time")

        if not title_el:
            return None

        href = title_el.get("href", "")
        if href.startswith("/"):
            href = BASE_URL + href

        return {
            "source": "ctgoodjobs",
            "external_id": href.split("/")[-1].split("?")[0],
            "title": title_el.get_text(strip=True),
            "company": company_el.get_text(strip=True) if company_el else "Unknown",
            "location": location_el.get_text(strip=True) if location_el else "Hong Kong",
            "url": href,
            "description": "",
            "posted_date": date_el.get_text(strip=True) if date_el else "",
        }
    except Exception:
        return None

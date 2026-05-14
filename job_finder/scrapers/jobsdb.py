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

BASE_URL = "https://hk.jobsdb.com"


def scrape_jobsdb(max_per_keyword: int = 20) -> list[dict]:
    jobs = []
    seen_urls = set()

    for keyword in SEARCH_KEYWORDS:
        try:
            jobs_from_keyword = _scrape_keyword(keyword, max_per_keyword)
            for job in jobs_from_keyword:
                if job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    jobs.append(job)
        except Exception as e:
            log.error(f"[JobsDB] Error scraping '{keyword}': {e}")

    log.info(f"[JobsDB] Found {len(jobs)} unique jobs")
    return jobs


def _scrape_keyword(keyword: str, max_results: int) -> list[dict]:
    jobs = []
    page = 1
    per_page = 30

    while len(jobs) < max_results:
        url = f"{BASE_URL}/{keyword.replace(' ', '-')}-jobs-in-Hong-Kong"
        params = {"pg": page}

        resp = requests.get(url, headers=HEADERS, params=params, timeout=15)
        if resp.status_code != 200:
            break

        soup = BeautifulSoup(resp.text, "lxml")
        listings = soup.select("article[data-automation='normalJob']")
        if not listings:
            listings = soup.select("div[data-automation='job-card']")
        if not listings:
            break

        for listing in listings:
            job = _parse_listing(listing)
            if job:
                jobs.append(job)
            if len(jobs) >= max_results:
                break

        page += 1
        if len(listings) < per_page:
            break

    return jobs


def _parse_listing(listing):
    try:
        title_el = listing.select_one("a[data-automation='jobTitle']")
        if not title_el:
            title_el = listing.select_one("h3 a") or listing.select_one("a[class*='title']")

        company_el = listing.select_one("a[data-automation='jobCompany']")
        if not company_el:
            company_el = listing.select_one("span[class*='company']")

        location_el = listing.select_one("span[data-automation='jobLocation']")
        date_el = listing.select_one("span[data-automation='jobListingDate']")

        if not title_el:
            return None

        href = title_el.get("href", "")
        if href.startswith("/"):
            href = BASE_URL + href

        return {
            "source": "jobsdb",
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


def fetch_job_description(url: str) -> str:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(resp.text, "lxml")
        desc_el = soup.select_one("div[data-automation='jobDescription']")
        if desc_el:
            return desc_el.get_text(separator="\n", strip=True)[:3000]
    except Exception:
        pass
    return ""

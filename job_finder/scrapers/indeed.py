import requests
from bs4 import BeautifulSoup
from job_finder.config import SEARCH_KEYWORDS

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

BASE_URL = "https://hk.indeed.com"


def scrape_indeed(max_per_keyword: int = 20) -> list[dict]:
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
            print(f"[Indeed] Error scraping '{keyword}': {e}")

    print(f"[Indeed] Found {len(jobs)} unique jobs")
    return jobs


def _scrape_keyword(keyword: str, max_results: int) -> list[dict]:
    jobs = []
    start = 0

    while len(jobs) < max_results:
        params = {"q": keyword, "l": "Hong Kong", "start": start}
        resp = requests.get(f"{BASE_URL}/jobs", headers=HEADERS, params=params, timeout=15)
        if resp.status_code != 200:
            break

        soup = BeautifulSoup(resp.text, "lxml")
        listings = soup.select("div.job_seen_beacon") or soup.select("div[class*='cardOutline']")
        if not listings:
            break

        for listing in listings:
            job = _parse_listing(listing)
            if job:
                jobs.append(job)
            if len(jobs) >= max_results:
                break

        start += 10
        if len(listings) < 10:
            break

    return jobs


def _parse_listing(listing):
    try:
        title_el = listing.select_one("h2.jobTitle a") or listing.select_one("a[id^='job_']")
        company_el = listing.select_one("span[data-testid='company-name']") or listing.select_one("span.companyName")
        location_el = listing.select_one("div[data-testid='text-location']") or listing.select_one("div.companyLocation")
        date_el = listing.select_one("span[data-testid='myJobsStateDate']") or listing.select_one("span.date")

        if not title_el:
            return None

        href = title_el.get("href", "")
        if href.startswith("/"):
            href = BASE_URL + href

        job_id = ""
        if "jk=" in href:
            job_id = href.split("jk=")[1].split("&")[0]

        return {
            "source": "indeed",
            "external_id": job_id,
            "title": title_el.get_text(strip=True).replace("new", "").strip(),
            "company": company_el.get_text(strip=True) if company_el else "Unknown",
            "location": location_el.get_text(strip=True) if location_el else "Hong Kong",
            "url": href,
            "description": "",
            "posted_date": date_el.get_text(strip=True) if date_el else "",
        }
    except Exception:
        return None

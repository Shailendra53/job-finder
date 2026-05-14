import requests
import time
from bs4 import BeautifulSoup
from job_finder.config import SEARCH_KEYWORDS, PROFILE
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

BASE_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def scrape_linkedin(max_per_keyword: int = 25) -> list:
    jobs = []
    seen_urls = set()

    for keyword in SEARCH_KEYWORDS:
        try:
            found = _fetch_keyword(keyword, max_per_keyword)
            for job in found:
                if job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    jobs.append(job)
            time.sleep(1)  # polite delay between keywords
        except Exception as e:
            log.error(f"[LinkedIn] Error fetching '{keyword}': {e}")

    log.info(f"[LinkedIn] Found {len(jobs)} unique jobs")
    return jobs


def _fetch_keyword(keyword: str, max_results: int) -> list:
    jobs = []
    start = 0

    while len(jobs) < max_results:
        params = {
            "keywords": keyword,
            "location": PROFILE["location"],
            "start": start,
            "f_TPR": "r604800",  # posted in last 7 days
        }
        resp = requests.get(BASE_URL, params=params, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            log.warning(f"[LinkedIn] HTTP {resp.status_code} for '{keyword}'")
            break

        soup = BeautifulSoup(resp.text, "lxml")
        cards = soup.find_all("div", class_="base-card")
        if not cards:
            break

        for card in cards:
            job = _parse_card(card)
            if job:
                jobs.append(job)
            if len(jobs) >= max_results:
                break

        start += 10
        if len(cards) < 10:
            break

    return jobs


def _parse_card(card) -> dict:
    try:
        title_el = card.find("h3", class_="base-search-card__title")
        company_el = card.find("h4", class_="base-search-card__subtitle")
        location_el = card.find("span", class_="job-search-card__location")
        date_el = card.find("time")
        link_el = card.find("a", class_=lambda c: c and "full-link" in c)

        if not title_el or not link_el:
            return None

        url = link_el.get("href", "").split("?")[0]
        entity_urn = card.get("data-entity-urn", "")
        job_id = entity_urn.split(":")[-1] if entity_urn else ""

        company_name = "Unknown"
        if company_el:
            a = company_el.find("a")
            company_name = (a or company_el).get_text(strip=True)

        return {
            "source": "linkedin",
            "external_id": job_id,
            "title": title_el.get_text(strip=True),
            "company": company_name,
            "location": location_el.get_text(strip=True) if location_el else PROFILE["location"],
            "url": url,
            "description": "",
            "posted_date": date_el.get("datetime", "")[:10] if date_el else "",
        }
    except Exception:
        return None

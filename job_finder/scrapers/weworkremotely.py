import requests
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

RSS_FEEDS = [
    "https://weworkremotely.com/categories/remote-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss",
    "https://weworkremotely.com/categories/remote-back-end-programming-jobs.rss",
]

WWR_NS = "https://weworkremotely.com"


def scrape_weworkremotely() -> list:
    jobs = []
    seen_urls = set()

    for feed_url in RSS_FEEDS:
        try:
            resp = requests.get(feed_url, headers=HEADERS, timeout=15)
            if resp.status_code != 200:
                log.warning(f"[WWR] HTTP {resp.status_code} for {feed_url}")
                continue

            root = ET.fromstring(resp.text)
            items = root.findall(".//item")
            for item in items:
                job = _parse_item(item)
                if job and job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    jobs.append(job)
        except Exception as e:
            log.error(f"[WWR] Error fetching {feed_url}: {e}")

    log.info(f"[WWR] Found {len(jobs)} unique jobs")
    return jobs


def _parse_item(item) -> dict:
    try:
        raw_title = item.findtext("title", "")
        link = item.findtext("link", "")
        pub_date = item.findtext("pubDate", "")[:10]
        region = item.findtext(f"{{{WWR_NS}}}region", "Remote")
        company = item.findtext(f"{{{WWR_NS}}}company", "")

        # WWR title format: "Company: Role at Company"  or just "Role"
        if ": " in raw_title:
            parts = raw_title.split(": ", 1)
            if not company:
                company = parts[0].strip()
            title = parts[1].strip()
        else:
            title = raw_title.strip()

        if not title or not link:
            return None

        raw_desc = item.findtext("description", "")
        description = BeautifulSoup(raw_desc, "lxml").get_text(separator="\n", strip=True)[:3000]

        return {
            "source": "weworkremotely",
            "external_id": link.split("/")[-1],
            "title": title,
            "company": company or "Unknown",
            "location": region or "Remote",
            "url": link,
            "description": description,
            "posted_date": pub_date,
        }
    except Exception:
        return None

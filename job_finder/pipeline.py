from concurrent.futures import ThreadPoolExecutor, as_completed
import os
import psutil

from job_finder.config import PROFILE, SCRAPERS_ENABLED, MAX_MEMORY_MB
from job_finder.storage import init_db, insert_job, job_exists
from job_finder.matcher import score_job, pre_filter
from job_finder.profile_store import load_location_prefs
from job_finder.logger import get_pipeline_logger
from job_finder.scrapers import (
    scrape_linkedin,
    scrape_remotive,
    scrape_remoteok,
    scrape_weworkremotely,
    scrape_himalayas,
    scrape_adzuna,
    scrape_jooble,
    scrape_jobsdb,
    scrape_ctgoodjobs,
    scrape_jobicy,
    scrape_workingnomads,
)
from job_finder.scrapers.description_fetcher import fetch_description, NEEDS_FETCH

log = get_pipeline_logger()

SCRAPER_MAP = {
    "linkedin":       scrape_linkedin,
    "remotive":       scrape_remotive,
    "remoteok":       scrape_remoteok,
    "weworkremotely": scrape_weworkremotely,
    "himalayas":      scrape_himalayas,
    "adzuna":         scrape_adzuna,
    "jooble":         scrape_jooble,
    "jobsdb":         scrape_jobsdb,
    "ctgoodjobs":     scrape_ctgoodjobs,
    "jobicy":         scrape_jobicy,
    "workingnomads":  scrape_workingnomads,
}

# Max scrapers running simultaneously — keeps network + memory usage bounded
MAX_SCRAPER_WORKERS = 4


def _run_scrapers(stop_event) -> tuple[list, int]:
    """Run all enabled scrapers in parallel, return (jobs, total_scraped)."""
    enabled = {
        name: fn for name, fn in SCRAPER_MAP.items()
        if SCRAPERS_ENABLED.get(name)
    }
    all_jobs = []
    total_scraped = 0

    _proc = psutil.Process(os.getpid())

    with ThreadPoolExecutor(max_workers=MAX_SCRAPER_WORKERS, thread_name_prefix="scraper") as pool:
        futures = {pool.submit(fn): name for name, fn in enabled.items()}

        for future in as_completed(futures):
            name = futures[future]
            if stop_event is not None and stop_event.is_set():
                log.info("[Pipeline] Stop requested — discarding pending scrapers.")
                for f in futures:
                    f.cancel()
                break

            rss_mb = _proc.memory_info().rss / 1024 / 1024
            if rss_mb >= MAX_MEMORY_MB:
                log.warning(f"[Pipeline] Memory cap reached ({rss_mb:.0f} MB >= {MAX_MEMORY_MB} MB) — skipping remaining scrapers.")
                for f in futures:
                    f.cancel()
                break

            try:
                jobs = future.result()
                log.info(f"[Scraper:{name}] Finished — {len(jobs)} jobs")
                all_jobs.extend(jobs)
                total_scraped += len(jobs)
            except Exception as e:
                log.error(f"[Scraper:{name}] Failed: {e}")

    return all_jobs, total_scraped


def run_pipeline(stop_event=None):
    log.info("=== Job Finder Pipeline Starting ===")
    init_db()

    def should_stop():
        return stop_event is not None and stop_event.is_set()

    prefs = load_location_prefs()
    loc       = prefs["preferred_location"]
    work_mode = prefs["work_mode"]
    log.info(f"[Pipeline] Location: {loc} | Work mode: {work_mode}")

    min_score = PROFILE["min_match_score"]
    saved = skipped = duplicate = 0

    # ── Phase 1: scrape in parallel ────────────────────────────────────────
    log.info(f"[Pipeline] Scraping with up to {MAX_SCRAPER_WORKERS} parallel workers…")
    all_jobs, total_scraped = _run_scrapers(stop_event)
    log.info(f"[Pipeline] Scraping complete — {total_scraped} total jobs collected.")

    if should_stop():
        log.info("[Pipeline] Stopped after scraping phase.")
        return 0

    # Deduplicate by URL before scoring (saves LLM calls)
    seen_urls = {}
    for job in all_jobs:
        seen_urls.setdefault(job["url"], job)
    unique_jobs = list(seen_urls.values())
    log.info(f"[Pipeline] {len(unique_jobs)} unique jobs after deduplication (dropped {total_scraped - len(unique_jobs)} cross-source dupes).")

    # ── Phase 2: score sequentially (LLM is single-threaded) ──────────────
    for job in unique_jobs:
        if should_stop():
            log.info("[Pipeline] Stopped by user.")
            break

        if job_exists(job["url"]):
            duplicate += 1
            continue

        should_skip, skip_reason = pre_filter(job)
        if should_skip:
            log.info(f"[Pre-filter] Skipped: {job['title'][:60]} — {skip_reason}")
            skipped += 1
            continue

        if not job.get("description") and job.get("source") in NEEDS_FETCH:
            log.info(f"[DescFetcher] Fetching description for: {job['title'][:60]}")
            job["description"] = fetch_description(job)

        score, reason = score_job(job, location=loc, work_mode=work_mode)
        job["match_score"] = score
        job["match_reason"] = reason
        job["pipeline_location"] = loc
        has_desc = "with desc" if job.get("description") else "no desc"
        log.info(f"[Matcher] {job['title'][:50]} @ {job['company'][:25]} → {score}/100 ({has_desc})")

        if score >= min_score:
            if insert_job(job):
                saved += 1
        else:
            skipped += 1

    status = "Stopped" if should_stop() else "Done"
    log.info(f"[Pipeline] {status}. Scraped: {total_scraped} | Duplicates: {duplicate} | Saved: {saved} | Below threshold: {skipped}")
    return saved

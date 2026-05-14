import time
import schedule
from job_finder.config import SCHEDULE_INTERVAL_HOURS
from job_finder.pipeline import run_pipeline
from job_finder.logger import get_pipeline_logger

log = get_pipeline_logger()


def start():
    log.info(f"[Scheduler] Running pipeline every {SCHEDULE_INTERVAL_HOURS} hours.")
    run_pipeline()
    schedule.every(SCHEDULE_INTERVAL_HOURS).hours.do(run_pipeline)
    while True:
        schedule.run_pending()
        time.sleep(60)

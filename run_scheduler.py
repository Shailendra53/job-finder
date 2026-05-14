"""Run the pipeline on a schedule (every N hours)."""
import os
os.nice(10)  # run at lower OS priority so other apps stay responsive

from dotenv import load_dotenv
load_dotenv()

from job_finder.scheduler import start

if __name__ == "__main__":
    start()

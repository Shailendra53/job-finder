"""Run the job scraping pipeline once."""
import os
os.nice(10)  # run at lower OS priority so other apps stay responsive

from dotenv import load_dotenv
load_dotenv()

from job_finder.pipeline import run_pipeline

if __name__ == "__main__":
    saved = run_pipeline()
    print(f"\nDone. {saved} new jobs saved to the database.")

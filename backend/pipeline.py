"""Runs the full MediaLens pipeline.

Run it once from the command line with `python -m backend.pipeline`, or let the
API process schedule it locally (see RUN_SCHEDULER in config.py).
"""
from datetime import datetime

from backend import database as db
from backend.config import PIPELINE_INTERVAL_HOURS


def run_pipeline():
    # Imported here so the API can load this module without the ML libraries.
    from backend.clustering import run_clustering
    from backend.framing import run_framing
    from backend.ingestion import run_ingestion
    from backend.scoring import run_scoring

    print("=== Running MediaLens pipeline ===")
    db.init_indexes()
    article_count = run_ingestion()
    if article_count == 0:
        raise RuntimeError("No articles were ingested; every feed may be down")
    # Sentiment runs before clustering, so new clusters can be scored right away.
    run_framing()
    cluster_count = run_clustering()
    run_scoring()
    db.log_pipeline_run(article_count, cluster_count)
    print("=== Pipeline complete ===")


def create_scheduler():
    from apscheduler.schedulers.background import BackgroundScheduler

    scheduler = BackgroundScheduler()
    scheduler.add_job(
        run_pipeline,
        "interval",
        hours=PIPELINE_INTERVAL_HOURS,
        id="medialens_pipeline",
        next_run_time=datetime.now(),  # first run now, in the background
        max_instances=1,
    )
    return scheduler


if __name__ == "__main__":
    run_pipeline()

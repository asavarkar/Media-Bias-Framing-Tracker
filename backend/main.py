import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend import queries
from backend.config import ALLOWED_ORIGINS, PIPELINE_API_KEY, RUN_SCHEDULER
from backend.pipeline import create_scheduler, run_pipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = None
    if RUN_SCHEDULER:
        scheduler = create_scheduler()
        scheduler.start()
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


app = FastAPI(title="MediaLens API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET"],
)


@app.get("/api/summary")
def get_summary():
    return queries.get_summary()


@app.get("/api/topics")
def get_topics():
    return queries.get_topics()


@app.get("/api/framing")
def get_framing(
    topic: str | None = Query(default=None),
    cluster_id: str | None = Query(default=None),
):
    return queries.get_framing(topic=topic, cluster_id=cluster_id)


@app.get("/api/stories")
def get_stories(
    min_divergence: float = Query(default=5.0),
    topic: str = Query(default="all"),
):
    return queries.get_stories(min_divergence=min_divergence, topic=topic)


@app.get("/api/outlets")
def get_outlets():
    return queries.get_outlets()


@app.get("/api/outlets/{outlet_name}/articles")
def get_outlet_articles(outlet_name: str):
    return queries.get_outlet_articles(outlet_name)


@app.post("/api/pipeline/run")
def trigger_pipeline(x_api_key: str = Header(default="")):
    """Manually trigger the full pipeline. Needs the X-API-Key header."""
    if not PIPELINE_API_KEY:
        raise HTTPException(status_code=403, detail="Manual pipeline runs are disabled")
    if not secrets.compare_digest(x_api_key.encode(), PIPELINE_API_KEY.encode()):
        raise HTTPException(status_code=401, detail="Invalid API key")
    try:
        run_pipeline()
    except ImportError as err:
        raise HTTPException(status_code=503, detail="This server has no ML libraries installed") from err
    return {"status": "ok"}


@app.get("/health")
def health():
    return {"status": "ok"}

# MediaLens (News Framing Analyzer)

[![CI](https://github.com/asavarkar/Media-Bias-Framing-Tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/asavarkar/Media-Bias-Framing-Tracker/actions/workflows/ci.yml)

A full-stack NLP application that automatically ingests news articles from 7 major outlets every 4 hours, uses machine learning to cluster articles about the same event, and quantifies how differently each outlet frames that event, highlighting the stories where coverage diverges most sharply across the media landscape.

![MediaLens dashboard](docs/dashboard.png)

---

## Architecture

```
GitHub Actions, every 4 hours                    Always on
┌──────────────────────────────────┐
│ ingestion.py   RSS feeds         │
│      ▼                           │
│ framing.py     RoBERTa + spaCy   │      ┌───────────────┐      ┌──────────────────┐
│      ▼                           │ ───► │ MongoDB Atlas │ ───► │ FastAPI (Render) │
│ clustering.py  MiniLM embeddings │      └───────────────┘      └────────┬─────────┘
│      ▼                           │                                      ▼
│ scoring.py     divergence        │      snapshot.json          ┌──────────────────┐
│      ▼                           │ ──────────────────────────► │ React dashboard  │
│ snapshot.py    saved results     │                             │ (GitHub Pages)   │
└──────────────────────────────────┘                             └──────────────────┘
```

The ML models only run inside the scheduled job. The API has no ML dependencies and uses about 60 MB of memory, so it fits on a free server. Free servers go to sleep, so the dashboard first shows the results saved by the last pipeline run, then switches to live data when the API answers.

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Data ingestion | Python + feedparser (NewsAPI optional) | Fetch articles from 7 outlets |
| Embeddings | sentence-transformers (`all-MiniLM-L6-v2`) | Convert text to 384-dim vectors |
| Clustering | scikit-learn agglomerative clustering | Group articles by event |
| Sentiment | HuggingFace `cardiffnlp/twitter-roberta-base-sentiment-latest` | Per-article sentiment scoring |
| Linguistic features | spaCy + textstat | Hedge ratio, passive voice, readability |
| Database | MongoDB (Atlas or local) | Store articles, clusters, scores |
| Backend API | FastAPI + Uvicorn | Serve data to frontend |
| Scheduler | GitHub Actions (APScheduler locally) | Run pipeline every 4 hours |
| Tests | pytest + Ruff in GitHub Actions | Check every push |
| Frontend | React + Chart.js + Axios | Dashboard UI |

---

## Features

- **Automatic ingestion**: from CNN, BBC News, Fox News, NPR, Politico, The Guardian, and ABC News
- **Semantic clustering**: groups headlines about the same event using sentence embeddings, not keyword matching
- **Divergence scoring**: standard deviation of outlet-level mean sentiments per cluster, scaled 0–10
- **Framing features**: hedge ratio, passive voice ratio, Flesch reading ease, average sentence length per article
- **Live dashboard** with four views:
  - Metric cards (articles today, emotional intensity, high-divergence count, topics clustered)
  - Topic bar chart (story clusters sized by coverage volume, colored red if high-divergence)
  - Outlet framing chart (per-outlet sentiment for any selected topic)
  - Most divergent stories (outlet tags, divergence dots, numeric score)
- **ML-derived outlet lean labels**: computed from daily sentiment averages, not hardcoded

---

## Clustering Quality

The first version used K-means with one cluster per 15 articles. That forces unrelated stories together, because most events are covered by only a few articles. The current version uses agglomerative clustering with a cosine distance cutoff, so the data decides how many events there are.

Both were tested on the public [UCI News Aggregator](https://archive.ics.uci.edu/dataset/359/news+aggregator) dataset, using headlines from major national outlets split into 28-hour windows. The cutoff was chosen on the earlier windows (6,559 headlines) and scored on the later ones (6,058 headlines):

| Method | Precision | Recall | F1 |
|---|---|---|---|
| K-means | 0.19 | 0.88 | 0.31 |
| Agglomerative, cutoff 0.65 | 0.76 | 0.80 | 0.78 |

Precision is the share of grouped headline pairs that really are the same story. Recall is the share of same-story pairs that end up grouped. See [evaluation/README.md](evaluation/README.md) for how to reproduce this and what its limits are.

---

## Project Structure

```
├── backend/
│   ├── main.py          # FastAPI routes
│   ├── queries.py       # Dashboard queries, shared by the API and the snapshot
│   ├── pipeline.py      # Runs every pipeline step, plus the local scheduler
│   ├── ingestion.py     # RSS + NewsAPI fetch, cleanup, MongoDB upsert
│   ├── framing.py       # RoBERTa sentiment + spaCy linguistic features
│   ├── clustering.py    # Embeddings, clustering, story labels
│   ├── scoring.py       # Divergence score computation
│   ├── snapshot.py      # Saves the dashboard data as one JSON file
│   ├── database.py      # MongoDB connection, collections, indexes
│   └── config.py        # Constants and environment variables
├── evaluation/          # Clustering benchmark and hand-labeling tools
├── frontend/            # React + Chart.js dashboard
├── tests/
├── .github/workflows/   # CI, and the scheduled pipeline + deploy
├── render.yaml          # API deployment
├── requirements.txt     # Everything, including the ML libraries
└── requirements-api.txt # Only what the deployed API needs
```

---

## Run It Locally

You need Python 3.10+, Node.js 18+, and MongoDB (local or a free [Atlas](https://www.mongodb.com/atlas) cluster).

```bash
git clone https://github.com/asavarkar/Media-Bias-Framing-Tracker.git
cd Media-Bias-Framing-Tracker

python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm

cp .env.example .env              # then set MONGO_URI
uvicorn backend.main:app --reload --port 8000
```

The API starts right away and runs the pipeline in the background, then again every 4 hours. The first run downloads the models, so it takes a few minutes. Set `RUN_SCHEDULER=false` to turn this off, and use `python -m backend.pipeline` to run it once by hand.

In a second terminal:

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

To run the tests:

```bash
pip install -r requirements-dev.txt
pytest
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/summary` | Total articles, avg emotional intensity, high-divergence count, topic count |
| GET | `/api/topics` | The 20 biggest story clusters |
| GET | `/api/framing?cluster_id=...` | Per-outlet sentiment for one story, a `topic` name, or everything |
| GET | `/api/stories?min_divergence=5.0` | High-divergence stories with outlet tags and scores |
| GET | `/api/outlets` | All outlets with article count and ML-derived lean label |
| GET | `/api/outlets/{name}/articles` | Recent articles from one outlet |
| POST | `/api/pipeline/run` | Manually trigger the full pipeline (needs an `X-API-Key` header) |
| GET | `/health` | Server health check |

---

## How the Divergence Score Works

For each story cluster:

1. Group all articles by outlet
2. Compute each outlet's mean sentiment score (range: −1.0 to +1.0)
3. Compute the standard deviation across outlet means
4. Scale by 10: `divergence_score = min(std_dev × 10, 10.0)`

**Example:** A cluster where CNN scores −0.6, Fox News scores +0.3, and NPR scores 0.0 has a standard deviation of 0.374, so its divergence score is 3.7. A cluster where all outlets score near −0.2 would score near 0.

Clusters are only scored when covered by 3 or more outlets. Stories scoring ≥ 5.0 count as high-divergence.

---

## Outlets Covered

| Outlet | Source | Status |
|---|---|---|
| CNN | RSS | Active |
| BBC News | RSS | Active |
| Fox News | RSS | Active |
| NPR | RSS | Active |
| Politico | RSS | Active |
| The Guardian | RSS | Active |
| ABC News | RSS | Active |

---

## Deployment

Everything runs on free tiers.

1. **Database:** create a free MongoDB Atlas cluster and two database users: one that can read and write for the pipeline, and a read-only one for the API. GitHub and Render don't have fixed IP addresses, so allow access from anywhere (`0.0.0.0/0`) and use long random passwords.
2. **API:** in [Render](https://render.com), create a Blueprint from this repository. It reads `render.yaml` and asks for `MONGO_URI` (use the read-only user).
3. **Dashboard and pipeline:** in the GitHub repository settings
   - under Pages, set the source to **GitHub Actions**
   - under Secrets and variables > Actions, add a `MONGO_URI` secret (use the read-write user) and an `API_URL` variable with the Render address, such as `https://medialens-api.onrender.com`
4. Open the Actions tab and run the **Pipeline** workflow once. After that it runs every 4 hours.

GitHub pauses scheduled workflows in public repositories after 60 days without activity. The Actions tab has a button to turn them back on.

---

## Built With

Python · FastAPI · MongoDB · HuggingFace Transformers · sentence-transformers · scikit-learn · spaCy · React · Chart.js · GitHub Actions

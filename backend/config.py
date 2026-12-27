import os

from dotenv import load_dotenv

load_dotenv()

NEWSAPI_KEY = os.getenv("NEWSAPI_KEY", "")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = "medialens"

# Shared secret for POST /api/pipeline/run. The endpoint is disabled when unset.
PIPELINE_API_KEY = os.getenv("PIPELINE_API_KEY", "")

# When true, the API process also runs the pipeline on startup and every few
# hours, which is handy locally. Set it to false in production, where GitHub
# Actions runs the pipeline and the API is deployed without the ML libraries.
RUN_SCHEDULER = os.getenv("RUN_SCHEDULER", "true").lower() == "true"

# Comma-separated list of sites allowed to call the API from a browser.
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

# Outlet key -> NewsAPI source id (NewsAPI is optional, for local use only)
OUTLETS = {
    "cnn": "cnn",
    "fox-news": "fox-news",
    "bbc-news": "bbc-news",
    "npr": "npr",
    "politico": "politico",
    "the-guardian": "the-guardian-us",
    "abc-news": "abc-news",
}

# Several sections per outlet, so that more events are covered by 3+ outlets
OUTLET_RSS = {
    "cnn": ["http://rss.cnn.com/rss/edition.rss"],
    "fox-news": [
        "https://feeds.foxnews.com/foxnews/latest",
        "https://feeds.foxnews.com/foxnews/politics",
        "https://feeds.foxnews.com/foxnews/world",
        "https://feeds.foxnews.com/foxnews/national",
    ],
    "bbc-news": [
        "https://feeds.bbci.co.uk/news/rss.xml",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml",
    ],
    "npr": [
        "https://feeds.npr.org/1001/rss.xml",
        "https://feeds.npr.org/1003/rss.xml",
        "https://feeds.npr.org/1004/rss.xml",
        "https://feeds.npr.org/1014/rss.xml",
    ],
    "politico": [
        "https://rss.politico.com/politics-news.xml",
        "https://rss.politico.com/congress.xml",
        "https://rss.politico.com/defense.xml",
    ],
    "the-guardian": [
        "https://www.theguardian.com/world/rss",
        "https://www.theguardian.com/us-news/rss",
    ],
    "abc-news": [
        "https://abcnews.go.com/abcnews/topstories",
        "https://abcnews.go.com/abcnews/usheadlines",
        "https://abcnews.go.com/abcnews/internationalheadlines",
        "https://abcnews.go.com/abcnews/politicsheadlines",
    ],
}

PIPELINE_INTERVAL_HOURS = 4
ARTICLE_WINDOW_HOURS = 28
# Some feeds keep items for weeks. Undated items are kept.
MAX_ARTICLE_AGE_HOURS = 72
HIGH_DIVERGENCE_THRESHOLD = 5.0
MIN_OUTLETS_FOR_SCORING = 3

# Two groups of articles merge only while their cosine distance stays below this.
# Chosen on a labeled dataset: see evaluation/README.md.
CLUSTER_LINKAGE = "average"
CLUSTER_DISTANCE_THRESHOLD = 0.65
# A "story" needs at least this many articles; the rest stay unclustered.
MIN_CLUSTER_SIZE = 2

"""Writes every dashboard query to one JSON file.

The static frontend shows this file while the API wakes up. Usage:
    python -m backend.snapshot frontend/public/snapshot.json
"""
import json
import sys
from pathlib import Path

from backend import queries


def build_snapshot() -> dict:
    topics = queries.get_topics()
    outlets = queries.get_outlets()
    return {
        "summary": queries.get_summary(),
        "topics": topics,
        "stories": queries.get_stories(min_divergence=0),
        "outlets": outlets,
        "framing": {
            "all": queries.get_framing(),
            **{t["cluster_id"]: queries.get_framing(cluster_id=t["cluster_id"]) for t in topics},
        },
        "outlet_articles": {
            o["outlet"]: queries.get_outlet_articles(o["outlet"]) for o in outlets
        },
    }


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "frontend/public/snapshot.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_snapshot()))
    print(f"Snapshot written to {path}")

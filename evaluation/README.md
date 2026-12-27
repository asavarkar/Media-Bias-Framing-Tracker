# Evaluating the clustering

All commands run from the repository root, with `requirements.txt` installed.

## Public benchmark

```bash
python -m evaluation.benchmark
```

This downloads the [UCI News Aggregator](https://archive.ics.uci.edu/dataset/359/news+aggregator) dataset (29 MB), tries each distance cutoff on the earlier windows, and scores the best one on the later windows. It takes a few minutes on a laptop CPU. The K-means baseline in `baseline.py` is the method MediaLens used originally.

Limits to keep in mind:

- The headlines are from 2014 and cover business, technology, entertainment and health, not politics.
- The story labels come from a news aggregator, not from people.
- It measures whole windows of headlines, so long-running topics (a war, an election) are harder to split into events than these numbers suggest.

## Hand-labeled pairs

`data/pairs.csv` holds 200 pairs of headlines collected on December 27, 2026, always from two different outlets. They are spread evenly over five similarity ranges, because two random headlines are almost never about the same event. They weren't used to choose the cutoff, so they are a fair test of it on current news.

```bash
python -m evaluation.label_pairs   # answer y or n, and stop any time with q
python -m evaluation.evaluate      # precision and recall for both methods
```

Say yes only if both headlines are about the same specific event, not just the same topic.

To start over with today's news, delete `data/pairs.csv` and run `python -m evaluation.sample_pairs`.

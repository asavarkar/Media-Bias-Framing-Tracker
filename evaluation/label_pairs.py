"""Label the sampled pairs in the terminal. Progress is saved after each answer.

    python -m evaluation.label_pairs
"""
import csv

from evaluation.sample_pairs import PAIRS

QUESTION = "Same event? [y]es / [n]o / [b]ack / [q]uit: "


def read_pairs() -> list[dict]:
    with PAIRS.open(newline="") as f:
        return list(csv.DictReader(f))


def save_pairs(rows: list[dict]):
    with PAIRS.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    rows = read_pairs()
    i = next((n for n, row in enumerate(rows) if not row["same_event"]), len(rows))
    while i < len(rows):
        print(f"\n[{i + 1}/{len(rows)}]\n  A: {rows[i]['headline_a']}\n  B: {rows[i]['headline_b']}")
        answer = input(QUESTION).strip().lower()
        if answer == "q":
            return
        if answer == "b":
            i = max(i - 1, 0)
        elif answer in ("y", "n"):
            rows[i]["same_event"] = answer
            save_pairs(rows)
            i += 1
    print("\nAll pairs are labeled. Next: python -m evaluation.evaluate")


if __name__ == "__main__":
    main()

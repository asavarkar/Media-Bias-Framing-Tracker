from dataclasses import dataclass


@dataclass
class PairScore:
    precision: float
    recall: float
    f1: float

    def __str__(self) -> str:
        return f"precision {self.precision:.3f}  recall {self.recall:.3f}  F1 {self.f1:.3f}"


def from_counts(correct: int, predicted: int, actual: int) -> PairScore:
    """correct: pairs rightly grouped; predicted: pairs grouped; actual: true pairs."""
    precision = correct / predicted if predicted else 0.0
    recall = correct / actual if actual else 0.0
    f1 = 2 * precision * recall / (precision + recall) if correct else 0.0
    return PairScore(precision, recall, f1)


def score_pairs(clusters: list[int], pairs: list[tuple[int, int, bool]]) -> PairScore:
    """Score a clustering against labeled pairs of (index_a, index_b, same_event)."""
    predicted = [(a, b, same) for a, b, same in pairs if clusters[a] == clusters[b]]
    return from_counts(
        correct=sum(same for _, _, same in predicted),
        predicted=len(predicted),
        actual=sum(same for _, _, same in pairs),
    )

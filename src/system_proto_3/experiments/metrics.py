"""Count-based accuracy metrics for pill identification experiments."""

from collections import Counter, defaultdict
from dataclasses import dataclass


@dataclass(slots=True)
class AggregateMetrics:
    images: int
    exact_image_matches: int
    expected_pills: int
    predicted_pills: int
    true_positive: int
    false_positive: int
    false_negative: int

    @property
    def exact_image_accuracy(self) -> float:
        return self.exact_image_matches / self.images if self.images else 0.0

    @property
    def precision(self) -> float:
        denom = self.true_positive + self.false_positive
        return self.true_positive / denom if denom else 0.0

    @property
    def recall(self) -> float:
        denom = self.true_positive + self.false_negative
        return self.true_positive / denom if denom else 0.0

    @property
    def f1(self) -> float:
        denom = self.precision + self.recall
        return 2 * self.precision * self.recall / denom if denom else 0.0


def compare_counts(expected: Counter[str], predicted: Counter[str]) -> tuple[int, int, int]:
    pill_types = expected.keys() | predicted.keys()
    tp = sum(min(expected[t], predicted[t]) for t in pill_types)
    fp = sum(max(0, predicted[t] - expected[t]) for t in pill_types)
    fn = sum(max(0, expected[t] - predicted[t]) for t in pill_types)
    return tp, fp, fn


def per_type_metrics(
    expected_by_image: dict[str, Counter[str]],
    predicted_by_image: dict[str, Counter[str]],
) -> list[dict[str, int | float | str]]:
    totals: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for filename in expected_by_image.keys() | predicted_by_image.keys():
        expected = expected_by_image.get(filename, Counter())
        predicted = predicted_by_image.get(filename, Counter())
        for pill_type in expected.keys() | predicted.keys():
            totals[pill_type]["tp"] += min(expected[pill_type], predicted[pill_type])
            totals[pill_type]["fp"] += max(0, predicted[pill_type] - expected[pill_type])
            totals[pill_type]["fn"] += max(0, expected[pill_type] - predicted[pill_type])

    rows = []
    for pill_type in sorted(totals):
        tp, fp, fn = totals[pill_type]["tp"], totals[pill_type]["fp"], totals[pill_type]["fn"]
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        rows.append({
            "pill_type": pill_type,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
        })
    return rows

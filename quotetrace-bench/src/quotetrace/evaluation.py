"""Top-k retrieval metrics. Answerable and unanswerable cases use separate denominators."""

from statistics import mean

from .dataset import Dataset
from .workflow import build_search

METHODS = ("bm25", "trigram", "hybrid")


def average(values: list[float]) -> float | None:
    return mean(values) if values else None


def evaluate(dataset: Dataset, k: int) -> dict:
    if k < 1:
        raise ValueError("k must be positive")
    graph = build_search(dataset.runbooks)
    results = []
    for case in dataset.cases:
        state = graph.invoke({"query": case.query, "release": case.release})
        results.append(
            {
                "case": case.id,
                "relevant": list(case.relevant),
                "rankings": {method: state[method][:k] for method in METHODS},
            }
        )
    metrics = {}
    for method in METHODS:
        recall, reciprocal_rank, abstention = [], [], []
        for row in results:
            found = row["rankings"][method]
            labels = set(row["relevant"])
            if labels:
                recall.append(len(labels.intersection(found)) / len(labels))
                first = next((i for i, key in enumerate(found, 1) if key in labels), None)
                reciprocal_rank.append(1 / first if first else 0.0)
            else:
                abstention.append(float(not found))
        metrics[method] = {
            "recall_at_k": average(recall),
            "mrr_at_k": average(reciprocal_rank),
            "abstention": average(abstention),
        }
    return {"k": k, "metrics": metrics, "cases": results}

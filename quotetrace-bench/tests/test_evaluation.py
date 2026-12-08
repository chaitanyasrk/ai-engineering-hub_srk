import pytest

from quotetrace.dataset import Case, Dataset, Runbook, load_dataset
from quotetrace.evaluation import evaluate


def test_top_k_metrics_and_separate_denominators():
    # Two same-scoring candidates expose rank-2, truncation and partial recall.
    docs = tuple(Runbook(id=i, release="r", title="alpha", text="alpha") for i in ("A", "B"))
    cases = (
        Case(id="second", release="r", query="alpha", relevant=("B",)),
        Case(id="both", release="r", query="alpha", relevant=("A", "B")),
        Case(id="abstain", release="r", query="zzz", relevant=()),
        Case(id="false-positive", release="r", query="alpha", relevant=()),
    )
    data = Dataset(runbooks=docs, cases=cases)
    assert evaluate(data, 1)["metrics"]["hybrid"] == {
        "mrr_at_k": 0.5,
        "recall_at_k": 0.25,
        "abstention": 0.5,
    }
    assert evaluate(data, 2)["metrics"]["hybrid"] == {
        "mrr_at_k": 0.75,
        "recall_at_k": 1.0,
        "abstention": 0.5,
    }


def test_no_negative_examples_produces_null():
    data = load_dataset()
    data = Dataset(runbooks=data.runbooks, cases=(data.cases[0],))
    assert evaluate(data, 3)["metrics"]["hybrid"]["abstention"] is None


def test_invalid_k():
    with pytest.raises(ValueError, match="positive"):
        evaluate(load_dataset(), 0)


def test_fixture_and_failure_case_are_visible():
    report = evaluate(load_dataset(), 3)
    assert len(report["cases"]) == 18
    rows = {row["case"]: row for row in report["cases"]}
    assert rows["related-no-answer"]["rankings"]["hybrid"][0] == "W72"
    assert report["metrics"]["hybrid"]["abstention"] == pytest.approx(2 / 3)

import json

import pytest
from pydantic import ValidationError

from quotetrace.dataset import Dataset, load_dataset


def test_load_external_corpus(tmp_path):
    sample = load_dataset()
    path = tmp_path / "external.json"
    path.write_text(sample.model_dump_json())
    assert load_dataset(path) == sample


@pytest.mark.parametrize("fault", ["runbook", "case", "duplicate_label", "cross_scope", "unknown"])
def test_invalid_ground_truth(fault):
    raw = json.loads(load_dataset().model_dump_json())
    first = raw["cases"][0]
    if fault == "runbook":
        raw["runbooks"].append(raw["runbooks"][0])
    elif fault == "case":
        raw["cases"].append(first)
    elif fault == "duplicate_label":
        first["relevant"] *= 2
    elif fault == "cross_scope":
        first["relevant"] = ["Q11"]
    else:
        first["relevant"] = ["DOES-NOT-EXIST"]
    with pytest.raises(ValidationError):
        Dataset.model_validate(raw)

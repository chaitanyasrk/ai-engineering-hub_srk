import json

import pytest

from quotetrace.cli import main
from quotetrace.dataset import Case, Dataset, load_dataset


def test_search(capsys):
    assert main(["search", "--release", "v2", "-k", "1", "watrfall"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert len(result) == 1
    assert (result[0]["id"], result[0]["release"]) == ("W72", "v2")


@pytest.mark.parametrize("threshold", [[], ["--min-hybrid-mrr", "1"]])
def test_bench(threshold, capsys):
    assert main(["bench", *threshold]) == 0
    assert json.loads(capsys.readouterr().out)["k"] == 3


@pytest.mark.parametrize(
    "args",
    [
        ["bench", "-k", "0"],
        ["bench", "--min-hybrid-mrr", "nan"],
        ["bench", "--min-hybrid-mrr", "1.1"],
        ["--dataset", "missing.json", "bench"],
    ],
)
def test_usage_error(args):
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2


def test_invalid_file(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("broken")
    with pytest.raises(SystemExit) as error:
        main(["--dataset", str(path), "bench"])
    assert error.value.code == 2


@pytest.mark.parametrize("labels", [(), ("Q12",)])
def test_gate_exits_one_and_keeps_report(labels, tmp_path, capsys):
    data = load_dataset()
    data = Dataset(
        runbooks=data.runbooks,
        cases=(Case(id="unknown", release="v2", query="xyzxyz", relevant=labels),),
    )
    path = tmp_path / "custom.json"
    path.write_text(data.model_dump_json())
    assert main(["--dataset", str(path), "bench", "--min-hybrid-mrr", "0.5"]) == 1
    score = json.loads(capsys.readouterr().out)["metrics"]["hybrid"]["mrr_at_k"]
    assert score == (0 if labels else None)

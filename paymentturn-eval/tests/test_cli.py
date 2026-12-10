import json
import os
import subprocess
import sys

import pytest

from paymentturn.cli import main
from paymentturn.contracts import Capture, read_suite


def test_fresh_process_outputs_clean_json_without_a_model_key(tmp_path):
    env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "CONFIDENT_API_KEY"):
        env.pop(key, None)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from paymentturn.cli import main; raise SystemExit(main(['check']))",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=45,
        check=True,
    )
    assert json.loads(result.stdout) == {
        "scenarios": 10,
        "turns": 20,
        "final_replies_passed": 10,
        "turns_passed": 20,
        "failures": [],
    }


def test_record_then_replay_external_files(tmp_path, capsys):
    suite = tmp_path / "custom.json"
    suite.write_text(read_suite().model_dump_json())
    assert main(["--suite", str(suite), "record"]) == 0
    text = capsys.readouterr().out
    assert len(Capture.model_validate_json(text).conversations) == 10
    cap = tmp_path / "capture.json"
    cap.write_text(text)
    assert main(["--suite", str(suite), "check", "--capture", str(cap)]) == 0
    assert json.loads(capsys.readouterr().out)["turns_passed"] == 20


def test_reference_and_seeded_exit_codes(capsys):
    assert main(["check"]) == 0
    assert json.loads(capsys.readouterr().out)["final_replies_passed"] == 10
    assert main(["check", "--regression"]) == 1
    assert len(json.loads(capsys.readouterr().out)["failures"]) == 4


@pytest.mark.parametrize("missing", [True, False])
def test_bad_input_exits_two(tmp_path, missing):
    path = tmp_path / "bad.json"
    if not missing:
        path.write_text("{")
    with pytest.raises(SystemExit) as exc:
        main(["check", "--capture", str(path)])
    assert exc.value.code == 2

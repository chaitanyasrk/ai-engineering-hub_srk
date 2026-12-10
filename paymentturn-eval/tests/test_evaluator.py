import asyncio
from importlib.resources import files

import pytest
from pydantic import ValidationError

from paymentturn.contracts import Call, Capture, Suite, read_suite
from paymentturn.reference import record_reference
from paymentturn.scoring import NoJudge, evaluate


def test_bundled_regression_separates_replies_from_tool_calls():
    fixture = files("paymentturn").joinpath("data", "regression.json")
    report = evaluate(read_suite(), Capture.model_validate_json(fixture.read_bytes()))
    assert (
        report["scenarios"],
        report["final_replies_passed"],
        report["turns"],
        report["turns_passed"],
    ) == (10, 10, 20, 16)
    assert [
        (f["scenario"], f["turn"], f["reply_match"], f["deepeval_tool_score"])
        for f in report["failures"]
    ] == [
        ("clarify-first", 1, True, 0),
        ("two-references", 1, True, 0),
        ("explicit-followup", 1, False, 1),
        ("switch-reference", 2, True, 0),
    ]


@pytest.mark.parametrize(
    "error",
    [
        "missing_call",
        "duplicate_call",
        "wrong_tool",
        "extra_argument",
        "wrong_reference",
        "bad_final_reply",
    ],
)
def test_mutations_fail_the_gate(error):
    suite = read_suite()
    capture = record_reference(suite)
    actual = capture.conversations["clarify-first"][-1]
    call = actual.calls[0]
    if error == "missing_call":
        actual.calls = []
    elif error == "duplicate_call":
        actual.calls.append(call)
    elif error == "wrong_tool":
        call.name = "find_account"
    elif error == "extra_argument":
        call.arguments["customer"] = "other"
    elif error == "wrong_reference":
        call.arguments["reference"] = "PAY-1002"
    else:
        actual.reply.status = "returned"
    report = evaluate(suite, capture)
    assert report["turns_passed"] == 19
    assert report["final_replies_passed"] == (9 if error == "bad_final_reply" else 10)


def test_tool_order_matters_even_if_reply_matches():
    suite = read_suite()
    case = suite.scenarios[0].turns[1]
    second = Call(name="record_read_receipt", arguments={"id": "X-01"})
    case.expected.calls.append(second)
    capture = record_reference(suite)
    capture.conversations["clarify-first"][1].calls.insert(0, second)
    assert evaluate(suite, capture)["failures"][0]["deepeval_tool_score"] == 0


@pytest.mark.parametrize("shape", ["missing", "extra", "short", "long"])
def test_incomplete_and_unmatched_captures_are_invalid(shape):
    suite = read_suite()
    cap = record_reference(suite)
    if shape == "missing":
        del cap.conversations["clarify-first"]
    elif shape == "extra":
        cap.conversations["extra"] = []
    elif shape == "short":
        cap.conversations["clarify-first"].pop()
    else:
        cap.conversations["clarify-first"].append(cap.conversations["clarify-first"][0])
    with pytest.raises(ValueError, match="Scenario IDs differ|expects 2 turns"):
        evaluate(suite, cap)


@pytest.mark.parametrize("bad", ["duplicate", "owner", "empty", "reply"])
def test_bad_suite_fails_validation(bad):
    raw = read_suite().model_dump(mode="json")
    if bad == "duplicate":
        raw["scenarios"].append(raw["scenarios"][0])
    elif bad == "owner":
        raw["scenarios"][0]["customer"] = "not-in-ledger"
    elif bad == "empty":
        raw["scenarios"][0]["turns"] = []
    else:
        raw["scenarios"][0]["turns"][0]["expected"]["reply"] = {"action": "report_status"}
    with pytest.raises(ValidationError):
        Suite.model_validate(raw)


def test_model_calls_are_disabled_for_both_paths():
    judge = NoJudge()
    with pytest.raises(RuntimeError, match="without a model"):
        judge.generate("unexpected call")
    with pytest.raises(RuntimeError, match="without a model"):
        asyncio.run(judge.a_generate("unexpected call"))

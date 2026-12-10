import pytest

from paymentturn.contracts import Ask, read_suite
from paymentturn.reference import build_reference, record_reference


@pytest.mark.parametrize(
    ("question", "remembered", "expected"),
    [
        ("Which transfer?", None, None),
        ("That transfer?", None, None),
        ("That payment?", "PAY-1001", "PAY-1001"),
        ("New transfer?", "PAY-1001", None),
        ("Check PAY-1001 or PAY-1002", "PAY-1001", None),
        ("Check PAY-1001a", None, None),
        ("The same transfer PAY-10012", "PAY-1001", None),
        ("Check pay-1001 (PAY-1001)", None, "PAY-1001"),
    ],
)
def test_reference_resolution(question, remembered, expected):
    graph = build_reference({"PAY-1001": "pending"})
    result = graph.invoke({"text": question, "remembered": remembered})
    assert result["remembered"] == expected
    seen = result["observation"]
    assert [c.arguments for c in seen.calls] == ([{"reference": expected}] if expected else [])
    if expected is None:
        assert isinstance(seen.reply, Ask)


def test_shared_reference_uses_customer_context():
    suite = read_suite()
    trace = record_reference(suite).conversations
    assert trace["clarify-first"][1].reply.status == "pending"
    assert trace["explicit-followup"][0].reply.status == "returned"
    assert trace["scoped-records"][0].reply.action == "not_found"
    assert trace["new-conversation"][0].reply.action == "ask_reference"


def test_expected_labels_never_drive_reference():
    suite = read_suite()
    baseline = record_reference(suite)
    suite.scenarios[0].turns[0].expected.reply = suite.scenarios[0].turns[1].expected.reply
    assert record_reference(suite) == baseline

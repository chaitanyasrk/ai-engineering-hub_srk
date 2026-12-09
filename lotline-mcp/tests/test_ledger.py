import pytest
from pydantic import ValidationError

from lotline.ledger import Consumption, Ledger, load_ledger


def test_diamond_is_deduplicated_and_paths_are_deterministic():
    ledger = load_ledger()
    result = ledger.trace("SEAL-17")
    assert [(b.id, [e.id for e in b.evidence]) for b in result.finished] == [
        ("PUMP-31", ["USE-01", "USE-03"]),
        ("PUMP-32", ["USE-02", "USE-05"]),
    ]
    shuffled = Ledger(lots=ledger.lots[::-1], events=ledger.events[::-1])
    assert shuffled.trace("SEAL-17") == result


def test_shortest_path_wins_and_finished_lot_can_feed_another():
    data = load_ledger()
    extra = (
        Consumption(id="DIRECT", source="SEAL-17", output="PUMP-31"),
        Consumption(id="REWORK", source="PUMP-31", output="PUMP-33"),
    )
    result = Ledger(lots=data.lots, events=data.events + extra).trace("SEAL-17")
    assert [e.id for e in result.finished[0].evidence] == ["DIRECT"]
    assert [e.id for e in result.finished[-1].evidence] == ["DIRECT", "REWORK"]


def test_empty_trace_is_distinct_from_unknown():
    ledger = load_ledger()
    for lot, status in [("SEAL-19", "traced"), ("SEAL-99", "unknown_lot")]:
        trace = ledger.trace(lot)
        assert trace.status == status and trace.finished == ()


def test_query_finished_lot_includes_itself():
    (batch,) = load_ledger().trace("PUMP-31").finished
    assert (batch.id, batch.evidence) == ("PUMP-31", ())


@pytest.mark.parametrize(
    ("problem", "message"),
    [
        ("lot", "Duplicate lot"),
        ("event", "Duplicate event"),
        ("bad_source", "Unknown lot"),
        ("bad_output", "Unknown lot"),
        ("cycle", "Cyclic"),
        ("self", "Cyclic"),
    ],
)
def test_invalid_ledger(problem, message):
    raw = load_ledger().model_dump(mode="json")
    if problem == "lot":
        raw["lots"].append(raw["lots"][0])
    elif problem == "event":
        raw["events"].append(raw["events"][0])
    elif problem == "bad_source":
        raw["events"][0]["source"] = "NONE-99"
    elif problem == "bad_output":
        raw["events"][0]["output"] = "NONE-99"
    else:
        source = "PUMP-31" if problem == "cycle" else "SEAL-17"
        raw["events"].append({"id": "BACK", "source": source, "output": "SEAL-17"})
    with pytest.raises(ValidationError, match=message):
        Ledger.model_validate(raw)


def test_external_file(tmp_path):
    path = tmp_path / "ledger.json"
    data = load_ledger()
    path.write_text(data.model_dump_json())
    assert load_ledger(path) == data

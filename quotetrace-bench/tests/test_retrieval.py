import pytest

from quotetrace.dataset import Runbook, load_dataset
from quotetrace.retrieval import ScopedRetriever, fuse, rank_documents, tokens
from quotetrace.workflow import build_search


def test_tokenization_handles_codes():
    assert tokens("The RATE_BAND-02 and ID") == ["rate", "band", "02", "id"]


@pytest.mark.parametrize("method", ["bm25", "trigram"])
def test_metadata_and_ties_are_stable(method):
    books = tuple(Runbook(id=i, release="v2", title="X", text="net amount") for i in ("Z", "A"))
    docs = ScopedRetriever(method=method, books=books).invoke("net")
    assert [(d.id, d.metadata, d.page_content) for d in docs] == [
        (i, {"release": "v2", "title": "X"}, "net amount") for i in ("A", "Z")
    ]


@pytest.mark.parametrize("method", ["bm25", "trigram"])
def test_empty_analyzed_document_and_query(method):
    books = (Runbook(id="A", release="v1", title="The", text="and"),)
    assert rank_documents(books, "price", method) == []
    assert rank_documents(books, "the and", method) == []


def test_fusion_rewards_consensus_and_does_not_duplicate():
    assert fuse((["Z", "B"], ["A", "B"])) == ["B", "A", "Z"]
    assert fuse(([], [])) == []


@pytest.mark.parametrize("release,target", [("v1", "Q11"), ("v2", "Q12")])
def test_graph_filters_before_both_retrievers(release, target):
    dataset = load_dataset()
    books = {d.id: d.release for d in dataset.runbooks}
    state = build_search(dataset.runbooks).invoke(
        {"query": "bundle option drift", "release": release}
    )
    for method in ("bm25", "trigram", "hybrid"):
        assert state[method][0] == target
        assert all(books[key] == release for key in state[method])


def test_unknown_release_abstains_and_no_state_leaks_across_calls():
    graph = build_search(load_dataset().runbooks)
    graph.invoke({"query": "bundle option drift", "release": "v1"})
    state = graph.invoke({"query": "bundle option drift", "release": "missing"})
    assert state["bm25"] == state["trigram"] == state["hybrid"] == []


def test_fuzzy_path_recovers_misspelling():
    graph = build_search(load_dataset().runbooks)
    state = graph.invoke({"query": "watrfall sequncing", "release": "v2"})
    assert state["bm25"] == []
    assert state["trigram"] == state["hybrid"] == ["W72"]

"""A read-only LangGraph with independent exact and fuzzy retrieval branches."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .dataset import Runbook
from .retrieval import ScopedRetriever, fuse


class SearchState(TypedDict, total=False):
    query: str
    release: str
    pool: tuple[Runbook, ...]
    bm25: list[str]
    trigram: list[str]
    hybrid: list[str]


def build_search(books: tuple[Runbook, ...]):
    def scope(state: SearchState):
        return {"pool": tuple(doc for doc in books if doc.release == state["release"])}

    def lexical(state: SearchState):
        retriever = ScopedRetriever(books=state["pool"], method="bm25")
        return {"bm25": [doc.id for doc in retriever.invoke(state["query"])]}

    def fuzzy(state: SearchState):
        retriever = ScopedRetriever(books=state["pool"], method="trigram")
        return {"trigram": [doc.id for doc in retriever.invoke(state["query"])]}

    def merge(state: SearchState):
        return {"hybrid": fuse((state["bm25"], state["trigram"]))}

    graph = StateGraph(SearchState)
    for name, node in (("scope", scope), ("lexical", lexical), ("fuzzy", fuzzy), ("merge", merge)):
        graph.add_node(name, node)
    graph.add_edge(START, "scope")
    graph.add_edge("scope", "lexical")
    graph.add_edge("scope", "fuzzy")
    graph.add_edge(["lexical", "fuzzy"], "merge")
    graph.add_edge("merge", END)
    return graph.compile()

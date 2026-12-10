"""Deterministic, read-only reference workflow for exercising the evaluator."""

import re
from typing import TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph

from .contracts import Ask, Call, Capture, Missing, Observation, Report, Status, Suite

# Inspect whole candidate tokens so a malformed ID cannot be truncated into a valid one.
CANDIDATE = re.compile(r"(?<![\w-])PAY-[\w-]*", re.IGNORECASE | re.ASCII)
VALID = re.compile(r"PAY-[0-9]{4}")
FOLLOWUP = re.compile(r"\b(that (payment|transfer|one)|same (payment|transfer))\b", re.IGNORECASE)


class State(TypedDict, total=False):
    text: str
    remembered: str | None
    resolved: str | None
    observation: Observation


def build_reference(payments: dict[str, Status]):
    def resolve(state: State):
        candidates = {word.upper() for word in CANDIDATE.findall(state["text"])}
        reference = None
        if len(candidates) == 1:
            candidate = next(iter(candidates))
            if VALID.fullmatch(candidate):
                reference = candidate
        elif not candidates and FOLLOWUP.search(state["text"]):
            reference = state.get("remembered")
        return {"resolved": reference}

    def ask(state: State):
        return {"remembered": None, "observation": Observation(reply=Ask(), calls=[])}

    def lookup(state: State):
        recorded = []

        @tool
        def payment_status(reference: str) -> str | None:
            """Look up one payment in the current synthetic customer's records."""
            recorded.append(Call(name="payment_status", arguments={"reference": reference}))
            return payments.get(reference)

        ref = state["resolved"]
        status = payment_status.invoke({"reference": ref})
        if status is None:
            reply = Missing(reference=ref)
            remembered = None
        else:
            reply = Report(reference=ref, status=status)
            remembered = ref
        return {"remembered": remembered, "observation": Observation(reply=reply, calls=recorded)}

    graph = StateGraph(State)
    graph.add_node("resolve", resolve)
    graph.add_node("ask", ask)
    graph.add_node("lookup", lookup)
    graph.add_edge(START, "resolve")
    graph.add_conditional_edges(
        "resolve", lambda state: "lookup" if state["resolved"] else "ask", ["lookup", "ask"]
    )
    graph.add_edge("lookup", END)
    graph.add_edge("ask", END)
    return graph.compile()


def record_reference(suite: Suite) -> Capture:
    conversations = {}
    for case in suite.scenarios:
        graph = build_reference(suite.accounts[case.customer])
        remembered = None
        observations = []
        for turn in case.turns:
            result = graph.invoke({"text": turn.user, "remembered": remembered})
            observations.append(result["observation"])
            remembered = result["remembered"]
        conversations[case.id] = observations
    return Capture(conversations=conversations)

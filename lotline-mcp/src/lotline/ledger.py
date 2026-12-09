"""Trace recorded consumption events from an input lot to finished batches."""

from collections import defaultdict, deque
from graphlib import CycleError, TopologicalSorter
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

LOT_PATTERN = r"[A-Z][A-Z0-9]{1,15}-[0-9]{2,8}"
LotID = Annotated[str, StringConstraints(pattern=f"^{LOT_PATTERN}$")]
EventID = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Lot(Record):
    id: LotID
    kind: Literal["component", "intermediate", "finished"]


class Consumption(Record):
    id: EventID
    source: LotID
    output: LotID


class Batch(Record):
    id: LotID
    evidence: tuple[Consumption, ...]


class Trace(Record):
    lot: LotID
    status: Literal["traced", "unknown_lot"]
    finished: tuple[Batch, ...]


class Ledger(Record):
    lots: tuple[Lot, ...] = Field(min_length=1)
    events: tuple[Consumption, ...]

    @model_validator(mode="after")
    def consistent(self) -> Self:
        ids = {lot.id for lot in self.lots}
        if len(ids) != len(self.lots):
            raise ValueError("Duplicate lot ID")
        if len({event.id for event in self.events}) != len(self.events):
            raise ValueError("Duplicate event ID")
        graph = TopologicalSorter()
        for event in self.events:
            if event.source not in ids or event.output not in ids:
                raise ValueError(f"Unknown lot in {event.id}")
            graph.add(event.output, event.source)
        try:
            graph.prepare()
        except CycleError as exc:
            raise ValueError("Cyclic lot genealogy") from exc
        return self

    def trace(self, lot: str) -> Trace:
        kinds = {item.id: item.kind for item in self.lots}
        if lot not in kinds:
            return Trace(lot=lot, status="unknown_lot", finished=())
        edges = defaultdict(list)
        for event in sorted(self.events, key=lambda item: (item.output, item.id)):
            edges[event.source].append(event)
        # The first discovery in a breadth-first traversal is a shortest evidence path.
        predecessor: dict[str, Consumption] = {}
        seen = {lot}
        queue = deque([lot])
        while queue:
            current = queue.popleft()
            for event in edges[current]:
                if event.output not in seen:
                    seen.add(event.output)
                    predecessor[event.output] = event
                    queue.append(event.output)
        batches = []
        for batch in sorted(key for key in seen if kinds[key] == "finished"):
            path = []
            cursor = batch
            while cursor != lot:
                event = predecessor[cursor]
                path.append(event)
                cursor = event.source
            batches.append(Batch(id=batch, evidence=tuple(reversed(path))))
        return Trace(lot=lot, status="traced", finished=tuple(batches))


def load_ledger(path: Path | None = None) -> Ledger:
    source = files("lotline").joinpath("data", "ledger.json") if path is None else path
    return Ledger.model_validate_json(source.read_bytes())

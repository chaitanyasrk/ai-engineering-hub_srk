"""Validated corpus and relevance judgments shared by the CLI and the benchmark."""

from importlib.resources import files
from pathlib import Path
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Key = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4096)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Runbook(Record):
    id: Key
    release: Key
    title: Text
    text: Text


class Case(Record):
    id: Key
    release: Key
    query: Text
    relevant: tuple[Key, ...]


class Dataset(Record):
    runbooks: tuple[Runbook, ...] = Field(min_length=1)
    cases: tuple[Case, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_labels(self) -> Self:
        releases = {doc.id: doc.release for doc in self.runbooks}
        if len(releases) != len(self.runbooks):
            raise ValueError("Runbook IDs must be unique")
        if len({case.id for case in self.cases}) != len(self.cases):
            raise ValueError("Case IDs must be unique")
        for case in self.cases:
            if len(set(case.relevant)) != len(case.relevant):
                raise ValueError(f"{case.id} has duplicate labels")
            for label in case.relevant:
                if releases.get(label) != case.release:
                    raise ValueError(f"{case.id} has an unknown or cross-release label: {label}")
        return self


def load_dataset(path: Path | None = None) -> Dataset:
    source = path if path is not None else files("quotetrace").joinpath("data", "sample.json")
    return Dataset.model_validate_json(source.read_bytes())

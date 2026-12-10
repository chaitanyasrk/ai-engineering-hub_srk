"""Public format for labeled conversations and structured agent traces."""

from importlib.resources import files
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, model_validator

Reference = Annotated[str, StringConstraints(pattern=r"^PAY-[0-9]{4}$")]
Status = Literal["pending", "posted", "returned"]
Key = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,48}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Ask(Record):
    action: Literal["ask_reference"] = "ask_reference"


class Report(Record):
    action: Literal["report_status"] = "report_status"
    reference: Reference
    status: Status


class Missing(Record):
    action: Literal["not_found"] = "not_found"
    reference: Reference


class Call(Record):
    name: str
    arguments: dict[str, JsonValue]


class Observation(Record):
    reply: Annotated[Ask | Report | Missing, Field(discriminator="action")]
    calls: list[Call]


class Turn(Record):
    user: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    expected: Observation


class Scenario(Record):
    id: Key
    customer: Key
    turns: list[Turn] = Field(min_length=1)


class Suite(Record):
    accounts: dict[Key, dict[Reference, Status]]
    scenarios: list[Scenario] = Field(min_length=1)

    @model_validator(mode="after")
    def check_cases(self) -> Self:
        if len({case.id for case in self.scenarios}) != len(self.scenarios):
            raise ValueError("Scenario IDs must be unique")
        for case in self.scenarios:
            if case.customer not in self.accounts:
                raise ValueError(f"Unknown customer in {case.id}")
        return self


class Capture(Record):
    conversations: dict[Key, list[Observation]]


def read_suite(path: Path | None = None) -> Suite:
    file = path if path is not None else files("paymentturn").joinpath("data", "suite.json")
    return Suite.model_validate_json(file.read_bytes())

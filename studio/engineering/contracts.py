"""Version 1. No client-supplied identity, permissions, paths or executable names."""
from __future__ import annotations

import hashlib
import json
import math
import uuid
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError


class Error(Exception):
    def __init__(self, code, **details):
        super().__init__(code)
        self.code = code
        self.details = details

    def payload(self):
        return {"error": self.code, "details": self.details}


def require(condition, code, **details):
    if not condition:
        raise Error(code, **details)


def uid():
    return uuid.uuid4().hex


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def digest(value):
    data = value if isinstance(value, bytes) else encode(value).encode()
    return hashlib.sha256(data).hexdigest()


def decode(data):
    def unique(items):
        result = dict(items)
        require(len(result) == len(items), "duplicate-field")
        return result

    def number(text):
        x = float(text)
        require(math.isfinite(x), "nonfinite")
        return x

    try:
        return json.loads(data, object_pairs_hook=unique, parse_constant=number, parse_float=number)
    except (ValueError, RecursionError, UnicodeError) as exc:
        raise Error("invalid-json") from exc


Id = Annotated[str, Field(pattern="^[a-f0-9]{32}$")]
Hash = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]
Key = Annotated[str, Field(pattern="^[a-zA-Z0-9_.-]{1,64}$")]
Revision = Annotated[int, Field(ge=1, le=2**53 - 1)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Scope(Record):
    project: Id
    revision: Revision


class Entity(Scope):
    component: Id
    build: Hash
    topology: Hash
    level: Literal["boundary"]
    number: Annotated[int, Field(gt=0)]
    owner: Id
    signature: Hash


class SetValue(Record):
    op: Literal["set"]
    node: Id
    field: Key
    expression: Annotated[str, Field(max_length=160)]
    display_unit: Annotated[str, Field(max_length=24)] | None = None


class Terminal(Record):
    op: Literal["terminal"]
    node: Id
    face: Entity


class Copy(Record):
    op: Literal["duplicate", "delete"]
    node: Id


Change = Annotated[Union[SetValue, Terminal, Copy], Field(discriminator="op")]
Changes = Annotated[list[Change], Field(min_length=1, max_length=12)]


class Request(Record):
    version: Literal[1]
    project: Id


class Snapshot(Request):
    op: Literal["snapshot"]


class Base(Request):
    base: Revision


class Read(Base):
    op: Literal["geometry", "preflight"]


class Describe(Base):
    op: Literal["describe"]
    node: Id


class Preview(Base):
    op: Literal["preview", "draft"]
    changes: Changes


class Write(Base):
    key: Key


class Commit(Write):
    op: Literal["commit", "propose"]
    changes: Changes
    plan: Hash


class Undo(Write):
    op: Literal["undo"]


class Decide(Write):
    op: Literal["adopt", "reject"]
    proposal: Id
    plan: Hash


class Submit(Write):
    op: Literal["mesh", "solve"]
    study: Id


class Stop(Request):
    op: Literal["stop"]
    run: Id
    key: Key


class Query(Request):
    op: Literal["run", "evidence"]
    run: Id


class Evaluate(Request):
    op: Literal["evaluate"]
    run: Id
    artifact: Hash
    field: Literal["T"]
    frame: Literal[0]
    association: Literal["point"]
    method: Literal["volume_mean", "nodal_mean", "minimum", "maximum"]


class Events(Request):
    op: Literal["events"]
    after: Annotated[int, Field(ge=0, le=2**53 - 1)]


COMMAND = TypeAdapter(Annotated[Union[Snapshot, Read, Describe, Preview, Commit, Undo,
                                      Decide, Submit, Stop, Query, Evaluate, Events],
                                Field(discriminator="op")])


def parse(data):
    # Match exact JSON primitive types, including numeric literals (True == 1 in Python).
    try:
        cmd = COMMAND.validate_python(data)
        require(encode(cmd.model_dump(exclude_unset=True)) == encode(data), "malformed")
        return cmd
    except (ValidationError, ValueError, TypeError, RecursionError) as exc:
        raise Error("malformed") from exc


class Artifact(Request):
    run: Id
    artifact: Hash

"""Shared wire constraints and the interface required by the state store."""

from typing import Annotated, Protocol
from uuid import UUID

import msgspec

Digest = Annotated[
    str, msgspec.Meta(min_length=16, max_length=16, pattern="^[0-9a-f]{16}$")
]
Head = Annotated[
    str, msgspec.Meta(min_length=40, max_length=40, pattern="^[0-9a-f]{40}$")
]
Number = Annotated[int, msgspec.Meta(gt=0, le=2**63 - 1)]


class Signal(Protocol):
    def key(self) -> str: ...
    def scope(self) -> str: ...


class Delivery(msgspec.Struct, frozen=True):
    id: UUID
    signal: object
    scope: str = ""


class Notification(
    msgspec.Struct, tag="work.pending", frozen=True, forbid_unknown_fields=True
):
    reason: str
    subject: str
    root: UUID
    key: str

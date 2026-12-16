"""Public data returned by the landing operations."""

from typing import Literal

from aos.core.api import Name, Wire
from aos.core.types import Head, Number


class Enqueued(Wire):
    pr: Number
    root: Name


class Granted(Wire):
    generation: Number
    duration_ms: Number


class Begun(Wire):
    pr: Number
    generation: Number
    phase: Literal["uncertain"]


class Reconciled(Wire):
    pr: Number
    outcome: Literal["merged", "open"]
    generation: Number


class Status(Wire):
    pr: Number
    phase: Literal["idle", "queued", "claimed", "uncertain", "landed", "expired"]
    generation: int
    plan: Name | None
    remaining_ms: int


class Withdrawn(Wire):
    pr: Number
    phase: Literal["withdrawn"]


class Publication(Wire):
    pr: Number
    generation: Number
    remaining_ms: Number
    effect: Name | None
    merge_sha: Head | None = None
    open_issues: tuple[Number, ...] = ()


class Validated(Wire):
    gate_key: Name
    expires_ms: Number | None

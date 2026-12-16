"""Offline requests. The observer supplies destination evidence at reconciliation."""

from typing import Literal

from aos.core.api import Name, Rev, Wire
from aos.core.types import Head, Number


class Enqueue(Wire):
    pr: Number
    head: Head
    issue: Number


class Claim(Wire):
    pr: Number
    head: Head
    merger: Name
    execution: Name
    after_generation: Rev = 0


class Begin(Wire):
    pr: Number
    head: Head
    generation: Number


class Reconcile(Wire):
    pr: Number
    head: Head
    generation: Number
    outcome: Literal["open", "merged", "unknown"]
    merge_sha: Head | None = None

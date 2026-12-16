"""Offline requests. The observer supplies destination evidence at reconciliation."""

from typing import Literal

from aos.core.api import Name, Rev, Wire
from aos.core.types import Head, Number
from aos.plugins.rounds.contracts import Evidence


class Enqueue(Wire):
    pr: Number
    head: Head
    issue: Number
    plan: Name | None = None
    evidence: Evidence | None = None


class Claim(Wire):
    pr: Number
    head: Head
    merger: Name
    execution: Name
    after_generation: Rev = 0
    plan: Name | None = None
    evidence: Evidence | None = None


class Begin(Wire):
    pr: Number
    head: Head
    generation: Number
    plan: Name | None = None
    evidence: Evidence | None = None


class Reconcile(Wire):
    pr: Number
    head: Head
    generation: Number
    outcome: Literal["open", "merged", "unknown"]
    merge_sha: Head | None = None


class Status(Wire):
    pr: Number


class Withdraw(Wire):
    pr: Number
    head: Head
    plan: Name


class ResolutionReceipt(Wire):
    comment: Number
    actor: Name
    login: Name
    body: Name


class PublicSignoff(Wire):
    owner: Name
    comment: Number
    login: Name
    body: Name
    gate_key: Name | None = None
    receipts: tuple[ResolutionReceipt, ...] = ()


class Publication(Wire):
    pr: Number
    head: Head
    generation: Number
    plan: Name
    evidence: Evidence
    signoff: PublicSignoff


class Validate(Wire):
    pr: Number
    head: Head
    plan: Name
    evidence: Evidence
    signoff: PublicSignoff


class GateAttempt(Validate):
    attempt: Name

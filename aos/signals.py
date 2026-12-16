"""Two domain facts. No dependency on the recorder or storage layout."""

from typing import Annotated, Literal
from uuid import UUID

import msgspec

Digest = Annotated[str, msgspec.Meta(pattern="^[0-9a-f]{16}$")]
Head = Annotated[str, msgspec.Meta(pattern="^[0-9a-f]{40}$")]
Number = Annotated[int, msgspec.Meta(gt=0, le=2**63 - 1)]


class Directive(
    msgspec.Struct, tag="board.directive", frozen=True, forbid_unknown_fields=True
):
    board: Number
    comment: Number
    lane: Digest

    def key(self):
        return f"board/{self.board}/{self.comment}"

    def scope(self):
        return f"lane/{self.lane}"


class Attestation(
    msgspec.Struct, tag="review.attested", frozen=True, forbid_unknown_fields=True
):
    pr: Number
    head: Head
    plan: Digest
    reviewer: Digest
    verdict: Literal["LGTM", "NON-BLOCKING", "BLOCKS"]

    def key(self):
        return f"review/{self.pr}/{self.head}/{self.plan}/{self.reviewer}"

    def scope(self):
        return f"pr/{self.pr}"


Signal = Directive | Attestation
decode = msgspec.json.Decoder(Signal).decode


class Delivery(msgspec.Struct, frozen=True):
    id: UUID
    signal: Signal

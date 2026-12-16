"""Import a stopped capture as evidence. Never execute captured commands."""

from collections import Counter

import msgspec

from .signals import Signal


def project(rows, store):
    stats = Counter()
    for row in rows:
        if not isinstance(row, dict) or row.get("schema") != 1:
            stats["unknown"] += 1
            continue
        if row.get("kind") != "change":
            continue
        source = row.get("source"), row.get("op")
        if source == ("forge", "tag") and row.get("action") == "directive":
            fields = {
                "type": "board.directive",
                "board": row.get("target"),
                "comment": row.get("comment"),
                "lane": row.get("target_lane"),
            }
        elif source == ("review", "attest"):
            if row.get("changed") is not True:
                stats["retry" if row.get("changed") is False else "unknown"] += 1
                continue
            fields = dict(
                type="review.attested",
                **{
                    k: row.get(k) for k in ("pr", "head", "plan", "reviewer", "verdict")
                },
            )
        else:
            continue
        try:
            signal = msgspec.convert(fields, Signal, strict=True)
        except msgspec.ValidationError:
            stats["unknown"] += 1
            continue
        stats[store.apply(signal)] += 1
    return dict(stats)

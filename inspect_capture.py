"""Offline check of a single fleet's stopped 0.8.5 capture. No live inputs by default."""

import argparse
import json
from collections import Counter
from pathlib import Path

SAMPLE = Path(__file__).parent / "fixtures" / "synthetic.jsonl"


def records(path):
    if path.is_dir():
        previous = path / "previous.jsonl"
        paths = ([previous] if previous.exists() else []) + [path / "current.jsonl"]
    else:
        paths = [path]
    for segment in paths:
        with segment.open("rb") as stream:
            for line in stream:
                try:
                    yield json.loads(line)
                except (ValueError, RecursionError):
                    yield None


def summarize(rows):
    directives = {}
    reviews = {}
    starts, ends = set(), set()
    counts = Counter()
    for row in rows:
        if not isinstance(row, dict) or row.get("schema") != 1:
            counts["unreadable_or_unsupported"] += 1
            continue
        lost = row.get("lost")
        if type(lost) is int and lost >= 0:
            counts["reported_drops"] += lost
        key = row.get("id")
        if row.get("kind") in ("start", "end"):
            if not isinstance(key, str) or not key:
                counts["missing_call_ids"] += 1
            elif row["kind"] == "start":
                starts.add(key)
            elif type(row.get("exit")) is int:
                ends.add(key)
            continue
        if row.get("kind") != "change":
            counts["unknown_kind"] += 1
            continue
        event = row.get("source"), row.get("op")
        if event == ("forge", "tag"):
            if not row.get("action"):
                counts["unclassified_tags"] += 1
                continue
            if row["action"] != "directive":
                continue
            group = directives
            identity = row.get("target"), row.get("comment")
            value = row.get("target_lane")
        elif event == ("review", "attest"):
            if row.get("changed") is False:
                counts["review_retries"] += 1
                continue
            if row.get("changed") is not True:
                counts["unknown_review_change"] += 1
                continue
            group = reviews
            identity = tuple(row.get(k) for k in ("pr", "head", "plan", "reviewer"))
            value = row.get("verdict")
        else:
            continue
        if (
            not all(type(x) in (str, int) and x for x in identity)
            or not isinstance(value, str)
            or not value
        ):
            counts["incomplete_signals"] += 1
            continue
        if identity in group:
            if group[identity] == value:
                counts["duplicate_records"] += 1
            else:
                counts["conflicting_records"] += 1
                group[identity] = None
        else:
            group[identity] = value
    return {
        "calls": len(starts),
        "calls_without_known_exit": len(starts - ends),
        "orphan_known_exits": len(ends - starts),
        "directive_candidates": sum(v is not None for v in directives.values()),
        "distinct_lane_targets": len(set(directives.values()) - {None}),
        "new_attestation_candidates": sum(v is not None for v in reviews.values()),
        "diagnostics": dict(counts),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=SAMPLE)
    print(json.dumps(summarize(records(parser.parse_args().path)), indent=2))

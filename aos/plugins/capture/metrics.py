"""Aggregate capture metadata. Never export call, seat or machine IDs."""

from collections import Counter, defaultdict
from math import ceil


def distribution(values):
    ordered = sorted(values)
    if not ordered:
        return {"n": 0}
    return {
        "n": len(ordered),
        "p50": ordered[ceil(len(ordered) * 0.5) - 1],
        "p95": ordered[ceil(len(ordered) * 0.95) - 1],
        "max": ordered[-1],
    }


def number(value):
    return type(value) is int and 0 <= value < 2**63


def label(value):
    return value if isinstance(value, str) and 0 < len(value) <= 64 else "unknown"


def route_name(start):
    return "/".join(
        [
            ("child" if start.get("parent") else "root"),
            *(label(start.get(k)) for k in ("entry", "route", "op")),
        ]
    )


def fleet_writes(writes, starts):
    """Join after reading all starts. Attribute only to the immediate writer."""
    groups = defaultdict(list)
    for row in writes:
        key = row.get("id")
        start = starts.get(key) if isinstance(key, str) else None
        groups[route_name(start) if start else "unattributed"].append(row)
    result = {}
    for route, group in groups.items():
        sizes = [r["bytes"] for r in group if number(r.get("bytes"))]
        result[route] = {
            "writes": len(group),
            "writing_calls": len({r["id"] for r in group})
            if route != "unattributed"
            else None,
            "bytes": sum(sizes),
            "missing_sizes": len(group) - len(sizes),
            "equal_summaries": sum(
                isinstance(r.get("before"), dict) and r["before"] == r.get("after")
                for r in group
            ),
        }
    return result


def profile(rows):
    starts, ends = {}, {}
    changes = Counter()
    writes = []
    unlinked = partial = 0
    sizes = defaultdict(list)
    locks = defaultdict(list)
    for row in rows:
        if not isinstance(row, dict) or row.get("schema") != 1:
            continue
        key = row.get("id")
        if row.get("kind") == "change":
            source = label(row.get("source"))
            changes[source] += 1
            if source == "fleet":
                writes.append(row)
            partial += int(row.get("partial") is True)
            unlinked += int(not key)
            if number(row.get("bytes")):
                sizes[source].append(row["bytes"])
            timing = row.get("locks")
            if isinstance(timing, dict):
                for name, sample in timing.items():
                    if not isinstance(sample, dict):
                        continue
                    for field in ("wait_ns", "hold_ns"):
                        if number(sample.get(field)):
                            locks[f"{source}/{name}/{field}"].append(sample[field])
        elif isinstance(key, str) and key:
            if row.get("kind") == "start":
                starts.setdefault(key, row)
            elif row.get("kind") == "end" and type(row.get("exit")) is int:
                ends.setdefault(key, row)
    mix = Counter()
    durations = defaultdict(list)
    harnesses = Counter()
    versions = Counter()
    exits = Counter()
    for key, start in starts.items():
        route = route_name(start)
        mix[route] += 1
        harnesses[label(start.get("harness"))] += 1
        versions[label(start.get("version"))] += 1
        end = ends.get(key, {})
        exits[str(end.get("exit", "unknown"))] += 1
        if number(end.get("duration_ns")):
            durations[route].append(end["duration_ns"])
    return {
        "calls_by_route": dict(mix),
        "fleet_writes_by_route": fleet_writes(writes, starts),
        "harnesses": dict(harnesses),
        "versions": dict(versions),
        "exits": dict(exits),
        "duration_ns": {k: distribution(v) for k, v in durations.items()},
        "change_rows": dict(changes),
        "partial_rows": partial,
        "changes_without_id": unlinked,
        "bytes_by_source": {
            k: {"total": sum(v), **distribution(v)} for k, v in sizes.items()
        },
        "lock_samples_ns": {k: distribution(v) for k, v in locks.items()},
    }

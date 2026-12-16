"""Fence observations by collector generation while the service owns its OS lock."""

from aos.core.api import Name, Operation, Refused, Wire


class Generation(Wire):
    generation: Name


def start(ctx, p):
    ctx.put("service/watcher", {"generation": p.generation})
    return {"generation": p.generation}


def stop(ctx, p):
    if (ctx.get("service/watcher") or {}).get("generation") != p.generation:
        raise Refused("stale_watcher")
    ctx.delete("service/watcher")
    return {"generation": p.generation}


operations = tuple(
    Operation(
        "watch." + name,
        Generation,
        fn,
        ("operator",),
        "watch.service." + name,
        Generation,
        internal=True,
        replay="resource",
    )
    for name, fn in (("start", start), ("stop", stop))
)

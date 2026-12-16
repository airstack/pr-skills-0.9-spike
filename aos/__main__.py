"""Run the isolated projection. No fleet credentials or network required."""

import argparse
import json
from contextlib import closing
from pathlib import Path
from uuid import UUID

import msgspec

from .adapters.capture import project, records
from .adapters.report import summarize
from .core.store import Store
from .plugins import decode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--workspace", default="demo")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("import").add_argument("path", type=Path)
    commands.add_parser("status")
    commands.add_parser("inspect").add_argument("path", type=Path)
    wait = commands.add_parser("wait")
    wait.add_argument("scope")
    wait.add_argument("--timeout", type=float, default=0)
    ack = commands.add_parser("ack")
    ack.add_argument("scope")
    ack.add_argument("id", type=UUID)
    args = parser.parse_args()
    if args.command == "inspect":
        print(json.dumps(summarize(records(args.path)), indent=2))
        return
    if not args.workspace.isalnum():
        parser.error("use an alphanumeric workspace name")
    root = Path(__file__).resolve().parents[1] / "local" / args.workspace
    root.parent.mkdir(exist_ok=True, mode=0o700)
    with closing(Store(root, decode, args.history)) as store:
        result = {}
        if args.command == "import":
            result["changes"] = project(records(args.path), store)
        elif args.command == "wait":
            result["delivery"] = msgspec.to_builtins(
                store.wait(args.scope, args.timeout)
            )
        elif args.command == "ack":
            result["result"] = store.ack(args.scope, args.id)
        print(
            json.dumps(
                dict(
                    **result,
                    pending=store.counts(),
                    history_drops=store.history.dropped,
                )
            )
        )


if __name__ == "__main__":
    main()

"""Assemble the offline watcher in a process independent of the CLI."""

import sys
from pathlib import Path

from .core.watcher.server import run
from .plugins import decode

if __name__ == "__main__":
    run(Path(sys.argv[1]), decode)

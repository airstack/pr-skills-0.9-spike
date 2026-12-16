"""Local offline transport. Only the service opens the database during a wait."""

import fcntl
import json
import math
import socket
import sys
from pathlib import Path
from time import monotonic, sleep

VERSION = 1
START_LIMIT = 4.0
IO_LIMIT = 2.0


def request(root, op, *, io_limit=IO_LIMIT, **fields):
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(io_limit)
        conn.connect(str(root / "watch.sock"))
        conn.sendall(
            json.dumps({"version": VERSION, "op": op, **fields}).encode() + b"\n"
        )
        conn.settimeout(io_limit + fields.get("timeout", 0))
        with conn.makefile("rb") as stream:
            line = stream.readline(8192)
    if not line:
        raise ConnectionResetError("watcher exited")
    reply = json.loads(line)
    if reply.get("version") != VERSION:
        raise OSError("incompatible watcher protocol")
    if "error" in reply:
        raise OSError(reply["error"])
    return reply


def status(root, io_limit=IO_LIMIT):
    try:
        return request(root, "status", io_limit=io_limit)
    except (FileNotFoundError, ConnectionError):
        return {"state": "off"}


def launch(root, lock):
    import subprocess
    from threading import Thread

    # The worker inherits the reservation immediately, even if we are killed
    # before it starts listening. Only the worker keeps the lock after return.
    fd = lock.fileno()
    child = subprocess.Popen(
        [sys.executable, "-I", "-m", "aos.worker", str(root), str(fd)],
        pass_fds=(fd,),
        cwd=Path(__file__).resolve().parents[3],
        env={"LANG": "C.UTF-8"},
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    Thread(target=child.wait, daemon=True).start()
    return child


def ensure(root, budget=START_LIMIT):
    root = root.absolute()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    until = monotonic() + budget
    with (root / "owner.lock").open("a") as lock:
        child = None
        while (remaining := until - monotonic()) > 0:
            result = status(root, min(IO_LIMIT, remaining))
            if result["state"] == "running":
                return result
            if child is None:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    pass
                else:
                    child = launch(root, lock)
            elif child.poll() is not None:
                raise OSError(
                    "watcher failed to start. Check the workspace and installed environment"
                )
            sleep(min(0.03, remaining))
    raise TimeoutError("watcher startup timed out")


def wait(root, scope, timeout, caller=None):
    if not math.isfinite(timeout) or not 0 <= timeout <= 86400:
        raise ValueError("timeout must be finite and between 0 and 86400 seconds")
    # A warm wait needs one request. All attempts share a single deadline
    # and one startup allowance, even if ownership changes during a wait.
    deadline = monotonic() + timeout
    hard_limit = deadline + START_LIMIT
    for attempt in range(3):
        try:
            return request(
                root,
                "wait",
                scope=scope,
                caller=caller,
                timeout=max(0, deadline - monotonic()),
            )
        except (FileNotFoundError, ConnectionError):
            if attempt == 2:
                raise
            ensure(root, min(START_LIMIT, hard_limit - monotonic()))


def background_wait(root, scope, timeout, caller=None):
    """Replace the CLI with this stdlib-only client so idle waits release plugin memory."""
    import os

    os.execv(
        sys.executable,
        [
            sys.executable,
            "-I",
            "-S",
            __file__,
            str(root),
            scope,
            str(timeout),
            json.dumps(caller),
        ],
    )


if __name__ == "__main__":
    # The parent has already parsed all public options via Click.
    try:
        reply = wait(
            Path(sys.argv[1]),
            sys.argv[2],
            float(sys.argv[3]),
            json.loads(sys.argv[4]) if len(sys.argv) > 4 else None,
        )
    except (ValueError, OSError) as exc:
        raise SystemExit(
            f"Watcher unavailable: {exc}. Check the source manually."
        ) from exc
    if reply["delivery"] is None:
        reply["next"] = "Check the source manually and run aos service watcher status."
    print(json.dumps(reply))

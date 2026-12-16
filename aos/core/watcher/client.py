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


def request(root, op, **fields):
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(2 + fields.get("timeout", 0))
        conn.connect(str(root / "watch.sock"))
        conn.sendall(
            json.dumps({"version": VERSION, "op": op, **fields}).encode() + b"\n"
        )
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


def status(root):
    try:
        return request(root, "status")
    except (FileNotFoundError, ConnectionError):
        return {"state": "off"}


def ensure(root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    until = monotonic() + START_LIMIT
    with (root / "start.lock").open("a") as lock:
        child = None
        while monotonic() < until:
            result = status(root)
            if result["state"] == "running":
                return result
            if child is None:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    sleep(0.03)
                    continue
                result = status(root)
                if result["state"] == "running":
                    return result
                import subprocess
                from threading import Thread

                child = subprocess.Popen(
                    [sys.executable, "-I", "-m", "aos.worker", str(root)],
                    cwd=Path(__file__).resolve().parents[3],
                    env={"LANG": "C.UTF-8"},
                    start_new_session=True,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                # Reap the process if the invoking CLI outlives its watcher.
                Thread(target=child.wait, daemon=True).start()
            elif child.poll() is not None:
                raise OSError(
                    "watcher failed to start. Check the workspace and installed environment."
                )
            sleep(0.03)
    raise TimeoutError("watcher startup timed out")


def wait(root, scope, timeout):
    if not math.isfinite(timeout) or not 0 <= timeout <= 86400:
        raise ValueError("timeout must be finite and between 0 and 86400 seconds")
    ensure(root)
    deadline = monotonic() + timeout
    for attempt in range(3):
        try:
            return request(
                root, "wait", scope=scope, timeout=max(0, deadline - monotonic())
            )
        except (FileNotFoundError, ConnectionError):
            if attempt == 2:
                raise
            ensure(root)


def background_wait(root, scope, timeout):
    """Replace the CLI with this stdlib-only client so idle waits release plugin memory."""
    import os

    os.execv(
        sys.executable,
        [sys.executable, "-I", "-S", __file__, str(root), scope, str(timeout)],
    )


if __name__ == "__main__":
    # The parent has already parsed all public options via Click.
    try:
        reply = wait(Path(sys.argv[1]), sys.argv[2], float(sys.argv[3]))
    except (ValueError, OSError) as exc:
        raise SystemExit(
            f"Watcher unavailable: {exc}. Check the source manually."
        ) from exc
    if reply["delivery"] is None:
        reply["next"] = "Check the source manually and run aos service watcher status."
    print(json.dumps(reply))

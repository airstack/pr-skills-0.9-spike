"""Package the checkout for a disposable installation. No consumer updates."""

import argparse
import base64
import compileall
import hashlib
import importlib.metadata
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import venv
from pathlib import Path

from launcher import cache

SOURCE = Path(__file__).resolve().parents[1]
HOME = ".aos-pr-skills"
ADAPTER = "pr-telemetry-fleet.py"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def payload(root):
    """Package only runtime code, static plugin selection and dependency inputs."""
    files = [root / "pyproject.toml", root / "uv.lock", root / "aos/plugins.json"]
    files.extend(sorted((root / "aos").rglob("*.py")))
    for path in files:
        require(path.is_file() and path.resolve() == path, "missing or linked source")
        yield path.relative_to(root).as_posix(), path.read_bytes()


def manifest(files):
    info = {"format": 1, "files": {name: sha(body) for name, body in files.items()}}
    return (json.dumps(info, sort_keys=True, indent=2) + "\n").encode()


def build(checkout):
    require(
        not checkout.exists() and not checkout.is_symlink(),
        "destination must not exist",
    )
    files = {"aos": (SOURCE / "scripts/launcher.py").read_bytes()}
    files[ADAPTER] = (SOURCE / "scripts" / ADAPTER).read_bytes()
    files.update(("runtime/" + k, v) for k, v in payload(SOURCE))
    lock = manifest(files)
    pin = sha(lock)
    with tempfile.TemporaryDirectory(dir=checkout.parent) as temp:
        stage = Path(temp) / HOME
        for name, data in files.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        stage.chmod(0o755)
        (stage / ADAPTER).chmod(0o644)
        (stage / "aos").chmod(0o755)
        (stage / "runtime.lock").write_bytes(lock)
        (stage / "runtime.sha256").write_text(pin + "\n")
        checkout.mkdir(mode=0o700)
        stage.rename(checkout / HOME)
    return pin


def verify(checkout):
    root = checkout / HOME
    require(
        not root.is_symlink() and not (root / "runtime").is_symlink(), "linked runtime"
    )
    launcher = root / "aos"
    require(
        not launcher.is_symlink() and os.access(launcher, os.X_OK),
        "launcher must be executable",
    )
    require(not (root / ADAPTER).is_symlink(), "linked telemetry adapter")
    files = {"aos": launcher.read_bytes(), ADAPTER: (root / ADAPTER).read_bytes()}
    files.update(("runtime/" + k, v) for k, v in payload(root / "runtime"))
    for path in (root / "runtime").rglob("*"):
        require(
            not path.is_symlink()
            and (path.is_dir() or path.relative_to(root).as_posix() in files),
            "unexpected runtime file",
        )
    lock = manifest(files)
    pin = sha(lock)
    require(
        not (root / "runtime.lock").is_symlink()
        and not (root / "runtime.sha256").is_symlink()
        and lock == (root / "runtime.lock").read_bytes()
        and (root / "runtime.sha256").read_text() == pin + "\n",
        "runtime lock mismatch",
    )
    return pin


def dependencies(root):
    project = tomllib.loads((root / "pyproject.toml").read_text())
    locked = tomllib.loads((root / "uv.lock").read_text())
    versions = {
        p["name"]: p["version"] for p in locked["package"] if "registry" in p["source"]
    }
    for spec in project["project"]["dependencies"]:
        name, version = spec.split("==")
        require(
            name in ("click", "msgspec") and versions.get(name) == version,
            "unsupported runtime lock",
        )
        distribution = importlib.metadata.distribution(name)
        require(
            distribution.version == version,
            "run prepare in the locked development environment",
        )
        # Copy installed RECORD entries rather than invoking a package installer.
        # Only the two locked runtime packages are part of the environment.
        for entry in distribution.files or ():
            require(
                entry.parts[0] in (name, f"{name}-{version}.dist-info")
                and ".." not in entry.parts,
                "unexpected dependency file",
            )
            if "__pycache__" in entry.parts:
                continue
            body = entry.locate().read_bytes()
            if entry.name != "RECORD":
                actual = (
                    base64.urlsafe_b64encode(hashlib.sha256(body).digest())
                    .decode()
                    .rstrip("=")
                )
                require(
                    entry.hash
                    and entry.hash.mode == "sha256"
                    and actual == entry.hash.value,
                    "installed dependency differs from RECORD",
                )
            yield str(entry), body


def prepared_files(root, pin):
    for key, data in payload(root):
        if key.startswith("aos/"):
            yield key, data
    yield "aos/runtime.sha256", (pin + "\n").encode()
    yield from dependencies(root)


def smoke(root):
    result = subprocess.run(
        [root / "bin/python", "-I", "-B", "-m", "aos", "schema"],
        capture_output=True,
        timeout=10,
        check=True,
    )
    require(
        json.loads(result.stdout)["writer"].endswith("-" + root.name),
        "prepared writer pin mismatch",
    )


def site(root):
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    return root / "lib" / version / "site-packages"


def bytecode(packages):
    return {
        path.relative_to(packages).as_posix(): sha(path.read_bytes())
        for path in packages.rglob("*.pyc")
    }


def validate_cache(root, source, pin):
    require((root / "ready").read_text() == pin + "\n", "incomplete cache")
    packages = site(root)
    expected = dict(prepared_files(source, pin))
    for key, data in expected.items():
        require((packages / key).read_bytes() == data, "cache mismatch")
    compiled = bytecode(packages)
    require(
        compiled == json.loads((root / "bytecode.json").read_text()),
        "bytecode mismatch",
    )
    files = expected.keys() | compiled.keys()
    for path in packages.rglob("*"):
        require(
            not path.is_symlink()
            and (path.is_dir() or path.relative_to(packages).as_posix() in files),
            "unexpected cached file",
        )
    smoke(root)


def prepare(checkout):
    pin = verify(checkout)
    source = checkout / HOME / "runtime"
    base = Path(cache())
    require(
        not base.resolve().is_relative_to(checkout.resolve()),
        "cache must be outside checkout",
    )
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(
        not base.is_symlink()
        and base.stat().st_uid == os.getuid()
        and not base.stat().st_mode & 0o022,
        "runtime cache must be private",
    )
    target = base / pin
    require(not target.is_symlink(), "linked runtime cache")
    if target.exists():
        validate_cache(target, source, pin)
        return pin
    with tempfile.TemporaryDirectory(dir=base) as temp:
        stage = Path(temp) / pin
        venv.EnvBuilder(with_pip=False, symlinks=True).create(stage)
        packages = site(stage)
        for name, data in prepared_files(source, pin):
            path = packages / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        require(verify(checkout) == pin, "source changed during preparation")
        require(
            compileall.compile_dir(
                str(packages), quiet=2, stripdir=str(packages), optimize=0
            ),
            "compilation failed",
        )
        (stage / "bytecode.json").write_text(
            json.dumps(bytecode(packages), sort_keys=True)
        )
        smoke(stage)
        (stage / "ready").write_text(pin + "\n")
        try:
            stage.rename(target)
        except OSError:
            if not (target / "ready").is_file():
                raise
            validate_cache(target, source, pin)
    return pin


def main():
    commands = {"build": build, "verify": verify, "prepare": prepare}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=commands)
    parser.add_argument("checkout", type=Path)
    args = parser.parse_args()
    try:
        pin = commands[args.action](args.checkout.absolute())
    except (
        ValueError,
        OSError,
        subprocess.SubprocessError,
        importlib.metadata.PackageNotFoundError,
    ) as exc:
        parser.error(str(exc))
    print(json.dumps({"action": args.action, "pin": pin}))


if __name__ == "__main__":
    main()

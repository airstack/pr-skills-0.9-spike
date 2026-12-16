"""Locate previous installations before creating a new writer authority."""

import os
import re
import subprocess
from pathlib import Path

from .api import Refused


def previous_stores(common):
    """Check every checkout, even if an override currently hides its state."""
    marker = common / "pr-skills-primary"
    primary = Path(marker.read_text().strip()) if marker.is_file() else common.parent
    if not primary.is_absolute() or not primary.is_dir():
        raise Refused("fleet.primary_required")
    try:
        rows = subprocess.check_output(
            ["git", "--git-dir", str(common), "worktree", "list", "--porcelain", "-z"],
            timeout=5,
            stderr=subprocess.DEVNULL,
        ).split(b"\0")
    except subprocess.SubprocessError as exc:
        raise Refused("fleet.checkout_inventory_required") from exc
    roots = {primary} | {
        Path(os.fsdecode(row[9:])) for row in rows if row.startswith(b"worktree ")
    }
    configs = {
        base / ".aos-pr-skills/config" / name
        for base in roots
        for name in ("pr-skills.env", "pr-skills.local.env")
    }
    if path := os.environ.get("AOS_PR_SKILLS_ENV"):
        configs.add(Path(path).expanduser())
    values = {".aos-pr-skills/state", os.environ.get("AOS_DIR", "")}
    for path in configs:
        if path.is_file():
            values.update(
                re.findall(r'^AOS_DIR="([^"\n]*)"$', path.read_text(), re.MULTILINE)
            )
    return {primary / Path(value).expanduser() for value in values if value}


def require_empty(common):
    for directory in previous_stores(common):
        for filename in ("fleet.json", "inbox.sqlite3"):
            candidate = directory / filename
            if candidate.exists() or candidate.is_symlink():
                raise Refused("fleet.migration_required")

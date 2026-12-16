"""File-only enrollment settings shared by setup and the stdlib fleet adapter."""

import re
from pathlib import Path

FIELD = re.compile(r'^(AOS_[A-Z_]+)="([^"\n]*)"$', re.MULTILINE)


def primary(common):
    marker = common / "pr-skills-primary"
    if marker.is_symlink():
        raise ValueError("invalid primary marker")
    if marker.is_file():
        path = Path(marker.read_text().strip())
        if not path.is_absolute() or not path.is_dir():
            raise ValueError("invalid primary marker")
        return path.resolve()
    return common.parent


def settings(home, checkout):
    rel = ".aos-pr-skills/config/pr-skills.env"
    shared = checkout / rel
    if not shared.is_file():
        shared = home / rel
    result = {}
    for path in (shared, home / ".aos-pr-skills/config/pr-skills.local.env"):
        if path.is_symlink():
            raise ValueError("invalid config")
        if path.is_file():
            result.update(FIELD.findall(path.read_text(encoding="utf8")))
    return result


def diagnostics(root):
    """Optional local recording must never prevent an operation."""
    try:
        home = primary(root.parent)
        return settings(home, home).get("AOS_HISTORY") == "yes"
    except (ValueError, OSError):
        return False

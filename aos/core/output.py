"""Human CLI presentation. Keep this stdlib-only for the lightweight wait client."""

from textwrap import indent


def scalar(value):
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value) if value != "" else "none"


def lines(value):
    """Retain identifiers and multiline content without printing wire metadata."""
    if isinstance(value, dict):
        if not value:
            yield "none"
        for key, item in value.items():
            if isinstance(item, (list, dict)) and not item:
                yield f"{key}: none"
            elif isinstance(item, (list, dict)) or "\n" in str(item):
                yield f"{key}:"
                yield indent("\n".join(lines(item)), "  ")
            else:
                yield f"{key}: {scalar(item)}"
    elif isinstance(value, list):
        if not value:
            yield "none"
        for item in value:
            yield "- " + indent("\n".join(lines(item)), "  ")[2:]
    else:
        yield scalar(value)


def setup(report):
    yield "Setup ready" if report["ready"] else "Setup not ready"
    yield f"Mode: {report['mode']}   Harness: {report['harness']}   Inventory: {report['inventory']} ({report['source']})"
    yield "Checks: " + ", ".join(f"{k} {v}" for k, v in report["checks"].items())
    yield "Services: " + (", ".join(report["services"]) or "none")
    for name, available in report["commands"].items():
        if not available:
            yield f"Missing operation: {name}"
    for role in report["roles"]:
        yield f"  {role['role']}: {role['choices']} available, {role['missing']} missing"
        for note in role["notes"]:
            yield "    " + note
    for error in dict.fromkeys(report["errors"]):
        yield f"Problem: {error}"
    if "runtime.invalid_policy" in report["errors"]:
        directory = (
            ".aos-pr-skills/config"
            if report["mode"] == "installed"
            else "the offline workspace’s config directory"
        )
        yield f"Check config.json in {directory}."
    if ext := report.get("extensions"):
        yield f"Plugins: {', '.join(ext['plugins']) or 'none'}"
        yield f"Active: {ext['active'] or 'none'}"
        yield f"Candidate: {ext['digest']}"
        if ext["digest"] != ext["active"]:
            yield f"After review: aos --operator setup activate {ext['digest']}"


def render(route, value):
    if route == "setup.check" and isinstance(value, dict) and "ready" in value:
        return "\n".join(setup(value))
    if route == "setup.explain" and isinstance(value, dict) and "commands" in value:
        rows = [f"Active extensions: {value['active'] or 'none'}"]
        for name, cmd in value["commands"].items():
            mode = "write" if cmd["write"] else "read"
            if cmd["write"] and cmd["dry_run"]:
                mode += ", preview"
            rows.append(f"{name.replace('.', ' ')}  ({mode})  {cmd['provider']}")
            for hook in cmd["hooks"]:
                rows.append(f"  {hook['phase']}: {hook['provider']}")
            for key in ("children", "codes"):
                if cmd[key]:
                    rows.append(f"  {key}: {', '.join(cmd[key])}")
        return "\n".join(rows)
    if isinstance(value, dict) and {"code", "outcome"} <= value.keys():
        result = [f"{value['outcome']}  {value['code']}"]
        if "rev" in value and value["rev"] is not None:
            result.append(f"Revision: {value['rev']}")
        if value.get("replayed"):
            result.append("Replayed from receipt")
        if value.get("data") is not None:
            result.append(render(route, value["data"]))
        for field in ("retry", "next", "errors"):
            if value.get(field) and not (field == "retry" and value.get("ok")):
                result.extend(lines({field: value[field]}))
        return "\n".join(result)
    return "\n".join(lines(value))

"""Assemble only the spike's reviewed Markdown and runtime for an offline rehearsal."""

import argparse
from hashlib import sha1
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .package import SOURCE, build
else:
    from package import SOURCE, build


def candidate(destination):
    # This tag is a fixture for the installed lock parser, never release provenance.
    with TemporaryDirectory() as path:
        stage = Path(path)
        lock = stage / ".aos-pr-skills/config/pr-skills.lock"
        lock.parent.mkdir(parents=True)
        lines = [
            "# Local rehearsal only. This is not a published release.",
            "tag v0.9.0",
        ]
        for source in sorted((SOURCE / "skills").glob("pr-*/**/*.md")):
            if source.resolve() != source:
                raise ValueError("linked skill source")
            name = ".agents/" + source.relative_to(SOURCE).as_posix()
            data = source.read_bytes()
            blob = sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False)
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            lines.append(f"file {blob.hexdigest()} {name}")
        lock.write_text("\n".join(lines) + "\n")
        return build(destination, stage)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    print(candidate(parser.parse_args().destination.absolute()))

"""Offline artifact placement and guarded Git disposal in a private repository."""

import os
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from aos.bundle import registry
from aos.core.api import Caller, Refused
from aos.core.context import Workspace
from aos.core.enrollment import host, initialize, location
from aos.plugins import decode
from aos.plugins.workspace.local import Local, git


class Workspaces(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(
            patch.dict(
                os.environ, {"HOME": str(base), "AOS_HOST_FILE": str(base / "host")}
            )
        )
        self.repo = base / "primary"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / ".gitignore").write_text("dist/\n")
        self.commit(self.repo)
        host(True)
        root = location(self.repo)
        initialize(root, "org/project", "node", registry(), decode)
        self.ws = Workspace(root, decode, registry=registry, managed=True)
        self.local = Local(self.ws)

    def commit(self, repo):
        git(repo, "add", "-A")
        git(
            repo,
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "file",
        )

    def test_private_shared_scratch_and_authority(self):
        private = Path(self.local.scratch(pr=12)["path"])
        self.assertEqual(private.stat().st_mode & 0o777, 0o700)
        self.assertNotEqual(private, Path(self.local.scratch(issue=12)["path"]))
        with self.assertRaisesRegex(Refused, "ambiguous"):
            self.local.scratch(issue=12, pr=12)
        with self.ws.authority() as authority:
            self.assertFalse(
                authority.call(
                    "seat.bind",
                    {
                        "seat": "root",
                        "execution": "ex",
                        "role": "director",
                        "identity": "alpha",
                        "route": "dir",
                        "routing_verified": True,
                    },
                ).exit_code
            )
        root = replace(self.ws, caller=Caller("root", "ex"))
        self.assertEqual(Path(Local(root).scratch(pr=12)["path"]), private)
        with root.authority() as authority:
            self.assertFalse(
                authority.call(
                    "seat.bind",
                    {
                        "seat": "lane",
                        "execution": "cx",
                        "role": "coordinator",
                        "parent": "root",
                        "identity": "beta",
                        "lane": "dev",
                        "route": "coord",
                        "routing_verified": True,
                    },
                ).exit_code
            )
        lane = Local(replace(root, caller=Caller("lane", "cx")))
        self.assertEqual(lane.scratch(lane="dev")["scope"], "lane/dev")
        with self.assertRaisesRegex(Refused, "outside_scope"):
            lane.scratch(lane="other")
        with self.assertRaisesRegex(Refused, "stale_execution"):
            Local(replace(root, caller=Caller("lane", "wrong"))).scratch()
        private.rmdir()
        private.symlink_to(self.repo)
        with self.assertRaisesRegex(Refused, "private_directory"):
            self.local.scratch(pr=12)
        self.assertFalse(self.local.inspect()["dirty"])

    def test_clean_disposal_and_preserving_ignored_files(self):
        with self.assertRaisesRegex(Refused, "invalid_name"):
            self.local.create("../external", "HEAD")
        info = self.local.create("check", "HEAD")
        tree = Path(info["path"])
        self.assertEqual(location(tree), self.ws.root)
        self.assertFalse(self.local.inspect()["dirty"])
        self.assertFalse(self.local.cleanup("check")["removed"])
        for rel in ("notes", "dist/ignored"):
            path = tree / rel
            path.parent.mkdir(exist_ok=True)
            path.write_text("keep")
            with self.assertRaisesRegex(Refused, "preserve"):
                self.local.cleanup("check", True)
            self.assertEqual(path.read_text(), "keep")
            path.unlink()
        (tree / "dist").rmdir()
        git(tree, "update-index", "--assume-unchanged", ".gitignore")
        with self.assertRaisesRegex(Refused, "hidden_changes"):
            self.local.cleanup("check", True)
        git(tree, "update-index", "--no-assume-unchanged", ".gitignore")
        git(self.repo, "worktree", "lock", tree)
        with self.assertRaisesRegex(Refused, "in_use"):
            self.local.cleanup("check", True)
        git(self.repo, "worktree", "unlock", tree)
        self.assertTrue(self.local.cleanup("check", True)["removed"])
        self.assertFalse(tree.exists())

    def test_unshared_dependencies_and_changed_head(self):
        tree = Path(self.local.create("review", "HEAD")["path"])
        (tree / "note").write_text("keep")
        self.commit(tree)
        with self.assertRaisesRegex(Refused, "preserve"):
            self.local.cleanup("review", True)
        (self.repo / ".venv").symlink_to("/tmp")
        self.commit(self.repo)
        with self.assertRaisesRegex(Refused, "linked_dependency"):
            self.local.create("copy", "HEAD")

    def view(self, *args, status=0):
        import json

        from click.testing import CliRunner

        from aos.plugins.workspace.commands import workspace

        result = CliRunner().invoke(workspace, args, obj=self.ws)
        self.assertEqual(
            result.exit_code, status, repr(result.exception) + result.output
        )
        return json.loads(result.output)

    def test_plans_do_not_create_or_follow_paths(self):
        self.assertEqual(self.view("size")["bytes"], 0)
        self.assertFalse(self.view("prune")["trees"])
        self.assertFalse((self.repo / ".aos-work").exists())
        tree = Path(self.local.create("check", "HEAD")["path"])
        self.assertTrue(self.view("prepare", "check")["clean_start"])
        self.assertEqual(self.view("prune")["trees"][0]["status"], "eligible")
        (self.repo / "notes.local").write_text("keep")
        (self.repo / "other.local").symlink_to(self.repo / "notes.local")
        (self.repo / "skip.local").write_text("keep")
        (tree / "skip.local").symlink_to("missing")
        self.assertEqual(self.view("link", "check", "*")["candidates"], ["notes.local"])
        self.assertFalse((tree / "notes.local").exists())
        self.assertFalse(self.view("prepare", "check", status=1)["clean_start"])
        (tree / "loop").symlink_to(self.repo)
        before = self.view("size", "check")
        (self.repo / "notes.local").write_bytes(b"x" * 100000)
        self.assertEqual(before, self.view("size", "check"))
        scratch = Path(self.local.scratch()["path"])
        (scratch / "preserved").write_text("keep")
        plan = self.view("prune", "--days", "0")
        self.assertTrue(plan["private_scratch"]["review"])
        self.assertEqual(plan["trees"][0]["status"], "workspace.preserve")
        self.assertTrue((scratch / "preserved").exists())
        self.assertTrue(tree.exists())

    def test_dirty_branch_links_rename_and_limit(self):
        branch = self.local.inspect()["branch"]
        self.assertFalse(self.view("dirty", "--base-branch", branch)["dirty"])
        self.assertTrue(self.view("dirty", "--base-branch", "wrong", status=1)["dirty"])
        git(self.repo, "mv", ".gitignore", "renamed")
        (self.repo / "extra").write_text("extra")
        (self.repo / ".venv").symlink_to(self.repo)
        status = self.view("dirty", "--base-branch", branch, "--max", "1", status=1)
        self.assertEqual(status["files"], [{"path": "renamed", "status": "R "}])
        self.assertEqual(status["omitted"], 2)
        self.assertEqual(status["linked_dependencies"], [".venv"])

    def test_repo_commands_do_not_run_in_checkout_or_status(self):
        marker = self.repo.parent / "executed"
        (self.repo / ".gitattributes").write_text("tracked filter=custom\n")
        (self.repo / "tracked").write_text("content")
        self.commit(self.repo)
        script = self.repo / ".git" / "hooks" / "post-checkout"
        script.write_text(f'#!/bin/sh\ntouch "{marker}"\ncat\n')
        script.chmod(0o700)
        for key in [
            "core.fsmonitor",
            "filter.custom.clean",
            "filter.custom.smudge",
            "filter.custom.process",
        ]:
            git(self.repo, "config", key, str(script))
        tree = Path(self.local.create("check", "HEAD")["path"])
        self.assertEqual((tree / "tracked").read_text(), "content")
        (tree / "tracked").write_text("content2")
        self.assertTrue(self.local.inspect("check")["dirty"])
        self.assertFalse(marker.exists())

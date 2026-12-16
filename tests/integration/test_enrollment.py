"""Exercise a real linked Git checkout with no external calls."""

import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from click.testing import CliRunner

from aos.cli import cli
from aos.core.api import Refused
from aos.core.enrollment import inspect, location


class Enrollment(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.primary = self.base / "repo"
        self.primary.mkdir()
        self.link = self.base / "linked"
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "AOS_HOST_FILE": str(self.base / "host"),
                    "GIT_CONFIG_GLOBAL": os.devnull,
                },
            )
        )
        for args in (
            ("init", "-q"),
            (
                "-c",
                "user.email=ci@example.invalid",
                "-c",
                "user.name=ci",
                "commit",
                "--allow-empty",
                "-qm",
                "init",
            ),
            ("worktree", "add", "-qd", str(self.link)),
        ):
            subprocess.run(
                ["git", *args], cwd=self.primary, check=True, capture_output=True
            )
        self.enterContext(patch("aos.cli.lookup", return_value="R_123"))
        self.runner = CliRunner()
        self.run_cli("host", "enroll")

    def run_cli(self, *args):
        reply = self.runner.invoke(cli, args)
        self.assertEqual(reply.exit_code, 0, (reply.output, reply.exception))
        return reply.output

    def test_share_only_the_enrolled_authority(self):
        root = location(self.primary)
        self.assertEqual(location(self.link), root)
        with self.assertRaisesRegex(Refused, "unenrolled"):
            inspect(root)
        self.assertFalse(root.exists())
        self.run_cli(
            "--repo-root",
            str(self.primary),
            "--operator",
            "fleet",
            "init",
            "--repo",
            "example/project",
        )
        self.assertEqual(inspect(root), ("example/project", "R_123"))
        meta = self.run_cli(
            "--repo-root", str(self.link), "--operator", "state", "describe"
        )
        self.assertEqual(
            meta,
            self.run_cli(
                "--repo-root", str(self.primary), "--operator", "state", "describe"
            ),
        )
        os.environ["AOS_HOST_FILE"] = str(self.base / "other")
        self.run_cli("host", "enroll")
        with self.assertRaisesRegex(Refused, "enrollment_mismatch"):
            inspect(root)
        (root / "state.sqlite").unlink()
        with self.assertRaisesRegex(Refused, "store_missing"):
            inspect(root)
        self.assertFalse((root / "state.sqlite").exists())

    def test_managed_watcher_with_offline_forge(self):
        import json

        from aos.core.watcher import client
        from tests.integration.support import until

        root = location(self.primary)
        operator = ["--repo-root", str(self.primary), "--operator"]
        self.run_cli(*operator, "fleet", "init", "--repo", "example/project")
        self.run_cli(
            *operator,
            "call",
            "seat.bind",
            json.dumps(
                {
                    "seat": "d",
                    "execution": "e1",
                    "identity": "alex",
                    "role": "director",
                    "route": "t3:root",
                    "routing_verified": True,
                }
            ),
        )
        actor = ["--repo-root", str(self.link), "--as", "d", "e1"]
        self.assertEqual(json.loads(self.run_cli(*actor, "wait"))["mode"], "manual")
        self.assertEqual(client.status(root)["state"], "off")
        (root / "watch.env").write_text(
            'AOS_UNIFIED_WATCH="yes"\nAOS_WATCH_TIMEOUT=2\n'
        )
        gh = self.base / "gh"
        gh.write_text("""#!/bin/sh
case "$*" in
  *graphql*) echo '{"data":{"repository":{"nameWithOwner":"example/project","pullRequests":{"totalCount":0,"pageInfo":{"hasNextPage":false},"nodes":[]}}}}' ;;
  *repos/example/project*) echo '{"node_id":"R_123","full_name":"example/project"}' ;;
  *) exit 1 ;;
esac
""")
        gh.chmod(0o700)
        with patch.dict(
            os.environ, {"PATH": str(self.base) + os.pathsep + os.environ["PATH"]}
        ):
            try:
                self.assertIsNone(json.loads(self.run_cli(*actor, "wait"))["delivery"])
                until(lambda: client.status(root)["sources"]["pulls"]["state"] == "ok")
                status = client.status(root)
                self.assertEqual(status["sources"]["decisions"]["state"], "ok")
                self.assertNotEqual(
                    self.runner.invoke(
                        cli, [*actor, "service", "watcher", "stop"]
                    ).exit_code,
                    0,
                )
            finally:
                if client.status(root)["state"] == "running":
                    self.run_cli(*operator, "service", "watcher", "stop")
                    until(lambda: client.status(root)["state"] == "off")

    def test_pause_preserves_mail_and_manual_mode_releases_waiter(self):
        from concurrent.futures import ThreadPoolExecutor

        from aos.core.api import Caller
        from aos.core.watcher import client
        from aos.sdk import connect
        from tests.integration.support import until

        root = location(self.primary)
        self.run_cli(
            "--repo-root",
            str(self.primary),
            "--operator",
            "fleet",
            "init",
            "--repo",
            "example/project",
        )
        operator = self.enterContext(connect(root))
        actor = {"seat": "d", "execution": "e1"}
        seat = operator.call(
            "seat.bind",
            {
                **actor,
                "identity": "alex",
                "role": "director",
                "route": "t3:root",
                "routing_verified": True,
            },
        )
        self.assertEqual(seat.code, "committed")
        director = self.enterContext(connect(root, Caller(**actor)))
        message = director.call(
            "inbox.send",
            {
                "message": "brief",
                "target": "seat/d",
                "subject": "todo",
                "body": "check",
            },
        )
        self.assertEqual(message.code, "committed", message)
        early = director.call("watch.wait", {}).data["delivery"]
        operator.call("control.hold", {"token": "pause"})
        self.assertEqual(
            director.call("watch.ack", {"delivery": early["id"]}).code, "delivery_held"
        )
        control = director.call("watch.wait", {}).data["delivery"]
        self.assertEqual(control["signal"]["reason"], "control.held")
        self.assertEqual(control["epoch"], 1)
        self.assertGreater(control["subject_rev"], message.rev)
        self.assertEqual(
            director.call("watch.ack", {"delivery": control["id"]}).code, "acked"
        )
        self.assertIsNone(director.call("watch.wait", {}).data["delivery"])
        operator.call("control.release", {"token": "pause"})
        for _ in range(2):
            delivery = director.call("watch.wait", {}).data["delivery"]
            self.assertEqual(
                director.call("watch.ack", {"delivery": delivery["id"]}).code, "acked"
            )
        self.assertIsNone(director.call("watch.wait", {}).data["delivery"])
        (root / "watch.env").write_text("AOS_UNIFIED_WATCH=yes\n")
        with (
            patch.dict(os.environ, {"PATH": str(self.base)}),
            ThreadPoolExecutor(1) as pool,
        ):
            try:
                waiter = pool.submit(client.wait, root, "@self", 3, actor)
                until(lambda: client.status(root).get("waiting") == 1)
                self.assertEqual(
                    director.call("watch.mode", {"enabled": False}).code, "committed"
                )
                self.assertEqual(waiter.result(timeout=2)["mode"], "manual")
                self.assertEqual(director.call("watch.wait", {}).data["mode"], "manual")
            finally:
                if client.status(root)["state"] == "running":
                    client.request(root, "stop")
                    until(lambda: client.status(root)["state"] == "off")

    def test_init_cannot_bypass_an_existing_store_or_cutover_marker(self):
        root = location(self.primary)
        cmd = [
            "--repo-root",
            str(self.primary),
            "--operator",
            "fleet",
            "init",
            "--repo",
            "example/project",
        ]
        config = self.link / ".aos-pr-skills/config/pr-skills.env"
        config.parent.mkdir(parents=True)
        config.write_text('AOS_DIR="alternate"\n')
        for name in (
            "alternate/fleet.json",
            ".aos-pr-skills/state/fleet.json",
            ".aos-pr-skills/state/inbox.sqlite3",
        ):
            old = self.primary / name
            old.parent.mkdir(parents=True, exist_ok=True)
            old.write_text('{"schema":0}')
            self.assertIn(
                "migration_required", str(self.runner.invoke(cli, cmd).exception)
            )
            self.assertFalse(root.exists())
            old.unlink()

    def test_pin_migration_preserves_obligations_and_fences_old_writer(self):
        from types import SimpleNamespace

        from aos.core.upgrade import change
        from aos.sdk import connect

        root = location(self.primary)
        args = ["--repo-root", str(self.primary), "--operator"]
        self.run_cli(*args, "fleet", "init", "--repo", "example/project")
        old = self.enterContext(connect(root))
        target = SimpleNamespace(pin="f" * 32)
        with self.assertRaisesRegex(Refused, "pause_required"):
            change(root, target)
        old.call("control.hold", {"token": "paused"})
        with old.store.db as db:
            db.execute(
                "INSERT INTO resource VALUES('landing/lease',1,?)",
                (b'{"phase":"uncertain","pr":1}',),
            )
        with self.assertRaisesRegex(Refused, "reconcile_first"):
            change(root, target)
        with old.store.db as db:
            db.execute(
                "UPDATE resource SET body=? WHERE key='landing/lease'",
                (b'{"phase":"idle","generation":1}',),
            )
        stale = change(root, target)
        old.call("control.hold", {"token": "hold", "pr": 5})
        with self.assertRaisesRegex(Refused, "preview_changed"):
            change(root, target, stale["digest"])
        plan = change(root, target)
        self.assertEqual(change(root, target, plan["digest"])["action"], "applied")
        self.assertEqual(
            old.call("control.release", {"token": "paused"}).outcome, "conflict"
        )
        self.assertEqual(change(root, target)["epoch"], stale["epoch"])
        self.assertEqual(change(root, target)["source"], target.pin)
        self.assertIsNotNone(old.state.read("control/pr/5")[1])

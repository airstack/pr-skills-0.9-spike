"""Drive real notification acknowledgments on an authority clock, without sleeps."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from click.testing import CliRunner

from aos.bundle import registry
from aos.core.api import Caller
from aos.core.context import Workspace
from aos.plugins import decode
from aos.plugins.supervision.commands.switch import report, switch
from aos.sdk import connect


class Supervision(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.op = self.enterContext(connect(self.root))
        self.d = self.bind(self.op, "d", "director")
        self.c = self.bind(self.d, "c", "coordinator", lane="ops")
        self.o = self.bind(self.c, "o", "owner")
        self.r = self.bind(self.o, "r", "reviewer")
        self.time = self.enterContext(patch("aos.core.engine.time_ns"))
        self.at(0)

    def at(self, s):
        self.time.return_value = (1_800_000_000 + s) * 10**9

    def bind(self, parent, sid, role, **kwargs):
        execution = sid + "-exec"
        self.ok(
            parent,
            "seat.bind",
            seat=sid,
            execution=execution,
            role=role,
            identity=sid,
            parent=parent.caller.seat if parent != self.op else None,
            **kwargs,
        )
        return self.enterContext(connect(self.root, Caller(sid, execution)))

    def ok(self, a, op, **p):
        result = a.call(op, p)
        self.assertEqual(result.exit_code, 0, result)
        return result.data

    def tick(self, seconds):
        self.at(seconds)
        result = self.op.provider_call("supervision.tick", {})
        self.assertEqual(result.exit_code, 0, result)
        return result.data

    def send(self, target):
        self.ok(
            self.d,
            "inbox.send",
            target=target,
            message="job",
            subject="work",
            body="secret",
        )

    def pending(self, a):
        return a.store.wait("@self", a.caller)

    def ack(self, a):
        delivery = self.pending(a)
        self.assertEqual(a.store.ack(None, delivery.id, a.caller), "acked")

    def test_levels_backoff_no_cascade_and_cleanup(self):
        self.send("r")
        original = self.pending(self.r)
        self.assertEqual(self.tick(119)["overdue"], 0)
        self.assertIsNone(self.pending(self.o))
        self.assertEqual(self.tick(120)["overdue"], 1)
        self.assertEqual(self.pending(self.o).signal.reason, "supervision.overdue")
        self.assertEqual(self.pending(self.r), original)
        self.assertIsNone(self.pending(self.c))
        self.ack(self.o)
        self.tick(240)
        self.assertIsNone(self.pending(self.o))
        first = self.pending(self.c)
        self.assertIsNotNone(first)
        self.assertIsNone(self.pending(self.d))
        self.assertEqual(self.tick(360)["operator_due"], 0)
        self.assertIsNotNone(self.pending(self.d))
        self.assertIsNotNone(self.pending(self.o))
        health = self.tick(480)
        self.assertEqual((health["pending"], health["operator_due"]), (1, 1))
        self.assertEqual(self.pending(self.c), first)
        before = self.op.state.describe()
        self.tick(481)
        self.assertEqual(self.op.state.describe(), before)
        self.ack(self.r)
        self.assertEqual(self.tick(482)["pending"], 0)
        for receiver in (self.o, self.c, self.d):
            self.assertIsNone(self.pending(receiver))
        self.assertFalse(any(raw for _, _, raw in self.op.state.scan("supervision/")))

    def test_handoff_hold_and_resume_restart_grace(self):
        self.send("r")
        self.tick(120)
        self.assertIsNotNone(self.pending(self.o))
        target = {"seat": "o", "transfer": "move"}
        self.ok(self.c, "handoff.begin", **target, execution="o-exec", reason="test")
        self.assertEqual(self.tick(121)["held"], 1)
        self.assertIsNone(self.pending(self.d))
        self.ok(self.c, "handoff.abort", **target)
        self.assertEqual(self.tick(1000)["overdue"], 0)
        self.assertIsNone(self.pending(self.o))
        self.tick(1120)
        self.assertIsNotNone(self.pending(self.o))
        self.ok(self.op, "control.hold", token="pause", lane="ops")
        self.assertEqual(self.tick(1130)["held"], 1)
        self.assertIsNone(self.pending(self.o))
        self.ok(self.op, "control.release", token="pause", lane="ops")
        self.assertEqual(self.tick(2000)["overdue"], 0)
        self.assertEqual(self.tick(2120)["overdue"], 1)

    def test_lane_uses_the_coordinator_chain(self):
        order = self.ok(self.d, "board.accept", board=2, comment=4, lane="ops")
        self.assertEqual(self.pending(self.c).scope, "lane/ops")
        health = self.tick(120)
        self.assertEqual(health["oldest"][0]["scope"], "lane/ops")
        self.assertIsNotNone(self.pending(self.d))
        self.assertEqual(self.tick(240)["operator_due"], 1)
        self.ok(self.c, "board.read", order=order["order"])
        self.assertEqual(self.tick(241)["pending"], 0)
        self.assertIsNone(self.pending(self.d))

    def test_operator_switch_without_worker_or_director_context(self):
        self.send("d")
        self.at(120)
        self.assertEqual(self.r.call("supervision.health", {}).code, "role_denied")
        self.assertEqual(self.op.call("supervision.tick", {}).code, "provider_required")
        before = self.op.state.describe()
        workspace = Workspace(self.root, decode, True, registry)
        with patch("aos.core.watcher.client.ensure", side_effect=AssertionError):
            reply = CliRunner().invoke(switch, [], obj=workspace)
        self.assertEqual(reply.exit_code, 1, (reply.output, reply.exception))
        self.assertNotIn("secret", reply.output)
        data = json.loads(reply.output)
        self.assertEqual(data["alerts"], ["overdue-root", "watcher-unavailable"])
        self.assertEqual(self.op.state.describe(), before)
        self.assertFalse((self.root / "events.sqlite").exists())
        self.assertIsNotNone(self.pending(self.d))
        self.assertEqual(self.ok(self.d, "supervision.health")["operator_due"], 1)

    def test_switch_checks_managed_generation_and_sources(self):
        self.send("d")
        self.at(120)
        health = self.ok(self.d, "supervision.health") | {"generation": "a"}
        status = {
            "state": "running",
            "generation": "b",
            "sources": {
                k: {"state": "ok"}
                for k in ("board", "pulls", "decisions", "supervision")
            },
        }

        def alerts():
            return report(health, status, managed=True, enabled=True)["alerts"]

        self.assertIn("generation-mismatch", alerts())
        status["generation"] = "a"
        self.assertEqual(alerts(), ["overdue-root"])
        status["sources"]["decisions"]["state"] = "stalled"
        self.assertIn("source-decisions", alerts())
        health["manual"] = True
        self.assertEqual(alerts(), [])

    def test_ack_between_plan_and_commit_prevents_a_stale_parent_wake(self):
        self.send("r")
        before = self.op.state.describe()
        self.tick(5)
        self.assertEqual(self.op.state.describe(), before)
        self.at(120)
        commit = self.op.state.commit

        def concurrent_ack(*args):
            self.ack(self.r)
            return commit(*args)

        with patch.object(self.op.state, "commit", side_effect=concurrent_ack):
            result = self.op.provider_call("supervision.tick", {})
        self.assertEqual(result.code, "revision_conflict")
        self.assertIsNone(self.pending(self.o))
        self.assertEqual(self.tick(125)["pending"], 0)

    def test_manual_mode_suppresses_relay_but_keeps_source(self):
        self.send("r")
        self.tick(120)
        self.ok(self.r, "watch.mode", enabled=False)
        self.assertEqual(self.tick(125)["held"], 1)
        self.assertIsNone(self.pending(self.o))
        self.assertIsNotNone(self.pending(self.r))
        self.ok(self.r, "watch.mode", enabled=True)
        self.assertEqual(self.tick(1000)["pending"], 1)
        self.assertIsNone(self.pending(self.o))
        self.assertEqual(self.tick(1120)["overdue"], 1)
        self.assertIsNotNone(self.pending(self.o))

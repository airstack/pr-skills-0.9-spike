"""Lost replies must never produce a second public post."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from aos.core.api import Caller, Refused
from aos.plugins.board.github import header, publish
from aos.sdk import connect


class FakeForge:
    repo = "example/project"

    def __init__(self, state):
        self.current = 7
        self.body = header(state)
        self.posts = []
        self.lose_reply = True

    def active(self):
        return self.issue(self.current)

    def issue(self, board):
        return {"number": board, "body": self.body}

    def api(self, path):
        assert path == "user"
        return {"login": "test"}

    def post(self, board, text):
        comment = {
            "id": 42,
            "body": text,
            "user": self.api("user"),
            "issue_url": f"https://api.github.com/repos/{self.repo}/issues/{board}",
        }
        self.posts.append(comment)
        if self.lose_reply:
            raise TimeoutError
        return comment

    def comments(self, board):
        return [p for p in self.posts if p["issue_url"].endswith(f"/{board}")]


class Publication(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.operator = self.enterContext(connect(self.root))
        self.operator.call(
            "seat.bind",
            {"seat": "d", "role": "director", "identity": "alex", "execution": "d1"},
        )
        self.director = self.enterContext(connect(self.root, Caller("d", "d1")))
        self.director.call(
            "seat.bind",
            {
                "seat": "c",
                "role": "coordinator",
                "parent": "d",
                "lane": "deploy",
                "identity": "jo",
                "execution": "c1",
            },
        )
        self.forge = FakeForge(self.director.state)

    def send(self):
        return publish(self.director, self.forge, "deploy", "Check the queue", "n1")

    def test_lost_reply_then_rotation(self):
        with self.assertRaises(TimeoutError):
            self.send()
        self.assertIsNone(self.director.store.wait("lane/deploy"))
        import msgspec

        pending = msgspec.json.decode(self.director.state.scan("effect/")[0][2])
        self.assertEqual(
            self.operator.call(
                "effect.reconcile",
                {
                    "key": pending["key"],
                    "attempt": 1,
                    "outcome": "absent",
                    "evidence": "unverified",
                },
            ).code,
            "effect.provider_reconciliation_required",
        )
        self.forge.current = 8
        self.assertEqual(self.send().outcome, "pending")
        self.assertEqual(self.send().code, "unchanged")
        self.assertEqual(len(self.forge.posts), 1)
        delivery = self.director.store.wait("@self", Caller("c", "c1"))
        self.assertEqual(delivery.scope, "lane/deploy")
        self.assertEqual(delivery.signal.reason, "board.directive")
        self.assertEqual(self.director.store.counts(), {"lane": 1})

    def test_hold_and_unverified_comment(self):
        self.operator.call("control.hold", {"lane": "deploy", "token": "paused"})
        self.assertEqual(self.send().code, "lane_held")
        self.assertFalse(self.forge.posts)
        self.operator.call("control.release", {"lane": "deploy", "token": "paused"})
        with self.assertRaises(TimeoutError):
            self.send()
        self.forge.posts[0]["user"] = {"login": "other"}
        with self.assertRaisesRegex(Refused, "unverified_destination"):
            self.send()
        self.assertEqual(len(self.forge.posts), 1)
        self.assertIsNone(self.director.store.wait("lane/deploy"))
        self.assertEqual(
            self.director.call("board.confirm", {}).code, "provider_required"
        )

    def test_read_only_recovery_fenced_after_restart(self):
        from aos.plugins.board.recovery import recover

        with self.assertRaises(TimeoutError):
            self.send()
        self.operator.provider_call("watch.start", {"generation": "new"})
        self.operator.service_generation = "old"
        self.assertEqual(recover(self.operator, self.forge).code, "stale_watcher")
        self.assertFalse(self.director.store.counts())
        self.operator.service_generation = "new"
        self.forge.current = 8
        self.assertEqual(recover(self.operator, self.forge).exit_code, 0)
        self.assertEqual(recover(self.operator, self.forge).data, {"entries": []})
        self.assertEqual(self.director.store.counts(), {"lane": 1})
        self.assertEqual(len(self.forge.posts), 1)

"""Exercise approval, an uncertain result, and a second PR on the same issue."""

import unittest

from aos.core.api import Actor, Context, Refused
from aos.plugins.landing import inputs, rules

HEAD = "a" * 40
MERGED = "b" * 40


class Landing(unittest.TestCase):
    def setUp(self):
        self.owner = Actor("o", "owner-exec", "owner")
        self.director = Actor("d", "dir-exec", "director")
        self.merger = Actor("m", "run", "merger")
        self.ctx = Context(self.owner, 100, lambda key: (0, None))
        for actor in (self.owner, self.director, self.merger):
            self.ctx.put(
                f"seat/{actor.seat}",
                {
                    "seat": actor.seat,
                    "role": actor.role,
                    "execution": actor.execution,
                    "parent": None if actor == self.director else "d",
                    "active": True,
                },
            )
        self.ctx.put("review/7", {"status": "approved", "owner": "o", "head": HEAD})
        rules.enqueue(self.ctx, inputs.Enqueue(7, HEAD, 42))
        self.ctx.actor = self.director
        rules.claim(self.ctx, inputs.Claim(7, HEAD, "m", "run"))

    def test_grant_rechecks_controls_review_and_expiry(self):
        self.ctx.actor = self.merger
        begin = inputs.Begin(7, HEAD, 1)
        self.ctx.put("control/pr/7", {"active": True})
        with self.assertRaisesRegex(Refused, "landing.held"):
            rules.begin(self.ctx, begin)
        self.ctx.delete("control/pr/7")
        review = self.ctx.get("review/7")
        self.ctx.put("review/7", {**review, "status": "blocked"})
        with self.assertRaisesRegex(Refused, "landing.review_required"):
            rules.begin(self.ctx, begin)
        self.ctx.put("review/7", review)
        self.ctx.now_ms += rules.DURATION_MS
        with self.assertRaisesRegex(Refused, "landing.expired"):
            rules.begin(self.ctx, begin)
        self.assertEqual(self.ctx.get(rules.LEASE)["phase"], "claimed")

    def test_uncertainty_prevents_regrant_until_verified_then_allows_follow_up(self):
        self.ctx.actor = self.merger
        rules.begin(self.ctx, inputs.Begin(7, HEAD, 1))
        self.ctx.actor = self.director
        self.ctx.now_ms += rules.DURATION_MS
        done = inputs.Reconcile(7, HEAD, 1, "merged", MERGED)
        with self.assertRaisesRegex(Refused, "landing.shutdown_required"):
            rules.reconcile(self.ctx, done)
        self.ctx.put("seat/m", {**self.ctx.get("seat/m"), "active": False})
        with self.assertRaisesRegex(Refused, "landing.evidence_required"):
            rules.reconcile(self.ctx, inputs.Reconcile(7, HEAD, 1, "unknown"))
        with self.assertRaisesRegex(Refused, "landing.busy"):
            rules.claim(self.ctx, inputs.Claim(8, HEAD, "m", "run"))
        rules.reconcile(self.ctx, done)
        self.ctx.actor = self.owner
        with self.assertRaisesRegex(Refused, "landing.already_landed"):
            rules.enqueue(self.ctx, inputs.Enqueue(7, HEAD, 42))
        self.ctx.put(
            "seat/c",
            {"seat": "c", "role": "coordinator", "parent": "d", "active": True},
        )
        self.ctx.put("seat/o", {**self.ctx.get("seat/o"), "parent": "c"})
        self.ctx.put("review/8", self.ctx.get("review/7"))
        rules.enqueue(self.ctx, inputs.Enqueue(8, HEAD, 42))
        self.ctx.put(
            "seat/next",
            {
                **self.ctx.get("seat/m"),
                "seat": "next",
                "active": True,
                "execution": "new",
            },
        )
        self.ctx.actor = self.director
        rules.claim(self.ctx, inputs.Claim(8, HEAD, "next", "new", 1))
        with self.assertRaisesRegex(Refused, "landing.stale_grant"):
            rules.reconcile(self.ctx, done)
        self.assertEqual(self.ctx.get(rules.LEASE)["generation"], 2)
        self.assertIn(("seat/next", "landing.granted", "pr/8"), self.ctx.wakes)

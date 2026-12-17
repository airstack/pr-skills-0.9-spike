"""One CLI grant through the real planners and a simulated forge."""

import json
from unittest.mock import patch

from click.testing import CliRunner

from aos.cli import cli
from tests.integration.test_review_landing import PublicationFixture


class LandingRun(PublicationFixture):
    def invoke(self, *options, code=0, generation="1"):
        with (
            patch("aos.cli.lookup", return_value="node"),
            patch("aos.plugins.landing.commands.merge.GitHub", return_value=self.forge),
        ):
            args = [
                "--repo-root",
                str(self.operator.store.directory.parent),
                "--as",
                "m",
                "e-m",
                "--trace",
                "pr",
                "landing",
                "run",
                "--generation",
                generation,
                *options,
            ]
            reply = CliRunner().invoke(cli, args, catch_exceptions=False)
        self.assertEqual(reply.exit_code, code, reply.output)
        return json.loads(reply.output)

    def test_preview_then_publish_then_resume(self):
        self.claim()
        before = self.operator.state.describe()
        preview = self.invoke()
        self.assertEqual(preview["execution"], "planned")
        self.assertEqual(self.forge.put_count, 0)
        self.assertEqual(self.operator.state.describe(), before)
        self.assertEqual(
            self.invoke("--publish", generation="2", code=1)["code"],
            "landing.wrong_receiver",
        )
        result = self.invoke("--publish")
        self.assertEqual(result["code"], "merged_pending_reconciliation")
        self.assertEqual(result["next"]["actor"], "d")
        self.assertIn("pr.landing.merge", [s["route"] for s in result["steps"]])
        replay = self.invoke("--publish")
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["data"]["merge_sha"], result["data"]["merge_sha"])
        self.assertEqual(self.forge.put_count, 1)

    def test_lost_reply_cannot_retry(self):
        self.claim()
        original = self.forge.api

        def lose(path, *args, **kwargs):
            result = original(path, *args, **kwargs)
            if path.endswith("/merge"):
                raise OSError("lost reply")
            return result

        self.forge.api = lose
        for _ in range(2):
            result = self.invoke("--publish", code=2)
            self.assertEqual(result["retry"], "after-reconcile")
            self.assertIn("reconcile", result["next"]["cmd"])
        self.assertEqual(self.forge.put_count, 1)

    def test_pending_does_not_create_an_intent(self):
        self.claim()
        rollup = self.forge.row["last"]["nodes"][0]["commit"]["statusCheckRollup"]
        rollup["state"] = "PENDING"
        self.assertEqual(self.invoke("--publish")["code"], "pending")
        self.assertEqual(self.forge.put_count, 0)
        rollup["state"] = "SUCCESS"
        self.assertEqual(
            self.invoke("--publish")["code"], "merged_pending_reconciliation"
        )

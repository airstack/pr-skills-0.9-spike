"""Exercise the mounted Click commands in-process, including their help."""

import json
import unittest
from unittest.mock import patch

from click import Group
from click.testing import CliRunner

from aos.cli import cli
from tests.fixtures import SAMPLE


class CLI(unittest.TestCase):
    def test_every_help_is_available_without_state(self):
        def paths(group, prefix=()):
            for name, command in group.commands.items():
                path = (*prefix, name)
                yield path
                if isinstance(command, Group):
                    yield from paths(command, path)

        with patch("aos.core.context.Store", side_effect=AssertionError):
            for path in paths(cli):
                with self.subTest(path=path):
                    result = CliRunner().invoke(cli, [*path, "--help"])
                    self.assertEqual(result.exit_code, 0, result.output)
                    self.assertIn("Example", result.output)
                    self.assertNotIn("aos pr pr ", result.output)

    def test_profile_pairs_calls_and_keeps_lock_samples_separate(self):
        result = CliRunner().invoke(cli, ["inspect", "--profile", str(SAMPLE)])
        self.assertEqual(result.exit_code, 0, result.output)
        profile = json.loads(result.output)["profile"]
        self.assertEqual(profile["exits"], {"0": 3, "1": 1})
        self.assertEqual(profile["lock_samples_ns"]["fleet/fleet/hold_ns"]["n"], 2)
        self.assertEqual(profile["bytes_by_source"]["fleet"]["total"], 11484)
        self.assertNotIn("aaaaaaaaaaaaaaaa", result.output)

    def test_grouped_help_and_unbound_discovery(self):
        runner = CliRunner()
        with (
            patch("aos.routes.load", side_effect=AssertionError),
            patch("aos.core.context.Store", side_effect=AssertionError),
        ):
            for option in ("--help", "--help-all"):
                result = runner.invoke(cli, [option])
                self.assertEqual(result.exit_code, 0, result.output)
                for section in ("Work:", "Coordination:", "Operations:"):
                    self.assertIn(section, result.output)
                self.assertNotIn("  landing ", result.output)
                self.assertEqual("  api " in result.output, option == "--help-all")
        for path, expected in (
            ("pr", ["Inspect:", "Act:", "review", "publish", "landing", "report"]),
            ("pr landing", ["Queue:", "Grant and pull request:", "select", "merge"]),
            ("pr review attest", ["aos --as r r1 pr review attest"]),
            ("fleet hold", ["aos fleet hold"]),
            ("watch", ["--scope", "ack", "overdue"]),
        ):
            with self.subTest(path=path):
                result = runner.invoke(cli, [*path.split(), "--help"])
                self.assertEqual(result.exit_code, 0, result.output)
                for text in expected:
                    self.assertIn(text, result.output)

    def test_source_and_canonical_inventory_agree(self):
        from aos.routes import source_root

        routes = cli.commands
        paths = dict(routes.leaves())
        self.assertEqual(len(paths), len(list(routes.leaves())))
        for path, leaf in paths.items():
            with self.subTest(path=path):
                self.assertIsInstance(leaf.aos_write, bool)
                if path == "api.list":
                    continue
                source = leaf.aos_source.split(".")
                self.assertEqual(source_root(path.split(".")), source[0])
                cmd = cli
                for part in source:
                    cmd = cmd.commands[part]
                self.assertEqual(cmd.aos_path, path)
                self.assertEqual(cmd.aos_write, leaf.aos_write)

    def test_watch_supports_explicit_and_legacy_scope_without_eating_actions(self):
        runner = CliRunner()
        with patch("aos.plugins.watch.commands.watch.run") as wait:
            for args in ("watch pr/7 --timeout 0", "watch --scope pr/7 --timeout 0"):
                observed = runner.invoke(cli, args.split())
                self.assertEqual(observed.exit_code, 0, observed.output)
                self.assertEqual(wait.call_args.args[1:], ("pr/7", 0))
            for args in (
                "watch ack bad-token",
                "watch --scope pr/7 ack bad-token",
                "watch typo",
            ):
                observed = runner.invoke(cli, args.split())
                self.assertEqual(observed.exit_code, 2, observed.output)
            self.assertEqual(wait.call_count, 2)

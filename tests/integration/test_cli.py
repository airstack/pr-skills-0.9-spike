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

    def test_profile_pairs_calls_and_keeps_lock_samples_separate(self):
        result = CliRunner().invoke(cli, ["inspect", "--profile", str(SAMPLE)])
        self.assertEqual(result.exit_code, 0, result.output)
        profile = json.loads(result.output)["profile"]
        self.assertEqual(profile["exits"], {"0": 3, "1": 1})
        self.assertEqual(profile["lock_samples_ns"]["fleet/fleet/hold_ns"]["n"], 2)
        self.assertEqual(profile["bytes_by_source"]["fleet"]["total"], 11484)
        self.assertNotIn("aaaaaaaaaaaaaaaa", result.output)

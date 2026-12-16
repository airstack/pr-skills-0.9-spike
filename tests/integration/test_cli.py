"""Exercise the mounted Click commands in-process, including their help."""

import json
import unittest
from unittest.mock import patch

from click.testing import CliRunner

from aos.cli import cli
from tests.fixtures import SAMPLE


class CLI(unittest.TestCase):
    def test_every_help_is_available_without_state(self):
        with patch("aos.core.context.Store", side_effect=AssertionError):
            for name in cli.commands:
                with self.subTest(name=name):
                    result = CliRunner().invoke(cli, [name, "--help"])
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

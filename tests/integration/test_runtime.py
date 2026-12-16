"""Resolve local routes and send lifecycle events through the ordinary authority."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from click.testing import CliRunner

from aos.bundle import registry
from aos.core.api import Refused
from aos.core.context import Workspace
from aos.plugins import decode
from aos.plugins.runtime.commands import hook, models
from aos.plugins.runtime.policy import resolve


class Runtime(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.workspace = Workspace(self.root, decode, registry=registry)
        self.config = self.root / "config"
        self.config.mkdir()
        self.policy = {
            "schema": 1,
            "roles": {
                "implementer": {"models": ["astra", "opus"], "effort": "medium"},
                "review-reader": {
                    "models": ["astra", "opus"],
                    "effort": "high",
                    "differFrom": "implementer",
                },
                "council": {"models": ["astra", "opus"], "need": "all"},
                "director": {"compaction": {"compactAt": "120k", "autoCompact": True}},
            },
            "catalog": {"astra": {"vendor": "openai", "tier": "top"}},
        }
        self.machine = {
            "schema": 1,
            "instances": {
                "untrusted": {"driver": "codex", "models": ["opus"]},
                "codex": {"driver": "codex", "models": ["astra"]},
                "claudeAgent": {"driver": "claudeAgent", "models": ["claude-opus-5-5"]},
            },
            "harnessModels": {
                "codex": [
                    {
                        "model": "astra",
                        "slug": "astra-{effort}",
                        "efforts": ["medium", "high"],
                    }
                ]
            },
        }
        self.save()

    def save(self):
        (self.config / "config.json").write_text(json.dumps(self.policy))
        (self.config / "config.local.json").write_text(json.dumps(self.machine))

    def command(self, *args, exit_code=0):
        result = CliRunner().invoke(models, args, obj=self.workspace)
        self.assertEqual(result.exit_code, exit_code, (result.output, result.exception))
        return json.loads(result.output)

    def test_approved_override_is_scoped_and_policy_bound(self):
        selected = self.command("pick", "implementer", "--pr", "9")["data"]
        self.assertEqual(selected["choices"][0]["model"], "astra")
        reader = self.command("pick", "security-reader", "--pr", "9")["data"]
        self.assertEqual(reader["choices"][0]["instance"], "claudeAgent")
        self.assertIn("proxy_excluded", reader["notes"])
        self.command(
            "approve",
            "implementer",
            "--model",
            "claude-opus-5-5",
            "--reason",
            "Owner asked",
        )
        changed = self.command("pick", "implementer")["data"]
        self.assertEqual(changed["choices"][0]["instance"], "claudeAgent")
        self.assertIn("approved_override", changed["notes"])
        self.policy["roles"]["implementer"]["effort"] = "high"
        self.save()
        restored = self.command("pick", "implementer", "--harness", "codex")["data"]
        self.assertEqual(restored["choices"][0]["options"]["slug"], "astra-high")
        self.assertNotIn("approved_override", restored["notes"])

    def test_machine_gap_substitute_requires_current_role_and_unique_models(self):
        from hashlib import sha256

        from aos.core.api import encode

        policy = self.policy["roles"]["designer"] = {
            "models": ["missing"],
            "effort": "low",
        }
        self.machine["approvals"] = [
            {
                "role": "designer",
                "roleHash": "sha256:" + sha256(encode(policy)).hexdigest()[:16],
                "wanted": "missing",
                "use": "opus",
                "quote": "private",
            }
        ]
        self.save()
        chosen = self.command("pick", "pr-designer")["data"]
        self.assertIn("machine_approval", chosen["notes"])
        self.assertEqual(chosen["choices"][0]["model"], "claude-opus-5-5")
        self.assertNotIn("private", json.dumps(chosen))
        policy["effort"] = "high"
        self.save()
        gap = self.command("pick", "designer", exit_code=1)["data"]
        self.assertEqual(gap["gaps"], ["missing"])

    def test_no_silent_downgrade_or_missing_panel(self):
        self.command("avoid", "codex", "--minutes", "2", "--reason", "quota")
        picks = self.command("pick", "council", exit_code=1)["data"]
        self.assertEqual(picks["gaps"], ["astra"])
        self.assertEqual(len(picks["choices"]), 1)
        blocked = self.command(
            "pick",
            "implementer",
            "--effort",
            "max",
            "--reason",
            "expensive",
            exit_code=1,
        )
        self.assertEqual(blocked["code"], "runtime.approval_required")
        with self.assertRaisesRegex(Refused, "ambiguous_reader"):
            resolve(self.root, "pr-reviewer")
        self.policy["roles"]["implementer"]["effort"] = "turbo"
        self.save()
        with self.assertRaisesRegex(Refused, "invalid_config"):
            resolve(self.root, "implementer")

    def bind(self, provider):
        with self.workspace.authority() as authority:
            result = authority.call(
                "seat.bind",
                {
                    "role": "director",
                    "identity": "lead",
                    "seat": "d",
                    "execution": "exec",
                    "route": provider + ":local",
                    "routing_verified": True,
                },
            )
        self.assertEqual(result.code, "committed")

    def observe(self, provider, event, **extra):
        data = json.dumps(
            {
                "session_id": "local",
                "hook_event_name": event,
                "transcript_path": "/private/transcript",
                "last_assistant_message": "private",
                **extra,
            }
        )
        result = CliRunner().invoke(
            hook, ["observe", provider], input=data, obj=self.workspace
        )
        self.assertEqual(result.exit_code, 0, result.exception)
        return result.output

    def test_codex_duplicate_and_subagent_boundaries(self):
        self.bind("codex")
        self.assertFalse(self.observe("codex", "PreCompact", agent_id="sub"))
        self.assertFalse(self.observe("codex", "SessionStart"))
        self.assertFalse(self.observe("codex", "PreCompact", session_id="unknown"))
        self.assertFalse(self.observe("codex", "PostCompact"))
        self.assertFalse(self.observe("codex", "PreCompact"))
        self.assertIn("handoff", self.observe("codex", "PostCompact"))
        self.assertFalse(self.observe("codex", "SessionStart"))
        with self.workspace.authority() as authority:
            state = authority.state.read("runtime/session/d")[1]
            self.assertNotIn(b"private", state)
            self.assertNotIn(b"local", state)

    def test_claude_thresholds_and_fail_open(self):
        self.bind("claude")
        self.assertFalse(self.observe("claude", "Stop", context_tokens=119999))
        self.assertIn("compact", self.observe("claude", "Stop", context_tokens=120000))
        self.assertFalse(self.observe("claude", "Stop", context_tokens=130000))
        self.assertIn("compact", self.observe("claude", "Stop", context_tokens=144000))
        with patch.object(Workspace, "authority", side_effect=OSError("private")):
            self.assertFalse(self.observe("claude", "PreCompact"))
        (self.config / "config.json").write_text("not JSON")
        self.assertFalse(self.observe("claude", "PreCompact"))

"""Exercise real receiver fences, scoped delivery and supervisor recovery offline."""

import tempfile
import unittest
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path

from aos.core.api import Caller, Refused
from aos.sdk import connect


def claim(execution):
    return sha256(execution.encode()).hexdigest()


class Seats(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.directory = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.operator = self.stack.enter_context(connect(self.directory))
        self.lead = self.bind(self.operator, "lead", "director")
        self.lane = self.bind(self.lead, "ops", "coordinator", lane="deploy")
        self.other = self.bind(self.lead, "other", "coordinator", lane="test")
        self.base = {"transfer": "t", "seat": "ops"}

    def session(self, name, execution):
        return self.stack.enter_context(
            connect(self.directory, Caller(name, execution))
        )

    def ok(self, sdk, operation, payload):
        result = sdk.call(operation, payload)
        self.assertEqual(result.exit_code, 0, result)
        return result.data

    def bind(self, parent, name, role, **extra):
        payload = {
            "seat": name,
            "execution": "e-" + name,
            "identity": name,
            "role": role,
            **extra,
        }
        if parent is not self.operator:
            payload["parent"] = parent.caller.seat
        self.ok(parent, "seat.bind", payload)
        return self.session(name, payload["execution"])

    def begin(self):
        self.ok(
            self.lead,
            "handoff.begin",
            {**self.base, "execution": "e-ops", "reason": "rotation"},
        )

    def disable(self, execution="e-ops", successor="new", **extra):
        return {
            **self.base,
            "execution": execution,
            "successor": successor,
            "route": "thread-" + successor,
            "evidence": "stop-" + execution,
            "claim_sha256": sha256(claim(successor).encode()).hexdigest(),
            "routing_verified": True,
            "receiver_disabled": True,
            **extra,
        }

    def successor(self, name):
        actor = self.session("ops", name)
        self.ok(actor, "handoff.bind", {**self.base, "claim": claim(name)})
        return actor

    def attest(self, sdk):
        info = self.ok(sdk, "handoff.inventory", {"seat": "ops"})
        self.ok(sdk, "handoff.attest", {**self.base, "snapshot": info["snapshot"]})

    def test_fence_reservations_and_failed_successor(self):
        child = self.bind(self.lane, "owner", "owner")
        self.begin()
        denial = self.lead.call("handoff.disable", self.disable())
        self.assertEqual(denial.code, "handoff.child_proof_required")
        params = self.disable(lost={"owner": "e-owner"})
        self.ok(self.lead, "handoff.disable", params)
        self.ok(self.lead, "handoff.disable", params)
        self.assertEqual(child.call("inbox.list", {}).code, "stale_execution")
        self.assertEqual(
            self.lead.call("handoff.abort", self.base).code, "handoff.stale_step"
        )
        self.assertEqual(
            self.session("ops", "new")
            .call("handoff.bind", {**self.base, "claim": "0" * 64})
            .code,
            "handoff.wrong_claim",
        )
        other = {
            "seat": "another",
            "role": "owner",
            "parent": "other",
            "execution": "e-another",
            "route": "thread-new",
            "identity": "alice",
        }
        self.assertEqual(
            self.other.call("seat.bind", other).code, "seat.receiver_in_use_or_fenced"
        )
        self.ok(self.lead, "handoff.disable", self.disable("new", "next"))
        first = self.successor("next")
        self.attest(first)
        self.assertEqual(
            self.lead.call(
                "handoff.disable", self.disable("next", "third", evidence="stop-new")
            ).code,
            "handoff.reused_evidence",
        )
        self.ok(self.lead, "handoff.disable", self.disable("next", "third"))
        self.assertEqual(first.call("inbox.list", {}).code, "stale_execution")
        final = self.successor("third")
        self.attest(final)
        self.ok(self.lead, "handoff.complete", {**self.base, "successor": "third"})
        resume = {
            "seat": "owner",
            "execution": "new-owner",
            "previous": "e-owner",
            "route": "e-owner",
        }
        self.assertEqual(
            final.call("seat.continue", resume).code, "seat.receiver_in_use_or_fenced"
        )
        self.ok(final, "seat.continue", {**resume, "route": "new-route"})

    def test_real_wait_rotation_and_control_change_after_attestation(self):
        self.ok(
            self.lead, "board.accept", {"board": 1, "comment": 42, "lane": "deploy"}
        )
        old = self.lane.store.wait("lane/deploy", self.lane.caller)
        self.begin()
        with self.assertRaises(Refused):
            self.lane.store.ack("lane/deploy", old.id, self.lane.caller)
        send = {"target": "lead", "message": "m", "subject": "hello"}
        self.assertEqual(self.lane.call("inbox.send", send).code, "handoff.frozen")
        self.ok(self.other, "inbox.send", send)
        self.ok(self.lead, "handoff.disable", self.disable())
        successor = self.successor("new")
        self.attest(successor)
        self.ok(self.lead, "control.hold", {"token": "hold", "lane": "deploy"})
        complete = {**self.base, "successor": "new"}
        self.assertEqual(
            self.lead.call("handoff.complete", complete).code,
            "handoff.reconcile_required",
        )
        self.attest(successor)
        self.ok(self.lead, "handoff.complete", complete)
        self.assertEqual(
            successor.store.ack("lane/deploy", old.id, successor.caller), "unchanged"
        )
        self.assertNotEqual(
            successor.store.wait("lane/deploy", successor.caller).id, old.id
        )

    def test_replacement_late_membership_and_atomic_ack(self):
        payload = {
            "message": "m1",
            "target": "lane/deploy",
            "subject": "brief",
            "key": "instructions",
            "body": "One\nTwo",
        }
        self.ok(self.lead, "inbox.send", payload)
        self.assertEqual(
            self.other.call("inbox.read", {"message": "m1"}).code,
            "inbox.wrong_recipient",
        )
        owner = self.bind(self.lane, "customer", "owner")
        self.assertEqual(
            self.ok(owner, "inbox.read", {"message": "m1"})["body"], "One\nTwo"
        )
        self.assertEqual(
            owner.call("inbox.ack", {"messages": ["m1", "missing"]}).code,
            "inbox.stale_message",
        )
        self.assertEqual(
            self.ok(self.lead, "inbox.status", {"message": "m1"})["counts"],
            {"read": 1, "pending": 1},
        )
        self.ok(self.lead, "inbox.send", {**payload, "message": "m2", "replace": "m1"})
        old = self.ok(owner, "inbox.read", {"message": "m1"})
        self.assertIsNone(old["body"])
        self.assertEqual(old["state"], "superseded")
        self.assertEqual(
            owner.call("inbox.ack", {"messages": ["m1"]}).code, "inbox.stale_message"
        )
        self.ok(owner, "inbox.read", {"message": "m2"})
        self.ok(owner, "inbox.ack", {"messages": ["m2"]})
        self.ok(self.lead, "inbox.clear", {"message": "m2"})
        self.assertEqual(
            self.ok(owner, "inbox.read", {"message": "m2"})["state"], "cleared"
        )

    def test_transient_ack_survives_handoff_and_persistent_ack_is_per_execution(self):
        transient = {"target": "ops", "message": "once", "subject": "notify"}
        self.ok(self.lead, "inbox.send", transient)
        self.ok(
            self.lead, "inbox.send", {**transient, "key": "policy", "message": "always"}
        )
        for message in ("once", "always"):
            self.ok(self.lane, "inbox.read", {"message": message})
        self.ok(self.lane, "inbox.ack", {"messages": ["once", "always"]})
        self.begin()
        self.ok(self.lead, "handoff.disable", self.disable())
        successor = self.successor("new")
        items = self.ok(successor, "inbox.list", {})["items"]
        self.assertEqual(
            [(item["message"], item["state"]) for item in items],
            [("always", "pending")],
        )
        self.attest(successor)
        self.ok(self.lead, "inbox.send", {**transient, "message": "later"})
        self.assertEqual(
            self.lead.call("handoff.complete", {**self.base, "successor": "new"}).code,
            "handoff.reconcile_required",
        )

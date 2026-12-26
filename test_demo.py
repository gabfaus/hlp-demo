import copy
import shutil
import tempfile
import unittest
from pathlib import Path

from demo import BASE, GateError, MockDestination, UncertainWrite, approve, execute, handoff, prepare


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for path in (BASE / name for name in ("front.svg", "label.svg", "internal.svg")):
            shutil.copy2(path, self.root / path.name)
        self.manifest = prepare(self.root)
        self.approval = approve(self.manifest, human_confirmed=True)
        self.destination = MockDestination()

    def tearDown(self):
        self.tmp.cleanup()

    def test_explicit_approval_required(self):
        with self.assertRaises(GateError):
            approve(self.manifest, human_confirmed=False)
        with self.assertRaises(GateError):
            execute(self.manifest, None, self.destination, self.root)
        self.assertEqual(self.destination.writes, 0)

    def test_ordered_explicit_gallery(self):
        payload = handoff(self.manifest, self.approval, self.root)
        self.assertEqual([x["file"] for x in payload["gallery"]], ["front.svg", "label.svg"])
        self.assertNotIn("internal.svg", [x["file"] for x in payload["gallery"]])

    def test_modified_commercial_field_blocked(self):
        altered = copy.deepcopy(self.manifest)
        altered["product"]["price_cents"] += 1
        with self.assertRaises(GateError):
            handoff(altered, self.approval, self.root)

    def test_asset_tampering_blocked(self):
        (self.root / "label.svg").write_bytes(b"tamper")
        with self.assertRaises(GateError):
            handoff(self.manifest, self.approval, self.root)

    def test_internal_diagram_remains_excluded_even_when_approved(self):
        self.manifest["gallery"].append("internal.svg")
        a = approve(self.manifest, human_confirmed=True)
        with self.assertRaises(GateError):
            handoff(self.manifest, a, self.root)

    def test_lost_response_reconciles_and_retry_is_idempotent(self):
        first = execute(self.manifest, self.approval, self.destination, self.root, lose_response=True)
        second = execute(self.manifest, self.approval, self.destination, self.root)
        self.assertEqual(first, second)
        self.assertTrue(first["matches_approval"])
        self.assertEqual(self.destination.writes, 1)

    def test_audit_blocks_mismatch(self):
        execute(self.manifest, self.approval, self.destination, self.root)
        self.destination.records[self.approval.manifest_sha256]["payload"]["listing"]["price_cents"] = 1
        with self.assertRaises(GateError):
            execute(self.manifest, self.approval, self.destination, self.root)
        self.assertEqual(self.destination.writes, 1)

    def test_unresolved_write_stops(self):
        class NoConfirmation(MockDestination):
            def send(self, key, payload, *, lose_response=False):
                raise UncertainWrite()
        destination = NoConfirmation()
        with self.assertRaisesRegex(GateError, "unresolved"):
            execute(self.manifest, self.approval, destination, self.root)
        self.assertEqual(destination.writes, 0)


if __name__ == "__main__":
    unittest.main()

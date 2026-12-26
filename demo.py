from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent


class GateError(Exception):
    """The requested action is outside the approved revision."""


class UncertainWrite(Exception):
    """The mock destination accepted a write but the response was lost."""


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value: Any) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def asset(root: Path, name: str, role: str) -> dict:
    if Path(name).name != name:
        raise GateError("Only explicit local file names are allowed")
    return {"file": name, "role": role, "sha256": fingerprint(root / name)}


def prepare(root: Path = BASE) -> dict:
    # The order is deliberate. The internal diagram is evidence, not a gallery image.
    assets = [
        asset(root, "front.svg", "commercial"),
        asset(root, "label.svg", "commercial"),
        asset(root, "internal.svg", "internal"),
    ]
    return {
        "revision": 1,
        "product": {
            "sku": "DEMO-PART-001",
            "title": "Fictional bracket demonstration",
            "description": "Synthetic listing used only in the offline portfolio demo.",
            "price_cents": 1999,
            "currency": "BRL",
        },
        "assets": assets,
        "gallery": ["front.svg", "label.svg"],
    }


@dataclass(frozen=True)
class Approval:
    manifest_sha256: str


def approve(manifest: dict, *, human_confirmed: bool) -> Approval:
    if human_confirmed is not True:
        raise GateError("Human approval required")
    return Approval(digest(manifest))


def handoff(manifest: dict, approval: Approval | None, root: Path = BASE) -> dict:
    if approval is None or approval.manifest_sha256 != digest(manifest):
        raise GateError("Manifest is unapproved or has changed")
    entries = {item["file"]: item for item in manifest["assets"]}
    gallery = manifest["gallery"]
    if not gallery or len(gallery) != len(set(gallery)):
        raise GateError("Gallery must have unique, ordered entries")
    for name in gallery:
        item = entries.get(name)
        if item is None or item["role"] != "commercial" or Path(name).name != name:
            raise GateError("Gallery contains incompatible asset")
        if fingerprint(root / name) != item["sha256"]:
            raise GateError("Approved asset bytes changed")
    return {
        "revision": manifest["revision"],
        "listing": dict(manifest["product"]),
        "gallery": [dict(entries[name]) for name in gallery],
    }


class MockDestination:
    def __init__(self):
        self.records: dict[str, dict] = {}
        self.writes = 0

    def find(self, key: str) -> dict | None:
        record = self.records.get(key)
        return json.loads(json.dumps(record)) if record else None

    def send(self, key: str, payload: dict, *, lose_response: bool = False) -> dict:
        if key not in self.records:
            self.writes += 1
            self.records[key] = {
                "id": f"MOCK-{self.writes:03d}",
                "payload": json.loads(json.dumps(payload)),
            }
        if lose_response:
            raise UncertainWrite("Mock response lost after acceptance")
        result = self.find(key)
        assert result is not None
        return result


def audit(record: dict, approved_payload: dict) -> dict:
    return {
        "id": record["id"],
        "matches_approval": digest(record["payload"]) == digest(approved_payload),
    }


def execute(
    manifest: dict, approval: Approval | None, destination: MockDestination,
    root: Path = BASE, *, lose_response: bool = False,
) -> dict:
    payload = handoff(manifest, approval, root)
    assert approval is not None
    key = approval.manifest_sha256
    record = destination.find(key)
    if record is None:
        try:
            record = destination.send(key, payload, lose_response=lose_response)
        except UncertainWrite:
            # Never blindly retry a potentially accepted write.
            record = destination.find(key)
            if record is None:
                raise GateError("Acceptance unresolved; stop before retry")
    result = audit(record, payload)
    if not result["matches_approval"]:
        raise GateError("Destination payload differs from approval")
    return result


if __name__ == "__main__":
    manifest = prepare()
    destination = MockDestination()
    approval = approve(manifest, human_confirmed=True)  # Simulated demo gate only.
    result = execute(manifest, approval, destination, lose_response=True)
    again = execute(manifest, approval, destination)
    print(json.dumps({
        "mode": "offline-simulation-only",
        "gallery": manifest["gallery"],
        "audit": result,
        "repeat_audit": again,
        "mock_writes": destination.writes,
    }, indent=2))

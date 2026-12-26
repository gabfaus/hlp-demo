# HLP — listing pipeline architecture demo

A small, standalone portfolio demonstration inspired by the architecture of the Honda Listing Pipeline (HLP) 0.10.0. The original private project helps prepare and review real listings. This demo uses a wholly fictional product, locally generated schematic assets and a mock destination. It does **not** contain the production code, catalogs, reference photos, commercial data, credentials, seller information or integrations. It cannot create or change listings.

## What this demonstrates

- **Visual preparation:** explicit asset roles, ordered commercial-gallery selection, exclusion of internal diagrams, SHA-256 fingerprints.
- **Commercial preparation:** build a compact listing manifest containing the synthetic product identity, title, description, price and currency.
- **Human gate:** the exact manifest is approved; any later content/asset change requires re-approval.
- **Execution handoff:** pass only the approved fields and ordered gallery. Reject tampered assets or altered manifests.
- **Mock publication and audit:** an idempotency key identifies the approved revision. A lost response is reconciled against the mock destination before any retry. Confirm the stored payload matches approval.

```mermaid
flowchart LR
  A[Visual preparation] --> C[Manifest]
  B[Commercial preparation] --> C
  C --> D{Human approval}
  D -->|Approved revision| E[Handoff]
  D -->|Not approved| C
  E --> F[Mock destination]
  F --> G[Readback and audit]
  F -->|Uncertain response| H[Reconcile by key]
  H --> G
```

## Run

Python 3.10+; standard library only. Unzip, open a terminal in the folder, and run:

```bash
python demo.py
python -m unittest -v
```

The demonstration's explicit approval is simulated to make it runnable without human input. The output includes a mock listing identifier and the ordered gallery. The tests check the approval barrier, file integrity, exclusions and retries, without any network communication.

## Scope and limitations

The demo models the architectural handoff, not image generation, real OEM fitment, pricing, catalog retrieval, marketplaces or ERP links. The mock destination is in-memory and does not model persistent transactional state or live network guarantees. In real operations, uncertain writes require an authoritative readback and explicit handling of unresolved state. No API calls or credentials are needed. This package is a private demonstration, not a release or license grant.

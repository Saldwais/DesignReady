# DesignReady

[![DesignReady project showcase and documented evidence](docs/marketing/project-evidence.jpg)](https://github.com/Saldwais/DesignReady/blob/main/validation/gorgon-environmental-sensor.md)

**[Explore the documented evidence](https://github.com/Saldwais/DesignReady/blob/main/validation/gorgon-environmental-sensor.md)** · [View original project artwork](docs/marketing/project-cover.jpg)

A deterministic, dependency-free engineering handoff auditor. DesignReady helps small engineering teams catch documentary gaps **before** handing a design to manufacturing. It does not design a part, authenticate evidence, certify a product, or authorize manufacture.

## Why

Requirements, test results, drawings, process constraints, material approvals, risk dispositions, and signoffs often live in separate documents. A successful-looking handoff can hide old revisions, missing evidence, contradictory test results, or unsupported substitutions. This tool turns an explicitly curated JSON manifest into a repeatable checklist with machine-readable findings.

## Quick start

Python 3.10+; no third-party packages, no accounts, no internet, no API key.

```sh
git clone https://github.com/Saldwais/DesignReady.git
cd DesignReady
python designready.py examples/complete.json
python designready.py examples/blocked.json
python -m unittest discover -s tests -v
```

The examples are intentionally **synthetic**, for a low-load desk organizer. They are not real test records or release authority. The complete fixture has 2/2 required requirements verified and zero findings; the blocked fixture exposes out-of-range measurements, unqualified process, open high risk and pending signoff.

## What it checks

| Dimension | Example issue detected |
|---|---|
| Scope | Empty checklist, no required requirements |
| Traceability | Evidence refers to undeclared requirement; approved unused material flags scope |
| Revision | Evidence does not match release revision |
| Verification | Contradictory evidence, failed verification or mismatched method |
| Coverage | Required requirement lacks passing current evidence |
| Units | Mismatched measurement units |
| Tolerance | Measured value outside declared inclusive min/max |
| Materials | Unapproved grade or substitute, missing documented approval |
| Process | Unknown material, qualification missing, undocumented constraint |
| Risk | Unresolved high/critical risk, undocumented acceptance |
| Checklist | Incomplete tasks or missing reviewer/evidence |
| Approval | Missing or stale human release signoff |

Input malformed or ambiguous enough to prevent audit (duplicate IDs/JSON keys, non-finite values anywhere in the manifest, invalid enums even in stale or orphaned evidence, reversed tolerances) fails closed. Unknown fields are permitted as metadata, but their values must remain finite JSON data.

## Manifest

Inspect [examples/complete.json](examples/complete.json) to write your own. Use a new revision each time the released design changes. Evidence and signoff reference strings point to user-managed records; by default DesignReady never opens them. Approved materials with no linked declared process trigger a warning to verify the intended scope (for example, whether a listed spare or alternate belongs in the manifest).

Top-level keys: project, revision, requirements, evidence, materials, processes, risks, checklist, signoff.

- **requirements**: id, description, required (boolean), method (measurement, inspection, review or test). Measurement requires limit with unit and at least one numeric min/max. Bounds inclusive.
- **evidence**: id, requirement_id, revision, method, reference, outcome (pass, fail, pending); measurement requires unit and numeric value. Multiple current records must agree as to PASS; a contradictory current record blocks the linked required requirement. Stale evidence is a warning and cannot satisfy a requirement.
- **materials**: id, grade, specification, approved (boolean); approval_reference if approved. Optional substitute object with grade, approved and approval_reference.
- **processes**: id, name, material_id, qualified, qualification_reference, constraints array containing name, met, reference.
- **risks**: id, description, owner, severity (low, medium, high, critical), status (open, mitigated, accepted), disposition_reference if closed and accepted_by if accepted.
- **checklist**: id, item, complete, reviewed_by and reference when complete.
- **signoff**: status (pending, approved, rejected), revision, reviewer and reference when approved.

Exactly matching unit labels are required. No automatic unit conversion. A report can be consumed in CI; pass your own file with the same schema, or use `python designready.py -` for stdin. Report keys include requirements_verified, requirements_required, blockers, warnings, status and sorted findings.

| Exit status | Meaning |
|---|---|
| 0 | COMPLETE_MANIFEST: no reported documentary gaps |
| 1 | BLOCKED: at least one blocker |
| 2 | Invalid input/file or command arguments |
| 3 | REVIEW_WARNINGS: warnings only; review before proceeding |

A zero exit code is **not** a release approval, and the manifest's signoff is only a claim. It is not a digital signature or approval enforcement mechanism. Use real, authenticated records and qualified human review for safety, material suitability, tolerances, supplier qualifications, applicability, regulation, and final release. Not intended for safety-critical, regulated, hazardous or weapon engineering.

## Optional local evidence-byte verification

For each current-revision passing evidence row, add an `artifacts` array:
`[{"path":"record.txt","sha256":"64 hexadecimal characters"}]`. Run
`python designready.py manifest.json --artifact-root ./trusted-records`.
Every declared artifact must be a regular local file below the explicit root
with the expected bytes; missing, modified, unsafe-path and oversized artifacts
block coverage. Symlinks, absolute paths, parent traversal and non-regular files
are rejected. Files are streamed, limited to 16 MiB each and 256 total entries
(32 per row). Use a trusted, stable directory without concurrent changes; this
is not an adversarial filesystem sandbox. No network access or implicit
downloads. Stale or nonpassing evidence is not opened. The JSON report includes
digest-check results and linked requirement coverage. With no option, the
previous documentary behavior is unchanged.

A SHA-256 match establishes byte equality to a supplied digest, not provenance,
content correctness, signature, approval or engineering fitness. The caller is
responsible for obtaining trustworthy digests and human approval. Signoff
requirements remain unchanged. In particular an unknown signoff is still blocked.

## Roadmap

Candidate extensions: controlled schema evolution, signed evidence and independent source authentication, BOM revision integration, and adapters to established product lifecycle management systems. These are **not** implemented in v0.1.

## Credits & license

Independent open-source engineering tool by Saleh Aldwais. MIT license.

## Compare design revisions

```sh
python designready.py examples/complete.json --compare examples/blocked.json
```

Reports added, removed, and modified records by ID, plus new, persistent, and no-longer-reported findings. Both manifests must belong to the same project. Exit status describes the current manifest as before. A finding may disappear because a record was removed, so review removed records too. To verify artifacts in both revisions, provide both `--artifact-root` and `--previous-artifact-root` (they may point to the same directory).

## Latest verification

On December 30, 2026, `python3 -m unittest discover -s tests -v`: **58/58 tests passed**. See [verification results](validation/2026-12-30-development.md). Documentary audit only; this does not authenticate evidence or authorize manufacturing.

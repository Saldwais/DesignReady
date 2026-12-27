# Strict offline byte-integrity check on real OpenFlexure documents

Executed December 27, 2026 UTC, on the preceding [curated real OpenFlexure dossier](openflexure-block-stage.md) with an additional optional artifact-level evidence verification. This test downloads public source documents into a separate local directory, verifies the pinned bytes, maps the corresponding evidence references to those artifacts and uses the actual DesignReady CLI. No hardware was manufactured or operated, no release authority or paper authenticity is inferred.

## Actual public record bytes

| Artifact | Pinned public source | SHA-256 of retrieved contents |
|---|---|---|
| Hardware.yaml | [OpenFlexure BOM at 1ae4608](https://gitlab.com/openflexure/openflexure-block-stage/-/blob/1ae460826b353180e27878f7d292ecbe5ce88a45/docs/Hardware.yaml) | `62dcb70d151f4aebb5a0878f0949caa33a9f2d2607306c3a4f7b8a1cfe465128` |
| print_parts.md | [OpenFlexure process document at 1ae4608](https://gitlab.com/openflexure/openflexure-block-stage/-/blob/1ae460826b353180e27878f7d292ecbe5ce88a45/docs/print_parts.md) | `2f8ecad3dc5b689cbe977db81ac82e49d5e22609f4027f039163bb9df23e80c6` |
| openflexure-paper-v1.pdf | [Meng et al., pinned preprint 1911.09986v1](https://arxiv.org/pdf/1911.09986v1) | `6837a519d56e84180d92f38cac03d75e94337e11fc3638cc40c5b71dde724cf9` |

The PDF text was reviewed for the historical 62 nm and 57 nm movements and 1.6 µm mean 16 hour drift, as in the original dossier. Two current evidence rows reference exact pinned source docs; four historical rows refer to the same pinned paper. A byte digest match does not show that each assertion is true; it binds the evidence descriptor to a specific local file. The source documents themselves are not copied into this repository.

## Observed strict-mode CLI outcomes

| Case | Verified required | Blockers | Warnings | Status | Artifact results |
|---|---:|---:|---:|---|---|
| Current v1.1.0 | 2/7 | 18 | 5 | BLOCKED | 3 matched artifact declarations across 2 current evidence rows |
| Paper-era v1.0.0 | 4/7 | 16 | 3 | BLOCKED | 4 matched declarations referencing same pinned preprint |
| Controlled process-document byte change | 0/7 | 22 | 5 | BLOCKED | 2 digest mismatches, BOM's other artifact remains matched |
| Controlled missing historical preprint | 0/7 | 24 | 3 | BLOCKED | All 4 declarations unreadable |

All exit 1 because no reviewed author-signed current-revision production release is present. Matching artifacts retain the same documentary requirement coverage as the old audit but a modified or missing artifact cannot satisfy a requirement in the new strict mode. The historical records are never silently accepted as current-revision records. Controls alter/delete **separate local copies only**, not OpenFlexure's real evidence. A verified digest does not replace human signoff, prove the record's authorship or authenticate evidence against external authorities. No real manufacturing test, no certification, no new physical measurements. The original 41 tests plus 12 additional local tests passed (53 total).

## Reproduce

Use the [actual tested harness](openflexure-artifacts.py), with a temporary directory containing the three source records from pinned public URLs:

```sh
mkdir /tmp/openflexure-records
curl -fsSL 'https://gitlab.com/api/v4/projects/openflexure%2Fopenflexure-block-stage/repository/files/docs%2FHardware.yaml/raw?ref=1ae460826b353180e27878f7d292ecbe5ce88a45' -o /tmp/openflexure-records/Hardware.yaml
curl -fsSL 'https://gitlab.com/openflexure/openflexure-block-stage/-/raw/1ae460826b353180e27878f7d292ecbe5ce88a45/docs/print_parts.md' -o /tmp/openflexure-records/print_parts.md
curl -fsSL 'https://arxiv.org/pdf/1911.09986v1' -o /tmp/openflexure-records/openflexure-paper-v1.pdf
python validation/openflexure-artifacts.py /tmp/openflexure-records
python -m unittest discover -s tests -v
```

The harness checks expected digests, then invokes the actual CLI on stdin in strict mode. Use a trusted stable local artifact directory, not an adversarial concurrently mutated tree. No external retrieval is performed by DesignReady itself or by the harness. No API or paid resources used.

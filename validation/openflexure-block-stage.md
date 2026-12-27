# External-document validation: OpenFlexure Block Stage

Executed December 27, 2026 UTC, against [DesignReady b28300c](https://github.com/Saldwais/DesignReady/commit/b28300c977455628f9083933874c1672b0be47a6), Python 3.12.16. Tested the actual public CLI, not a mocked auditor. This is a retrospective public-document review, **not manufacturing, specimen testing, approval, or a judgment of the OpenFlexure team's actual release process**.

## Actual project and source lineage

- [OpenFlexure Block Stage v1.1.0](https://gitlab.com/openflexure/openflexure-block-stage/-/tags/v1.1.0), source commit `1ae460826b353180e27878f7d292ecbe5ce88a45`, dated 2022-12-08. The tag author explicitly distinguishes the earlier paper-associated version (v1.0.0) from v1.1.0.
- Pinned [printing instructions](https://gitlab.com/openflexure/openflexure-block-stage/-/blob/1ae460826b353180e27878f7d292ecbe5ce88a45/docs/print_parts.md), [hardware specifications](https://gitlab.com/openflexure/openflexure-block-stage/-/blob/1ae460826b353180e27878f7d292ecbe5ce88a45/docs/Hardware.yaml) and [assembly-document index](https://gitlab.com/openflexure/openflexure-block-stage/-/blob/1ae460826b353180e27878f7d292ecbe5ce88a45/docs/index.md). The stage is released as CERN-OHL-S-2.0 open hardware; the observed source supplies PLA fabrication guidance, dimensions/specifications of selected metal fasteners, BOM and assembly links. These are public design specifications, not approval of a particular purchased batch or inspection of a physical part.
- Meng, Harrington, Stirling and Bowman, *Optics Express* 28, 4763–4772 (2020), [DOI 10.1364/OE.384207](https://doi.org/10.1364/OE.384207), [pinned preprint v1](https://arxiv.org/abs/1911.09986v1), sections 3.1, 3.2 (Fig. 5) and 4; [published research data record](https://doi.org/10.15125/BATH-00737). The authors report characteristic small-motion observations of 62 nm (X) and 57 nm (Z), a mean 16-hour drift of 1.6 µm, and an example automatic fibre-alignment experiment. These are historical results of other researchers, not new physical measurements by DesignReady or Saleh Aldwais.

The [original curated manifest](openflexure-block-stage.json) retains both revision identities instead of pretending historical measurements verify the later tagged design. Two review records genuinely document the presence of selected hardware specifications and process instructions at the exact v1.1.0 commit. Four historical performance records are deliberately scoped to the paper-era revision. The diagnostic thresholds (<=100 nm for the illustrated X/Z motions; <=2 µm for mean 16h drift) are curator-selected numerical checks based on the publication, **not** an author-signed specification, validated manufacturing tolerance, or a guarantee. The observed 62/57 nm movements are examples, not full qualification. A 100 nm measurement would meet the inclusive diagnostic threshold but not a strict sub-100 claim.

The handoff scope is intentionally limited to selected PLA, actuator screw and nut, not the full BOM. No material release, process capability record, actual lot inspection or signed release for a newly produced current specimen was found in the reviewed evidence. Unknown approvals and conformance are encoded conservatively as false/pending; this cannot prove an actual project deficiency or a failed inspection. The risk severity and completeness requirements are the curator's illustrative handoff checklist, not the project's own risk register. No reviewer authority is invented.

## Observed CLI results

All five runs exited **1 / BLOCKED**, as appropriate for a dossier lacking complete current-revision specimen and release evidence.

| Dossier | Verified required items | Blockers | Warnings | Meaning |
|---|---:|---:|---:|---|
| Pinned v1.1.0 baseline, unaltered documented evidence | 2/7 | 18 | 5 | Current documentary reviews count; four paper-era records flagged stale |
| Historical paper-era comparison | 4/7 | 16 | 3 | Four paper evidence records count; later document records are stale |
| Control: remove BOM review from current dossier | 1/7 | 19 | 5 | Missing review detected |
| Control: change X measurement unit from nm to um | 3/7 | 18 | 3 | UNIT_MISMATCH; no automatic conversion |
| Control: replace historical Z observed value with 101 nm | 3/7 | 18 | 3 | OUT_OF_RANGE |

The last two controls start from the historical comparison manifest. They are deliberately corrupted copies, **not flaws in OpenFlexure's measurements**. The baseline blocker breakdown was 5 uncovered requirements, 3 outstanding selected material approvals, 3 unverified process constraints, 3 unqualified processes, 3 incomplete checks and 1 pending release signoff. Warnings: 4 stale records and 1 open medium documentary risk. These are counts from the curator's selected manifest, not findings about private project records.

This test demonstrates revision separation on actual externally sourced experimental and design documents, and missing evidence/unit/range detection under separate controls. DesignReady does not authenticate cited records, determine engineering fitness, manufacture or test the stage, or certify compliance.

## Reproduce

From a fresh directory download only the tested CLI and original curator-generated manifest:

```sh
curl -fsSL https://raw.githubusercontent.com/Saldwais/DesignReady/b28300c977455628f9083933874c1672b0be47a6/designready.py -o designready.py
curl -fsSL https://raw.githubusercontent.com/Saldwais/DesignReady/dd28dd2be342d4a30c113944d268128d1cd6c824/validation/openflexure-block-stage.json -o openflexure.json
sha256sum designready.py
python designready.py openflexure.json
# Actual expected exit 1: documentary handoff BLOCKED
```

Tested CLI source SHA-256: `5173cc0b879a34b8437da0bba3dc64fe3b75f920251fb5044709d5cdd38b7ec9`. The original JSON is not overwritten. To reproduce the comparison and controlled alterations using the actual CLI on stdin:

```python
import collections, copy, json, subprocess, sys

base = json.load(open("openflexure.json"))
cases = {"current": base}
past = copy.deepcopy(base)
past["project"] = "OpenFlexure Block Stage paper-era retrospective claims review"
past["revision"] = "v1.0.0-paper-2020"
past["signoff"]["revision"] = past["revision"]
cases["paper-era"] = past
omission = copy.deepcopy(base)
omission["evidence"] = [e for e in omission["evidence"] if e["id"] != "E-BOM"]
cases["control-delete-BOM-review"] = omission
wrong_unit = copy.deepcopy(past)
for e in wrong_unit["evidence"]:
    if e["id"] == "E-X-2020":
        e["unit"] = "um"
cases["control-wrong-unit"] = wrong_unit
bad_value = copy.deepcopy(past)
for e in bad_value["evidence"]:
    if e["id"] == "E-Z-2020":
        e["value"] = 101
cases["control-out-of-range"] = bad_value

for name, manifest in cases.items():
    run = subprocess.run([sys.executable, "designready.py", "-"],
                         input=json.dumps(manifest), text=True, capture_output=True)
    report = json.loads(run.stdout)
    print(name, run.returncode, report["status"],
          report["requirements_verified"], report["requirements_required"],
          report["blockers"], report["warnings"],
          dict(collections.Counter(f["code"] for f in report["findings"])))
```

No proprietary engineering data, third-party source files, personal data, paid compute, or actual hardware operation was used.

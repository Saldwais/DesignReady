"""DesignReady: deterministic evidence and release-readiness audit."""
import argparse
import json
import math
import hashlib
import re
import stat
from pathlib import Path
import sys


class InputError(ValueError):
    """Invalid or ambiguous handoff manifest."""


def obj(value, path):
    if not isinstance(value, dict):
        raise InputError(path + " must be an object")
    return value


def string(value, path):
    if not isinstance(value, str) or not value.strip():
        raise InputError(path + " must be a nonempty string")
    return value.strip()


def boolean(value, path):
    if type(value) is not bool:
        raise InputError(path + " must be a boolean")
    return value


def number(value, path):
    if type(value) not in (int, float):
        raise InputError(path + " must be a finite number")
    try:
        valid = math.isfinite(value)
    except OverflowError:
        valid = False
    if not valid:
        raise InputError(path + " must be a finite number")
    return value


def choices(value, options, path):
    if value not in options:
        raise InputError(path + " must be one of " + ", ".join(options))
    return value


def indexed(data, key):
    rows = data.get(key)
    if not isinstance(rows, list):
        raise InputError(key + " must be an array")
    result = {}
    for i, row in enumerate(rows):
        path = f"{key}[{i}]"
        row = obj(row, path)
        rid = string(row.get("id"), path + ".id")
        if rid in result:
            raise InputError(f"duplicate {key} id: {rid}")
        result[rid] = row
    return result


def _verify_artifact(root, declaration, path):
    """Verify bytes under an explicitly supplied trusted local root; no retrieval."""
    declaration = obj(declaration, path)
    rel = string(declaration.get("path"), path + ".path")
    digest = string(declaration.get("sha256"), path + ".sha256")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        raise InputError(path + ".sha256 must be 64 hexadecimal characters")
    if rel.startswith("/") or "\\" in rel or ":" in rel or any(part in ("", ".", "..") for part in rel.split("/")):
        return "unsafe_path"
    cursor = root
    try:
        for part in rel.split("/"):
            cursor = cursor / part
            if cursor.is_symlink():
                return "unsafe_path"
        if not cursor.resolve(strict=True).is_relative_to(root):
            return "unsafe_path"
        if not stat.S_ISREG(cursor.stat().st_mode):
            return "not_regular_file"
        if cursor.stat().st_size > 16 * 1024 * 1024:
            return "size_limit"
        hasher = hashlib.sha256()
        n = 0
        with cursor.open("rb") as handle:
            for chunk in iter(lambda: handle.read(262144), b""):
                n += len(chunk)
                if n > 16 * 1024 * 1024:
                    return "size_limit"
                hasher.update(chunk)
        return "matched" if hasher.hexdigest() == digest.lower() else "digest_mismatch"
    except (OSError, ValueError, RuntimeError):
        return "unreadable"


def audit(manifest, *, artifact_root=None):
    """Audit claims for completeness and consistency; does not authenticate evidence."""
    m = obj(manifest, "manifest")
    # Guard the entire input, including forward-compatible metadata we do not
    # interpret, against non-finite numbers and non-JSON data in API calls.
    # CLI parsing separately rejects non-standard JSON constants.
    try:
        json.dumps(m, allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise InputError("manifest must contain finite JSON data: " + str(exc)) from exc
    project = string(m.get("project"), "project")
    revision = string(m.get("revision"), "revision")
    requirements = indexed(m, "requirements")
    evidence = indexed(m, "evidence")
    materials = indexed(m, "materials")
    processes = indexed(m, "processes")
    risks = indexed(m, "risks")
    checklist = indexed(m, "checklist")
    findings = []
    artifact_results = {}
    if artifact_root is not None:
        try:
            root = Path(artifact_root).resolve(strict=True)
        except (OSError, ValueError, RuntimeError) as exc:
            raise InputError("artifact_root must resolve to an existing directory") from exc
        if not root.is_dir():
            raise InputError("artifact_root must be a directory")

    def add(dimension, code, item, detail, level="blocker"):
        findings.append(dict(dimension=dimension, code=code, item=item,
                             detail=detail, level=level))

    for key, rows in (("requirements", requirements), ("materials", materials),
                      ("processes", processes), ("risks", risks),
                      ("checklist", checklist)):
        if not rows:
            add("scope", "EMPTY_SECTION", key, "No items declared; unknown coverage")

    linked = {rid: [] for rid in requirements}
    for eid, e in evidence.items():
        path = "evidence." + eid
        rid = string(e.get("requirement_id"), path + ".requirement_id")
        ev_rev = string(e.get("revision"), path + ".revision")
        method = choices(e.get("method"), ("measurement", "inspection", "review", "test"), path + ".method")
        string(e.get("reference"), path + ".reference")
        outcome = choices(e.get("outcome"), ("pass", "fail", "pending"), path + ".outcome")
        if rid not in requirements:
            add("traceability", "ORPHAN_EVIDENCE", eid, "Unknown requirement " + rid)
        elif ev_rev == revision:
            linked[rid].append((eid, e))
        else:
            add("revision", "STALE_EVIDENCE", eid, "Evidence revision differs", "warning")
        if artifact_root is not None and ev_rev == revision and outcome == "pass":
            declarations = e.get("artifacts")
            if declarations is None or declarations == []:
                artifact_results[eid] = ["missing"]
            elif not isinstance(declarations, list) or len(declarations) > 32:
                raise InputError(path + ".artifacts must be an array of at most 32 entries")
            else:
                if sum(len(x) for x in artifact_results.values()) + len(declarations) > 256:
                    raise InputError("artifact verification limit of 256 files exceeded")
                artifact_results[eid] = [_verify_artifact(root, a, path + ".artifacts")
                                         for a in declarations]
            for result in artifact_results[eid]:
                if result != "matched":
                    add("traceability", "ARTIFACT_NOT_VERIFIED", eid,
                        "Current passing evidence artifact: " + result)
        if ev_rev == revision and outcome == "fail":
            add("verification", "FAILED_EVIDENCE", eid, "Current verification failed")
        if method == "measurement":
            number(e.get("value"), path + ".value")
            string(e.get("unit"), path + ".unit")

    req_pass = 0
    required_count = 0
    coverage = []
    for rid, r in requirements.items():
        path = "requirements." + rid
        string(r.get("description"), path + ".description")
        required = boolean(r.get("required"), path + ".required")
        if required:
            required_count += 1
        method = choices(r.get("method"), ("measurement", "inspection", "review", "test"), path + ".method")
        spec = r.get("limit")
        if method == "measurement":
            spec = obj(spec, path + ".limit")
            unit = string(spec.get("unit"), path + ".limit.unit")
            lower = spec.get("min")
            upper = spec.get("max")
            if lower is None and upper is None:
                raise InputError(path + ".limit requires min or max")
            if lower is not None:
                lower = number(lower, path + ".limit.min")
            if upper is not None:
                upper = number(upper, path + ".limit.max")
            if lower is not None and upper is not None and lower > upper:
                raise InputError(path + ".limit min exceeds max")
        elif spec is not None:
            raise InputError(path + ".limit only allowed for measurement")
        accepted = False
        bad = False
        passing_ids = []
        for eid, e in linked[rid]:
            if e["method"] != method:
                add("verification", "METHOD_MISMATCH", eid, "Evidence method differs from requirement")
                bad = True
                continue
            if e["outcome"] != "pass":
                bad = True
                continue
            if artifact_root is not None and any(
                    result != "matched" for result in artifact_results.get(eid, ["missing"])):
                bad = True
                continue
            if method == "measurement":
                value = e["value"]
                if e["unit"].strip() != unit:
                    add("units", "UNIT_MISMATCH", eid, "Explicit identical units required; no automatic conversion")
                    bad = True
                    continue
                if (lower is not None and value < lower) or (upper is not None and value > upper):
                    add("tolerance", "OUT_OF_RANGE", eid, f"Measurement {value} {unit} outside limits")
                    bad = True
                    continue
            accepted = True
            passing_ids.append(eid)
        if artifact_root is not None:
            coverage.append({"requirement_id": rid, "required": required,
                             "current_evidence": sorted(eid for eid, _ in linked[rid]),
                             "passing_current_evidence": sorted(passing_ids),
                             "verified": accepted and not bad})
        if accepted and not bad and required:
            req_pass += 1
        if not accepted or bad:
            add("coverage", "UNVERIFIED_REQUIREMENT", rid,
                "No passing, consistent current-revision evidence",
                "blocker" if required else "warning")
    if required_count == 0:
        add("scope", "NO_REQUIRED_REQUIREMENTS", "requirements", "No required requirement declared")

    for mid, mat in materials.items():
        path = "materials." + mid
        string(mat.get("grade"), path + ".grade")
        string(mat.get("specification"), path + ".specification")
        approved = boolean(mat.get("approved"), path + ".approved")
        if not approved:
            add("materials", "MATERIAL_UNAPPROVED", mid, "Material approval is outstanding")
        if approved and not isinstance(mat.get("approval_reference"), str):
            add("materials", "MATERIAL_APPROVAL_UNDOCUMENTED", mid, "Missing approval reference")
        elif approved:
            string(mat["approval_reference"], path + ".approval_reference")
        if mat.get("substitute") is not None:
            sub = obj(mat["substitute"], path + ".substitute")
            string(sub.get("grade"), path + ".substitute.grade")
            if not boolean(sub.get("approved"), path + ".substitute.approved"):
                add("materials", "SUBSTITUTION_UNAPPROVED", mid, "Unapproved substitution proposed")
            elif not isinstance(sub.get("approval_reference"), str) or not sub["approval_reference"].strip():
                add("materials", "SUBSTITUTION_UNDOCUMENTED", mid, "Substitution approval needs reference")

    process_materials = set()
    for pid, proc in processes.items():
        path = "processes." + pid
        string(proc.get("name"), path + ".name")
        mid = string(proc.get("material_id"), path + ".material_id")
        if mid not in materials:
            add("process", "UNKNOWN_MATERIAL", pid, "Process references undeclared material " + mid)
        else:
            process_materials.add(mid)
        qualified = boolean(proc.get("qualified"), path + ".qualified")
        if not qualified:
            add("process", "PROCESS_UNQUALIFIED", pid, "Process qualification outstanding")
        elif not isinstance(proc.get("qualification_reference"), str) or not proc["qualification_reference"].strip():
            add("process", "QUALIFICATION_UNDOCUMENTED", pid, "Qualification needs reference")
        constraints = proc.get("constraints")
        if not isinstance(constraints, list) or not constraints:
            add("process", "NO_CONSTRAINTS", pid, "No process constraints documented")
        else:
            for j, c in enumerate(constraints):
                c = obj(c, path + f".constraints[{j}]")
                name = string(c.get("name"), path + ".constraint.name")
                ok = boolean(c.get("met"), path + ".constraint.met")
                if not ok:
                    add("process", "CONSTRAINT_NOT_MET", pid, name)
                elif not isinstance(c.get("reference"), str) or not c["reference"].strip():
                    add("process", "CONSTRAINT_UNDOCUMENTED", pid, name)

    for mid, mat in materials.items():
        if mat["approved"] and mid not in process_materials:
            add("traceability", "MATERIAL_UNUSED", mid,
                "Approved material has no linked declared process; review scope", "warning")

    for risk_id, risk in risks.items():
        path = "risks." + risk_id
        string(risk.get("description"), path + ".description")
        string(risk.get("owner"), path + ".owner")
        sev = choices(risk.get("severity"), ("low", "medium", "high", "critical"), path + ".severity")
        status = choices(risk.get("status"), ("open", "mitigated", "accepted"), path + ".status")
        if status == "open":
            add("risk", "RISK_OPEN", risk_id, sev + " residual risk",
                "blocker" if sev in ("high", "critical") else "warning")
        else:
            string(risk.get("disposition_reference"), path + ".disposition_reference")
            if status == "accepted":
                string(risk.get("accepted_by"), path + ".accepted_by")
            if sev == "critical" and status == "accepted":
                add("risk", "CRITICAL_RISK_ACCEPTANCE", risk_id, "Critical risk requires separate expert assessment; not releasable here")

    for cid, check in checklist.items():
        path = "checklist." + cid
        string(check.get("item"), path + ".item")
        complete = boolean(check.get("complete"), path + ".complete")
        if not complete:
            add("checklist", "CHECKLIST_INCOMPLETE", cid, "Release checklist item incomplete")
        else:
            reviewer = check.get("reviewed_by")
            ref = check.get("reference")
            if not isinstance(reviewer, str) or not reviewer.strip() or not isinstance(ref, str) or not ref.strip():
                add("checklist", "CHECKLIST_UNDOCUMENTED", cid, "Reviewer and evidence reference required")

    signoff = obj(m.get("signoff"), "signoff")
    status = choices(signoff.get("status"), ("pending", "approved", "rejected"), "signoff.status")
    if status != "approved":
        add("approval", "SIGNOFF_PENDING", "signoff", "Human release signoff is not approved")
    else:
        string(signoff.get("reviewer"), "signoff.reviewer")
        ref = string(signoff.get("reference"), "signoff.reference")
        if string(signoff.get("revision"), "signoff.revision") != revision:
            add("approval", "SIGNOFF_STALE", "signoff", "Signoff does not cover current revision")

    blockers = sum(f["level"] == "blocker" for f in findings)
    warnings = len(findings) - blockers
    report = dict(project=project, revision=revision, requirements_verified=req_pass,
                requirements_required=required_count, blockers=blockers, warnings=warnings,
                status="BLOCKED" if blockers else "REVIEW_WARNINGS" if warnings else "COMPLETE_MANIFEST",
                findings=sorted(findings, key=lambda f: (f["dimension"], f["code"], f["item"], f["detail"])),
                limitation="Documentary consistency only; no independent evidence authentication or manufacturing release authorization.")
 
    if artifact_root is not None:
        report["artifact_verification"] = {
            "mode": "local_sha256_only",
            "evidence": [{"evidence_id": eid, "results": artifact_results[eid]}
                         for eid in sorted(artifact_results)],
            "requirement_coverage": sorted(coverage, key=lambda c: c["requirement_id"]),
            "limitation": "Hashes prove byte equality to a caller-provided digest, not authenticity, applicability, authority, or signoff."
        }
    return report


def _reject_duplicate_keys(pairs):
    data = {}
    for k, v in pairs:
        if k in data:
            raise InputError("Duplicate JSON key: " + k)
        data[k] = v
    return data


def _reject_constant(value):
    raise InputError("Non-finite JSON constant: " + value)


def compare_revisions(previous, current, *, artifact_root=None, previous_artifact_root=None):
    """Compare two audited manifests of the same project by stable record IDs."""
    before = audit(previous, artifact_root=previous_artifact_root)
    after = audit(current, artifact_root=artifact_root)
    if previous["project"] != current["project"]:
        raise InputError("cannot compare manifests from different projects")

    def canonical(value):
        return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)

    changes = {}
    for section in ("requirements", "evidence", "materials", "processes", "risks", "checklist"):
        old, new_ = indexed(previous, section), indexed(current, section)
        modified = []
        for key in sorted(old.keys() & new_.keys()):
            fields = sorted(k for k in old[key].keys() | new_[key].keys()
                            if (k in old[key]) != (k in new_[key])
                            or canonical(old[key].get(k)) != canonical(new_[key].get(k)))
            if fields:
                modified.append({"id": key, "fields": fields})
        changes[section] = {
            "added": sorted(new_.keys() - old.keys()),
            "removed": sorted(old.keys() - new_.keys()),
            "modified": modified,
        }

    def finding_key(f):
        return (f["dimension"], f["code"], f["item"], f["detail"], f["level"])

    old_findings = {finding_key(f): f for f in before["findings"]}
    new_findings = {finding_key(f): f for f in after["findings"]}
    sections = {"requirements", "evidence", "materials", "processes", "risks", "checklist"}
    other_changes = sorted(
        k for k in previous.keys() | current.keys()
        if k not in sections and (
            (k in previous) != (k in current)
            or canonical(previous.get(k)) != canonical(current.get(k))))
    report = dict(after)
    report["revision_comparison"] = {
        "previous_revision": before["revision"],
        "current_revision": after["revision"],
        "previous_status": before["status"],
        "current_status": after["status"],
        "blocker_delta": after["blockers"] - before["blockers"],
        "warning_delta": after["warnings"] - before["warnings"],
        "changes": changes,
        "changed_top_level_fields": other_changes,
        "new_findings": [new_findings[k] for k in sorted(new_findings.keys() - old_findings.keys())],
        "no_longer_reported_findings": [old_findings[k] for k in sorted(old_findings.keys() - new_findings.keys())],
        "persistent_findings": [new_findings[k] for k in sorted(new_findings.keys() & old_findings.keys())],
        "limitation": "A finding can disappear because its record was removed. Check removed records; absence does not prove the underlying issue was fixed.",
    }
    return report


def _load_manifest(path):
    if path == "-":
        return json.load(sys.stdin, object_pairs_hook=_reject_duplicate_keys, parse_constant=_reject_constant)
    with open(path, encoding="utf-8") as f:
        return json.load(f, object_pairs_hook=_reject_duplicate_keys, parse_constant=_reject_constant)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="JSON manifest file, or - for stdin")
    parser.add_argument("--artifact-root", help="Require matching local SHA-256 artifacts for each current passing evidence record")
    parser.add_argument("--compare", help="Previous JSON manifest of the same project; report revision changes")
    parser.add_argument("--previous-artifact-root", help="Artifact directory for the previous manifest; requires --compare and --artifact-root")
    args = parser.parse_args(argv)
    try:
        if args.compare == "-":
            raise InputError("--compare must be a file")
        if args.compare is None and args.previous_artifact_root is not None:
            raise InputError("--previous-artifact-root requires --compare")
        if args.compare is not None:
            if (args.artifact_root is None) != (args.previous_artifact_root is None):
                raise InputError("comparing artifacts requires both --artifact-root and --previous-artifact-root")
        manifest = _load_manifest(args.manifest)
        if args.compare is not None:
            report = compare_revisions(_load_manifest(args.compare), manifest,
                                       artifact_root=args.artifact_root,
                                       previous_artifact_root=args.previous_artifact_root)
        else:
            report = audit(manifest, artifact_root=args.artifact_root)
    except (InputError, OSError, json.JSONDecodeError, UnicodeError, RecursionError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 1 if report["blockers"] else 3 if report["warnings"] else 0


if __name__ == "__main__":
    sys.exit(main())

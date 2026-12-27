import copy
import json
import unittest
from io import StringIO
from contextlib import redirect_stdout, redirect_stderr
import designready

FIXTURE = {"project":"Synthetic low-load desk organizer","revision":"R2","requirements":[{"id":"R1","description":"Width range","required":True,"method":"measurement","limit":{"unit":"mm","min":98,"max":102}},{"id":"R2","description":"No burrs","required":True,"method":"inspection"}],"evidence":[{"id":"E1","requirement_id":"R1","revision":"R2","method":"measurement","reference":"synthetic measurement record","outcome":"pass","value":100,"unit":"mm"},{"id":"E2","requirement_id":"R2","revision":"R2","method":"inspection","reference":"synthetic inspection","outcome":"pass"}],"materials":[{"id":"M1","grade":"Generic PLA","specification":"Synthetic supplier sheet","approved":True,"approval_reference":"synthetic material review"}],"processes":[{"id":"P1","name":"Prototype assembly","material_id":"M1","qualified":True,"qualification_reference":"synthetic trial","constraints":[{"name":"Fit checked","met":True,"reference":"synthetic fit check"}]}],"risks":[{"id":"K1","description":"Poor fit","severity":"medium","status":"mitigated","owner":"Demo reviewer","disposition_reference":"synthetic tolerance review"}],"checklist":[{"id":"C1","item":"Drawing reviewed","complete":True,"reviewed_by":"Demo reviewer","reference":"synthetic drawing review"}],"signoff":{"status":"approved","reviewer":"Demo reviewer","reference":"synthetic signoff","revision":"R2"}}

class AuditTest(unittest.TestCase):
    def manifest(self):
        return copy.deepcopy(FIXTURE)
    def report(self, m):
        return designready.audit(m)
    def assert_code(self, m, code):
        self.assertIn(code, [f["code"] for f in self.report(m)["findings"]])
    def test_clean(self):
        r = self.report(self.manifest())
        self.assertEqual(r["status"], "COMPLETE_MANIFEST")
        self.assertEqual(r["requirements_verified"], 2)
        self.assertEqual(r["blockers"], 0)
        self.assertIn("no independent", r["limitation"])
    def test_duplicate_id(self):
        m = self.manifest()
        m["requirements"].append(copy.deepcopy(m["requirements"][0]))
        with self.assertRaises(designready.InputError):
            self.report(m)
    def test_missing_required_evidence(self):
        m = self.manifest()
        m["evidence"].pop()
        self.assert_code(m, "UNVERIFIED_REQUIREMENT")
    def test_orphan_evidence(self):
        m = self.manifest()
        m["evidence"][0]["requirement_id"] = "not-found"
        self.assert_code(m, "ORPHAN_EVIDENCE")
    def test_stale_evidence(self):
        m = self.manifest()
        m["evidence"][0]["revision"] = "R1"
        self.assert_code(m, "STALE_EVIDENCE")
        self.assert_code(m, "UNVERIFIED_REQUIREMENT")
    def test_conflicting_pass_and_fail(self):
        m = self.manifest()
        e = copy.deepcopy(m["evidence"][0])
        e.update(id="E3", outcome="fail")
        m["evidence"].append(e)
        self.assert_code(m, "FAILED_EVIDENCE")
        self.assertEqual(self.report(m)["requirements_verified"], 1)
    def test_out_of_range(self):
        m = self.manifest()
        m["evidence"][0]["value"] = 102.001
        self.assert_code(m, "OUT_OF_RANGE")
    def test_inclusive_limits(self):
        for val in (98, 102):
            with self.subTest(val=val):
                m = self.manifest()
                m["evidence"][0]["value"] = val
                self.assertEqual(self.report(m)["blockers"], 0)
    def test_unit_mismatch(self):
        m = self.manifest()
        m["evidence"][0]["unit"] = "m"
        self.assert_code(m, "UNIT_MISMATCH")
    def test_method_mismatch(self):
        m = self.manifest()
        m["evidence"][0]["method"] = "review"
        self.assert_code(m, "METHOD_MISMATCH")
    def test_non_finite_and_bool(self):
        for val in (float("nan"), float("inf"), True, 10**500):
            with self.subTest(val=str(val)[:10]):
                m = self.manifest()
                m["evidence"][0]["value"] = val
                with self.assertRaises(designready.InputError):
                    self.report(m)
    def test_inverted_limits(self):
        m = self.manifest()
        m["requirements"][0]["limit"]["min"] = 103
        with self.assertRaises(designready.InputError):
            self.report(m)
    def test_empty_limits(self):
        m = self.manifest()
        m["requirements"][0]["limit"] = {"unit":"mm"}
        with self.assertRaises(designready.InputError):
            self.report(m)
    def test_unapproved_material(self):
        m = self.manifest()
        m["materials"][0]["approved"] = False
        self.assert_code(m, "MATERIAL_UNAPPROVED")
    def test_unapproved_substitution(self):
        m = self.manifest()
        m["materials"][0]["substitute"] = {"grade":"ABS","approved":False}
        self.assert_code(m, "SUBSTITUTION_UNAPPROVED")
    def test_unrecorded_material_approval(self):
        m = self.manifest()
        m["materials"][0].pop("approval_reference")
        self.assert_code(m, "MATERIAL_APPROVAL_UNDOCUMENTED")
    def test_unknown_material_process(self):
        m = self.manifest()
        m["processes"][0]["material_id"] = "M2"
        self.assert_code(m, "UNKNOWN_MATERIAL")
    def test_unqualified_process(self):
        m = self.manifest()
        m["processes"][0]["qualified"] = False
        self.assert_code(m, "PROCESS_UNQUALIFIED")
    def test_constraint_failure(self):
        m = self.manifest()
        m["processes"][0]["constraints"][0]["met"] = False
        self.assert_code(m, "CONSTRAINT_NOT_MET")
    def test_constraints_missing(self):
        m = self.manifest()
        m["processes"][0]["constraints"] = []
        self.assert_code(m, "NO_CONSTRAINTS")
    def test_constraint_missing_record(self):
        m = self.manifest()
        m["processes"][0]["constraints"][0]["reference"] = ""
        self.assert_code(m, "CONSTRAINT_UNDOCUMENTED")
    def test_open_high_risk_blocks(self):
        m = self.manifest()
        m["risks"][0].update(severity="high", status="open")
        self.assert_code(m, "RISK_OPEN")
        self.assertEqual(self.report(m)["status"], "BLOCKED")
    def test_open_low_risk_warns(self):
        m = self.manifest()
        m["risks"][0].update(severity="low", status="open")
        self.assertEqual(self.report(m)["status"], "REVIEW_WARNINGS")
    def test_critical_acceptance_blocks(self):
        m = self.manifest()
        m["risks"][0].update(severity="critical", status="accepted", accepted_by="Reviewer")
        self.assert_code(m, "CRITICAL_RISK_ACCEPTANCE")
    def test_incomplete_checklist(self):
        m = self.manifest()
        m["checklist"][0]["complete"] = False
        self.assert_code(m, "CHECKLIST_INCOMPLETE")
    def test_undocumented_checklist(self):
        m = self.manifest()
        m["checklist"][0]["reviewed_by"] = ""
        self.assert_code(m, "CHECKLIST_UNDOCUMENTED")
    def test_signoff_stale(self):
        m = self.manifest()
        m["signoff"]["revision"] = "R1"
        self.assert_code(m, "SIGNOFF_STALE")
    def test_signoff_pending(self):
        m = self.manifest()
        m["signoff"] = {"status":"pending"}
        self.assert_code(m, "SIGNOFF_PENDING")
    def test_empty_scope(self):
        m = self.manifest()
        m["requirements"] = []
        self.assert_code(m, "EMPTY_SECTION")
        self.assert_code(m, "NO_REQUIRED_REQUIREMENTS")
    def test_optional_unverified_warning(self):
        m = self.manifest()
        m["requirements"].append({"id":"optional","description":"Visual choice","required":False,"method":"review"})
        self.assertEqual(self.report(m)["status"], "REVIEW_WARNINGS")
    def test_wrong_schema(self):
        m = self.manifest()
        m["requirements"][0]["required"] = "yes"
        with self.assertRaises(designready.InputError):
            self.report(m)
    def test_invalid_evidence_method_for_stale(self):
        m = self.manifest()
        m["evidence"][0].update(revision="R1", method="not-a-method")
        with self.assertRaises(designready.InputError):
            self.report(m)
    def test_invalid_evidence_method_for_orphan(self):
        m = self.manifest()
        m["evidence"][0].update(requirement_id="absent", method="not-a-method")
        with self.assertRaises(designready.InputError):
            self.report(m)
    def test_invalid_evidence_method_for_current(self):
        m = self.manifest()
        m["evidence"][0]["method"] = "not-a-method"
        with self.assertRaises(designready.InputError):
            self.report(m)
    def test_unknown_nested_metadata_nonfinite(self):
        for val in (float("nan"),float("inf"),float("-inf")):
            with self.subTest(val=val):
                m = self.manifest()
                m["metadata"] = {"nested":[{"unknown":val}]}
                with self.assertRaises(designready.InputError):
                    self.report(m)
    def test_approved_unused_material_warns(self):
        m = self.manifest()
        m["materials"].append({**m["materials"][0], "id":"M2"})
        self.assert_code(m, "MATERIAL_UNUSED")
        self.assertEqual(self.report(m)["status"], "REVIEW_WARNINGS")
    def test_finite_metadata_is_permitted(self):
        m = self.manifest()
        m["metadata"] = {"nested":[{"unknown":1.2}]}
        self.assertEqual(self.report(m)["status"], "COMPLETE_MANIFEST")
    def test_cli_nonfinite_json_constants_and_overflow(self):
        from unittest.mock import patch
        for constant in ("NaN", "Infinity", "-Infinity", "1e999", "-1e999"):
            with self.subTest(constant=constant):
                payload = json.dumps(self.manifest())[:-1] + ',"metadata":{"value":' + constant + '}}'
                out, err = StringIO(), StringIO()
                with patch("sys.stdin", StringIO(payload)), redirect_stdout(out), redirect_stderr(err):
                    self.assertEqual(designready.main(["-"]), 2)
                self.assertEqual(out.getvalue(), "")
                self.assertIn("Input error:", err.getvalue())
    def test_order_independence(self):
        m = self.manifest()
        m["evidence"][0]["value"] = 0
        m["signoff"]["status"] = "pending"
        expected = self.report(m)
        m["evidence"].reverse()
        m["requirements"].reverse()
        self.assertEqual(self.report(m), expected)
    def test_cli_contract(self):
        from unittest.mock import patch
        for status, code in (("approved",0),("pending",1)):
            m = self.manifest()
            m["signoff"]["status"] = status
            out, err = StringIO(), StringIO()
            with patch("sys.stdin", StringIO(json.dumps(m))), redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(designready.main(["-"]), code)
            self.assertIn("findings", json.loads(out.getvalue()))
        m = self.manifest()
        m["risks"][0]["status"] = "open"
        with patch("sys.stdin", StringIO(json.dumps(m))), redirect_stdout(StringIO()):
            self.assertEqual(designready.main(["-"]), 3)
    def test_cli_invalid_duplicate_key(self):
        from unittest.mock import patch
        with patch("sys.stdin", StringIO('{"project":"first","project":"second"}')), redirect_stderr(StringIO()):
            self.assertEqual(designready.main(["-"]), 2)


class ArtifactTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        import hashlib
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.manifest = copy.deepcopy(FIXTURE)
        for i,e in enumerate(self.manifest["evidence"]):
            data = f"original record {i}".encode()
            name = f"record{i}.txt"
            (self.root/name).write_bytes(data)
            e["artifacts"] = [{"path":name,"sha256":hashlib.sha256(data).hexdigest()}]
    def run_audit(self):
        return designready.audit(self.manifest, artifact_root=self.root)
    def test_verified(self):
        r = self.run_audit()
        self.assertEqual(r["requirements_verified"],2)
        self.assertEqual(r["status"],"COMPLETE_MANIFEST")
        self.assertEqual(r["artifact_verification"]["evidence"][0]["results"],["matched"])
        self.assertTrue(all(c["verified"] for c in r["artifact_verification"]["requirement_coverage"]))
    def test_missing_descriptor(self):
        self.manifest["evidence"][0].pop("artifacts")
        r=self.run_audit()
        self.assertEqual(r["status"],"BLOCKED")
        self.assertEqual(r["requirements_verified"],1)
    def test_missing_file(self):
        (self.root/"record0.txt").unlink()
        self.assertEqual(self.run_audit()["artifact_verification"]["evidence"][0]["results"],["unreadable"])
    def test_tamper(self):
        (self.root/"record0.txt").write_bytes(b"changed")
        self.assertEqual(self.run_audit()["requirements_verified"],1)
        self.assertEqual(self.run_audit()["artifact_verification"]["evidence"][0]["results"],["digest_mismatch"])
    def test_traversal_rejected(self):
        for path in ("../outside.txt","/etc/passwd","C:\\x","a/../b","a//b"):
            with self.subTest(path=path):
                self.manifest["evidence"][0]["artifacts"][0]["path"] = path
                self.assertEqual(self.run_audit()["artifact_verification"]["evidence"][0]["results"],["unsafe_path"])
    def test_symlink_rejected(self):
        link=self.root/"link"
        try:
            link.symlink_to(self.root/"record0.txt")
        except (OSError, NotImplementedError):
            self.skipTest("symlink unsupported")
        self.manifest["evidence"][0]["artifacts"][0]["path"]="link"
        self.assertEqual(self.run_audit()["artifact_verification"]["evidence"][0]["results"],["unsafe_path"])
    def test_directory_rejected(self):
        (self.root/"folder").mkdir()
        self.manifest["evidence"][0]["artifacts"][0]["path"]="folder"
        self.assertEqual(self.run_audit()["artifact_verification"]["evidence"][0]["results"],["not_regular_file"])
    def test_digest_malformed(self):
        self.manifest["evidence"][0]["artifacts"][0]["sha256"]="abc"
        with self.assertRaises(designready.InputError): self.run_audit()
    def test_stale_no_read(self):
        self.manifest["evidence"][0]["revision"]="R1"
        self.manifest["evidence"][0]["artifacts"][0]["path"]="../outside"
        r=self.run_audit(); self.assertEqual(r["requirements_verified"],1)
        self.assertEqual([x["evidence_id"] for x in r["artifact_verification"]["evidence"]],["E2"])
    def test_default_compatible(self):
        self.manifest["evidence"][0].pop("artifacts")
        r=designready.audit(self.manifest)
        self.assertEqual(r["status"],"COMPLETE_MANIFEST")
        self.assertNotIn("artifact_verification",r)
    def test_cli_strict(self):
        from unittest.mock import patch
        out = StringIO()
        with patch("sys.stdin",StringIO(json.dumps(self.manifest))),redirect_stdout(out):
            self.assertEqual(designready.main(["-","--artifact-root",str(self.root)]),0)
        self.assertEqual(json.loads(out.getvalue())["requirements_verified"],2)
    def test_unverified_does_not_override_signoff(self):
        self.manifest["signoff"]["status"]="pending"
        self.assertEqual(self.run_audit()["status"],"BLOCKED")

if __name__ == "__main__":
    unittest.main()

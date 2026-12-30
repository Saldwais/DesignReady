import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from designready import InputError, compare_revisions

ROOT = Path(__file__).resolve().parents[1]

class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.current = json.loads((ROOT / "examples/complete.json").read_text())
        self.previous = json.loads((ROOT / "examples/blocked.json").read_text())

    def cli(self, *args, **kwargs):
        return subprocess.run([sys.executable, "designready.py", *map(str, args)],
                              cwd=ROOT, capture_output=True, text=True, **kwargs)

    def test_tracks_resolved_and_new_findings(self):
        out = compare_revisions(self.previous, self.current)["revision_comparison"]
        self.assertTrue(out["no_longer_reported_findings"])
        self.assertEqual(out["new_findings"], [])
        self.assertEqual(out["current_status"], "COMPLETE_MANIFEST")
        reverse = compare_revisions(self.current, self.previous)["revision_comparison"]
        self.assertEqual(reverse["new_findings"], out["no_longer_reported_findings"])

    def test_reordering_is_not_a_change_but_edits_are(self):
        changed = copy.deepcopy(self.current)
        changed["requirements"].reverse()
        same = compare_revisions(self.current, changed)["revision_comparison"]
        self.assertTrue(all(not any(v.values()) for v in same["changes"].values()))
        changed["requirements"] = [r for r in changed["requirements"] if r["id"] != "R1"]
        changed["materials"][0]["grade"] = "Other material"
        changed["revision"] = "R3"
        out = compare_revisions(self.current, changed)["revision_comparison"]
        self.assertEqual(out["changes"]["requirements"]["removed"], ["R1"])
        self.assertEqual(out["changes"]["materials"]["modified"], [{"id": "M1", "fields": ["grade"]}])
        self.assertIn("revision", out["changed_top_level_fields"])
        self.assertTrue(any(f["code"] == "SIGNOFF_STALE" for f in out["new_findings"]))

    def test_different_projects_are_rejected(self):
        other = copy.deepcopy(self.current)
        other["project"] = "Another project"
        with self.assertRaises(InputError):
            compare_revisions(other, self.current)

    def test_cli_preserves_current_exit_status_and_stdin(self):
        p = self.cli("-", "--compare", "examples/complete.json", input=json.dumps(self.previous))
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertTrue(json.loads(p.stdout)["revision_comparison"]["new_findings"])
        p = self.cli("examples/complete.json", "--compare", "examples/blocked.json")
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_artifact_comparison_requires_both_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = self.cli("examples/complete.json", "--compare", "examples/complete.json",
                         "--artifact-root", tmp)
            self.assertEqual(p.returncode, 2)
            self.assertEqual(p.stdout, "")
            p = self.cli("examples/complete.json", "--previous-artifact-root", tmp)
            self.assertEqual(p.returncode, 2)
            p = self.cli("examples/complete.json", "--compare", "examples/complete.json",
                         "--artifact-root", tmp, "--previous-artifact-root", tmp)
            self.assertIn(p.returncode, (0, 1, 3), p.stderr)
            self.assertIn("artifact_verification", json.loads(p.stdout))

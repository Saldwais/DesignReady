"""Strict local artifact check on the previously documented public OpenFlexure dossier."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
SOURCE_DIGESTS={
    "Hardware.yaml":"62dcb70d151f4aebb5a0878f0949caa33a9f2d2607306c3a4f7b8a1cfe465128",
    "print_parts.md":"2f8ecad3dc5b689cbe977db81ac82e49d5e22609f4027f039163bb9df23e80c6",
    "openflexure-paper-v1.pdf":"6837a519d56e84180d92f38cac03d75e94337e11fc3638cc40c5b71dde724cf9",
}
parser=argparse.ArgumentParser()
parser.add_argument("source_dir",type=Path)
args=parser.parse_args()
for name,digest in SOURCE_DIGESTS.items():
    assert hashlib.sha256((args.source_dir/name).read_bytes()).hexdigest()==digest, name
base=json.loads((ROOT/"validation/openflexure-block-stage.json").read_text())
for e in base["evidence"]:
    if e["id"]=="E-BOM": names=["Hardware.yaml","print_parts.md"]
    elif e["id"]=="E-PROCESS-DOC": names=["print_parts.md"]
    else: names=["openflexure-paper-v1.pdf"]
    e["artifacts"]=[{"path":name,"sha256":SOURCE_DIGESTS[name]} for name in names]
past=copy.deepcopy(base)
past["revision"]="v1.0.0-paper-2020"
past["signoff"]["revision"]=past["revision"]
def run(label,m,folder,expected_verified):
    r=subprocess.run([sys.executable,str(ROOT/"designready.py"),"-","--artifact-root",str(folder)],
                     input=json.dumps(m),capture_output=True,text=True)
    assert r.returncode==1, (r.returncode,r.stderr)
    out=json.loads(r.stdout)
    assert out["requirements_verified"]==expected_verified
    assert any(f["code"]=="SIGNOFF_PENDING" for f in out["findings"])
    print(json.dumps(dict(case=label,verified=out["requirements_verified"],required=out["requirements_required"],
                          blockers=out["blockers"],warnings=out["warnings"],status=out["status"],
                          evidence=out["artifact_verification"]["evidence"])))
run("current",base,args.source_dir,2)
run("paper-era",past,args.source_dir,4)
with tempfile.TemporaryDirectory() as d:
    folder=Path(d)
    for name in SOURCE_DIGESTS: shutil.copyfile(args.source_dir/name,folder/name)
    (folder/"print_parts.md").write_bytes((folder/"print_parts.md").read_bytes()+b"\ncontrol-change\n")
    run("controlled changed process doc",base,folder,0)
    # Remove only historical preprint; original remains untouched.
    (folder/"openflexure-paper-v1.pdf").unlink()
    run("controlled missing historical paper",past,folder,0)

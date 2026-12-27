# Real project validation: RTGS Lab Gorgon environmental temperature sensor

Independent documentary audit, executed 2026-12-27 UTC using DesignReady `af3d32be38570bffc4ef2d3a5f1549bd0f4180d8`. The program file's Git blob was checked against the pinned version. The [upstream Gorgon hardware repository](https://github.com/RTGS-Lab/Project-Gorgon-Hardware/tree/c0785d022d151d660c4fcaf5caaab4ece1cc90fd) supplies actual board and enclosure design files. Its [2026-09-06 handoff](https://github.com/RTGS-Lab/Project-Gorgon-Hardware/blob/c0785d022d151d660c4fcaf5caaab4ece1cc90fd/docs/design-review-2026-09-06/README.md) identifies hardware review revision `8b84860ecc22e27c8c2fa7a2cfa7f66302e375bf`, unresolved findings and an absence of fabrication authorization.

We applied six **curator-defined** checklist requirements: BOM presence, structurally readable binary cover STL, scope and handoff documentation, clean current-revision DRC, clean current-revision ERC, and documented current physical qualification. These are not author-defined specifications, a complete engineering design review, or a certification.

The actual historical DRC file reports 148 rule violations and zero unconnected pads; the actual ERC file reports 157 messages (28 errors, 129 warnings). These are tool findings, not a count of hardware defects. The historical review did not establish current physical qualification. Current evidence was not inferred from historical results.

| Case | Verified / required | Blockers | Warnings | CLI exit |
|---|---:|---:|---:|---:|
| Current pinned documentary review | 3/6 | 8 | 2 | 1 (BLOCKED) |
| Historical review revision | 0/6 | 13 | 3 | 1 (BLOCKED) |
| Control: incorrect expected cover digest | 2/6 | 10 | 2 | 1 (BLOCKED) |

Five current artifact declarations matched in the baseline. The control's wrong digest blocks CAD coverage without modifying any source bytes. The two historical reports are stale for the current revision; when the historical revision is selected, their failures become active but current documentation is stale. Empty material/process approvals, incomplete checklist, unresolved qualification risk and absent signoff remain explicit. No physical measurements, manufacture, actual hardware tests or release claims were made.

## Reproduce

Fetch the pinned public files into a dedicated local folder. The SHA-256 values recorded from downloaded bytes are:

| Local file | Upstream path relative to pinned revision | SHA-256 |
|---|---|---|
| readme.md | README.md | 1eac2fab8c8230c4bec9dc505db84a97cfc8243dfbd7757d9312fecdf98b58c0 |
| mechanical.csv | SDI12-Analog-Mux%20BOM%20-%20Mechanical.csv | ddc389f1995f3b4a394dd93636721608b9da937bccaa38f9b183d76e9c025d2e |
| bom.csv | production/bom.csv | a7cb430affd9fffc8cf8b2fd923a6b83a50aeb6e4e52cd6bb69c9cca49d7f23a |
| enclosure.stl | CAD/enclosure/Cover.stl | 71dd663a357666a29e18027f93eea8291018ac791d397682d0f615a648154060 |
| review.md | docs/design-review-2026-09-06/README.md | de8c61f58602f0c4b21a29ad15876966ba9964713f19cd3d95999e421a096c7c |
| drc.rpt | docs/design-review-2026-09-06/gorgon-drc.rpt | 4fa7ea019476fba5269a63e6e47acc2c5aed3af980665159d929271775319430 |
| erc.rpt | docs/design-review-2026-09-06/gorgon-erc.rpt | dbf2b2ef7f82f74183f863990ee556b61072845c0c94d7b50c12f4aa19e629e0 |

Use the corresponding `https://raw.githubusercontent.com/RTGS-Lab/Project-Gorgon-Hardware/c0785d022d151d660c4fcaf5caaab4ece1cc90fd/<path>` URLs. Verify all seven digests before running this manifest construction script from the trusted directory of downloaded files (first argument is the absolute DesignReady checkout path).

```python
import hashlib,json,struct,subprocess,sys
from pathlib import Path
d=Path.cwd()
repo=Path(sys.argv[1])
rev='c0785d022d151d660c4fcaf5caaab4ece1cc90fd'
old='8b84860ecc22e27c8c2fa7a2cfa7f66302e375bf'
paths={'readme.md':'README.md','mechanical.csv':'SDI12-Analog-Mux%20BOM%20-%20Mechanical.csv','bom.csv':'production/bom.csv','enclosure.stl':'CAD/enclosure/Cover.stl','review.md':'docs/design-review-2026-09-06/README.md','drc.rpt':'docs/design-review-2026-09-06/gorgon-drc.rpt','erc.rpt':'docs/design-review-2026-09-06/gorgon-erc.rpt'}
digests={p:hashlib.sha256((d/p).read_bytes()).hexdigest() for p in paths}
mesh=(d/'enclosure.stl').read_bytes()
assert len(mesh)==84+50*struct.unpack_from('<I',mesh,80)[0]
assert 'Found 148 DRC violations' in (d/'drc.rpt').read_text()
assert 'ERC messages: 157  Errors 28  Warnings 129' in (d/'erc.rpt').read_text()
assert old in (d/'review.md').read_text()
def req(i,desc,method='review'):
    return dict(id=i,description=desc,required=True,method=method)
def ev(i,rid,files,revision=rev,outcome='pass',method='review'):
    return dict(id=i,requirement_id=rid,revision=revision,method=method,outcome=outcome,
      reference='; '.join('https://github.com/RTGS-Lab/Project-Gorgon-Hardware/blob/'+rev+'/'+paths[p] for p in files),
      artifacts=[dict(path=p,sha256=digests[p]) for p in files])
m=dict(project='Independent Gorgon document audit',revision=rev,
 requirements=[req('bom','BOM files exist'),req('cad','Cover STL file structure'),req('doc','Design and handoff documentation'),req('drc','Clean current DRC','test'),req('erc','Clean current ERC','test'),req('bench','Current physical qualification','test')],
 evidence=[ev('e-bom','bom',['mechanical.csv','bom.csv']),ev('e-cad','cad',['enclosure.stl']),ev('e-doc','doc',['readme.md','review.md']),ev('e-drc-old','drc',['drc.rpt'],old,'fail','test'),ev('e-erc-old','erc',['erc.rpt'],old,'fail','test')],
 materials=[],processes=[],risks=[dict(id='qualification',description='Historical unresolved findings and unestablished qualification',owner='Not established in curator audit',severity='high',status='open')],
 checklist=[dict(id='qualification',item='Current qualification and release',complete=False)],signoff=dict(status='pending',revision=rev))
def run(label,manifest,expected):
    p=subprocess.run([sys.executable,str(repo/'designready.py'),'-','--artifact-root',str(d)],input=json.dumps(manifest),text=True,capture_output=True)
    r=json.loads(p.stdout)
    assert p.returncode==1
    assert tuple(r[k] for k in ('requirements_verified','requirements_required','blockers','warnings'))==expected
    print(label, r['status'], expected, r['artifact_verification']['evidence'])
run('current',m,(3,6,8,2))
run('historical',m|{'revision':old,'signoff':dict(status='pending',revision=old)},(0,6,13,3))
m['evidence'][1]['artifacts'][0]['sha256']='0'*64
run('wrong expected digest',m,(2,6,10,2))
```

The SHA check binds file bytes only. It does not prove design validity or authorize release. No upstream file is copied into this repository or modified.

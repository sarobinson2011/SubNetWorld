"""Deterministic source distribution including the pinned upstream verifier."""
import hashlib, sys, io, zipfile
from pathlib import Path

root=Path(__file__).resolve().parent
names='README.md WORLD.md baseline.json branch.json evidence.py model.py world.py test_model.py offline.py build.py'.split()
def sha(b):return hashlib.sha256(b).hexdigest()
def build(kit):
    files={n:(root/n).read_bytes() for n in names}
    if sha(kit)!='e1adfdeb85af2755fb67d7d29d6551c29f5c35e056dee1cc6ce2b47fce08f9ce':raise ValueError('wrong Fabric package')
    if sha(files['WORLD.md'])!='4849eea1249c7eda031fdcc8acee1d6ae08989131e22f0f53375739caa27d950':raise ValueError('matrix mismatch')
    files['SubNetFabric-0.1.0-rc2.zip']=kit
    files['SHA256SUMS']=''.join(sha(data)+'  '+key+'\n' for key,data in sorted(files.items())).encode()
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        for k,v in sorted(files.items()):
            item=zipfile.ZipInfo(k)
            item.create_system=3
            item.external_attr=0o100600<<16
            z.writestr(item,v)
    return out.getvalue()
if __name__=='__main__':
    data=build(Path(sys.argv[1]).read_bytes())
    with Path(sys.argv[2]).open('xb') as out:out.write(data)
    print(sha(data),sys.argv[2])

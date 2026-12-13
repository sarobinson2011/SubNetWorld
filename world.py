"""SubNetWorld, profile World-001. Each run has a fresh process and state."""
import argparse, os, sys, subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from evidence import verify,check,encode,sha
from model import parse,simulate

HERE=Path(__file__).resolve().parent
NAMES=['World-001','World-002','World-003']
def execute(package,history,definition,target):
    check(not target.exists(),'output exists')
    config=parse(definition.read_bytes())
    phases=verify(package,history)
    ticks,metrics=simulate(config,phases)
    check(len(ticks)==101 and ticks[0]['queue']==ticks[-1]['queue']==[],'uncollapsed world')
    records={'definition.json':encode(config),'phases.json':encode(phases),
             'ticks.jsonl':b''.join(map(encode,ticks)),'metrics.json':encode(metrics)}
    target.mkdir(mode=0o700)
    for name,data in records.items():
        with (target/name).open('xb') as f:f.write(data)

def batch(package,history,root):
    check(not root.exists() and not root.is_symlink(),'use a fresh output path')
    root.mkdir(mode=0o700)
    for i,name in enumerate(NAMES):
        profile=HERE/('branch.json' if i==2 else 'baseline.json')
        subprocess.run([sys.executable,'-IB',Path(__file__).resolve(),'run',package,history,profile,root/name],check=True)
    a,b,c=[root/n for n in NAMES]
    files={p.relative_to(root).as_posix():sha(p.read_bytes()) for p in root.glob('*/*')}
    check(all(p.read_bytes()==(b/p.name).read_bytes() for p in a.iterdir()),'repeat diverged')
    check((c/'phases.json').read_bytes()==(a/'phases.json').read_bytes(),'branch history changed')
    left,right=(parse((d/'definition.json').read_bytes()) for d in (a,c))
    diff={k:[v,right[k]] for k,v in left.items() if v!=right[k]}
    check(diff=={'service_budget':[2,3]},'branch drift')
    receipt=encode(dict(schema='world-batch/1',execution=NAMES,branch_delta=diff,repeat_equal=True,files=files))
    (root/'receipt.json').write_bytes(receipt)
    files['receipt.json']=sha(receipt)
    (root/'SHA256SUMS').write_bytes(''.join(files[k]+'  '+k+'\n' for k in sorted(files)).encode())

if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(required=True,dest='cmd')
    for name in ['run','batch']:
        cli=sub.add_parser(name)
        cli.add_argument('fabric_zip',type=Path)
        cli.add_argument('history',type=Path)
        if name=='run':cli.add_argument('definition',type=Path)
        cli.add_argument('output',type=Path)
    args=p.parse_args()
    try:
        if args.cmd=='batch':batch(args.fabric_zip,args.history,args.output)
        else:execute(args.fabric_zip,args.history,args.definition,args.output)
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        sys.exit(str(exc))

"""Verify the pinned Fabric history before permitting any logical execution."""
import hashlib, json, subprocess, sys, tempfile, zipfile, tarfile, io
from pathlib import Path

ZIP='e1adfdeb85af2755fb67d7d29d6551c29f5c35e056dee1cc6ce2b47fce08f9ce'
RAW='8d906aac760f73f2a5230b098e50038c8ffe7efaf002cdeeede9169e847021cb'
APP='ee729629d33c7849baca18800fed4ca9b561c4b99f39f9367aa80f566fa1ab69'
def check(ok,why):
    if not ok: raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def encode(obj):return (json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def extract(history, verified):
    with tarfile.open(fileobj=io.BytesIO(history),mode='r:gz') as arc:
        def data(k):return arc.extractfile(k).read()
        members={k:sha(data(k)) for k in ('host.json','events.jsonl','fabric/link.jsonl','inventories/initial.json','inventories/after-removal.json','inventories/replacement.json')}
        events=list(map(json.loads,data('events.jsonl').splitlines()))
        link=list(map(json.loads,data('fabric/link.jsonl').splitlines()))
        host=json.loads(data('host.json'))
        check(json.loads(data('status.json'))['result']=='PASS' and host['restored'] and not host['residuals'],'unqualified history')
        boots=host['boots']
        check(len(set(boots.values()))==3 and verified['survivor']['boot_id']==boots['02'],'client continuity')
        phases={}
        for window,(name,inventory,event,refs,peer) in zip(verified['timeline'],[
                ('initial','initial',21,[32,34],'01'),('gap','after-removal',49,[54,60],None),
                ('replacement','replacement',61,[92,94],'03')],strict=True):
            check(window['phase']==name and events[event-1]['phase']==inventory,'phase order')
            thing='inventories/'+inventory+'.json'
            tx=window['transactions']['request' if peer else 'gap']
            a,b=(link[n-1] for n in refs)
            check(b['tx']==tx and b['slot']=='02' and b['job_id']==host['job_id']==verified['job_id'],'misbound transaction')
            x,y=map(lambda r:json.loads(r['stdout']),(a,b))
            if peer:
                check(a['op']=='record' and a['tx']==tx and a['slot']==peer and b['op']=='receive'
                      and x['response']==y['response'] and y['response'].startswith('HTTP/1.1 200 OK')
                      and boots[peer] in y['response'],'service response')
            else:
                check(events[45]['event']=='host.removed' and events[45]['slot']=='01' and events[52]['event']=='host.launch'
                      and events[52]['slot']=='03' and a['op']=='absent' and not x['provider_present'] and b['op']=='timeout'
                      and y['outcome']=='timeout' and events[48]['monotonic_ns'] < b['ended_ns'] < events[52]['monotonic_ns'],'absent interval')
            item=dict(phase=name,job=host['job_id'],client=boots['02'],provider=boots.get(peer),transaction=tx,
                      available=bool(peer),inventory=thing,events=[event] if peer else [46,49,53],link=refs,
                      members={k:v for k,v in members.items() if not k.startswith('inventories/') or k==thing})
            phases[name]=dict(item,sha256=sha(encode(item)))
        return phases

def verify(package,source):
    raw=Path(source).read_bytes()
    check(sha(raw)==RAW,'wrong Fabric return')
    kit=Path(package).read_bytes()
    check(sha(kit)==ZIP,'wrong Fabric package')
    with zipfile.ZipFile(io.BytesIO(kit)) as z:
        for line in z.read('SHA256SUMS').decode().splitlines():
            digest,name=line.split('  ')
            check(sha(z.read(name))==digest,'manifest '+name)
        app=z.read('SubNetFabric.pyz')
    check(sha(app)==APP,'executable mismatch')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'SubNetFabric.pyz'
        p.write_bytes(app)
        archive=Path(tmp)/'history.tar.gz'
        archive.write_bytes(raw)
        result=subprocess.check_output([sys.executable,'-IB',p,'review',archive,RAW],cwd=tmp,timeout=180)
    return extract(raw,json.loads(result)['fabric'])

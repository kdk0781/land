"""Create a read-only APT INSIGHT index from the verified published snapshots.
Generated index lives only in the Pages artifact, never in the collection cache.
"""
import argparse, collections, hashlib, json
from pathlib import Path
from district_rules import districts_for

ROOT=Path(__file__).resolve().parent
def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
def sha(data):return hashlib.sha256(data).hexdigest()
def put(output,name,obj):
    data=encode(obj); digest=sha(data)[:16]; filename=f'{name}-{digest}.json'
    (output/filename).write_bytes(data)
    return filename
def key(region,dong,apt,address):
    # Same address/name matching as the published rent join. Unknown addresses
    # must not merge with known addresses or claim independently collected rent.
    return tuple([*region,dong,apt,address or ''])
def build(root,output):
    output.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('schema')!=2 or not manifest.get('months'):raise ValueError('manifest schema')
    units={}; months=[]
    def unit(k):
        if k not in units:
            units[k]={'id':sha(encode(k))[:24],'identity':list(k),'sales':[],'rents':[]}
        return units[k]
    for m in sorted(manifest['months'],key=lambda x:x['month']):
        ym=m['month']; raw=(root/'data'/f'{ym}.json').read_bytes()
        if sha(raw)[:16]!=m['hash']:raise ValueError(f'{ym}: manifest hash mismatch')
        obj=json.loads(raw);rows=obj['rows']
        if obj['month']!=ym or obj['source']!=m['source'] or len(rows)!=m['count']:raise ValueError(f'{ym}: snapshot mismatch')
        for r in rows:
            # 0=normal, 1=cancelled, 2=unknown; keep matching contract rows
            u=unit(key(r[:2],r[2],r[3],r[13]))
            u['sales'].append([ym,r[7],round(r[4],2),r[8],r[5],2 if r[10] is None else int(r[10]),r[11]])
        c=m.get('coverage') or {};i=m.get('integrity') or {}
        n=c.get('expected'); verified=i.get('expected')
        months.append([ym,obj['source'],bool(n and c.get('fresh')==n and not c.get('failed') and verified==n and i.get('tradeVerified')==n),bool(n and c.get('rentFresh')==n and not c.get('rentFailed') and verified==n and i.get('rentVerified')==n),m['hash']])
        if obj['source']!='molit':continue
        districts=districts_for(ym,root)
        pending=set(c.get('pendingRent',[]))|set(i.get('pendingRent',[]))
        # Independent jeonse counts: never repeat rent figures per sale row.
        for code,p in obj.get('districtSlices',{}).items():
            if code not in districts or code in pending or not p.get('rentAt') or p.get('rentPending'):continue
            for dong,apt,address,area,deposit,count in p.get('rentStats',[]):
                if address and count>0 and deposit>0:
                    unit(key(districts[code],dong,apt,address))['rents'].append([ym,round(area,2),deposit,count])
    # 1024 small detail buckets, content-addressed so changed batches alone
    # invalidate client cache; the catalog is the single current pointer.
    buckets=collections.defaultdict(dict); catalog=[]
    for k,u in units.items():
        ident=u['id'];bucket=f'{int(ident[:3],16)//4:03x}'  # 1024 possible buckets
        if ident in buckets[bucket]:raise ValueError('identity hash collision')
        u['sales'].sort();u['rents'].sort()
        areas=sorted({x[2] for x in u['sales']}|{x[1] for x in u['rents']})
        catalog.append([ident,*k,len(u['sales']),sum(x[3] for x in u['rents']),areas])
        buckets[bucket][ident]={'sales':u['sales'],'rents':u['rents']}
    paths={b:put(output,'detail-'+b,{'schema':1,'units':entries}) for b,entries in sorted(buckets.items())}
    catalog.sort(key=lambda x:tuple(x[1:6])); payload={'schema':1,'months':months,'total':len(catalog),'entries':catalog,'buckets':paths}
    # Pointer written only after all detail buckets are complete.
    temp=output/'catalog.tmp';temp.write_bytes(encode(payload));temp.replace(output/'catalog.json')
    print(f'APT INSIGHT: {len(catalog):,} complexes / {len(paths):,} detail shards / {sum(p.stat().st_size for p in output.glob("*.json")):,} bytes')
    return payload
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=ROOT);p.add_argument('--output',type=Path,required=True);a=p.parse_args();build(a.root,a.output)

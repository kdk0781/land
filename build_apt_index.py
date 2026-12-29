"""Create a read-only APT INSIGHT index from the verified published snapshots.
Generated index lives only in the Pages artifact, never in the collection cache.
"""
import argparse, collections, hashlib, json, math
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
def normalized_area(value):
    """The original snapshot remains immutable; only index-compatible areas pass."""
    if type(value) not in (int,float):return None,'not_numeric'
    if isinstance(value,float) and not math.isfinite(value):return None,'not_finite'
    if value<=0:return None,'non_positive'
    if value>=10000:return None,'out_of_range'
    rounded=round(value,2)
    if not 0<rounded<10000:return None,'rounding_out_of_range'
    return rounded,None

def build(root,output):
    output.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('schema')!=2 or not manifest.get('months'):raise ValueError('manifest schema')
    units={}; months=[]; ledger=[]
    def unit(k):
        if k not in units:
            units[k]={'id':sha(encode(k))[:24],'identity':list(k),'sales':[],'rents':[]}
        return units[k]
    for m in sorted(manifest['months'],key=lambda x:x['month']):
        ym=m['month']; raw=(root/'data'/f'{ym}.json').read_bytes()
        if sha(raw)[:16]!=m['hash']:raise ValueError(f'{ym}: manifest hash mismatch')
        obj=json.loads(raw);rows=obj['rows']
        if obj['month']!=ym or obj['source']!=m['source'] or len(rows)!=m['count']:raise ValueError(f'{ym}: snapshot mismatch')
        counts={'month':ym,'salesInput':len(rows),'salesIndexed':0,'salesExcluded':0,
                'rentInput':0,'rentIndexed':0,'rentExcluded':0,'rentExcludedGroups':0,
                'saleReasons':{},'rentReasons':{}}
        ledger.append(counts)
        for r in rows:
            area,reason=normalized_area(r[4])
            if reason:
                counts['salesExcluded']+=1
                counts['saleReasons'][reason]=counts['saleReasons'].get(reason,0)+1
                continue
            counts['salesIndexed']+=1
            # 0=normal, 1=cancelled, 2=unknown; keep matching contract rows
            u=unit(key(r[:2],r[2],r[3],r[13]))
            u['sales'].append([ym,r[7],area,r[8],r[5],2 if r[10] is None else int(r[10]),r[11]])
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
                    counts['rentInput']+=count
                    area,reason=normalized_area(area)
                    if reason:
                        counts['rentExcluded']+=count
                        counts['rentExcludedGroups']+=1
                        counts['rentReasons'][reason]=counts['rentReasons'].get(reason,0)+count
                        continue
                    counts['rentIndexed']+=count
                    unit(key(districts[code],dong,apt,address))['rents'].append([ym,area,deposit,count])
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
    numeric=('salesInput','salesIndexed','salesExcluded','rentInput','rentIndexed','rentExcluded','rentExcludedGroups')
    totals={k:sum(m[k] for m in ledger) for k in numeric}
    audit={'schema':1,'months':ledger,'totals':totals}
    print('DATA SANITIZER:',json.dumps(totals,ensure_ascii=False),flush=True)
    for m in ledger:
        if m['salesExcluded'] or m['rentExcluded']:
            print('면적 분석 제외:',json.dumps(m,ensure_ascii=False),flush=True)
    catalog.sort(key=lambda x:tuple(x[1:6])); payload={'schema':1,'months':months,'total':len(catalog),'entries':catalog,'buckets':paths,'sanitization':audit}
    # Pointer written only after all detail buckets are complete.
    temp=output/'catalog.tmp';temp.write_bytes(encode(payload));temp.replace(output/'catalog.json')
    print(f'APT INSIGHT: {len(catalog):,} complexes / {len(paths):,} detail shards / {sum(p.stat().st_size for p in output.glob("*.json")):,} bytes')
    return payload
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=ROOT);p.add_argument('--output',type=Path,required=True);a=p.parse_args();build(a.root,a.output)

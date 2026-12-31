"""Read-only regional SMART MATCH index. Preserve existing full index for compatibility."""
import hashlib,json,re
from collections import defaultdict
from pathlib import Path
DIRECTORY='apt-index/match-regions.json'
REGION=re.compile(r'apt-index/match-region-[0-9a-f]{16}\.json')
def enc(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def record(b):return {'sha256':sha(b),'bytes':len(b)}
def check(ok,msg='지역 추천 인덱스 불일치'):
    if not ok:raise ValueError(msg)
def dump(root,path,raw):
    p=root/path;tmp=p.with_suffix('.tmp');tmp.write_bytes(raw);tmp.replace(p)
def build(root,c,m):
    grouped=defaultdict(list)
    for e,r in zip(c['entries'],m['entries']):
        check(e[0]==r[0]);grouped[e[1]].append((e,r))
    entries=[]
    for sido,pairs in sorted(grouped.items()):
        cat=[e for e,r in pairs];stats=[r for e,r in pairs]
        # Each shard has only necessary detail-bucket references; no full catalog download.
        buckets={b:c['buckets'][b] for b in sorted({f'{int(e[0][:3],16)//4:03x}' for e in cat})}
        obj={'schema':1,'sido':sido,'catalogSha':m['catalogSha'],'manifestSha':m['manifestSha'],'windows':m['windows'],'months':c['months'],'entries':cat,'matches':stats,'buckets':buckets}
        raw=enc(obj);p='apt-index/match-region-'+sha(raw)[:16]+'.json';dump(root,p,raw)
        entries.append({'sido':sido,'districts':sorted({e[2] for e in cat}),'total':len(cat),'path':p,**record(raw)})
    d={'schema':1,'catalogSha':m['catalogSha'],'manifestSha':m['manifestSha'],'total':c['total'],'months':c['months'],'windows':m['windows'],'regions':entries}
    dump(root,DIRECTORY,enc(d))
    validate(d,lambda p:(root/p).read_bytes(),c,m)
    print(f'SMART MATCH REGION: {len(entries)} regions / {len(enc(d)):,} directory bytes; {sum(e["bytes"] for e in entries):,} regional bytes')
    return [DIRECTORY]+[r['path'] for r in entries]
def validate(d,get,c,m):
    check(isinstance(d,dict) and d.get('schema')==1 and d.get('catalogSha')==m['catalogSha'] and d.get('manifestSha')==m['manifestSha'] and d.get('months')==c['months'] and d.get('windows')==m['windows'] and d.get('total')==c['total'])
    group=defaultdict(list)
    for e,r in zip(c['entries'],m['entries']):group[e[1]].append((e,r))
    rows=d.get('regions');check(isinstance(rows,list) and len(rows)==len(group))
    seen=set()
    for row in rows:
        sido=row['sido'];check(sido in group and sido not in seen);seen.add(sido)
        p=row['path'];check(bool(REGION.fullmatch(p)));raw=get(p);check(record(raw)=={k:row[k] for k in ('sha256','bytes')} and sha(raw)[:16] in p,'지역 파일 해시 오류')
        obj=json.loads(raw);pairs=group[sido];es=[e for e,r in pairs];rs=[r for e,r in pairs]
        check(row['total']==len(es) and row['districts']==sorted({e[2] for e in es}))
        check(obj=={'schema':1,'sido':sido,'catalogSha':m['catalogSha'],'manifestSha':m['manifestSha'],'windows':m['windows'],'months':c['months'],'entries':es,'matches':rs,'buckets':{b:c['buckets'][b] for b in sorted({f'{int(e[0][:3],16)//4:03x}' for e in es})}})
    return d

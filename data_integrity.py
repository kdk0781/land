"""Audit evidence tied to saved district snapshots; never infer validity from HTTP success."""
import hashlib,json
from collections import defaultdict
VERSION=1
def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def trade_hash(rows):
    return digest(sorted(([ *r[:9], *r[10:14] ] for r in rows),key=lambda r:json.dumps(r,ensure_ascii=False)))
def raw_hash(rows):
    return digest(sorted(digest(r) for r in rows)) # preserve true multiplicity
def rent_hash(stats):
    return digest(sorted(stats))
def evidence(kind,part,code,ym):
    ev=part.get(kind+'Audit',{})
    if not isinstance(ev,dict) or ev.get('version')!=VERSION or ev.get('code')!=code or ev.get('month')!=ym or not part.get(kind+'At') or part.get(kind+'Pending') or ev.get('checkedAt')!=part.get(kind+'At'):
        return False
    if ev.get('queryCode') not in (code,ALIASES.get(code,code)):return False
    if code in ALIASES and ym>=202607 and ev.get('queryCode')!=ALIASES[code]:return False
    total=ev.get('apiTotal')
    if type(total)!=int or total<0 or not ev.get('rawHash') or (total==0 and not ev.get('repeatConfirmed')):return False
    if kind=='trade':
        return total==len(part.get('rows',[])) and ev.get('storedHash')==trade_hash(part['rows'])
    stats=part.get('rentStats')
    if not isinstance(stats,list):return False
    stored=sum(r[5] for r in stats)
    values=[ev.get(k) for k in ('jeonse','monthlyRent','unmatchedAddress','stored')]
    if any(type(x)!=int or x<0 for x in values):return False
    jeonse,monthly,unmatched,count=values
    # Validate the actual published sale-to-rent join, not just the independent stats hash.
    lookup={tuple(r[:4]):r[4:] for r in stats}
    linked=all([r[9],r[14]]==(lookup.get((r[2],r[3],r[13],round(r[4],2)),[0,0]) if r[13] else [0,0]) for r in part.get('rows',[]))
    return linked and total==jeonse+monthly and jeonse==stored+unmatched and stored==count and ev.get('storedHash')==rent_hash(stats)
def report(district,parts,ym,details=True):
    grouped=defaultdict(list)
    for code,area in district.items():grouped[area[0]].append(code)
    pending={'trade':set(),'rent':set()};zero={'trade':[],'rent':[]}
    issues=[]
    valid={kind:{c:evidence(kind,parts.get(c,{}),c,ym) and (kind!='trade' or all(r[:2]==list(district[c]) for r in parts.get(c,{}).get('rows',[]))) for c in district} for kind in pending}
    for kind in pending:
        for code,area in district.items():
            p=parts.get(code,{})
            if not valid[kind][code]:
                pending[kind].add(code)
                if details:issues.append({'code':code,'region':' '.join(area),'service':kind,'reason':'수집 실패/미확인' if not p.get(kind+'At') or p.get(kind+'Pending') else 'API 원본 대조 필요'})
        for province,codes in grouped.items():
            if not all(parts.get(c,{}).get(kind+'At') for c in codes):continue
            # Rent only: use raw jeonse count if available, otherwise saved independent groups.
            counts=[len(parts[c].get('rows',[])) if kind=='trade' else parts[c].get('rentAudit',{}).get('jeonse',sum(r[5] for r in parts[c].get('rentStats',[]))) for c in codes]
            if sum(counts)==0:
                zero[kind].append(province);pending[kind].update(codes)
                if details:issues.append({'region':province,'service':kind,'reason':'시·도 전체 0건 — 실제 누락 여부 확인 필요','districts':len(codes)})
    n=len(district)
    out={'version':VERSION,'month':ym,'expected':n,'tradeVerified':n-len(pending['trade']),'rentVerified':n-len(pending['rent']),
         'pendingTrade':sorted(pending['trade']),'pendingRent':sorted(pending['rent']),
         'zeroTradeProvinces':sorted(zero['trade']),'zeroRentProvinces':sorted(zero['rent']),
         'state':'verified' if not any(pending.values()) else 'pending'}
    for kind in ('trade','rent'):
        out[kind+'ApiTotal']=sum(p.get(kind+'Audit',{}).get('apiTotal',0) for c,p in parts.items() if c in district and valid[kind][c])
    out['jeonseContracts']=sum(p['rentAudit']['jeonse'] for c,p in parts.items() if c in district and valid['rent'][c])
    out['unmatchedAddress']=sum(p['rentAudit']['unmatchedAddress'] for c,p in parts.items() if c in district and valid['rent'][c])
    if details:out['issues']=issues
    return out
def from_snapshot(obj,district):
    if not obj or obj.get('source')!='molit':return report(district,{},obj.get('month') if obj else None)
    parts={code:{**meta,'rows':obj['rows'][meta['start']:meta['start']+meta['count']]} for code,meta in obj.get('districtSlices',{}).items()}
    return report(district,parts,obj['month'],details=False)

# 2026-07-01 Jeonnam-Gwangju merger. Keep stable historic slice IDs / labels
# for cross-month regional comparison; query the current MOLIT code instead.
# MOIS notice 127039; 27 legal district codes listed in national legal-dong index.
ALIASES={
 '29110':'12210','29140':'12240','29155':'12270','29170':'12300','29200':'12330',
 '46110':'12110','46130':'12130','46150':'12150','46170':'12170','46230':'12190',
 '46710':'12710','46720':'12720','46730':'12730','46770':'12740','46780':'12750',
 '46790':'12760','46800':'12770','46810':'12780','46820':'12790','46830':'12800',
 '46840':'12810','46860':'12820','46870':'12830','46880':'12840','46900':'12850',
 '46910':'12860','46920':'12870'
}

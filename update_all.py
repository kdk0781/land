"""Build and validate the monthly RealDash dataset manifest (no network needed)."""
import csv, hashlib, json, math, os, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
FIELDS=['sido','sg','dong','apt','area','floor','ym','day','price','jPrice','cancel','kind','aptId','jibun','rentCount']
def write_json(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')
    os.replace(tmp,path)
def validate_month(obj,ym):
    if obj.get('schema')!=2 or obj.get('month')!=ym or obj.get('source') not in ('legacy','molit'):
        raise ValueError(f'{ym}: 잘못된 데이터 형식')
    rows=obj['rows']
    if not rows and not (obj.get('source')=='molit' and obj.get('repairVersion')==2): raise ValueError(f'{ym}: 데이터 없음')
    for r in rows:
        if len(r)!=len(FIELDS) or r[6]!=ym or not all(isinstance(r[i],str) for i in (0,1,2,3,11,12,13)):
            raise ValueError(f'{ym}: 잘못된 행')
        if not r[0] or not r[1] or not r[3] or not all(isinstance(r[i],(int,float)) and math.isfinite(r[i]) for i in (4,5,6,7,8,9,14)) or r[4]<=0 or r[8]<=0 or r[9]<0 or r[14]<0 or r[10] not in (None,True,False):
            raise ValueError(f'{ym}: 유효하지 않은 값')
        date(ym//100,ym%100,int(r[7]))
    if obj['source']=='molit' and ((not obj.get('fetchedAt') and not (obj.get('repairVersion')==2 and not rows and obj.get('coverage',{}).get('available')==0)) or obj.get('districtCount',0)<200):
        raise ValueError(f'{ym}: 수집 메타데이터 누락')
    first=obj.get('firstSeen')
    if first is not None and (len(first)!=len(rows) or any(x is not None and (not isinstance(x,int) or x<20000101 or x>20991231) for x in first)):
        raise ValueError(f'{ym}: 최초확인일 불일치')
    if 'districtSlices' in obj:
        cursor=0
        for code,m in sorted(obj['districtSlices'].items()):
            if m['start']!=cursor or m['count']<0:raise ValueError(f'{ym}: 지역 경계 불일치')
            cursor+=m['count']
        if cursor!=len(rows):raise ValueError(f'{ym}: 지역별 건수 불일치')
    if obj.get('repairVersion') in (1,2):
        c=obj.get('coverage',{});expected=obj.get('districtCount')
        if c.get('expected')!=expected or not isinstance(expected,int) or expected<=0:
            raise ValueError(f'{ym}: 복구 대상 지역 수 불일치')
        slices=obj.get('districtSlices',{})
        codes=obj.get('districtCodes')
        if obj.get('repairVersion')==2:
            if not isinstance(codes,list) or len(codes)!=expected or any(not isinstance(x,str) for x in codes) or len(set(codes))!=expected:
                raise ValueError(f'{ym}: 대상 지역 코드 불일치')
        for kind,avail,fresh,failed,pending in [('trade','available','fresh','failed','pendingTrade'),('rent','rentAvailable','rentFresh','rentFailed','pendingRent')]:
            ids=c.get(pending)
            if not isinstance(ids,list) or len(ids)!=len(set(ids)) or any(not isinstance(x,str) for x in ids):
                raise ValueError(f'{ym}: 복구 대상 코드 오류')
            if not all(isinstance(c.get(k),int) and 0<=c[k]<=expected for k in (avail,fresh,failed)):
                raise ValueError(f'{ym}: 복구 범위 오류')
            if c[failed]!=len(ids) or c[fresh]+c[failed]!=expected or c[fresh]>c[avail]:
                raise ValueError(f'{ym}: 복구 집계 불일치')
            if obj.get('repairVersion')==2:
                actual_available=sum(bool(slices.get(code,{}).get(kind+'At')) for code in codes)
                actual_pending={code for code in codes if not slices.get(code,{}).get(kind+'At') or slices.get(code,{}).get(kind+'Pending')}
                if actual_available!=c[avail] or actual_pending!=set(ids):
                    raise ValueError(f'{ym}: 실제 지역별 상태와 수집률 불일치')
            for code in ids:
                a=slices.get(code,{})
                if a.get(kind+'At') and not a.get(kind+'Pending'):
                    raise ValueError(f'{ym}: 미해결 플래그 불일치')
        for meta in slices.values():
            if not isinstance(meta.get('rentStats',[]),list):raise ValueError(f'{ym}: 전세 집계 형식')
            keys=set()
            for r in meta.get('rentStats',[]):
                if not isinstance(r,list) or len(r)!=6 or not all(isinstance(x,str) and x for x in r[:3]) or not all(isinstance(x,(int,float)) and math.isfinite(x) and x>0 for x in r[3:]) or not isinstance(r[5],int):
                    raise ValueError(f'{ym}: 전세 집계 값 오류')
                k=tuple(r[:4])
                if k in keys:raise ValueError(f'{ym}: 전세 집계 중복')
                keys.add(k)
    return rows
def migrate_legacy():
    path=ROOT/'apt_trade_data.csv'
    if not path.exists(): return
    grouped=defaultdict(list)
    with path.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            ym=int(r['계약년월']); p=float(r['거래금액_n']); area=float(r['전용면적'])
            if not (p>0 and area>0): continue
            grouped[ym].append([r['sido'],r['sigungu'],r['dong'],r['아파트'],area,int(float(r['층'])),ym,int(r['계약일']),int(round(p)),max(0,round(float(r['jeonsePrice'] or 0))),None,'','','',0])
    for ym,rows in grouped.items():
        target=DATA/f'{ym}.json'
        if target.exists(): continue
        obj={'schema':2,'month':ym,'source':'legacy','fetchedAt':None,'rows':rows}
        validate_month(obj,ym);write_json(target,obj)
def freshness_metadata(obj,codes):
    """Independent successful collection timestamps, not attempt timestamps."""
    out={}
    for kind in ('trade','rent'):
        values=[]
        for code in codes:
            part=obj.get('districtSlices',{}).get(code,{})
            try:
                dt=datetime.fromisoformat(part.get(kind+'At') or '')
                if dt.tzinfo is not None:values.append(dt)
            except (ValueError,TypeError):pass
        out[kind]={'known':len(values),'oldest':min(values).isoformat() if values else None,
                   'latest':max(values).isoformat() if values else None}
    return out
def build_manifest():
    months=[]
    for p in sorted(DATA.glob('??????.json')):
        ym=int(p.stem);raw=p.read_bytes();obj=json.loads(raw);rows=validate_month(obj,ym)
        months.append({'month':ym,'file':f'data/{p.name}','hash':hashlib.sha256(raw).hexdigest()[:16],
            'source':obj['source'],'fetchedAt':obj.get('fetchedAt'),'count':len(rows),
            'activeCount':sum(r[10] is not True for r in rows),'latestDate':max((r[6]*100+r[7] for r in rows),default=None),
            'regions':sorted(set(r[0] for r in rows)),'coverage':obj.get('coverage'),'lastSeenDate':max((d for d in obj.get('firstSeen',[]) if d),default=None),**({'smartValidation':obj['smartValidation']} if obj.get('smartValidation') else {})})
    # Compute integrity from actual saved rows, never from a previous success flag.
    from data_integrity import from_snapshot
    from district_rules import districts_for
    start=202504
    current=int(datetime.now(timezone(timedelta(hours=9))).strftime('%Y%m'))
    by_month={m['month']:m for m in months}
    audit_total={'scopeStart':start,'scopeEnd':current,'months':0,'expected':0,'tradeVerified':0,'rentVerified':0,'publishedTrade':0,'publishedRent':0,'zeroTradeMonths':0,'zeroRentMonths':0,'unmatchedAddress':0,'jeonseContracts':0}
    if (ROOT/'districts.json').exists():
        ym=start
        while ym<=current:
            district=districts_for(ym,ROOT)
            m=by_month.get(ym);obj=None
            if m and m['source']=='molit':
                obj=json.loads((DATA/f'{ym}.json').read_text(encoding='utf-8'))
            audit=from_snapshot(obj,district)
            audit_total['months']+=1
            for k in ('expected','tradeVerified','rentVerified','unmatchedAddress','jeonseContracts'):audit_total[k]+=audit[k]
            if audit['zeroTradeProvinces']:audit_total['zeroTradeMonths']+=1
            if audit['zeroRentProvinces']:audit_total['zeroRentMonths']+=1
            if m:
                m['integrity']=audit
                if obj:
                    m['freshness']=freshness_metadata(obj,district)
                    c=obj.get('coverage') or {};audit_total['publishedTrade']+=c.get('fresh',0);audit_total['publishedRent']+=c.get('rentFresh',c.get('rentAvailable',0))
                else:
                    checkpoint=ROOT/'recovery_stage'/f'{ym}.json'
                    if checkpoint.exists():
                        st=json.loads(checkpoint.read_text(encoding='utf-8'))
                        m['integrityStaged']=from_snapshot(st,district)
            y,mo=divmod(ym,100);ym=(y+1)*100+1 if mo==12 else ym+1
    # Public coverage and unpublished recovery checkpoints are deliberately
    # separate. Never give a legacy month credit before atomic publication.
    from district_rules import districts_for
    for m in months:
        if m['source']!='legacy':continue
        ym=m['month']
        if (ROOT/'districts.json').exists():
            m['targetDistricts']=len(districts_for(ym,ROOT))
        checkpoint=ROOT/'recovery_stage'/f'{ym}.json'
        if checkpoint.exists():
            obj=json.loads(checkpoint.read_text(encoding='utf-8'));validate_month(obj,ym)
            c=obj['coverage']
            m['recoveryProgress']={k:c[k] for k in ('expected','fresh','rentFresh','failed','rentFailed')}
            if obj.get('smartValidation'):m['smartValidation']=obj['smartValidation']
    if not months: raise ValueError('월별 데이터 없음')
    manifest={'schema':2,'fields':FIELDS,'months':months,'lastApiUpdate':max((m['fetchedAt'] for m in months if m['fetchedAt']),default=None),'latestDate':max((m['latestDate'] for m in months if m['latestDate'] is not None),default=None),'total':sum(m['count'] for m in months)}
    if audit_total['expected']:
        audit_total['state']='verified' if audit_total['tradeVerified']==audit_total['rentVerified']==audit_total['expected'] else 'pending'
        manifest['integrity']=audit_total
    status=ROOT/'collection_status.json'
    if status.exists():
        st=json.loads(status.read_text(encoding='utf-8'));manifest['collection']={k:st.get(k) for k in ('attemptedAt','mode','state','savedMonths','message','recovery')}
    write_json(ROOT/'manifest.json',manifest);print(f"검증 완료: {len(months)}개월 / {manifest['total']:,}건")
    return manifest
if __name__=='__main__':
    try: migrate_legacy();build_manifest()
    except Exception as e: sys.exit(f'검증 오류: {e}')

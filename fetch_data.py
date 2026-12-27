"""MOLIT sale/rent API collector. A failed month never replaces its prior good snapshot."""
import argparse, concurrent.futures as cf, hashlib, json, os, sys, time
from collections import defaultdict
from datetime import datetime, date, timedelta, timezone
from urllib.parse import urlencode, unquote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree as ET
from update_all import ROOT, DATA, write_json, validate_month, migrate_legacy, build_manifest

KST=timezone(timedelta(hours=9))
ENDPOINTS={'trade':'https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev',
           'rent':'https://apis.data.go.kr/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent'}
WORKERS=5; PAGE_SIZE=1000
class ApiError(Exception): pass
def months_between(start,end):
    y,m=divmod(start,100)
    while y*100+m<=end:
        yield y*100+m
        m+=1
        if m==13: m=1;y+=1
def previous(ym):
    y,m=divmod(ym,100); return (y-1)*100+12 if m==1 else y*100+m-1
def districts_for(ym):
    d=json.loads((ROOT/'districts.json').read_text(encoding='utf-8'))
    if ym>=202602:
        d.pop('41590',None)
        for code in ('41591','41593','41595','41597'): d[code]=['경기도','화성시']
    if ym>=202607:
        for code in ('28110','28140','28260'): d.pop(code,None)
        for code,name in {'28125':'제물포구','28155':'영종구','28275':'서해구','28290':'검단구'}.items(): d[code]=['인천광역시',name]
    return d
def parse_page(raw):
    try:
        root=ET.fromstring(raw)
        for el in root.iter(): el.tag=el.tag.split('}')[-1]
    except ET.ParseError: raise ApiError('XML 파싱 실패') from None
    code=(root.findtext('.//resultCode') or root.findtext('.//returnReasonCode') or '').strip()
    if code not in ('00','000','0000','0'):
        if code in ('03','003'): return [],0
        raise ApiError('API resultCode='+ (code if code.isdigit() else 'unknown'))
    total=root.findtext('.//totalCount')
    if total is None or not total.strip().isdigit(): raise ApiError('totalCount 누락')
    items=[{c.tag:(c.text or '').strip() for c in item} for item in root.findall('.//item')]
    return items,int(total)
def request_page(kind,code,ym,page,key):
    url=ENDPOINTS[kind]+'?'+urlencode({'serviceKey':unquote(key),'LAWD_CD':code,'DEAL_YMD':ym,'pageNo':page,'numOfRows':PAGE_SIZE})
    for n in range(3):
        try:
            with urlopen(Request(url,headers={'Accept':'application/xml','User-Agent':'RealDash/2.0'}),timeout=35) as res:
                return parse_page(res.read(25*1024*1024))
        except HTTPError as e:
            msg=f'HTTP {e.code}'
            if e.code in (400,401,403): raise ApiError(msg) from None
        except ApiError as e:
            msg=str(e)
            if any(msg.endswith('='+c) for c in ('20','22','30','31','32','12')): raise ApiError(msg) from None
        except (URLError,TimeoutError,OSError): msg='네트워크 또는 타임아웃'
        if n<2: time.sleep(2**n)
    raise ApiError(msg)
def get_all(kind,code,ym,key,request=request_page):
    out=[];seen=set();page=1;expected=None
    while page<=100:
        rows,total=request(kind,code,ym,page,key)
        if expected is None: expected=total
        if total!=expected: raise ApiError('페이지 간 totalCount 변경')
        sig=hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        if rows and sig in seen: raise ApiError('반복 페이지 감지')
        seen.add(sig);out.extend(rows)
        if len(out)==total:return out
        if not rows or len(out)>total:raise ApiError('페이지 누락 또는 초과')
        page+=1
    raise ApiError('페이지 상한 초과')
def value(r,*keys,default=''):
    return next((str(r[k]).strip() for k in keys if r.get(k) not in (None,'')),default)
def num(v): return float(str(v).replace(',','').strip())
def identity(r):
    return (value(r,'umdNm','법정동'),value(r,'aptNm','아파트'),value(r,'jibun','지번'),round(num(value(r,'excluUseAr','전용면적')),2))
def collect_district(code,area,ym,key):
    t=get_all('trade',code,ym,key); rent=get_all('rent',code,ym,key)
    rent_map=defaultdict(list)
    for r in rent:
        if num(value(r,'monthlyRent','월세금액'))==0:
            dep=num(value(r,'deposit','보증금액'))
            if dep>0: rent_map[identity(r)].append(dep)
    rows=[]
    for r in t:
        dong,apt,jibun,sq=identity(r)
        if not dong or not apt or not jibun: # jibun may be withheld; preserve label but do not match ambiguous rent
            if not dong or not apt: raise ApiError('단지/법정동 누락')
        y=int(value(r,'dealYear','년'));m=int(value(r,'dealMonth','월'));day=int(value(r,'dealDay','일'))
        if y*100+m!=ym: raise ApiError('계약월 불일치')
        cancelled=bool(value(r,'cdealDay','해제사유발생일') or value(r,'cdealType') in ('O','Y','1','해제'))
        deps=rent_map.get((dong,apt,jibun,sq),[]) if jibun else []
        rows.append([*area,dong,apt,sq,int(num(value(r,'floor','층',default='0'))),ym,day,
                     round(num(value(r,'dealAmount','거래금액'))),round(sum(deps)/len(deps)) if deps else 0,
                     cancelled,value(r,'dealingGbn','거래유형'),value(r,'aptSeq'),jibun,len(deps)])
    return rows
def collect_month(ym,key):
    districts=districts_for(ym)
    # Fail quickly on invalid credentials/endpoint, including rent approval.
    get_all('trade','11110',ym,key);get_all('rent','11110',ym,key)
    rows=[];errors=[]
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        pending={ex.submit(collect_district,c,a,ym,key):c for c,a in districts.items()}
        for i,f in enumerate(cf.as_completed(pending),1):
            try: rows.extend(f.result())
            except Exception as e:
                errors.append(pending[f]);print(f'{ym} {pending[f]} 실패: {str(e) if isinstance(e,ApiError) else type(e).__name__}',flush=True)
            if i%50==0:print(f'{ym}: {i}/{len(districts)} 지역',flush=True)
    if errors: raise ApiError(f'{ym}: {len(errors)}개 지역 실패 — 기존 파일 유지')
    if not rows: raise ApiError(f'{ym}: 전국 매매 0건 — 기존 파일 유지')
    # Do not deduplicate indistinguishable real transactions; preserve API multiplicity.
    rows.sort(key=lambda r:(r[0],r[1],r[2],r[3],r[6],r[7],r[4],r[5],r[8],str(r[10]),r[12],r[13]))
    obj={'schema':2,'month':ym,'source':'molit','fetchedAt':datetime.now(KST).isoformat(timespec='seconds'),'districtCount':len(districts),'rows':rows}
    validate_month(obj,ym)
    old=DATA/f'{ym}.json'
    if old.exists():
        previous_data=json.loads(old.read_text(encoding='utf-8'))
        if previous_data.get('source')=='molit' and len(rows)<len(previous_data['rows'])*.8:
            raise ApiError(f'{ym}: 이전 건수 대비 20% 초과 급감 — 관리자 점검 필요')
    write_json(old,obj);print(f'{ym}: {len(rows):,}건 저장',flush=True)
def choose_months(current,start,end,backfill):
    if end and not start:raise ValueError('시작월을 입력하세요')
    if start:
        end=end or start
        if start>end or end>current or start<200601 or start%100 not in range(1,13) or end%100 not in range(1,13):raise ValueError('YYYYMM 범위를 확인하세요')
        result=list(months_between(start,end))
        if len(result)>3:raise ValueError('한 번에 최대 3개월 (API 할당량 보호)')
        return result
    result=[current,previous(current)]
    # Fill oldest missing month; April 2026 is partial in the original data.
    for ym in months_between(202604,previous(current)):
        if ym in result:continue
        p=DATA/f'{ym}.json'
        if not p.exists() or json.loads(p.read_text(encoding='utf-8')).get('source')!='molit':
            if backfill:result.append(ym);backfill-=1
            else:break
    if backfill and len(result)==2:
        result.append(previous(previous(current)))
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument('--from-month',type=int);p.add_argument('--to-month',type=int);p.add_argument('--backfill',type=int,default=1,choices=(0,1))
    a=p.parse_args();key=os.getenv('MOLIT_SERVICE_KEY','').strip()
    if not key:raise ApiError('MOLIT_SERVICE_KEY GitHub Secret을 설정하세요')
    migrate_legacy();current=int(datetime.now(KST).strftime('%Y%m'))
    selected=choose_months(current,a.from_month,a.to_month,a.backfill)
    print('수집 대상:',selected,flush=True)
    for ym in selected:collect_month(ym,key)
    build_manifest()
if __name__=='__main__':
    try:main()
    except (ApiError,ValueError) as e:sys.exit(str(e))
    except Exception as e:sys.exit('수집/검증 실패: '+type(e).__name__)

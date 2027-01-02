"""HIRA page collector. Secrets are never logged or retained. Only complete validated snapshots are published."""
import datetime, hashlib, json, math, os, re, shutil, socket, tempfile, time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, unquote
from urllib.request import Request, build_opener, HTTPRedirectHandler

ENDPOINT='https://apis.data.go.kr/B551182/hospInfoServicev2/getHospBasisList'
SCHEMA=1
MAX_PAGES=1500
MAX_BODY=16*1024*1024
MESSAGES={
 'key-missing':'LOCATION_DATA_KEY가 설정되지 않았습니다.',
 'auth':'인증키/서비스 승인·활성화 여부를 확인하세요.',
 'quota':'API 호출량 한도 또는 요청 제한에 도달했습니다.',
 'timeout':'API 응답 시간 초과. 일시 오류 재시도 후 중단했습니다.',
 'network':'API 연결 실패. 네트워크 또는 서버 상태를 확인하세요.',
 'server':'공공데이터 API 서버 오류입니다.',
 'parameter':'API 요청 파라미터 오류입니다.',
 'response-format':'API XML 응답 형식이 올바르지 않습니다.',
 'api-error':'API가 오류 응답을 반환했습니다.',
 'empty':'응답 건수가 없거나 페이지가 비어 있습니다.',
 'page-mismatch':'응답 페이지 번호/행 수가 요청과 일치하지 않습니다.',
 'dataset-changed':'수집 중 원본 건수/페이지가 변경되었습니다. 다음 실행에서 새로 수집합니다.',
 'duplicate':'페이지 간 동일 기관 ID 중복 발견. 다음 실행에서 새로 수집합니다.',
 'checkpoint-invalid':'중간 저장 검증 오류. 다음 실행에서는 재수집합니다.',
 'budget':'이번 실행의 페이지/시간 한도 도달. 기존 중간 저장부터 이어서 수집합니다.',
 'coordinates':'정상 좌표 비율이 설정 기준을 충족하지 못했습니다.',
 'publish-disabled':'공개 자료 이용 허용 설정을 확인하세요.',
 'shrink':'이전 정상 원본 대비 유효 의료기관 건수가 5% 이상 감소했습니다.',
 'region-mismatch':'시·도 필터 응답이 요청 지역과 일치하지 않습니다.',
 'regional-incomplete':'지역별 수집이 진행 중입니다. 검증된 지역부터 보존합니다.',
 'identity-mismatch':'전국 원본과 지역별 기관 ID 집합이 일치하지 않습니다. 공개를 보류합니다.',
 'internal':'수집 또는 파일 검증 중 내부 오류가 발생했습니다.',
 'targeted-wait':'독립 검증 경로의 중간 저장을 보존했습니다. 다음 실행에서 이어받습니다.'
}
class HiraError(Exception):
    def __init__(self,code,api_code=None,page=None,progress=None):
        self.code=code; self.api_code=api_code if isinstance(api_code,str) and re.fullmatch(r'[0-9]{1,3}',api_code) else None
        self.page=page;self.progress=progress or {}
        super().__init__(MESSAGES.get(code,MESSAGES['internal']))
    def diagnostic(self):
        return {**self.progress,'code':self.code,'message':str(self),'apiCode':self.api_code,'page':self.page}
def iso():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def canonical(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(obj):return hashlib.sha256(canonical(obj)).hexdigest()
def atomic(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.tmp-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(canonical(obj));f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def load(path):return json.loads(path.read_bytes())
def key_value():
    raw=os.environ.get('LOCATION_DATA_KEY','').strip()
    if not raw:raise HiraError('key-missing')
    # Decoding and percent-encoded keys accepted; encode exactly once, preserve literal plus.
    return unquote(raw) if re.search(r'%[0-9a-fA-F]{2}',raw) else raw
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def fetch_xml(key,page,size,region=None,*,kind=None,name=None,timeout=45):
    """One HTTPS call. Do not expose URL, exception string or server freeform text."""
    params={'ServiceKey':key,'pageNo':page,'numOfRows':size}
    if region:params['sidoCd']=region
    if kind is not None:params['clCd']=kind
    if name is not None:params['yadmNm']=name
    url=ENDPOINT+'?'+urlencode(params)
    try:
        with build_opener(NoRedirect()).open(Request(url,headers={'User-Agent':'RealDash-Location/3.7.7','Accept':'application/xml,text/xml'}),timeout=timeout) as f:
            raw=f.read(MAX_BODY+1)
    except HTTPError as e:
        status=e.code
        if status in (401,403):raise HiraError('auth',page=page) from None
        if status==429:raise HiraError('quota',page=page) from None
        if status in (408,504):raise HiraError('timeout',page=page) from None
        if status>=500:raise HiraError('server',page=page) from None
        raise HiraError('parameter' if status==400 else 'api-error',page=page) from None
    except (TimeoutError,socket.timeout):raise HiraError('timeout',page=page) from None
    except (URLError,OSError) as e:
        raise HiraError('timeout' if isinstance(getattr(e,'reason',None),(TimeoutError,socket.timeout)) else 'network',page=page) from None
    if len(raw)>MAX_BODY:raise HiraError('response-format',page=page)
    return raw

def classify(code):
    if code in ('20','21','30','31','32','33'):return 'auth'
    if code in ('22','429'):return 'quota'
    if code in ('10','11','12'):return 'parameter'
    if code=='05':return 'timeout'
    if code in ('01','02','04','99'):return 'server'
    if code=='03':return 'empty'
    return 'api-error'
# Common public-data error 22 = limited number of service requests (quota).
def parse(raw,page,size,region=None,allow_empty=False,address_sink=None):
    try:
        root=ET.fromstring(raw)
        for el in root.iter():el.tag=el.tag.rsplit('}',1)[-1]
        reason=root.findtext('.//returnReasonCode')
        code=(root.findtext('./header/resultCode') or reason or root.findtext('.//resultCode') or '').strip()
        if not code:raise HiraError('response-format',page=page)
        # A regional no-data response is only a candidate, never proof of coverage.
        # Reject contradictory bodies and all nationwide empty responses.
        if allow_empty and region and page==1:
            b=root.find('./body')
            if b is None and code=='03' and not root.findall('.//item'):return 0,[]
            if b is not None and code in ('00','0','0000','03'):
                count=b.findtext('totalCount')
                if count is not None and int(count)==0 and not b.findall('.//item') and int(b.findtext('pageNo','1'))==1:return 0,[]
        if code not in ('00','0','0000'):
            raise HiraError(classify(code),code,page)
        body=root.find('./body')
        if body is None:raise HiraError('response-format',page=page)
        total=int(body.findtext('totalCount','0')); reported_page=int(body.findtext('pageNo',str(page)))
        if total<=0:raise HiraError('empty',page=page)
        if reported_page!=page:raise HiraError('page-mismatch',page=page)
        items=body.findall('./items/item')
        if not items:raise HiraError('empty',page=page)
        if len(items)>size:raise HiraError('page-mismatch',page=page)
        rows=[];seen=set()
        for item in items:
            if region and (item.findtext('sidoCd') or '').strip()!=region:raise HiraError('region-mismatch',page=page)
            ident=(item.findtext('ykiho') or '').strip()
            if not ident:raise HiraError('response-format',page=page)
            hid=hashlib.sha256(ident.encode()).hexdigest()[:24]
            if hid in seen:raise HiraError('duplicate',page=page)
            seen.add(hid)
            # Keep only public facility fields, strip encrypted source ID and all contact data.
            if address_sink is not None:
                # Only callers repairing known IDs retain addresses temporarily.
                address=(item.findtext('addr') or '').strip()
                if address:address_sink[hid]=address
            rows.append({'id':hid,'name':(item.findtext('yadmNm') or '').strip(),'lat':(item.findtext('YPos') or item.findtext('yPos') or '').strip(),'lon':(item.findtext('XPos') or item.findtext('xPos') or '').strip(),'extra':(item.findtext('clCdNm') or '').strip()})
        return total,rows
    except HiraError:raise
    except (ET.ParseError,ValueError,TypeError,AttributeError):raise HiraError('response-format',page=page) from None

def request_page(key,page,size,fetch=fetch_xml,sleep=time.sleep):
    for attempt in range(3):
        try:return parse(fetch(key,page,size),page,size)
        except HiraError as e:
            if e.code not in ('timeout','network','server') or attempt==2:raise
            print(f'HIRA retry page={page} attempt={attempt+2}/3 reason={e.code}',flush=True)
            sleep(2**attempt)

def preflight(key,fetch=fetch_xml,sleep=time.sleep,size=500):
    # Probe actual collection page. Smaller page size fallback only for parameter errors.
    for candidate in dict.fromkeys([size,500,100]):
        try:
            total,rows=request_page(key,1,candidate,fetch,sleep)
            effective=len(rows) if total>len(rows) else candidate
            if effective<=0 or math.ceil(total/effective)>MAX_PAGES:raise HiraError('page-mismatch',page=1)
            print(f'HIRA preflight OK total={total} page_size={effective} first_rows={len(rows)}',flush=True)
            return total,effective,rows
        except HiraError as e:
            if e.code!='parameter' or candidate==100:raise
    raise HiraError('parameter',page=1)

def coordinate_ok(r):
    try:
        a,b=float(r['lat']),float(r['lon'])
        return 32.8<=a<=39 and 124<=b<=132 and bool(r['name'])
    except (TypeError,ValueError,KeyError):return False

def check(fetch=fetch_xml,sleep=time.sleep):
    try:
        t,s,r=preflight(key_value(),fetch,sleep,10)
        return {'code':'ok','message':'API 연결·인증 및 첫 페이지 응답 확인 완료','expectedRecords':t,'pageSize':s,'firstPageRows':len(r),'firstPageValidCoordinates':sum(coordinate_ok(v) for v in r),'firstPageRejectedCoordinates':sum(not coordinate_ok(v) for v in r)}
    except HiraError as e:return e.diagnostic()

def membership(rows):return digest(sorted(r['id'] for r in rows))
def fresh(root,total,size,first):
    root.mkdir(parents=True,exist_ok=True)
    # Preserve the preceding generation locally and in the next artifact.
    if (root/'meta.json').exists():
        prior=root/'previous'
        if prior.exists():shutil.rmtree(prior)
        prior.mkdir()
        for p in [root/'meta.json',*root.glob('page-*.json')]:
            if p.is_file():shutil.move(p,prior/p.name)
    m={'schema':SCHEMA,'startedAt':iso(),'total':total,'size':size,'firstHash':membership(first),'pages':{},'state':'collecting'}
    atomic(root/'meta.json',m);return m
def restore(root,total,size,first):
    try:
        m=load(root/'meta.json')
        started=datetime.datetime.fromisoformat(m['startedAt'])
        recent=datetime.datetime.now(datetime.timezone.utc)-started<datetime.timedelta(days=3)
        if not (m.get('schema')==SCHEMA and m.get('state')=='collecting' and recent and (m['total'],m['size'],m['firstHash'])==(total,size,membership(first))):
            return fresh(root,total,size,first),{},set()
        n=math.ceil(total/size);pages={};seen=set()
        for p,sha in sorted(m['pages'].items(),key=lambda kv:int(kv[0])):
            num=int(p)
            if str(num)!=p or not 1<=num<=n:raise ValueError()
            rs=load(root/f'page-{num:04d}.json')
            expected=min(size,total-(num-1)*size)
            if not isinstance(rs,list) or len(rs)!=expected or digest(rs)!=sha:raise ValueError()
            ids={r['id'] for r in rs}
            if len(ids)!=len(rs) or any(not re.fullmatch('[0-9a-f]{24}',v) for v in ids) or seen & ids:raise ValueError()
            if any(set(r)!= {'id','name','lat','lon','extra'} for r in rs):raise ValueError()
            pages[num]=rs;seen.update(ids)
        print(f'HIRA resumed pages={len(pages)}/{n} records={len(seen)}',flush=True)
        return m,pages,seen
    except (OSError,ValueError,TypeError,KeyError):
        print('HIRA checkpoint absent/invalid; starting fresh',flush=True)
        return fresh(root,total,size,first),{},set()
def store_page(root,m,n,rs):
    atomic(root/f'page-{n:04d}.json',rs)
    m['pages'][str(n)]=digest(rs);atomic(root/'meta.json',m)

def _collect_legacy(root,entry,fetch=fetch_xml,sleep=time.sleep,max_pages=200,max_seconds=1500):
    key=key_value();start=time.monotonic();root=Path(root)
    try:total,size,first=preflight(key,fetch,sleep,max(100,min(1000,int(entry.get('pageSize',500)))))
    except HiraError as e:
        e.progress={**checkpoint_progress(root),**e.progress};raise
    n=math.ceil(total/size);m,pages,seen=restore(root,total,size,first)
    def progress():return {'completedPages':len(pages),'expectedPages':n,'collectedRecords':len(seen),'expectedRecords':total}
    fetched=0
    try:
        for page in range(1,n+1):
            if page in pages:continue
            if fetched>=max_pages or time.monotonic()-start>=max_seconds:raise HiraError('budget',page=page)
            t,rs=(total,first) if page==1 else request_page(key,page,size,fetch,sleep)
            if t!=total:raise HiraError('dataset-changed',page=page)
            if len(rs)!=min(size,total-(page-1)*size):raise HiraError('page-mismatch',page=page)
            ids={r['id'] for r in rs}
            if len(ids)!=len(rs) or seen & ids:raise HiraError('duplicate',page=page)
            store_page(root,m,page,rs);pages[page]=rs;seen.update(ids);fetched+=1
            if page==1 or page%10==0 or page==n:print(f'HIRA checkpoint {page}/{n} records={len(seen)}/{total}',flush=True)
        if len(seen)!=total:raise HiraError('dataset-changed')
        # Re-probe first page to catch drift during collection. No incomplete output.
        t,rs=request_page(key,1,size,fetch,sleep)
        if t!=total or membership(rs)!=m['firstHash']:raise HiraError('dataset-changed',page=1)
        store_page(root,m,1,rs);pages[1]=rs
        valid=[];bad=0
        for p in sorted(pages):
            for r in pages[p]:
                try:
                    a,b=float(r['lat']),float(r['lon'])
                    if not (32.8<=a<=39 and 124<=b<=132 and r['name']):raise ValueError()
                    valid.append({**r,'lat':a,'lon':b})
                except (TypeError,ValueError):bad+=1
        diag={'code':'ok','message':'전체 API 페이지 수집·건수·중복 검증 완료',**progress(),'validRecords':len(valid),'rejectedRecords':bad}
        allowed=min(.05,max(0,float(entry.get('maxRejectedFraction',0))))
        if not valid or bad/total>allowed:raise HiraError('coordinates',progress={**progress(),'validRecords':len(valid),'rejectedRecords':bad})
        return valid,bad,diag
    except HiraError as e:
        if e.code in ('dataset-changed','duplicate','page-mismatch'):
            m['state']='restart';atomic(root/'meta.json',m)
        e.progress={**progress(),**e.progress};raise

def consumed(root):
    for p in (Path(root)/'meta.json',Path(root)/'regional'/'run.json',Path(root)/'regional'/'national-audit'/'meta.json',*(Path(root)/'regional').glob('[0-9]*/meta.json')):
        if p.exists():
            m=load(p);m['state']='consumed';atomic(p,m)

# A failed preflight must not erase progress. Verify each recorded page locally,
# independently of the API; this is saved progress, not fresh source verification.
def checkpoint_progress(root):
    try:
        root=Path(root);m=load(root/'meta.json')
        if m.get('schema')!=SCHEMA or m.get('state')!='collecting':return {}
        total,size=int(m['total']),int(m['size']);n=math.ceil(total/size)
        if total<=0 or size<=0 or n>MAX_PAGES:return {}
        ids=set();count=0
        for p,sha in m['pages'].items():
            num=int(p)
            if str(num)!=p or not 1<=num<=n:return {}
            rs=load(root/f'page-{num:04d}.json')
            if not isinstance(rs,list) or len(rs)!=min(size,total-(num-1)*size) or digest(rs)!=sha:return {}
            if any(not isinstance(r,dict) or set(r)!={'id','name','lat','lon','extra'} or not re.fullmatch('[0-9a-f]{24}',r.get('id','')) for r in rs):return {}
            current={r['id'] for r in rs}
            if len(current)!=len(rs) or current&ids:return {}
            ids.update(current);count+=1
        return {'completedPages':count,'expectedPages':n,'collectedRecords':len(ids),'expectedRecords':total,'checkpointOnly':True}
    except (OSError,ValueError,TypeError,KeyError,ZeroDivisionError):return {}


def resume_local(root):
    """Read and verify an existing generation without a live first-page request.
    This only authorizes collecting missing pages, NEVER public release.
    """
    root=Path(root)
    if not checkpoint_progress(root):raise HiraError('checkpoint-invalid')
    m=load(root/'meta.json')
    pages={int(p):load(root/f'page-{int(p):04d}.json') for p in m['pages']}
    if 1 not in pages or membership(pages[1])!=m.get('firstHash'):raise HiraError('checkpoint-invalid',page=1)
    return m,pages,{r['id'] for rs in pages.values() for r in rs}

def collect(root,entry,fetch=fetch_xml,sleep=time.sleep,max_pages=200,max_seconds=1500):
    # Test/custom fetches retain the original nationwide contract. Real runs
    # resume that checkpoint first; the separate regional collector is a fallback.
    if fetch is not fetch_xml:
        return _collect_legacy(root,entry,fetch,sleep,max_pages,max_seconds)
    import location_regional as R
    return R.recover(Path(root),entry,fetch,sleep,max_pages,max_seconds)

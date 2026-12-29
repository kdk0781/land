"""Read-only planner for the known December recovery backlog; no API calls."""
import argparse
import json
import os
from pathlib import Path

TARGET=202612

def plan(manifest,month=TARGET):
    if manifest.get('schema')!=2 or not isinstance(manifest.get('months'),list):
        raise ValueError('manifest 형식 오류')
    items=[m for m in manifest['months'] if m.get('month')==month]
    if not items:return {'pending':True,'trade':None,'rent':None}
    if len(items)!=1:raise ValueError('manifest 계약월 중복')
    m=items[0];c=m.get('coverage') or {};i=m.get('integrity') or {}
    n=m.get('targetDistricts') or c.get('expected')
    if type(n) is not int or n<=0:return {'pending':True,'trade':None,'rent':None}
    def remaining(fresh,failed,verified,pending):
        if m.get('source')!='molit' or c.get('expected')!=n or i.get('expected')!=n:return n
        # Counts and lists must both confirm completion. Union when codes are
        # available; use the maximum unresolved counter as a lower bound otherwise.
        codes=set(c.get(pending) or [])|set(i.get(pending) or [])
        f=c.get(fresh);v=i.get(verified);err=c.get(failed)
        if any(type(x) is not int or x<0 or x>n for x in (f,v,err)):return n
        return min(n,max(n-f,n-v,err,len(codes)))
    trade=remaining('fresh','failed','tradeVerified','pendingTrade')
    rent=remaining('rentFresh','rentFailed','rentVerified','pendingRent')
    return {'pending':bool(trade or rent),'trade':trade,'rent':rent}

def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',type=Path,default=Path('manifest.json'));p.add_argument('--month',type=int,default=TARGET)
    a=p.parse_args();r=plan(json.loads(a.manifest.read_text(encoding='utf-8')),a.month)
    print(f"{a.month} 복구 계획: 매매 {r['trade']} / 전세 {r['rent']} (검증 대기 포함, 코드 불완전 시 하한)",flush=True)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as f:f.write('pending='+str(r['pending']).lower()+'\n')
if __name__=='__main__':main()

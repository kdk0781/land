"""Trusted workflow delta bundles: preserve work before attempting a Git push."""
import argparse, hashlib, json, re, shutil, subprocess, sys
from pathlib import Path
from recovery_journal import atomic
from update_all import validate_month

ROOT=Path(__file__).resolve().parent
ALLOWED=re.compile(r'(?:data/\d{6}\.json|recovery_stage/\d{6}\.json|recovery_archive/\d{6}\.json|recovery_validation/\d{6}\.json|recovery_journal/\d{6}/(?:meta|\d{1,5})\.json|recovery_state/\d+-\d+\.json|collection_status\.json)')
ID=re.compile(r'\d+-\d+')
def git(*args,check=True):
    return subprocess.run(['git',*args],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=check)
def sha(raw):
    return None if raw is None else hashlib.sha256(raw).hexdigest()
def content(path):
    return path.read_bytes() if path.is_file() else None
def checked_path(rel):
    if not ALLOWED.fullmatch(rel):raise ValueError('허용되지 않은 백업 경로')
    path=ROOT/rel
    if path.is_symlink() or not path.resolve().is_relative_to(ROOT.resolve()):raise ValueError('심볼릭 링크 금지')
    return path
def validate(rel,raw):
    if raw is None:return
    obj=json.loads(raw)
    if rel.startswith(('data/','recovery_stage/','recovery_archive/')):
        validate_month(obj,int(Path(rel).stem))
    elif not isinstance(obj,dict):raise ValueError('체크포인트 JSON 형식 오류')
def marker(identity):
    if not ID.fullmatch(identity):raise ValueError('백업 ID 오류')
    return ROOT/'recovery_state'/f'{identity}.json'
def pack(out,identity):
    marker(identity)
    if out.exists():shutil.rmtree(out)
    out.mkdir(parents=True)
    files=set()
    for args in [('diff','--name-only','-z','HEAD'),('ls-files','--others','--exclude-standard','-z')]:
        files.update(git(*args).stdout.decode().split('\0'))
    entries=[]
    for rel in sorted(files):
        if not ALLOWED.fullmatch(rel):continue
        current=content(checked_path(rel))
        old=git('show',f'HEAD:{rel}',check=False)
        base=old.stdout if old.returncode==0 else None
        if current==base:continue
        validate(rel,current)
        entries.append({'path':rel,'base':sha(base),'result':sha(current)})
        if current is not None:
            target=out/'payload'/rel
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(current)
    atomic(out/'index.json',{'version':1,'id':identity,'baseCommit':git('rev-parse','HEAD').stdout.decode().strip(),'entries':entries})
    print(f'백업: {len(entries)}개 변경 파일 ({identity})',flush=True)
def restore(bundle):
    index=json.loads((bundle/'index.json').read_text())
    if index.get('version')!=1:raise ValueError('백업 버전 오류')
    identity=index['id'];mark=marker(identity)
    if mark.exists():
        print(f'이미 적용된 백업: {identity}');return
    planned=[];conflicts=[];seen=set()
    for entry in index['entries']:
        rel=entry['path'];path=checked_path(rel)
        if rel in seen:raise ValueError('백업 중복 경로')
        seen.add(rel)
        raw=content(bundle/'payload'/rel) if entry['result'] is not None else None
        if sha(raw)!=entry['result']:raise ValueError('백업 해시 오류: '+rel)
        validate(rel,raw)
        current=content(path)
        if sha(current)==entry['result']:continue
        if sha(current)!=entry['base']:
            # Status is a report, not transaction data. Preserve the newer report.
            if rel=='collection_status.json' and raw and current:
                if json.loads(current).get('attemptedAt','')>=json.loads(raw).get('attemptedAt',''):continue
            else:
                conflicts.append(rel);continue
        planned.append((path,raw))
    if conflicts:
        raise ValueError('동일 데이터 파일 충돌 — 덮어쓰지 않고 백업 보존: '+', '.join(conflicts))
    for path,raw in planned:
        if raw is None:path.unlink(missing_ok=True)
        else:
            # Preserve exact bytes and hashes for journal base matching.
            path.parent.mkdir(parents=True,exist_ok=True)
            tmp=path.with_suffix(path.suffix+'.restore-tmp')
            tmp.write_bytes(raw);tmp.replace(path)
    atomic(mark,{'id':identity,'baseCommit':index['baseCommit']})
    print(f'백업 복원: {identity} / {len(planned)}개 변경 파일')
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('pack');a.add_argument('directory',type=Path);a.add_argument('identity')
    a=sub.add_parser('restore');a.add_argument('directory',type=Path)
    args=p.parse_args()
    if args.cmd=='pack':pack(args.directory,args.identity)
    else:restore(args.directory)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,subprocess.CalledProcessError) as e:
        sys.exit(str(e))

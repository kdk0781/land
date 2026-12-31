"""One-time, fail-closed repository cleanup. Never fetch or mutate real-estate data."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
PLAN = Path(__file__).with_name('cleanup-plan.json')
# Fixed paths independently of the plan; root-only guides must also be in the audited plan.
LEGACY = {
    'trade.json', 'trade_gyeonggi_a.json', 'trade_gyeonggi_b.json',
    'trade_incheon.json', 'trade_seoul.json', 'kb.json', 'map.csv',
    'convert_kb.py', 'signal.html', 'data/test.json'
}
PROTECTED = ('ico/', 'recovery_', 'smart-map-seed/', 'data/', 'js/', 'css/', 'tests/',
             '.github/', 'maintenance/')
HEX40 = re.compile(r'[0-9a-f]{40}\Z')
HEX16 = re.compile(r'[0-9a-f]{16}\Z')
CLEANUP_WORKFLOW = '.github/workflows/repository_cleanup.yml'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(root, *args, raw=False):
    out = subprocess.check_output(['git', '-C', str(root), *args])
    return out if raw else out.decode('utf-8').strip()


def index(root):
    output = git(root, 'ls-files', '-s', '-z', raw=True)
    result = {}
    for item in output.split(b'\0'):
        if not item:
            continue
        meta, path = item.split(b'\t', 1)
        mode, blob, stage = meta.decode().split()
        require(stage == '0', '병합 충돌이 해결되지 않았습니다.')
        result[path.decode('utf-8')] = (mode, blob)
    return result


def blob(path):
    data = path.read_bytes()
    return hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest(), len(data)


def load_plan(path=PLAN):
    obj = json.loads(path.read_text(encoding='utf-8'))
    require(obj.get('schema') == 1 and obj.get('version') == '3.5.2' and
            obj.get('repository') == 'kdk0781/land' and HEX40.fullmatch(obj.get('auditedCommit', '')),
            '감사 계획 형식 오류')
    require(isinstance(obj.get('candidates'), dict) and isinstance(obj.get('sourceBlobs'), dict),
            '정리 목록 형식 오류')
    for name, entry in obj['candidates'].items():
        p = PurePosixPath(name)
        require(not p.is_absolute() and '..' not in p.parts and str(p) == name and '\\' not in name,
                f'잘못된 삭제 경로: {name}')
        is_guide = ('/' not in name and name != 'README.md' and
                    name.endswith(('.md', '.txt')) and entry.get('kind') == 'guide')
        is_legacy = name in LEGACY and entry.get('kind') == 'legacy'
        require(is_legacy or is_guide, f'허용되지 않은 삭제 경로: {name}')
        require(name == 'data/test.json' or not name.startswith(PROTECTED), f'보호 경로: {name}')
        require(HEX40.fullmatch(entry.get('blob', '')) and type(entry.get('bytes')) is int and
                entry['bytes'] >= 0, f'감사 해시 형식 오류: {name}')
    for name, sha in obj['sourceBlobs'].items():
        require(HEX40.fullmatch(sha) and name not in obj['candidates'] and source_path(name),
                f'소스 감사 해시 오류: {name}')
    return obj


def source_path(name):
    if name == CLEANUP_WORKFLOW or name.startswith('maintenance/'):
        return False
    return name.startswith(('js/', 'css/', 'tests/', '.github/workflows/')) or (
        not name.startswith(('data/', 'ico/', 'smart-map-seed/')) and
        not (name.startswith('recovery_') and '/' in name) and
        name.endswith(('.py', '.html', '.js', '.css', '.yml', '.yaml', '.cjs', '.mjs', '.ts', '.tsx'))
    )


def check_sources(root, plan, entries):
    actual = {name: value for name, value in entries.items()
              if source_path(name) and name not in plan['candidates']}
    expected = plan['sourceBlobs']
    require(set(actual) == set(expected),
            '감사 이후 실행 소스 파일 목록이 변경됐습니다. 삭제 전 참조 관계를 다시 확인하세요. '
            f'추가={sorted(set(actual)-set(expected))} 누락={sorted(set(expected)-set(actual))}')
    for name, sha in expected.items():
        p = root/name
        require(actual[name] == ('100644', sha) or actual[name] == ('100755', sha),
                f'감사 이후 소스 변경, 정리 중단: {name}')
        require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()) and
                blob(p)[0] == sha, f'작업 소스 변경: {name}')


def candidates(root, plan, entries):
    found = []
    absent = []
    for name, info in sorted(plan['candidates'].items()):
        p = root/name
        if name not in entries:
            require(not p.exists() and not p.is_symlink(), f'추적되지 않은 동일 경로 발견: {name}')
            absent.append(name)
            continue
        require(entries[name][0] in ('100644', '100755') and p.is_file() and not p.is_symlink()
                and p.resolve().is_relative_to(root.resolve()), f'일반 파일이 아님: {name}')
        require(entries[name][1] == info['blob'] and blob(p) == (info['blob'], info['bytes']),
                f'감사 후 삭제 후보 내용 변경: {name}. 원본을 보존하고 정리를 중단합니다.')
        found.append({'path': name, **info})
    return found, absent


def month_range(start, end):
    out = []
    require(isinstance(start, int) and isinstance(end, int) and start % 100 in range(1, 13)
            and end % 100 in range(1, 13) and start <= end, '기간 형식 오류')
    while start <= end:
        require(len(out) < 240, '비정상 검증 기간')
        out.append(start)
        y, m = divmod(start, 100)
        start = (y + 1) * 100 + 1 if m == 12 else start + 1
    return out


def verify_data(root, deep=True):
    # Imports are from this checkout, exactly the unchanged audited production validators.
    sys.path.insert(0, str(root))
    try:
        from update_all import validate_month
        from data_integrity import from_snapshot
        from district_rules import districts_for
    finally:
        sys.path.pop(0)
    for name in ('manifest.json', 'collection_status.json', 'districts.json', 'apt_trade_data.csv'):
        p = root/name
        require(p.is_file() and not p.is_symlink() and p.stat().st_size > 0, f'필수 원본 누락: {name}')
    raw = (root/'manifest.json').read_bytes()
    manifest = json.loads(raw)
    integrity = manifest.get('integrity', {})
    scope = month_range(integrity.get('scopeStart'), integrity.get('scopeEnd'))
    require(manifest.get('schema') == 2 and scope[0] == 202504 and scope[-1] >= 202612,
            '기존 21개월 데이터 범위가 보존되지 않았습니다.')
    months = manifest.get('months')
    require(isinstance(months, list) and all(isinstance(m, dict) for m in months), '월 자료 형식 오류')
    by_month = {m.get('month'): m for m in months}
    require(len(by_month) == len(months) and set(scope) <= set(by_month), '월별 자료 누락 또는 중복')
    actual_paths = {f'data/{p.name}' for p in (root/'data').glob('??????.json') if re.fullmatch(r'\d{6}\.json', p.name)}
    require(actual_paths == {f'data/{ym}.json' for ym in by_month}, '월별 파일과 manifest 목록 불일치')
    numbers = dict.fromkeys(('expected', 'tradeVerified', 'rentVerified', 'publishedTrade', 'publishedRent',
                             'zeroTradeMonths', 'zeroRentMonths', 'jeonseContracts', 'unmatchedAddress'), 0)
    total=0
    for ym in sorted(by_month):
        m = by_month[ym]
        path = f'data/{ym}.json'
        f = root/path
        require(m.get('file') == path and f.is_file() and not f.is_symlink() and
                HEX16.fullmatch(m.get('hash', '')), f'{ym}: 공개 파일 참조 오류')
        data = f.read_bytes()
        require(hashlib.sha256(data).hexdigest()[:16] == m['hash'], f'{ym}: 월별 파일 해시 불일치')
        obj = json.loads(data)
        require(obj.get('month') == ym and obj.get('source') == m.get('source') and
                len(obj.get('rows', [])) == m.get('count'), f'{ym}: 월/건수 불일치')
        if deep:
            validate_month(obj, ym)
        total += m['count']
        if ym not in scope:
            continue
        district = districts_for(ym,root)
        n = len(district)
        c = obj.get('coverage', {})
        require(n > 0 and all(c.get(k) == n for k in ('expected','available','fresh','rentAvailable','rentFresh')) and
                all(c.get(k) == 0 for k in ('failed','rentFailed')) and
                not c.get('pendingTrade') and not c.get('pendingRent'),
                f'{ym}: 매매/전세 수집률 100% 아님. 정리 전 복구 필요')
        require(c == m.get('coverage'), f'{ym}: 수집 메타데이터 불일치')
        audit = from_snapshot(obj,district) if deep else m.get('integrity', {})
        require(audit.get('state') == 'verified' and audit.get('expected') == n and
                audit.get('tradeVerified') == n and audit.get('rentVerified') == n and
                not audit.get('pendingTrade') and not audit.get('pendingRent') and
                not audit.get('zeroTradeProvinces') and not audit.get('zeroRentProvinces'),
                f'{ym}: 저장된 원본 검증률 100% 아님')
        require(audit == m.get('integrity'), f'{ym}: 원본 검증 결과와 manifest 불일치')
        for k in ('expected','tradeVerified','rentVerified','jeonseContracts','unmatchedAddress'):
            numbers[k] += audit[k]
        numbers['publishedTrade'] += c['fresh']
        numbers['publishedRent'] += c['rentFresh']
    require(total == manifest.get('total') and integrity.get('months') == len(scope) and
            integrity.get('state') == 'verified' and all(integrity.get(k) == v for k,v in numbers.items()),
            '전체 데이터 수집/검증 집계 불일치')
    status = json.loads((root/'collection_status.json').read_bytes())
    recovery = status.get('recovery', {})
    require(status.get('state') == 'ok' and all(recovery.get(k) == 0 for k in
        ('pendingTrade','pendingRent','pendingIntegrityTrade','pendingIntegrityRent')),
        '미복구 또는 수집 실패 상태에서 자동 정리를 진행하지 않습니다.')
    return {'manifestSha256':hashlib.sha256(raw).hexdigest(),'months':len(scope),
            'start':scope[0],'end':scope[-1], 'tradeRecords':total,
            'dataFiles':len(months), **numbers}


def clean_worktree(root):
    require(not git(root, 'status', '--porcelain', '--untracked-files=no'), '추적 파일 작업 트리가 깨끗하지 않습니다.')


def create_receipt(root, plan, deep=True):
    clean_worktree(root)
    entries = index(root)
    readme=root/'README.md'
    require('README.md' in entries and readme.is_file() and not readme.is_symlink()
            and hashlib.sha256(readme.read_bytes()).hexdigest()==plan.get('guideSha256'),
            '현재 v3.5.2 통합 README가 정확히 업로드되지 않았습니다. 기존 안내서 삭제를 중단합니다.')
    check_sources(root, plan, entries)
    found, absent = candidates(root, plan, entries)
    report = verify_data(root,deep=deep)
    return {'version':'3.5.2','head':git(root,'rev-parse','HEAD'), 'delete':found,'alreadyAbsent':absent,
            'bytes':sum(x['bytes'] for x in found),'data':report, 'auditCommit':plan['auditedCommit']}


def verify_staged(root, receipt):
    raw = git(root, 'diff','--cached','--name-status','--no-renames','-z',raw=True).split(b'\0')
    require(raw[-1] == b'', 'git diff 형식 오류')
    raw = raw[:-1]
    require(len(raw)%2 == 0, 'git diff 형식 오류')
    actual = [(raw[i].decode(),raw[i+1].decode()) for i in range(0,len(raw),2)]
    expected = [('D',x['path']) for x in receipt['delete']]
    require(sorted(actual) == sorted(expected), f'허용되지 않은 staged 변경: {actual}')
    require(not git(root,'diff','--name-only'), 'unstaged 변경 감지')
    require(git(root,'rev-parse','HEAD') == receipt['head'], '기준 커밋 변경')
    # Every retained file must still have exactly its original Git index object.
    before = git(root,'ls-tree','-r','-z','HEAD',raw=True)
    expected_index = {}
    for item in before.split(b'\0'):
        if not item: continue
        meta,name = item.split(b'\t',1); mode,typ,sha=meta.decode().split()
        if typ=='blob' and name.decode() not in {x['path'] for x in receipt['delete']}:
            expected_index[name.decode()] = (mode,sha)
    require(index(root) == expected_index,'보존 대상 Git 객체가 변경되었습니다.')
    for x in receipt['delete']:
        f=root/x['path']; require(not f.exists() and not f.is_symlink(),f'삭제 대상이 여전히 존재: {x["path"]}')
    require(verify_data(root, deep=False) == receipt['data'], '정리 후 데이터 해시/집계 변경 감지')


def apply(root, plan, receipt, backup_ref):
    require(re.fullmatch(r'refs/heads/backup/realdash-v3\.5\.2-[0-9]+-[0-9]+', backup_ref),
            '검증된 백업 브랜치 이름이 아닙니다.')
    refs = git(root, 'ls-remote','--heads','origin',backup_ref).splitlines()
    require(refs == [f'{receipt["head"]}\t{backup_ref}'], '원격 백업 브랜치가 현재 기준 커밋을 가리키지 않습니다.')
    current = git(root, 'ls-remote','--heads','origin','refs/heads/main').splitlines()
    require(current == [f'{receipt["head"]}\trefs/heads/main'], '원격 main이 변경됨. 정리 중단')
    require(create_receipt(root,plan,deep=False) == receipt, '정리 계획 또는 데이터가 검증 이후 변경됨')
    paths = [x['path'] for x in receipt['delete']]
    if paths:
        git(root,'rm','--',*paths)
    verify_staged(root,receipt)


def summary(receipt, mode):
    lines = [f'## Repository cleanup v3.5.2 — {mode}',f'- 기준 커밋: `{receipt["head"]}`',
             f'- 정리 예정/실행 대상: {len(receipt["delete"])}개 ({receipt["bytes"]:,} bytes)',
             f'- 이미 없는 파일: {len(receipt["alreadyAbsent"])}개',
             f'- 데이터: {receipt["data"]["months"]}개월 · 매매/전세 각각 수집 및 검증 {receipt["data"]["expected"]:,}/{receipt["data"]["expected"]:,}',
             '', '| 파일 | 용량 (bytes) | 분류 |','|---|---:|---|']
    lines += [f'| `{x["path"]}` | {x["bytes"]:,} | {x["kind"]} |' for x in receipt['delete']]
    print('\n'.join(lines))
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f:
            f.write('\n'.join(lines)+'\n\n')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode', choices=('plan','apply','verify'))
    p.add_argument('--receipt', type=Path, required=True)
    p.add_argument('--backup-ref')
    args=p.parse_args()
    require(not args.receipt.resolve().is_relative_to(ROOT),'receipt는 저장소 바깥에 기록해야 합니다.')
    plan=load_plan()
    if args.mode=='plan':
        receipt=create_receipt(ROOT,plan)
        args.receipt.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        summary(receipt,'검사 완료 / 아직 삭제 안 함')
        if os.getenv('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as f:
                print(f'head={receipt["head"]}\ncount={len(receipt["delete"])}',file=f)
    else:
        receipt=json.loads(args.receipt.read_text(encoding='utf-8'))
        if args.mode=='apply':
            require(args.backup_ref,'검증된 원격 백업 필요')
            apply(ROOT,plan,receipt,args.backup_ref)
            summary(receipt,'삭제 staged / 파일 정합성 통과')
        else:
            verify_staged(ROOT,receipt)
            print('PASS: 검증된 삭제 경로 외 모든 Git 객체 및 월별 데이터 동일')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as ex:
        print(f'::error::정리 중단: {ex}',file=sys.stderr)
        raise SystemExit(1)

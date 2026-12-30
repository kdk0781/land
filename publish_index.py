"""Publish ONLY audited public APT index files in a separate append-only Git branch.
No main-branch writes, force push, secret access, or API collection.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import deploy_guard as D

BRANCH = 'realdash-index'
REF = 'refs/heads/' + BRANCH

def publish(root, remote='origin'):
    root = root.resolve()
    marker = D.marker_structure(D.decode(D.local(root, D.MARKER)))
    # Revalidate every byte against sealed artifact before publishing.
    for p in [D.CATALOG, D.MARKET, D.MATCH, 'manifest.json', *marker['shards']]:
        rec = marker['files'].get(p) or marker['shards'][p]
        D.require(D.record(D.local(root, p)) == rec, '백업 공개 전 해시 오류: '+p)
    base_env = dict(os.environ, GIT_AUTHOR_NAME='github-actions[bot]',
        GIT_AUTHOR_EMAIL='41898282+github-actions[bot]@users.noreply.github.com',
        GIT_COMMITTER_NAME='github-actions[bot]',
        GIT_COMMITTER_EMAIL='41898282+github-actions[bot]@users.noreply.github.com')
    def git(*args, env=base_env, input=None):
        return subprocess.run(['git', *args], check=True, env=env, input=input,
                              stdout=subprocess.PIPE, text=True).stdout.strip()
    refs = git('ls-remote', '--heads', remote, REF)
    parent = refs.split()[0] if refs else None
    if parent:
        git('fetch', '--no-tags', remote, REF)
        D.require(git('rev-parse', 'FETCH_HEAD') == parent, '백업 브랜치 변경 감지, 다음 실행에서 재시도')
        previous = json.loads(git('show', parent+':release.json'))
        D.require(previous.get('schema') == 1 and previous.get('kind') == 'realdash-index', '기존 브랜치가 RealDash 백업 전용인지 확인 필요')
        if previous.get('manifestSha') == marker['files']['manifest.json']['sha256'] and previous.get('catalogSha') == marker['files'][D.CATALOG]['sha256'] and previous.get('marketSha') == marker['files'][D.MARKET]['sha256'] and previous.get('matchSha') == marker['files'][D.MATCH]['sha256']:
            # Existing immutable commit must actually have the expected tree.
            old = previous.get('commit','')
            D.require(D.re.fullmatch(r'[0-9a-f]{40}',old) and git('rev-parse', parent+'^') == old, '백업 포인터 오류')
            expected = {'manifest.json', D.CATALOG, D.MARKET, D.MATCH, *marker['shards']}
            D.require(set(git('ls-tree','-r','--name-only',old).splitlines()) == expected,'기존 백업 파일 누락')
            # Hash each existing Git blob against the freshly sealed snapshot.
            for p in expected:
                expected_blob=git('hash-object',str(root/p))
                D.require(git('rev-parse',old+':'+p)==expected_blob,'기존 백업 파일 변조: '+p)
            print('동일한 검증 자료가 이미 공개 브랜치에 있습니다.')
            return previous
    with tempfile.TemporaryDirectory(prefix='realdash-index-') as tmp:
        work=Path(tmp)/'tree'; work.mkdir()
        env=dict(base_env,GIT_INDEX_FILE=str(Path(tmp)/'index'),GIT_WORK_TREE=str(work))
        git('read-tree','--empty',env=env)
        for p in ['manifest.json',D.CATALOG,D.MARKET,D.MATCH,*marker['shards']]:
            f=work/p;f.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/p,f)
        git('add','-f','--','manifest.json','apt-index',env=env)
        tree=git('write-tree',env=env)
        data=git('commit-tree',tree,*(['-p',parent] if parent else []),'-m','RealDash verified public index')
        release={'schema':1,'kind':'realdash-index','commit':data,'sourceCommit':marker['sourceCommit'],
            'manifestSha':marker['files']['manifest.json']['sha256'],'catalogSha':marker['files'][D.CATALOG]['sha256'],'marketSha':marker['files'][D.MARKET]['sha256'],
            'matchSha':marker['files'][D.MATCH]['sha256'], 'total':marker['total'],'shardCount':marker['shardCount'],'builtAt':marker['builtAt']}
        (work/'release.json').write_text(json.dumps(release,separators=(',',':')),encoding='utf-8')
        git('add','-f','--','release.json',env=env)
        pointer=git('commit-tree',git('write-tree',env=env),'-p',data,'-m','RealDash index release pointer')
        # Non-force push; branch race causes failure rather than overwriting.
        git('push',remote,pointer+':'+REF)
        print(f'백업 공개 브랜치 갱신: {data} · {marker["total"]:,}개 단지')
        return release

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--remote',default='origin')
    a=p.parse_args();publish(a.root,a.remote)

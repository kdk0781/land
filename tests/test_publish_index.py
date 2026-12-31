import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import test_deploy_guard as fixture_module
from test_deploy_guard import write
import deploy_guard as D
import publish_index as P
from build_market_index import build as market_build

class PublishTests(unittest.TestCase):
    def test_isolated_branch_and_public_verification(self):
        fixture=fixture_module.GuardTests();fixture.setUp()
        self.addCleanup(fixture.tearDown)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);repo=base/'repo';bare=base/'remote.git'
            subprocess.run(['git','init','-q','--bare',str(bare)],check=True)
            subprocess.run(['git','init','-q',str(repo)],check=True)
            def git(*args,raw=False):
                return subprocess.check_output(['git','-C',str(repo),*args],text=not raw).strip() if not raw else subprocess.check_output(['git','-C',str(repo),*args])
            git('config','user.name','Test');git('config','user.email','test@example.invalid')
            git('symbolic-ref','HEAD','refs/heads/main')
            (repo/'keep.txt').write_text('existing main data')
            git('add','keep.txt');git('commit','-qm','Original data');git('remote','add','origin',str(bare));git('push','-q','origin','main')
            main=git('rev-parse','HEAD');cwd=Path.cwd()
            try:
                os.chdir(repo)
                release=P.publish(fixture.root)
                self.assertEqual(git('rev-parse','HEAD'),main)
                self.assertEqual(git('status','--porcelain'),'')
                self.assertEqual(git('ls-remote','origin','refs/heads/main').split()[0],main)
                self.assertEqual(P.publish(fixture.root),release)
                pointer=git('ls-remote','origin',P.REF).split()[0]
                def get_release(path):return git('show',pointer+':'+path,raw=True)
                def get_commit(sha):return lambda path:git('show',sha+':'+path,raw=True)
                self.assertEqual(D.check_backup(get_release,get_commit)['total'],1)
                self.assertEqual(set(git('ls-tree','-r','--name-only',release['commit']).splitlines()),{'manifest.json',D.CATALOG,D.MARKET,D.MATCH,D.BOUNDARY,D.DIRECTORY,fixture.shard,*release['assets']})
                # New snapshot must create descendant; immutable old commit remains.
                c=D.decode(fixture.get(D.CATALOG));c['months'][0][4]='b'*16
                write(fixture.root,D.CATALOG,c);write(fixture.root,'manifest.json',{'months':[{'month':202612,'source':'molit','count':1,'hash':'b'*16}]})
                market_build(fixture.root,fixture.root)
                D.seal(fixture.root,'b'*40,'101','1')
                new=P.publish(fixture.root);self.assertNotEqual(new['commit'],release['commit'])
                git('merge-base','--is-ancestor',release['commit'],new['commit'])
                self.assertEqual(git('rev-parse','HEAD'),main)
                with self.assertRaisesRegex(ValueError,'백업 manifest'):
                    D.check_backup(get_release,get_commit,fixture.root)
            finally:os.chdir(cwd)

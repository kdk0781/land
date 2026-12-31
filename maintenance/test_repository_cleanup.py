import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import repository_cleanup as c

class CleanupSafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'work'
        self.root.mkdir()
        self.remote=Path(self.tmp.name)/'remote.git'
        self.remote.mkdir()
        c.git(self.remote,'init','--bare','-b','main')
        self.g('init','-b','main')
        self.g('config','user.email','test@example.com')
        self.g('config','user.name','test')
        self.g('remote','add','origin',str(self.remote))
        for name,value in {'README.md':'new guide','trade.json':'legacy',
                'OLD.md':'old guide','index.html':'active page','data/202504.json':'source',
                'ico/R.ico':'favicon','recovery_journal.json':'journal'}.items():
            p=self.root/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(value)
        self.g('add','.')
        self.g('commit','-m','fixture')
        self.g('push','origin','main')
        self.plan={'auditedCommit':self.g('rev-parse','HEAD'),
            'guideSha256':hashlib.sha256((self.root/'README.md').read_bytes()).hexdigest(),
            'sourceBlobs':{'index.html':c.blob(self.root/'index.html')[0]},
            'candidates':{}}
        for name,kind in [('trade.json','legacy'),('OLD.md','guide')]:
            sha,size=c.blob(self.root/name)
            self.plan['candidates'][name]={'blob':sha,'bytes':size,'kind':kind}
        self.report={'months':21,'expected':5331}
        mocked=patch.object(c,'verify_data',return_value=self.report)
        mocked.start()
        self.addCleanup(mocked.stop)
        self.ref='refs/heads/backup/realdash-v3.5.2-1-1'
    def g(self,*args): return c.git(self.root,*args)
    def receipt(self): return c.create_receipt(self.root,self.plan)
    def commit(self,path,value):
        (self.root/path).write_text(value)
        self.g('add',path)
        self.g('commit','-m','modified fixture')
    def backup(self): self.g('push','origin',f'HEAD:{self.ref}')
    def test_shipped_plan_parses(self):
        self.assertEqual(len(c.load_plan()['candidates']),37)
    def test_preview_readonly(self):
        r=self.receipt()
        self.assertEqual(len(r['delete']),2)
        self.assertEqual(self.g('status','--porcelain'),'')
        self.assertEqual(r['head'],self.g('rev-parse','HEAD'))
    def test_changed_candidate_refused(self):
        self.commit('trade.json','new content')
        with self.assertRaisesRegex(ValueError,'삭제 후보 내용 변경'): self.receipt()
    def test_changed_active_source_refused(self):
        self.commit('index.html','new code')
        with self.assertRaisesRegex(ValueError,'소스 변경'): self.receipt()
    def test_new_active_source_refused(self):
        self.commit('new.py','print(1)')
        with self.assertRaisesRegex(ValueError,'목록이 변경'): self.receipt()
    def test_wrong_guide_refused(self):
        self.commit('README.md','other content')
        with self.assertRaisesRegex(ValueError,'README'): self.receipt()
    def test_missing_backup_refused(self):
        with self.assertRaisesRegex(ValueError,'원격 백업'): c.apply(self.root,self.plan,self.receipt(),self.ref)
        self.assertTrue((self.root/'trade.json').exists())
    def test_changed_remote_refused(self):
        r=self.receipt()
        self.backup()
        self.commit('README.md','other')
        self.g('push','origin','main')
        self.g('reset','--hard',r['head'])
        with self.assertRaisesRegex(ValueError,'원격 main'): c.apply(self.root,self.plan,r,self.ref)
    def test_apply_preserves_original_blobs_and_idempotent(self):
        r=self.receipt()
        self.backup()
        c.apply(self.root,self.plan,r,self.ref)
        c.verify_staged(self.root,r)
        for name in ('ico/R.ico','data/202504.json','recovery_journal.json','index.html'):
            self.assertTrue((self.root/name).is_file())
        self.assertFalse((self.root/'trade.json').exists())
        self.assertFalse((self.root/'OLD.md').exists())
        self.g('commit','-m','cleanup')
        self.assertEqual(self.receipt()['delete'],[])
    def test_unexpected_staged_delete_refused(self):
        r=self.receipt()
        self.backup()
        c.apply(self.root,self.plan,r,self.ref)
        self.g('rm','ico/R.ico')
        with self.assertRaisesRegex(ValueError,'허용되지 않은'): c.verify_staged(self.root,r)
    def test_already_absent(self):
        self.g('rm','trade.json')
        self.g('commit','-m','already removed')
        r=self.receipt()
        self.assertEqual(r['alreadyAbsent'],['trade.json'])
        self.assertEqual(len(r['delete']),1)
    def test_data_verification_failure_stops_preview(self):
        with patch.object(c,'verify_data',side_effect=ValueError('not verified')):
            with self.assertRaisesRegex(ValueError,'not verified'): self.receipt()
        self.assertTrue((self.root/'trade.json').exists())

if __name__=='__main__': unittest.main()

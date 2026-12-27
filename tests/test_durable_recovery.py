"""Crash checkpoints and push-conflict artifact tests (no API/network)."""
import json, subprocess, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
from contextlib import ExitStack
import fetch_data as f
import update_all as u
import recovery_backup as b
from recovery_journal import Journal
YM=202504
DIST={str(n).zfill(5):['서울','종로'] for n in range(200)}
def raw(kind):
    data=dict(umdNm='동',aptNm='단지',jibun='1',excluUseAr='84.9',dealYear='2025',dealMonth='4')
    if kind=='trade':data.update(floor='3',dealDay='1',dealAmount='50000',aptSeq='a')
    else:data.update(monthlyRent='0',deposit='30000')
    return data
def legacy_row():
    return ['서울','종로','동','단지',84.9,3,YM,1,50000,20000,None,'','a','1',1]

class Durable(unittest.TestCase):
    def environment(self,td):
        s=ExitStack()
        for m in (f,u):
            s.enter_context(patch.object(m,'ROOT',td))
            s.enter_context(patch.object(m,'DATA',td/'data'))
        s.enter_context(patch.object(f,'districts_for',return_value=DIST))
        s.enter_context(patch.object(f,'WORKERS',1))
        s.enter_context(patch.object(f,'DEADLINE',float('inf')))
        s.enter_context(patch.dict(f.BLOCKED,{},clear=True))
        s.enter_context(patch.dict(f.CALLS,trade=0,rent=0))
        return s
    def test_trade_saved_before_rent_crash_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);p=td/'data'/f'{YM}.json'
            u.write_json(p,dict(schema=2,source='legacy',month=YM,rows=[legacy_row()]))
            old=p.read_bytes()
            with self.environment(td):
                # Inject a process-like interruption after a completed trade.
                # All subsequent worker calls fail rather than fabricate data.
                def api(k,c,*args):
                    if k=='trade' and c=='00000':return [raw(k)]
                    raise KeyboardInterrupt()
                with patch.object(f,'get_all',side_effect=api):
                    with self.assertRaises(KeyboardInterrupt):f.collect_month(YM,'key',True,repair=True)
                record=json.loads((f.journal_path(YM)/'00000.json').read_text())
                self.assertTrue(record['tradeAt']);self.assertTrue(record['rentPending'])
                self.assertEqual(p.read_bytes(),old)
                calls=[]
                def resume(k,c,*args):calls.append((k,c));return [raw(k)]
                with patch.object(f,'get_all',side_effect=resume):
                    result=f.collect_month(YM,'key',True,repair=True)
                self.assertNotIn(('trade','00000'),calls)
                self.assertIn(('rent','00000'),calls)
                self.assertEqual(result['coverage']['fresh'],200)
                self.assertEqual(result['coverage']['rentFresh'],200)
                self.assertFalse(f.journal_path(YM).exists())
    def test_journal_changed_base_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);base=td/'data.json';base.write_text('{}')
            Journal(td/'j',base,{'11110':(True,False)},{})
            base.write_text('{"changed":true}')
            with self.assertRaises(ValueError):Journal(td/'j',base,{}, {})
            self.assertTrue((td/'j/meta.json').exists())
    def test_artifact_restores_after_concurrent_ico_change_and_blocks_data_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);repo=td/'repo';repo.mkdir();bundle=td/'bundle'
            def git(*a):
                return subprocess.run(['git',*a],cwd=repo,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            git('init');git('config','user.name','Test');git('config','user.email','test@example.com')
            p=repo/'data'/f'{YM}.json'
            original=dict(schema=2,source='legacy',month=YM,rows=[legacy_row()])
            u.write_json(p,original);(repo/'ico').mkdir();(repo/'ico/favicon.ico').write_bytes(b'old')
            git('add','.');git('commit','-m','base')
            before=p.read_bytes()
            new={**original,'rows':[legacy_row(),legacy_row()]}
            u.write_json(p,new);newbytes=p.read_bytes()
            with patch.object(b,'ROOT',repo):
                b.pack(bundle,'123-1')
                git('reset','--hard','HEAD')
                (repo/'ico/favicon.ico').write_bytes(b'new-icon')
                git('add','.');git('commit','-m','new icon')
                b.restore(bundle)
                self.assertEqual(p.read_bytes(),newbytes)
                self.assertEqual((repo/'ico/favicon.ico').read_bytes(),b'new-icon')
                self.assertTrue((repo/'recovery_state/123-1.json').exists())
                # Same-file concurrent change is protected, rather than clobbered.
                (repo/'recovery_state/123-1.json').unlink()
                u.write_json(p,{**original,'rows':[legacy_row()]*3})
                changed=p.read_bytes()
                with self.assertRaises(ValueError):b.restore(bundle)
                self.assertEqual(p.read_bytes(),changed)
                self.assertEqual((bundle/'payload/data'/f'{YM}.json').read_bytes(),newbytes)
    def test_artifact_hash_corruption_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);repo=td/'repo';repo.mkdir();bundle=td/'bundle';bundle.mkdir()
            (bundle/'index.json').write_text(json.dumps({'version':1,'id':'1-1','baseCommit':'x','entries':[{'path':'collection_status.json','base':None,'result':'invalid'}]}))
            with patch.object(b,'ROOT',repo):
                with self.assertRaises(ValueError):b.restore(bundle)
                self.assertFalse((repo/'collection_status.json').exists())

if __name__=='__main__':unittest.main()

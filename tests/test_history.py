"""Historical migration, checkpoint and public manifest regression tests."""
import json,tempfile,unittest,sys
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fetch_data as f
import update_all as u
from test_repair import sale,rent,row
YM=202504
DIST={str(n).zfill(5):['서울','종로'] for n in range(200)}
def raw(kind):
    r=sale() if kind=='trade' else rent()
    r.update(dealYear='2025',dealMonth='4')
    return r
def legacy_row():
    r=row();r[6]=YM;r[10]=None
    return r
class HistoryTests(unittest.TestCase):
    def env(self,td):
        s=ExitStack()
        for m in (f,u):
            s.enter_context(patch.object(m,'ROOT',td))
            s.enter_context(patch.object(m,'DATA',td/'data'))
        s.enter_context(patch.object(f,'districts_for',return_value=DIST))
        s.enter_context(patch.object(f,'DEADLINE',float('inf')))
        s.enter_context(patch.dict(f.BLOCKED,{},clear=True))
        s.enter_context(patch.dict(f.CALLS,trade=0,rent=0))
        return s
    def fixture(self,td,n=1):
        p=td/'data'/f'{YM}.json'
        u.write_json(p,dict(schema=2,source='legacy',month=YM,rows=[legacy_row() for _ in range(n)]))
        u.write_json(td/'districts.json',DIST)
        return p
    def test_stage_progress_and_atomic_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);p=self.fixture(td);before=p.read_bytes()
            with self.env(td):
                self.assertTrue(f.needs_recovery(YM))
                def api(kind,code,*_):
                    if code=='00000' and kind=='trade':raise f.ApiError('temporary')
                    return [raw(kind)]
                with patch.object(f,'get_all',side_effect=api):
                    r=f.collect_month(YM,'key',True,repair=True)
                self.assertTrue(r['staged']);self.assertEqual(p.read_bytes(),before)
                m=u.build_manifest()['months'][0]
                self.assertEqual(m['source'],'legacy');self.assertIsNone(m['coverage'])
                self.assertEqual(m['targetDistricts'],200)
                self.assertEqual(m['recoveryProgress']['fresh'],199)
                self.assertEqual(m['recoveryProgress']['rentFresh'],200)
                with patch.object(f,'get_all',return_value=[raw('trade')]) as mocked:
                    r=f.collect_month(YM,'key',True,repair=True)
                    mocked.assert_called_once_with('trade','00000',YM,'key')
                self.assertTrue(r['saved']);self.assertFalse(f.stage_path(YM).exists())
                m=u.build_manifest()['months'][0]
                self.assertEqual(m['coverage']['fresh'],200)
                self.assertEqual(m['coverage']['rentFresh'],200)
                self.assertNotIn('recoveryProgress',m)
                self.assertFalse(f.needs_recovery(YM))
    def test_suspicious_reduction_keeps_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);p=self.fixture(td,500);before=p.read_bytes()
            with self.env(td),patch.object(f,'get_all',side_effect=lambda k,*a:[raw(k)]):
                r=f.collect_month(YM,'key',True,repair=True)
                self.assertTrue(r['unverified']);self.assertFalse(r['saved']);self.assertEqual(p.read_bytes(),before)
                self.assertTrue(f.stage_path(YM).exists())
            with self.env(td),patch.object(f,'get_all') as api:
                r=f.collect_month(YM,'key',True,repair=True)
                self.assertTrue(r['unverified']);api.assert_not_called()
                self.assertEqual(p.read_bytes(),before)
if __name__=='__main__':unittest.main()

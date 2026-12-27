import sys, unittest, tempfile, json
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fetch_data as f
import update_all as u

def sale(amt='50000'):
    return dict(umdNm='동',aptNm='단지',jibun='1',excluUseAr='84.9',floor='3',dealYear='2026',dealMonth='12',dealDay='1',dealAmount=amt,aptSeq='a')
class LiveTests(unittest.TestCase):
    def test_trade_independent_of_rent_and_first_seen(self):
        def api(kind,*a):
            if kind=='rent':raise f.ApiError('API resultCode=30')
            return [sale()]
        with patch.object(f,'get_all',side_effect=api):
            a=f.collect_district('11110',['서울','종로'],202612,'key',None,True)
        self.assertEqual(len(a['rows']),1)
        self.assertEqual(a['firstSeen'],[None])
        self.assertIsNotNone(a['rentError'])
        with patch.object(f,'get_all',return_value=[sale(),sale('51000')]):
            b=f.collect_district('11110',['서울','종로'],202612,'key',a,False)
        self.assertEqual(b['firstSeen'][0],None)
        self.assertIsInstance(b['firstSeen'][1],int)
    def test_partial_new_month_and_prior_district_preservation(self):
        districts={str(n):['서울','종로'] for n in range(200)}
        def worker(code,area,ym,key,prior,with_rent,with_trade=True):
            if code=='199':raise f.ApiError('test outage')
            row=[*area,'동','단지',84.9,3,ym,1,50000,0,False,'','a','1',0]
            return dict(rows=[row],firstSeen=[None],tradeAt='2026-12-27T10:00:00+09:00',rentAt=None)
        with tempfile.TemporaryDirectory() as td, patch.object(f,'DATA',Path(td)), patch.object(f,'districts_for',return_value=districts),patch.object(f,'request_page',return_value=([],0)),patch.object(f,'collect_district',side_effect=worker):
            state=f.collect_month(202612,'key',False)
            self.assertTrue(state['saved'])
            self.assertEqual(state['coverage']['fresh'],199)
            self.assertEqual(len(json.loads((Path(td)/'202612.json').read_text())['rows']),199)
            def fail_next(code,*args):
                if code=='198':raise f.ApiError('outage')
                return worker(code,*args)
            with patch.object(f,'collect_district',side_effect=fail_next):
                state=f.collect_month(202612,'key',False)
            self.assertEqual(state['coverage']['available'],199)
            self.assertEqual(state['coverage']['fresh'],198)
    def test_recovery_newest_first_and_rotate(self):
        with tempfile.TemporaryDirectory() as td,patch.object(f,'DATA',Path(td)):
            self.assertEqual(f.choose_months(202612,None,None,'fast'),[202612])
            self.assertEqual(f.choose_months(202612,None,None,'daily'),[202612,202611])
            self.assertEqual(f.choose_months(202612,None,None,'repair',202610),[202611,202612,202605,202606,202607,202608,202609,202610])
            self.assertEqual(f.choose_months(202612,202605,202607,'manual'),[202607,202606,202605])
    def test_api_budget(self):
        with patch.dict(f.CALLS,trade=0),patch.dict(f.BUDGET,trade=1),patch.dict(f.BLOCKED,{},clear=True):
            f.reserve('trade')
            with self.assertRaises(f.ApiError):f.reserve('trade')
if __name__=='__main__':unittest.main()

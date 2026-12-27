import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fetch_data as f
import update_all as u
YM=202605
DATE='2026-12-27T14:00:00+09:00'
def sale():
    return dict(umdNm='동',aptNm='단지',jibun='1',excluUseAr='84.9',floor='3',dealYear='2026',dealMonth='5',dealDay='1',dealAmount='50000',aptSeq='a')
def rent():
    return dict(umdNm='동',aptNm='단지',jibun='1',excluUseAr='84.9',dealYear='2026',dealMonth='5',monthlyRent='0',deposit='30000')
def row():
    return ['서울','종로','동','단지',84.9,3,YM,1,50000,20000,False,'','a','1',1]
class RepairTests(unittest.TestCase):
    def test_rent_only_never_calls_trade_and_preserves_first_seen(self):
        old=dict(rows=[row()],firstSeen=[20260510],tradeAt=DATE,rentAt=None)
        with patch.object(f,'get_all',return_value=[rent()]) as api:
            out=f.collect_district('11110',['서울','종로'],YM,'key',old,True,False)
        api.assert_called_once_with('rent','11110',YM,'key')
        self.assertEqual(out['rows'][0][9],30000)
        self.assertEqual(old['rows'][0][9],20000)
        self.assertEqual(out['tradeAt'],DATE)
        self.assertEqual(out['firstSeen'],[20260510])
    def test_trade_only_uses_stored_rent_stats(self):
        old=dict(rows=[],firstSeen=[],tradeAt=None,rentAt=DATE,rentStats=[['동','단지','1',84.9,30000,2]])
        with patch.object(f,'get_all',return_value=[sale()]) as api:
            out=f.collect_district('11110',['서울','종로'],YM,'key',old,False,True)
        api.assert_called_once_with('trade','11110',YM,'key')
        self.assertEqual(out['rows'][0][9:10],[30000])
        self.assertEqual(out['rows'][0][14],2)
        self.assertEqual(out['rentAt'],DATE)
    def test_trade_failure_still_collects_rent(self):
        def api(k,*args):
            if k=='trade':raise f.ApiError('outage')
            return [rent()]
        old=dict(rows=[row()],firstSeen=[None],tradeAt=DATE,rentAt=None)
        with patch.object(f,'get_all',side_effect=api):
            out=f.collect_district('11110',['서울','종로'],YM,'key',old,True)
        self.assertTrue(out['tradePending'])
        self.assertFalse(out['rentPending'])
        self.assertEqual(out['rows'][0][8:10],[50000,30000])
    def test_failed_rent_keeps_previous(self):
        old=dict(rows=[row()],firstSeen=[None],tradeAt=DATE,rentAt=DATE)
        with patch.object(f,'get_all',side_effect=f.ApiError('HTTP 429')):
            out=f.collect_district('11110',['서울','종로'],YM,'key',old,True,False)
        self.assertEqual(out['rows'],old['rows'])
        self.assertEqual(out['rentAt'],DATE)
        self.assertTrue(out['rentPending'])
    def test_empty_valid_district_is_complete(self):
        with patch.object(f,'get_all',return_value=[]):
            out=f.collect_district('11110',['서울','종로'],YM,'key',None,True)
        self.assertTrue(out['tradeAt'] and out['rentAt'])
        self.assertEqual(out['rows'],[])
        self.assertFalse(out['rentPending'])
    def test_only_missing_services_until_100_percent(self):
        districts={str(n).zfill(5):['서울','종로'] for n in range(200)}
        rows=[];slices={}
        for c in districts:
            slices[c]={'start':len(rows),'count':1,'tradeAt':DATE,'rentAt':DATE,'tradePending':False,'rentPending':False}
            rows.append(row())
            stats=[['동','단지','1',84.9,20000,1]]
            slices[c].update(rentStats=stats,tradeAudit=f.audit('trade',c,YM,[sale()],[row()],DATE,False),rentAudit=f.audit('rent',c,YM,[dict(rent(),deposit='20000')],stats,DATE,False,{'jeonse':1,'monthlyRent':0,'unmatchedAddress':0,'stored':1}))
        slices['00001']['rentAt']=None
        slices['00002']['tradePending']=True
        rows[slices['00001']['start']][9]=0;rows[slices['00001']['start']][14]=0
        obj={'schema':2,'month':YM,'source':'molit','fetchedAt':DATE,'districtCount':200,'repairVersion':1,'coverage':{'expected':200,'available':200,'fresh':199,'failed':1,'rentAvailable':199,'rentFresh':199,'rentFailed':1,'pendingTrade':['00002'],'pendingRent':['00001']},'districtSlices':slices,'rows':rows,'firstSeen':[None]*len(rows)}
        with tempfile.TemporaryDirectory() as td,patch.object(f,'DATA',Path(td)),patch.object(f,'districts_for',return_value=districts):
            p=Path(td)/f'{YM}.json';u.write_json(p,obj)
            with patch.object(f,'get_all',side_effect=lambda k,*a:[sale()] if k=='trade' else [rent()]) as api:
                out=f.collect_month(YM,'key',True,repair=True)
                self.assertEqual({(c.args[0],c.args[1]) for c in api.call_args_list},{('rent','00001'),('trade','00002')})
                self.assertEqual(api.call_count,2)
                self.assertEqual(out['coverage']['fresh'],200)
                self.assertEqual(out['coverage']['rentFresh'],200)
                self.assertFalse(out['coverage']['pendingTrade'] or out['coverage']['pendingRent'])
                result=json.loads(p.read_text())
                self.assertEqual(result['rows'][0],obj['rows'][0])
                self.assertEqual(result['districtSlices']['00000']['tradeAt'],DATE)
                self.assertFalse(f.needs_recovery(YM))
                self.assertTrue(f.collect_month(YM,'key',True,repair=True)['skipped'])
                self.assertEqual(api.call_count,2)
    def test_legacy_not_overwritten_partial(self):
        districts={str(n).zfill(5):['서울','종로'] for n in range(200)}
        with tempfile.TemporaryDirectory() as td,patch.object(f,'ROOT',Path(td)),patch.object(f,'DATA',Path(td)/'data'),patch.object(f,'districts_for',return_value=districts):
            p=Path(td)/'data'/f'{YM}.json';u.write_json(p,{'schema':2,'source':'legacy','month':YM,'rows':[row()]})
            before=p.read_bytes()
            def api(k,c,*args):
                if k=='rent' and c=='00001':raise f.ApiError('temporary')
                return [sale()] if k=='trade' else [rent()]
            with patch.object(f,'get_all',side_effect=api):
                out=f.collect_month(YM,'key',True,repair=True)
                self.assertTrue(out['staged']);self.assertFalse(out['saved'])
            self.assertEqual(before,p.read_bytes())
            self.assertEqual(out['coverage']['rentFresh'],199)
            with patch.object(f,'get_all',return_value=[rent()]) as api:
                out=f.collect_month(YM,'key',True,repair=True)
                api.assert_called_once_with('rent','00001',YM,'key')
            self.assertTrue(out['saved'])
            self.assertEqual(json.loads(p.read_text())['source'],'molit')
            self.assertFalse(f.stage_path(YM).exists())
if __name__=='__main__':unittest.main()

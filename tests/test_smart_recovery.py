"""End-to-end runner tests with isolated files and mocked MOLIT responses."""
import json, os, sys, tempfile, unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from datetime import datetime
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fetch_data as f
import update_all as u
from test_repair import sale, rent, row, YM, DATE

DIST={str(n).zfill(5):['서울','종로'] for n in range(200)}
NOW=datetime(2026,5,27,14,tzinfo=f.KST)

class SmartRecoveryTests(unittest.TestCase):
    def fixture(self,td):
        rows=[];slices={}
        for code in DIST:
            slices[code]={'start':len(rows),'count':1,'tradeAt':DATE,'rentAt':DATE}
            rows.append(row())
            stats=[['동','단지','1',84.9,20000,1]]
            slices[code].update(rentStats=stats,tradeAudit=f.audit('trade',code,YM,[sale()],[row()],DATE,False),rentAudit=f.audit('rent',code,YM,[dict(rent(),deposit='20000')],stats,DATE,False,{'jeonse':1,'monthlyRent':0,'unmatchedAddress':0,'stored':1}))
        slices['00001']['rentPending']=True
        slices['00002']['tradePending']=True
        c={'expected':200,'available':200,'fresh':199,'failed':1,'rentAvailable':200,
           'rentFresh':199,'rentFailed':1,'pendingTrade':['00002'],'pendingRent':['00001']}
        obj=dict(schema=2,month=YM,source='molit',fetchedAt=DATE,districtCount=200,repairVersion=1,
                 coverage=c,districtSlices=slices,rows=rows,firstSeen=[None]*len(rows))
        u.write_json(td/'data'/f'{YM}.json',obj)
        return obj

    def context(self,td):
        stack=ExitStack()
        for module in (f,u):
            stack.enter_context(patch.object(module,'ROOT',td))
            stack.enter_context(patch.object(module,'DATA',td/'data'))
        stack.enter_context(patch.object(f,'districts_for',return_value=DIST))
        stack.enter_context(patch.object(f,'now_kst',return_value=NOW))
        stack.enter_context(patch.object(f.time,'sleep'))
        stack.enter_context(patch.dict(os.environ,MOLIT_SERVICE_KEY='fake'))
        stack.enter_context(patch.object(sys,'argv',['fetch_data.py','--mode','repair','--from-month',str(YM)]))
        stack.enter_context(patch.dict(f.BLOCKED,{},clear=True))
        stack.enter_context(patch.dict(f.CALLS,trade=0,rent=0))
        stack.enter_context(patch.dict(f.BUDGET,trade=1000,rent=1300))
        stack.enter_context(patch.object(f,'DEADLINE',float('inf')))
        return stack

    def test_three_pass_success_exact_calls_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);old=self.fixture(td);calls=Counter()
            def api(kind,code,*args):
                calls[kind,code]+=1
                if kind=='rent' and calls[kind,code]<3:raise f.ApiError('temporary error')
                return [rent()] if kind=='rent' else [sale()]
            with self.context(td),patch.object(f,'get_all',side_effect=api):
                self.assertEqual(f.main(),0)
                self.assertEqual(calls,{('rent','00001'):3,('trade','00002'):1})
                result=json.loads((td/'data'/f'{YM}.json').read_text())
                self.assertEqual(result['rows'][0],old['rows'][0])
                self.assertEqual(result['districtSlices']['00000']['tradeAt'],DATE)
                self.assertEqual(result['coverage']['fresh'],200)
                self.assertEqual(result['coverage']['rentFresh'],200)
                st=json.loads((td/'collection_status.json').read_text())
                self.assertEqual(st['state'],'ok')
                self.assertEqual([x['round'] for x in st['results']],[1,2,3])
                self.assertFalse(any(x['month']==YM for x in st['recovery']['months']))
                manifest=json.loads((td/'manifest.json').read_text())
                self.assertFalse(any(x['month']==YM for x in manifest['collection']['recovery']['months']))
                self.assertEqual(f.main(),0)
                self.assertEqual(sum(calls.values()),4)

    def test_blocked_api_defers_across_runs_without_repeating_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);self.fixture(td);calls=Counter()
            def api(kind,code,*args):
                calls[kind,code]+=1
                if kind=='rent':
                    f.block('rent','HTTP 429')
                    raise f.ApiError('HTTP 429')
                return [sale()]
            with self.context(td),patch.object(f,'get_all',side_effect=api):
                self.assertEqual(f.main(),2)
                self.assertEqual(calls,{('rent','00001'):1,('trade','00002'):1})
                result=json.loads((td/'data'/f'{YM}.json').read_text())
                self.assertTrue(result['districtSlices']['00001']['rentPending'])
                self.assertEqual(result['districtSlices']['00001']['rentError'],'HTTP 429')
                self.assertEqual(result['rows'][1][9],20000)
                self.assertEqual(result['coverage']['pendingRent'],['00001'])
            with self.context(td),patch.object(f,'get_all',return_value=[rent()]) as api2:
                self.assertEqual(f.main(),0)
                api2.assert_called_once_with('rent','00001',YM,'fake')

    def test_new_month_rent_success_without_any_sale_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp)
            def api(kind,*args):
                if kind=='trade':raise f.ApiError('temporary outage')
                return [rent()]
            with self.context(td),patch.object(f,'get_all',side_effect=api):
                self.assertEqual(f.main(),2)
                obj=json.loads((td/'data'/f'{YM}.json').read_text())
                self.assertEqual(obj['rows'],[])
                self.assertIsNone(obj['fetchedAt'])
                self.assertEqual(obj['coverage']['rentFresh'],200)
                self.assertEqual(obj['coverage']['fresh'],0)
                self.assertEqual(len(obj['districtSlices']['00000']['rentStats']),1)
            with self.context(td),patch.object(f,'get_all',return_value=[sale()]) as api2:
                self.assertEqual(f.main(),0)
                self.assertEqual(api2.call_count,200)
                self.assertTrue(all(c.args[0]=='trade' for c in api2.call_args_list))
                obj=json.loads((td/'data'/f'{YM}.json').read_text())
                self.assertEqual(len(obj['rows']),200)
                self.assertEqual(obj['rows'][0][9],30000)

    def test_v2_exact_coverage_validation_rejects_false_green(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);obj=self.fixture(td)
            obj.update(repairVersion=2,districtCodes=sorted(DIST))
            u.validate_month(obj,YM)
            obj['districtSlices']['00003']['rentPending']=True
            with self.assertRaises(ValueError):u.validate_month(obj,YM)

    def test_contradictory_empty_response_rejected(self):
        with self.assertRaises(f.ApiError):
            f.parse_page(b'<response><resultCode>03</resultCode><totalCount>1</totalCount></response>')

    def test_old_fast_rent_gap_inferred_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);obj=self.fixture(td)
            obj.pop('repairVersion')
            obj['coverage'].update(tradeOnly=True,rentFailed=0)
            obj['districtSlices']['00001'].pop('rentPending')
            obj['districtSlices']['00001']['rentAt']='2026-12-25T10:00:00+09:00'
            with self.context(td):
                self.assertTrue(f.old_parts(obj)['00001']['rentPending'])

if __name__=='__main__':unittest.main()

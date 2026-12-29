import unittest
from unittest.mock import patch
import fetch_data as f
from data_integrity import evidence
from update_all import freshness_metadata
from test_repair import sale,rent,YM
class GuardStatusTests(unittest.TestCase):
    def test_timestamps_separate_success_from_attempt(self):
        obj={'districtSlices':{'11110':{'tradeAt':'2026-12-29T12:00:00+09:00','rentAt':'2026-12-29T16:00:00+09:00','tradeAttemptAt':'2026-12-29T18:00:00+09:00'},'11140':{'tradeAt':'2026-12-29T13:00:00+09:00','rentAt':'invalid'}}}
        a=freshness_metadata(obj,['11110','11140'])
        self.assertEqual(a['trade'],{'known':2,'oldest':'2026-12-29T12:00:00+09:00','latest':'2026-12-29T13:00:00+09:00'})
        self.assertEqual(a['rent']['known'],1)
    def test_join_tampering_targets_rent_only(self):
        code='11110';d={code:['서울','종로']}
        with patch.object(f,'get_all',side_effect=lambda kind,*a:[sale() if kind=='trade' else rent()]):
            p=f.collect_district(code,d[code],YM,'key',None,True)
        self.assertTrue(evidence('trade',p,code,YM));self.assertTrue(evidence('rent',p,code,YM))
        p['rows'][0][9]+=1
        self.assertTrue(evidence('trade',p,code,YM));self.assertFalse(evidence('rent',p,code,YM))
        self.assertEqual(f.repair_targets(d,{code:p},YM),{code:(False,True)})
        with patch.object(f,'get_all',return_value=[rent()]) as api:
            p=f.collect_district(code,d[code],YM,'key',p,True,False)
        self.assertEqual(api.call_count,1)
        self.assertTrue(evidence('rent',p,code,YM))
        p['tradeAudit']['queryCode']='11140'
        self.assertFalse(evidence('trade',p,code,YM))

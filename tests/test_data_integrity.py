import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from collections import Counter
import fetch_data as f
import update_all as u
from data_integrity import ALIASES,report,evidence
from test_repair import sale,rent,DATE,YM,row
from district_rules import districts_for
class IntegrityTests(unittest.TestCase):
    def test_27_alias_codes_unique_and_match_config(self):
        d=districts_for(202612,Path(__file__).resolve().parents[1])
        self.assertEqual(set(ALIASES),{c for c in d if c.startswith(('29','46'))})
        self.assertEqual(len(set(ALIASES.values())),27)
        self.assertEqual(ALIASES['29200'],'12330');self.assertEqual(ALIASES['46110'],'12110')
    def test_current_code_used_for_old_month_and_no_double_count(self):
        code='29110'
        with patch.object(f,'get_all',side_effect=lambda k,c,*a:[dict(sale() if k=='trade' else rent(),sggCd=c)]) as api:
            p=f.collect_district(code,['광주광역시','동구'],YM,'key',None,True)
        self.assertEqual([x.args[1] for x in api.call_args_list],['12210','12210'])
        self.assertTrue(evidence('trade',p,code,YM));self.assertTrue(evidence('rent',p,code,YM))
        self.assertEqual(p['tradeAudit']['queryCode'],'12210')
        self.assertEqual(len(p['rows']),1)
    def test_old_alias_fallback_on_empty_and_historical(self):
        with patch.object(f,'get_all',side_effect=lambda k,c,*a:[] if c=='12210' else [dict(sale(),sggCd=c)]) as api:
            p=f.collect_district('29110',['광주광역시','동구'],YM,'key',None,False)
        self.assertEqual([x.args[1] for x in api.call_args_list],['12210','29110'])
        self.assertTrue(evidence('trade',p,'29110',YM))
    def test_province_zero_remains_pending_after_double_zero(self):
        with patch.object(f,'get_all',return_value=[]):
            p=f.collect_district('29110',['광주광역시','동구'],YM,'key',None,True)
        self.assertTrue(p['tradeAudit']['repeatConfirmed'])
        self.assertEqual(report({'29110':['광주광역시','동구']},{'29110':p},YM)['state'],'pending')
        self.assertEqual(f.repair_targets({'29110':['광주광역시','동구']},{'29110':p},YM),{'29110':(True,True)})
    def test_rent_service_validates_region_and_counts_nonmatching(self):
        with patch.object(f,'get_all',return_value=[dict(rent(),sggCd='12330')]):
            p=f.collect_district('29110',['광주광역시','동구'],YM,'key',None,True,False)
        self.assertTrue(p['rentPending'])
        rows=[rent(),dict(rent(),monthlyRent='50'),dict(rent(),jibun='')]
        with patch.object(f,'get_all',return_value=rows):
            p=f.collect_district('29110',['광주광역시','동구'],YM,'key',None,True,False)
        a=p['rentAudit'];self.assertEqual((a['apiTotal'],a['jeonse'],a['stored'],a['unmatchedAddress'],a['monthlyRent']),(3,2,1,1,1))
        self.assertTrue(evidence('rent',p,'29110',YM));p['rentStats'][0][4]+=1
        self.assertFalse(evidence('rent',p,'29110',YM))
    def test_disagreeing_empty_response_preserves_existing(self):
        old=dict(rows=[row()],firstSeen=[None],tradeAt=DATE,rentAt=DATE)
        with patch.object(f,'get_all',side_effect=[[],[sale()]]):
            p=f.collect_district('11110',['서울','종로'],YM,'key',old,False)
        self.assertTrue(p['tradePending']);self.assertEqual(p['rows'],old['rows'])
    def test_complete_existing_zero_districts_recovered_and_persisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);district={str(i).zfill(5):['서울','종로'] for i in range(200)}
            district.update({'29110':['광주광역시','동구'],'46110':['전라남도','목포시']})
            rows=[];slices={}
            for code in sorted(district):
                part={'start':len(rows),'count':0,'tradeAt':DATE,'rentAt':DATE,'rentStats':[]}
                if code not in ALIASES:
                    r=row();stats=[['동','단지','1',84.9,20000,1]];part.update(count=1,rentStats=stats,tradeAudit=f.audit('trade',code,YM,[sale()],[r],DATE,False),rentAudit=f.audit('rent',code,YM,[rent()],stats,DATE,False,{'jeonse':1,'monthlyRent':0,'unmatchedAddress':0,'stored':1}))
                    rows.append(r)
                slices[code]=part
            n=len(district)
            obj=dict(schema=2,month=YM,source='molit',fetchedAt=DATE,districtCount=n,repairVersion=2,districtCodes=sorted(district),coverage=dict(expected=n,available=n,fresh=n,failed=0,rentAvailable=n,rentFresh=n,rentFailed=0,pendingTrade=[],pendingRent=[]),rows=rows,firstSeen=[None]*len(rows),districtSlices=slices)
            u.write_json(root/'data'/f'{YM}.json',obj)
            with patch.object(f,'ROOT',root),patch.object(f,'DATA',root/'data'),patch.object(f,'districts_for',return_value=district),patch.object(f,'get_all',side_effect=lambda k,c,*a:[sale() if k=='trade' else rent()]) as api:
                self.assertTrue(f.needs_recovery(YM));result=f.collect_month(YM,'key',True,True)
                self.assertTrue(result['saved']);self.assertEqual(result['integrity']['state'],'verified')
                self.assertEqual(Counter(x.args[1] for x in api.call_args_list),{'12210':2,'12110':2})
                self.assertFalse(f.needs_recovery(YM))
if __name__=='__main__':unittest.main()

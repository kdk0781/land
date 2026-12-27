"""Offline verification: stable, disagreeing, blocked and checkpointed counts."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime
from smart_validation import validate_legacy,compare_provinces,trade_digest
import fetch_data as f
import update_all as u
import test_history as hmod
from test_history import DIST,YM,raw,legacy_row

def row(i=0):
    x=legacy_row();x[10]=False;x[8]+=i
    return x
def part(rows):
    return {'rows':rows,'firstSeen':[None]*len(rows),'tradeAt':'2026-12-27T20:00:00+09:00','rentAt':'2026-12-27T20:00:00+09:00','tradePending':False,'rentPending':False}
def stamp():return '2026-12-27T20:00:00+09:00'
class ValidationTests(unittest.TestCase):
    def test_moderate_drop_independent_match_and_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);h=hmod.HistoryTests();p=h.fixture(td,260);before=p.read_bytes()
            with h.env(td),patch.object(f,'get_all',side_effect=lambda k,*a:[raw(k)]) as api:
                result=f.collect_month(YM,'key',True,repair=True)
                self.assertTrue(result['saved']);self.assertEqual(result['validation']['state'],'verified')
                self.assertEqual(result['validation']['verifiedDistricts'],200)
                self.assertEqual(api.call_count,600)
                archive=td/'recovery_archive'/f'{YM}.json';self.assertEqual(archive.read_bytes(),before)
                self.assertEqual(json.loads(p.read_text())['source'],'molit')
                u.build_manifest();m=json.loads((td/'manifest.json').read_text())['months'][0]
                self.assertEqual(m['smartValidation']['state'],'verified')
    def test_repeat_evidence_and_severe_hold(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'audit.json';d={'11110':['서울','종로']}
            a={'11110':part([row(i) for i in range(4)])};old=[row(i) for i in range(10)]
            calls=[]
            def fetch(c,x):calls.append(c);return x
            result=validate_legacy(old,a,d,p,fetch,lambda:True,stamp)
            self.assertEqual(result['reason'],'extreme-drop');self.assertEqual(len(calls),1)
            result=validate_legacy(old,a,d,p,fetch,lambda:True,stamp)
            self.assertEqual(result['state'],'held');self.assertEqual(len(calls),1)
            # Changed legacy base invalidates prior audit.
            validate_legacy(old+[row(100)],a,d,p,fetch,lambda:True,stamp)
            self.assertEqual(len(calls),2)
    def test_disagreement_does_not_replace_and_next_stable_accepts(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'audit.json';d={'11110':['서울','종로']}
            a={'11110':part([row(i) for i in range(7)])};old=[row(i) for i in range(10)]
            before=trade_digest(a['11110']['rows'])
            candidates=iter([part([row(i) for i in range(6)]),part([row(i) for i in range(5)])])
            result=validate_legacy(old,a,d,p,lambda *_:next(candidates),lambda:True,stamp)
            self.assertEqual(result['state'],'held');self.assertEqual(trade_digest(a['11110']['rows']),before)
            new=part([row(i) for i in range(8)])
            result=validate_legacy(old,a,d,p,lambda *_:new,lambda:True,stamp)
            self.assertEqual(result['state'],'verified');self.assertEqual(len(a['11110']['rows']),8)
    def test_skip_other_province_and_resume_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'audit.json';d={'11110':['서울','종로'],'11140':['서울','중구'],'41110':['경기','수원']}
            old=[row(i) for i in range(20)];a={'11110':part([row(i) for i in range(7)]),'11140':part([row(i) for i in range(7)]),'41110':part([])}
            calls=[]
            def fetch(c,x):calls.append(c);return x
            result=validate_legacy(old,a,d,p,fetch,lambda:len(calls)<1,stamp)
            self.assertEqual(result['pendingDistricts'],1)
            result=validate_legacy(old,a,d,p,fetch,lambda:True,stamp)
            self.assertEqual(result['state'],'verified');self.assertEqual(calls,['11110','11140'])
    def test_counts_preserve_repeated_rows_and_cancel_metadata(self):
        d={'11110':['서울','종로']};r=row();cancel=row();cancel[10]=True
        a={'11110':part([r,r,cancel])}
        v=compare_provinces([legacy_row()]*3,a,d)[0]
        self.assertEqual(v['candidate'],3);self.assertEqual(v['candidateComparableRepeats'],2)
        self.assertEqual(v['candidateCancelled'],1)
        self.assertNotEqual(trade_digest([r]),trade_digest([r,r]))
    def test_empty_reread_preserves_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'audit.json';d={'11110':['서울','종로']}
            old=[row(i) for i in range(10)];a={'11110':part([row(i) for i in range(7)])}
            result=validate_legacy(old,a,d,p,lambda *_:part([]),lambda:True,stamp)
            self.assertEqual(result['state'],'held');self.assertEqual(len(a['11110']['rows']),7)
if __name__=='__main__':unittest.main()

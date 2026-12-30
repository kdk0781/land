import unittest
from unittest.mock import patch
import fetch_data as F
class FastReserveTests(unittest.TestCase):
    def setUp(self):
        self.result={'saved':True,'coverage':{'pendingTrade':['11110']}}
        self.budget=F.BUDGET.copy()
    def tearDown(self):
        F.BUDGET.update(self.budget)
    def test_reserve_only_for_pending_first_fast_round(self):
        with patch.object(F,'BLOCKED',{}),patch.object(F,'DEADLINE',float('inf')),patch.dict(F.BUDGET,trade=350):
            self.assertTrue(F.fast_repair_reserve(self.result,'fast',1))
            self.assertEqual(F.BUDGET['trade'],450)
            self.assertFalse(F.fast_repair_reserve(self.result,'fast',2))
            self.assertFalse(F.fast_repair_reserve(self.result,'repair',1))
            self.assertFalse(F.fast_repair_reserve({'saved':True},'fast',1))
            self.assertFalse(F.fast_repair_reserve({'saved':False,'coverage':{'pendingTrade':['11110']}},'fast',1))
    def test_provider_block_and_deadline(self):
        with patch.object(F,'BLOCKED',{'trade':'HTTP 429'}),patch.dict(F.BUDGET,trade=350):
            self.assertFalse(F.fast_repair_reserve(self.result,'fast',1))
            self.assertEqual(F.BUDGET['trade'],350)
        with patch.object(F,'BLOCKED',{}),patch.object(F,'DEADLINE',0):
            self.assertFalse(F.fast_repair_reserve(self.result,'fast',1))
    def test_configurable_limit(self):
        import os
        for value,expected in [('0',0),('25',25),('500',100),('-1',0),('bad',100)]:
            with patch.dict(os.environ,{'REALDASH_FAST_REPAIR_RESERVE':value}):
                self.assertEqual(F.fast_reserve_limit(),expected)

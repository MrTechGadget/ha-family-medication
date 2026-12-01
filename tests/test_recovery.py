# SPDX-License-Identifier: GPL-3.0-or-later
import sys, unittest
from pathlib import Path
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'home-assistant'))
from state_engine import Engine
from recovery_reference import recover

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.z = ZoneInfo('America/New_York')
        self.start = datetime(2026, 11, 29, 6, tzinfo=self.z)
        self.now = self.start.replace(hour=14)
        self.periods = {p:(time(h),time(h)) for p,h in [('morning',7),('afternoon',13),('evening',20)]}
        self.e = Engine()
    def test_offline_recovery_and_replay(self):
        other = self.e.add('other','morning',self.start)
        current = recover(self.e,'p1',self.start,self.now,self.periods,self.z)
        self.assertEqual(current.period,'afternoon')
        self.assertEqual(current.status,'due')
        self.assertEqual([d.status for d in self.e.doses.values() if d.profile=='p1'],['missed','due'])
        self.assertEqual(self.e.doses[other].status,'scheduled')
        saved = self.e.dumps()
        recover(self.e,'p1',self.start,self.now,self.periods,self.z)
        self.assertEqual(saved,self.e.dumps())
    def test_preserve_taken_and_skip(self):
        a=self.e.add('p1','morning',self.start.replace(hour=7))
        self.e.acknowledge('p1',a,self.start.replace(hour=7),'p1','phone')
        b=self.e.add('p1','afternoon',self.start.replace(hour=13))
        self.e.skip('p1',b,self.start.replace(hour=13),'p1','phone')
        recover(self.e,'p1',self.start,self.now,self.periods,self.z)
        self.assertEqual(self.e.doses[a].status,'taken')
        self.assertEqual(self.e.doses[b].status,'skipped')
    def test_multiday_and_ambiguity(self):
        end=self.start+timedelta(days=1,hours=13)
        recover(self.e,'p1',self.start,end,self.periods,self.z)
        self.assertEqual(sum(d.status=='missed' for d in self.e.doses.values()),4)
        saved=self.e.dumps()
        self.assertFalse(self.e.physical('p1',end,1,60))
        self.assertEqual(saved,self.e.dumps())
        current=self.e.current('p1',end)
        self.assertTrue(self.e.acknowledge('p1',current.id,end,'p1','phone',60))
    def test_conflict_atomic(self):
        saved=self.e.dumps()
        with self.assertRaises(ValueError):
            recover(self.e,'p1',self.start,self.now,dict(self.periods,evening=(time(7),time(7))),self.z)
        self.assertEqual(saved,self.e.dumps())
    def test_expired_deferral(self):
        a=self.e.add('p1','morning',self.start.replace(hour=7))
        self.e.defer('p1',a,self.start.replace(hour=7),120,'work')
        recover(self.e,'p1',self.start,self.now,self.periods,self.z)
        self.assertEqual(self.e.doses[a].status,'missed')
        self.assertIsNone(self.e.doses[a].destination)

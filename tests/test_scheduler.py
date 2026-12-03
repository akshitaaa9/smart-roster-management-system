import unittest
from datetime import date
from collections import Counter
from scheduler import generate, validate, required, day_match, month_dates
from seed import seed
from app import mutate

M='2026-12'
class RosterTests(unittest.TestCase):
    def setUp(self):
        self.s=seed();self.r=generate(self.s,M);self.s['rosters'][M]=self.r
    def test_dataset(self):
        self.assertEqual(len(self.s['employees']),32)
        counts=Counter()
        for b in self.s['brands']:
            ids={r['id'] for r in self.s['rules'] if r['brand']==b['id']}
            counts[len({a['employee'] for a in self.s['assignments'] if a['rule'] in ids})]+=1
        self.assertEqual(counts[1],20);self.assertEqual(sum(counts.values()),25)
        self.assertEqual(counts[2]+counts[3],5)
    def test_calendar(self):
        rules={r['id']:r for r in self.s['rules']};h=self.s['holidays']
        self.assertEqual(required(rules['B01-CS-AM'],date(2026,12,25),h),1)
        self.assertEqual(required(rules['B05-CS-AM'],date(2026,12,25),h),0)
        self.assertEqual(required(rules['B02-CS-AM'],date(2026,12,6),h),0)
        self.assertEqual(required(rules['B24-CS-AM'],date(2026,12,7),h),2)
    def test_no_double_booking_or_ineligible_staff(self):
        for d in month_dates(M):
            dem,staff,assigned,cand,occupied=day_match(self.s,d,self.r[d.isoformat()]);rules={r['id']:r for r in self.s['rules']}
            slots=[(e,rules[rid]['block']) for rid,es in staff.items() for e in es]
            self.assertEqual(len(slots),len(set(slots)))
            for rid,es in staff.items():
                self.assertLessEqual(len(es),dem[rid]);self.assertTrue(set(es)<=set(cand[rid]))
    def test_leave_backup_and_incremental_change(self):
        before=validate(self.s,M,self.r);other=dict(self.r['2026-12-08'])
        mutate(self.s,M,{'action':'event','employee':'E01','date':'2026-12-07','status':'L'})
        after=validate(self.s,M,self.r);self.assertEqual(after['mandatory'],before['mandatory']+2)
        self.assertEqual(self.r['2026-12-08'],other)
        self.assertEqual(self.r['2026-12-07']['E01'],'L')
        gap=next(x for x in after['issues'] if x.get('rule')=='B01-CS-AM' and x['date']=='2026-12-07')
        mutate(self.s,M,{'action':'backup','employee':gap['backups'][0]['id'],'rule':gap['rule'],'date':gap['date']})
        self.assertEqual(validate(self.s,M,self.r)['mandatory'],after['mandatory']-1)
    def test_hard_leave_cannot_be_overridden(self):
        self.r['2026-12-10']['E03']='W';v=validate(self.s,M,self.r)
        self.assertEqual(v['actual']['2026-12-10']['E03'],'L')
        self.assertTrue(any(i['type']=='Availability rule' and i.get('employee')=='E03' for i in v['issues']))
    def test_publish_rejects_invalid(self):
        with self.assertRaises(ValueError):mutate(self.s,M,{'action':'publish'})
    def test_maximum_matching_reassigns_flexible_employee(self):
        # A can cover either rule, B only the first. Two slots can be filled.
        s=seed();s['rules']=[r for r in s['rules'] if r['id'] in ('B01-CS-AM','B02-CS-AM')]
        s['assignments']=[{'employee':'E01','rule':'B01-CS-AM','date':''},{'employee':'E02','rule':'B01-CS-AM','date':''},{'employee':'E01','rule':'B02-CS-AM','date':''}]
        result=day_match(s,date(2026,12,7),{'E01':'W','E02':'W'});self.assertEqual(len(result[4]),2)
    def test_weekly_offs_full_weeks(self):
        v=validate(self.s,M,self.r);self.assertFalse(any(x['type']=='Weekly off missing' for x in v['issues']))

if __name__=='__main__':unittest.main()

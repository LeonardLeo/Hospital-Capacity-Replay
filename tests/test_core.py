import unittest,tempfile,csv
from pathlib import Path
from capacity.core import connect,ingest,snapshot,FIELDS
from capacity.forecast import predict,point,evaluate,shift
from capacity.acquire import Links
class CoreTests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)/'data.csv';self.db=connect(':memory:')
 def tearDown(self):self.db.close();self.tmp.cleanup()
 def add(self,id,pub,rows,kind='synthetic'):
    with self.p.open('w',newline='') as f:w=csv.writer(f);w.writerow(FIELDS);w.writerows(rows)
    return ingest(self.db,self.p,id,pub,'fixture',kind)
 def test_publication_and_revision(self):
    self.add('a','2025-01-04',[('A','Trust','2025-01-01',100,90)])
    self.add('b','2025-01-10',[('A','Trust','2025-01-01',100,95)])
    self.assertEqual(snapshot(self.db,'A','2025-01-03'),[])
    self.assertEqual(snapshot(self.db,'A','2025-01-04')[0]['occupancy'],90)
    self.assertEqual(snapshot(self.db,'A','2025-01-10')[0]['occupancy'],95)
    self.assertEqual(snapshot(self.db,'A','2025-01-01','retrospective')[0]['occupancy'],95)
 def test_undated_not_public(self):
    self.add('a',None,[('A','Trust','2025-01-01',100,90)])
    self.assertEqual(snapshot(self.db,'A','2026-01-01'),[])
 def test_conflicting_variants(self):
    for id,c in [('a',90),('b',95)]:self.add(id,'2025-01-04',[('A','Trust','2025-01-01',100,c)])
    self.assertEqual(snapshot(self.db,'A','2025-01-04')[0]['quality'],'conflicting releases')
 def test_missing_and_invalid_preserved(self):
    self.add('a','2025-01-05',[('A','Trust','2025-01-01',100,''),('A','Trust','2025-01-02',0,0),('A','Trust','2025-01-03',100,101)])
    self.assertEqual([x['quality'] for x in snapshot(self.db,'A','2025-01-05')],['missing','zero open beds','occupied exceeds open'])
 def test_immutable(self):
    r=[('A','Trust','2025-01-01',100,90)];self.add('a','2025-01-04',r);self.assertEqual(self.add('a','2025-01-04',r),1)
    with self.assertRaises(ValueError):self.add('a','2025-01-04',[('A','Trust','2025-01-01',100,91)])
 def test_duplicate_rolls_back(self):
    r=[('A','Trust','2025-01-01',100,90)]
    with self.assertRaises(ValueError):self.add('a','2025-01-04',r+r)
    self.assertEqual(self.db.execute('select count(*) from release').fetchone()[0],0)
 def test_no_mixed_data(self):
    r=[('A','Trust','2025-01-01',100,90)];self.add('a','2025-01-04',r)
    with self.assertRaises(ValueError):self.add('b','2025-01-04',r,'official-normalized')
 def test_publication_before_observation(self):
    with self.assertRaises(ValueError):self.add('a','2025-01-01',[('A','Trust','2025-01-02',100,90)])
 def test_links(self):
    p=Links('https://www.england.nhs.uk/a/');p.feed('<a href="x.csv">Good</a><a href="https://evil.example/y.xlsx">Bad</a><a href="a.pdf">PDF</a>');self.assertEqual(len(p.links),1);self.assertIsNone(p.links[0]['published_on'])
class ForecastTests(unittest.TestCase):
 def history(self):return [{'observed_on':shift('2025-01-01',i),'occupancy':90+i%7} for i in range(100)]
 def test_weekday_and_calibration(self):
    h=self.history();p=predict(h,h[-1]['observed_on']);self.assertEqual(p['point'],90+100%7);self.assertEqual(p['lower'],p['upper']);self.assertEqual(p['probability'],0)
 def test_future_rejected(self):
    with self.assertRaises(ValueError):predict(self.history(),'2025-01-01')
 def test_no_bridge_over_missing_calendar_day(self):
    h=self.history();target=shift(h[-1]['observed_on'],1);h=[r for r in h if r['observed_on']!=shift(target,-7)];self.assertIsNone(point(h,target,'weekday'))
 def test_short_history_no_probability(self):self.assertIsNone(predict(self.history()[:8],'2025-01-08')['probability'])
 def test_common_dates_and_perfect_weekday(self):
    e=evaluate(self.history(),'2025-03-01','2025-04-10');self.assertEqual(e['common_dates'],41);self.assertEqual(e['metrics']['weekday']['mae_pp'],0);self.assertEqual(e['metrics']['weekday']['interval_coverage'],1)

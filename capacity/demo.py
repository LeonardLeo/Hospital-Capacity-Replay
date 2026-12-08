"""Generate explicitly synthetic data and a reproducible static research example."""
import csv,json,random,math,argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from datetime import date,timedelta
from .core import connect,ingest,snapshot,FIELDS
from .forecast import evaluate,predict,shift
from .published import evaluate_published
from .operations import pressure
ROOT=Path(__file__).resolve().parents[1]
TRUSTS=[('SIM-A','Northbank (synthetic)',620,0),('SIM-B','Eastmere (synthetic)',410,2),('SIM-C','Westford (synthetic)',780,-2)]
def generate(out):
    rng=random.Random(42);start=date(2025,4,1);weeks={}
    for i in range(365):
        d=start+timedelta(days=i);end=d+timedelta(days=6-d.weekday());publication=end+timedelta(days=4)
        # Exercise the actual Christmas schedule in a synthetic release calendar.
        if end.isoformat()=='2025-12-21':publication=date(2025,12,31)
        if end.isoformat()=='2025-12-28':publication=date(2026,1,2)
        for code,name,beds,bias in TRUSTS:
            n=beds+(18 if 240<=i<=300 else 0);rate=88+bias+5*math.exp(-((i-275)/48)**2)+1.8*math.sin(i*2*math.pi/7)+rng.gauss(0,1.4)
            c=max(0,min(n,round(n*rate/100)));weeks.setdefault(publication.isoformat(),[]).append((code,name,d.isoformat(),n,c))
    with closing(connect(out/'demo.sqlite')) as db:
        for pub,rows in sorted(weeks.items()):
            path=out/(pub+'.csv')
            with path.open('w',newline='') as f:w=csv.writer(f);w.writerow(FIELDS);w.writerows(rows)
            ingest(db,path,'sim-'+pub,pub,'Generated fixture, seed 42','synthetic')
        result={'kind':'synthetic','trusts':[],'default_date':'2026-01-12','default_threshold':95}
        for code,name,_,_ in TRUSTS:
            all_rows=snapshot(db,code,'2026-03-31','retrospective');by_day={r['observed_on']:r for r in all_rows};replays=[]
            published=evaluate_published(db,code,'2025-11-01','2026-03-31','2026-04-10')
            october=evaluate_published(db,code,'2025-10-02','2025-10-31','2026-04-10')
            published_by_date={r['date']:r for r in october['predictions']+published['predictions']}
            for row in all_rows:
                d=row['observed_on']
                if d<'2025-10-01' or d>='2026-03-31':continue
                for mode in ('published','retrospective'):
                    history=snapshot(db,code,d,mode);nextday=shift(d,1)
                    models=(published_by_date[nextday]['models'] if mode=='published' else {m:predict(history,d,m) for m in ('weekday','persistence','mean7')})
                    replays.append({'date':d,'mode':mode,'history':history[-28:],'models':models,'forecast':models['weekday'],'pressure':pressure(history,d),'actual':by_day.get(nextday)})
            result['trusts'].append({'code':code,'name':name,'replays':replays,'evaluation':evaluate(all_rows,'2025-11-01','2026-03-31'),'published_evaluation':published})
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',default='demo/index.html');a=p.parse_args();out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp:result=generate(Path(tmp))
    published={t['code']:t['published_evaluation'] for t in result['trusts']}
    (out.parent/'published-evaluation.json').write_text(json.dumps(published,indent=2,allow_nan=False),encoding='utf-8')
    out.write_text((ROOT/'web/index.html').read_text().replace('__PAYLOAD__',json.dumps(result,separators=(',',':'),allow_nan=False).replace('<','\\u003c')).replace('__APP_JS__',(ROOT/'web/app.js').read_text()))
    summary={t['code']:t['evaluation']['metrics'] for t in result['trusts']};(out.parent/'evaluation.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
if __name__=='__main__':main()

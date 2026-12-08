"""Calendar-aware baseline predictions and strictly prior residual calibration."""
from datetime import date,timedelta
from statistics import mean
import math

def shift(d,n):return (date.fromisoformat(d)+timedelta(days=n)).isoformat()
def point(history,target,method):
    values={r['observed_on']:r['occupancy'] for r in history if r['occupancy'] is not None and r['observed_on']<target}
    if method=='weekday':return values.get(shift(target,-7))
    if method=='persistence':return values.get(shift(target,-1))
    if method=='mean7':
        v=[values.get(shift(target,-i)) for i in range(1,8)]
        return mean(v) if all(x is not None for x in v) else None
    raise ValueError('Unknown baseline')

def quantile(xs,q):
    a=sorted(xs);i=(len(a)-1)*q;j=math.floor(i);return a[j]+(a[min(j+1,len(a)-1)]-a[j])*(i-j)

def predict(history,cutoff,method='weekday',threshold=95):
    if not 0<=threshold<=100:raise ValueError('Threshold outside range')
    if any(r['observed_on']>cutoff for r in history):raise ValueError('Future observation supplied')
    target=shift(cutoff,1);estimate=point(history,target,method)
    residuals=[]
    for r in history:
        d=r['observed_on']
        if d<shift(cutoff,-90) or r['occupancy'] is None:continue
        p=point(history,d,method)
        if p is not None:residuals.append(r['occupancy']-p)
    result={'target':target,'point':estimate,'lower':None,'upper':None,'probability':None,'calibration_n':len(residuals),'method':method,'threshold':threshold}
    if estimate is not None and len(residuals)>=30:
        result.update(lower=max(0,min(100,estimate+quantile(residuals,.1))),upper=max(0,min(100,estimate+quantile(residuals,.9))),probability=mean(max(0,min(100,estimate+e))>=threshold for e in residuals))
    return result

def evaluate(history,start,end,threshold=95):
    """Retrospective daily-availability experiment, common target dates across baselines."""
    methods=('weekday','persistence','mean7');actual={r['observed_on']:r['occupancy'] for r in history};predictions=[]
    d=start
    while d<=end:
        origin=shift(d,-1);train=[r for r in history if r['observed_on']<=origin]
        a=actual.get(d);p={m:predict(train,origin,m,threshold) for m in methods}
        if a is not None and all(v['point'] is not None and v['probability'] is not None for v in p.values()):predictions.append({'date':d,'actual':a,'models':p})
        d=shift(d,1)
    summaries={}
    for m in methods:
        pairs=[(r['actual'],r['models'][m]) for r in predictions];n=len(pairs)
        if not n:continue
        tp=fp=fn=tn=0
        for a,p in pairs:
            event=a>=threshold;alert=p['probability']>=.5
            tp+=event and alert;fp+=not event and alert;fn+=event and not alert;tn+=not event and not alert
        summaries[m]={'n':n,'mae_pp':mean(abs(a-p['point']) for a,p in pairs),'rmse_pp':math.sqrt(mean((a-p['point'])**2 for a,p in pairs)),'interval_coverage':mean(p['lower']<=a<=p['upper'] for a,p in pairs),'brier':mean((p['probability']-(a>=threshold))**2 for a,p in pairs),'tp':tp,'fp':fp,'fn':fn,'tn':tn}
    return {'start':start,'end':end,'threshold':threshold,'common_dates':len(predictions),'metrics':summaries,'predictions':predictions}

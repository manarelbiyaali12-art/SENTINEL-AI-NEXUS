"""Validation-only diagnostics; never alters active model or threshold."""
import numpy as np
from ml.evaluation import metrics as M

def wilson(k,n):
    if not n:return None
    z=1.959963984540054;p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [float(max(0,c-h)),float(min(1,c+h))]

def diagnostics(y,scores,amount,threshold):
    y=np.asarray(y);s=np.asarray(scores);a=np.asarray(amount)
    if not(len(y)==len(s)==len(a) and len(y) and np.isfinite(s).all() and np.isfinite(a).all() and set(np.unique(y))=={0,1} and np.all((s>=0)&(s<=1)) and np.all(a>=0)):
        raise ValueError('Invalid binary labelled score data')
    m=M.threshold_metrics(y,s,threshold);groups=[]
    for low,high in [(0,10),(10,100),(100,500),(500,np.inf)]:
        mask=(a>=low)&(a<high)
        if mask.any():
            g=M.threshold_metrics(y[mask],s[mask],threshold);groups.append({'label':f'{low}–{high}' if np.isfinite(high) else '500+', 'rows':int(mask.sum()),'frauds':int(y[mask].sum()),'metrics':g})
    sweep=[]
    for t in sorted(set(np.linspace(0,1,101).round(2).tolist()+[float(threshold)])):
        v=M.threshold_metrics(y,s,t);v['missed_amount']=float(a[(y==1)&(s<t)].sum());sweep.append(v)
    return {'source':'historical validation scores; no independent evaluation, no model update','rows':len(y),'frauds':int(y.sum()),'threshold':threshold,'ranking':M.ranking_metrics(y,s),'official':m,'precision_ci95_wilson':wilson(m['tp'],m['tp']+m['fp']),'recall_ci95_wilson':wilson(m['tp'],m['tp']+m['fn']),'sweep':sweep,'amount_groups':groups,'calibration':M.calibration_bins(y,s),'caveat':'Wilson intervals assume independent Bernoulli observations; temporal dependence not accounted for. Amount groups are descriptive, not fairness groups.'}

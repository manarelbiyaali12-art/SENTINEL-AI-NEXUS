"""Behavioral ablation. Compare two feature sets per dataset on fixed chronological blocks."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve,average_precision_score,confusion_matrix
from catboost import CatBoostClassifier

def history(key, seconds, amount, attributes):
    # Same time means simultaneous. Use a single boundary per (key, timestamp).
    t=np.asarray(seconds,dtype=np.int64)
    g=pd.factorize(pd.Series(key))[0].astype(np.int64)
    if g.min()<0 or np.any(np.diff(t)<0):
        raise ValueError("Missing group or unordered times")
    stride=int(t.max()-t.min()+200000)
    encoded=g*stride+(t-t.min())+90000
    order=np.argsort(encoded,kind='stable')
    seq=encoded[order]
    left=seq.searchsorted(encoded)
    first=seq.searchsorted(g*stride)
    count=left-first
    money=np.r_[0.,np.cumsum(np.asarray(amount,dtype=float)[order])]
    mean=(money[left]-money[first])/np.maximum(count,1)
    out={'past_count':count, 'first_seen':(count==0).astype(int),
         'past_mean':mean, 'relative_amount':np.log1p(amount)-np.log1p(mean),
         'gap_seconds':np.where(count,encoded-seq[left-1],-1)}
    for window in (300,3600,86400):
        start=seq.searchsorted(encoded-window)
        out['count_'+str(window)]=left-start
        out['sum_'+str(window)]=money[left]-money[start]
    for col,values in attributes.items():
        known=pd.Series(t).groupby([g,values],dropna=False).transform('min')
        out['new_'+col]=np.where(values.isna()|(count==0),-1,(known==t).astype(int))
    return pd.DataFrame(out)

def inputs(dataset,fold=None):
    if dataset=='Xente':
        d=pd.read_parquet('xente_mobile_money_uganda_real.parquet').sort_values('ts',kind='stable').reset_index(drop=True)
        t=d.ts.dt.as_unit('s').astype('int64').to_numpy()
        y=d.label.to_numpy(dtype=int)
        a,b=(int((d.split=='train').sum()),int((d.split!='test').sum()))
        assert list(d.split.iloc[[0,a,b]])==['train','validation','test']
        if fold:
            a,b,end=[int(np.searchsorted(t,t[int(len(t)*f)])) for f in fold]
            d=d.iloc[:end].copy()
            y,t=y[:end],t[:end]
        cols=['ProviderId','ProductId','ProductCategory','ChannelId','PricingStrategy']
        x=d[cols+['Amount','Value']].copy()
        behavior=history(d.user_id,t,d.Value.abs(),{c:d[c] for c in ['ProductId','ChannelId','ProviderId']})
        info={'groups':int(d.user_id.nunique())}
    else:
        cols=['ProductCD','card1','card2','card3','card4','card5','card6','addr1','addr2','P_emaildomain','R_emaildomain']
        d=pd.read_csv('train_transaction.csv',usecols=cols+['TransactionID','isFraud','TransactionAmt','TransactionDT','dist1','dist2'])
        identity=pd.read_csv('train_identity.csv',usecols=['TransactionID','DeviceType','DeviceInfo'])
        d=d.merge(identity,how='left',on='TransactionID',validate='one_to_one').sort_values('TransactionDT',kind='stable').reset_index(drop=True)
        t=d.TransactionDT.to_numpy(dtype=np.int64)
        y=d.isFraud.to_numpy(dtype=int)
        a,b=[int(np.searchsorted(t,t[int(len(t)*f)])) for f in (.7,.85)]
        cols+=['DeviceType','DeviceInfo']
        x=d[cols+['TransactionAmt','dist1','dist2']].copy()
        # A proxy, NOT a unique person, card or device identifier.
        key=pd.util.hash_pandas_object(d[['card1','card2','card3','card5','card6','P_emaildomain']],index=False)
        behavior=history(key,t,d.TransactionAmt,{c:d[c] for c in ['DeviceInfo','DeviceType','addr1','ProductCD']})
        info={'groups':int(key.nunique()),'device_info_known':int(d.DeviceInfo.notna().sum())}
    assert t[a-1]<t[a] and t[b-1]<t[b]
    categories={}
    for c in cols:
        mapping=pd.Index(x[c].iloc[:a].dropna().unique())
        categories[c]=mapping.tolist()
        x[c]=mapping.get_indexer(x[c])
    x['hour_bin']=(t//3600)%24
    if dataset=='Xente' and not fold:
        Path('categories.json').write_text(json.dumps(categories))
    return x,behavior,y,a,b,cols,info

def threshold(y,s):
    p,r,v=precision_recall_curve(y,s)
    valid=np.flatnonzero(p[:-1]>=.85)
    if len(valid):
        return float(v[max(valid,key=lambda i:(r[i],p[i],v[i]))]),'precision_floor'
    return float(v[np.argmax(5*p[:-1]*r[:-1]/np.maximum(4*p[:-1]+r[:-1],1e-12))]),'fallback_f2'

def metrics(y,s,t):
    tn,fp,fn,tp=map(int,confusion_matrix(y,s>=t,labels=[0,1]).ravel())
    return dict(tp=tp,fp=fp,fn=fn,tn=tn,precision=tp/max(tp+fp,1),recall=tp/(tp+fn),ap=float(average_precision_score(y,s)))

def run(dataset):
    x,h,y,a,b,cols,info=inputs(dataset)
    out=dict(rows=[a,b-a,len(y)-b],frauds=[int(z.sum()) for z in [y[:a],y[a:b],y[b:]]],**info)
    print(dataset,out,flush=True)
    test={}
    for label,frame in [('baseline',x),('behavior',pd.concat([x,h],axis=1))]:
        model=CatBoostClassifier(iterations=200,depth=6,learning_rate=.08,random_seed=42,
            thread_count=5,allow_writing_files=False,verbose=50,cat_features=cols,has_time=True)
        model.fit(frame.iloc[:a],y[:a])
        s=model.predict_proba(frame.iloc[a:b])[:,1]
        t,rule=threshold(y[a:b],s)
        out[label]=dict(threshold=t,rule=rule,validation=metrics(y[a:b],s,t))
        if dataset=='Xente':
            model.save_model('Xente_'+label+'.cbm')
        test[label]=(model,frame)
    Path(dataset+'_validation.json').write_text(json.dumps(out,indent=2))
    for label,(model,frame) in test.items():
        s=model.predict_proba(frame.iloc[b:])[:,1]
        out[label]['test']=metrics(y[b:],s,out[label]['threshold'])
        if dataset=='Xente':
            restored=CatBoostClassifier().load_model('Xente_'+label+'.cbm')
            np.testing.assert_allclose(restored.predict_proba(frame.iloc[b:])[:,1],s,atol=1e-10)
            if label=='behavior':
                d=pd.read_parquet('xente_mobile_money_uganda_real.parquet').sort_values('ts',kind='stable').reset_index(drop=True)
                positive=d.iloc[b:][y[b:]==1]
                print('Test fraud users',positive.user_id.nunique())
                for key in ['user_id','ChannelId','ProductCategory']:
                    out[key+'_fraud_groups']=int(positive[key].nunique())
                out['largest_fraud_group']=int(positive.user_id.value_counts().max())
                first=~d.iloc[b:].user_id.isin(d.iloc[:a].user_id).to_numpy()
                out['users_not_in_training']=metrics(y[b:][first],s[first],out[label]['threshold'])
                for k in (1,50,5000):
                    assert np.isfinite(s[:k]).all()
    Path(dataset+'.json').write_text(json.dumps(out,indent=2))
    print(out,flush=True)

if __name__=='__main__':
    import sys
    for dataset in sys.argv[1:] or ['Xente','IEEE']:
        run(dataset)


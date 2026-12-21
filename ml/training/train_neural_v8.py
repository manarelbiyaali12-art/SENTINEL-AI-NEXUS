"""Train experimental neural models on strict chronological ULB splits; never promotes RF."""
import argparse, json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score, roc_auc_score
from ml import config
from ml.training.selection import prepare, strict_feature_parts
from ml.evaluation.metrics import threshold_metrics
from ml.inference.neural_runtime import ARTIFACT, forward
from ml.inference.integrity import write_digest

def select_threshold(y,s):
    s=np.asarray(s);y=np.asarray(y)
    order=np.argsort(-s,kind="stable");v=s[order];l=y[order]
    ends=np.flatnonzero(np.r_[v[1:]!=v[:-1],True])
    tp=np.cumsum(l)[ends];fp=ends+1-tp;fn=l.sum()-tp
    f2=5*tp/np.maximum(1,5*tp+fp+4*fn)
    return float(v[ends[np.argmax(f2)]])

def train(csv:Path,output:Path):
    if output.exists(): raise FileExistsError("Neural artifact exists; no overwrite")
    raw=pd.read_csv(csv); tr,va,te=strict_feature_parts(prepare(raw),[.6,.8])
    scaler=StandardScaler().fit(tr[config.FEATURES])
    X,V,T=[scaler.transform(d[config.FEATURES]) for d in [tr,va,te]]
    y=tr.Class.to_numpy();v=va.Class.to_numpy();t=te.Class.to_numpy()
    rng=np.random.default_rng(42);pos=np.flatnonzero(y==1); extra=rng.choice(pos,size=len(pos)*20,replace=True)
    models={"mlp":MLPClassifier(hidden_layer_sizes=(64,32),alpha=.01,max_iter=60,random_state=42),
            "ae":MLPRegressor(hidden_layer_sizes=(24,12,24),alpha=.001,max_iter=60,random_state=42)}
    models["mlp"].fit(np.vstack([X,X[extra]]),np.r_[y,y[extra]])
    legit=X[y==0];models["ae"].fit(legit,legit)
    bundle={"features":config.FEATURES,"mean":scaler.mean_.tolist(),"scale":scaler.scale_.tolist(),
            "dataset_sha256":hashlib.sha256(csv.read_bytes()).hexdigest(),
            "splits":[{"rows":len(d),"frauds":int(d.Class.sum()),"time_min":float(d.Time.min()),"time_max":float(d.Time.max())} for d in [tr,va,te]],"models":{}}
    for kind,m in models.items():
        score=lambda x: m.predict_proba(x)[:,1] if kind=="mlp" else ((m.predict(x)-x)**2).mean(axis=1)
        sv,st=score(V),score(T);thr=select_threshold(v,sv)
        bundle["models"][kind]={"weights":[w.tolist() for w in m.coefs_],"biases":[b.tolist() for b in m.intercepts_],
            "threshold":thr,"epochs":int(m.n_iter_),"validation_ap":float(average_precision_score(v,sv)),
            "test_ap":float(average_precision_score(t,st)),"test_auc":float(roc_auc_score(t,st)),
            "test":threshold_metrics(t,st,thr)}
        for i in (0,len(T)//2,len(T)-1):
            assert np.isclose(forward(bundle,kind,te.iloc[i].to_dict())["score"],st[i],rtol=1e-8,atol=1e-10)
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("x",encoding="utf8") as f: json.dump(bundle,f,allow_nan=False)
    write_digest(output)
    print("Experimental neural models written:",output)
    return bundle
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--csv",type=Path,default=config.RAW_CSV);p.add_argument("--out",type=Path,default=ARTIFACT)
    a=p.parse_args();train(a.csv,a.out)

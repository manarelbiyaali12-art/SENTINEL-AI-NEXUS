"""Full offline PSI, ablation and recent-window audit, requires original labeled CSV.
Writes only an audit report, not the deployed model. Run from project root.
"""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score
from ml import config
from ml.training.selection import prepare, temporal_parts, strict_feature_parts
from ml.training.audit_scores_v7 import compare

def psi(reference, observed, bins=10, eps=1e-4):
    r,o=np.asarray(reference,dtype=float),np.asarray(observed,dtype=float)
    if not len(r) or not len(o) or not np.isfinite(r).all() or not np.isfinite(o).all():
        raise ValueError("PSI requires finite, nonempty arrays")
    # Quantiles from reference only. Retain observed values outside train range.
    inner=np.unique(np.quantile(r,np.linspace(0,1,bins+1)[1:-1]))
    if np.ptp(r)==0:
        inner=np.array([r[0],np.nextafter(r[0],np.inf)])
    edges=np.r_[-np.inf,inner,np.inf]
    a=np.histogram(r,edges)[0]/len(r);b=np.histogram(o,edges)[0]/len(o)
    a=np.maximum(a,eps); b=np.maximum(b,eps)
    a/=a.sum();b/=b.sum()
    return float(np.sum((b-a)*np.log(b/a)))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",type=Path,default=config.RAW_CSV)
    p.add_argument("--out",type=Path,default=config.REPORTS/"audit_drift_v7.json")
    args=p.parse_args()
    if not args.csv.is_file():raise SystemExit("Place original creditcard.csv in ml/datasets or provide --csv PATH")
    if args.out.exists():
        from datetime import datetime, timezone
        args.out=args.out.with_name(args.out.stem+"_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+args.out.suffix)
    raw=pd.read_csv(args.csv);clean=prepare(raw)
    train,valid,test=strict_feature_parts(clean,[.6,.8])
    parts=[train,valid,test]
    assert train.Time.max()<valid.Time.min() and valid.Time.max()<test.Time.min()
    hashes=[set(pd.util.hash_pandas_object(d[config.FEATURES],index=False)) for d in parts]
    assert not (hashes[0]&hashes[1] or hashes[0]&hashes[2] or hashes[1]&hashes[2])
    scaler=StandardScaler().fit(train[config.FEATURES])
    scaled=[scaler.transform(d[config.FEATURES]) for d in parts]
    drift=[]
    for i,f in enumerate(config.FEATURES):
        a,b=psi(train[f],valid[f]),psi(train[f],test[f])
        drift.append({"feature":f,"psi_validation":a,"psi_test":b,
                      "psi_scaled_validation":psi(scaled[0][:,i],scaled[1][:,i]),
                      "psi_scaled_test":psi(scaled[0][:,i],scaled[2][:,i]),
                      "reference_mean":float(train[f].mean()),"validation_mean":float(valid[f].mean()),
                      "test_mean":float(test[f].mean())})
    # No test-derived selection: drift features identified using train -> validation only.
    high=[d["feature"] for d in sorted(drift,key=lambda d:-d["psi_validation"]) if d["psi_validation"]>=.25]
    feature_sets={"all":config.FEATURES,"without_top3":[f for f in config.FEATURES if f not in high[:3]],
                  "without_drift":[f for f in config.FEATURES if f not in high]}
    params=dict(n_estimators=150,max_depth=12,min_samples_leaf=5,max_features="sqrt",
                class_weight="balanced_subsample",random_state=42,n_jobs=-1)
    mid=len(valid)//2
    # Models selected on initial validation block by AP; calibration assessment performed separately
    # from model training. Historical experiment, not new external evidence.
    recent=train.iloc[len(train)//2:]
    trials={};models={}
    for name,features,fit in [(k,v,train) for k,v in feature_sets.items()]+[("recent_half",config.FEATURES,recent)]:
        if not features or fit.Class.nunique()!=2:continue
        model=RandomForestClassifier(**params).fit(fit[features],fit.Class)
        v=model.predict_proba(valid[features])[:,1]
        trials[name]={"features":features,"fit_rows":len(fit),"fit_frauds":int(fit.Class.sum()),
                      "selection_ap":float(average_precision_score(valid.Class.iloc[:mid],v[:mid]))}
        models[name]=(model,features,v)
        print(name,trials[name]["selection_ap"],flush=True)
    selected=max(trials,key=lambda n:trials[n]["selection_ap"])
    # Only selected model and predeclared baseline are evaluated on final test.
    evaluations={}
    for name in dict.fromkeys(["all",selected]):
        model,features,v=models[name]
        t=model.predict_proba(test[features])[:,1]
        evaluations[name]=compare(pd.DataFrame({"y":valid.Class.to_numpy(),"score":v}),pd.DataFrame({"y":test.Class.to_numpy(),"score":t}),.35)
    result={"status":"retrospective full CSV audit; recent half means later historical train rows, not new external data",
            "raw_rows":len(raw),"clean_rows":len(clean),"strict_rows":sum(map(len,parts)),
            "splits":[{"name":n,"rows":len(d),"frauds":int(d.Class.sum()),"time_min":float(d.Time.min()),"time_max":float(d.Time.max())} for n,d in zip(["train","validation","test"],parts)],
            "feature_overlap":0,"drift":drift,"validation_drift_features":high,
            "selection":"AP on first half of validation; calibration fitted there, calibration and threshold selected on second half; no test selection",
            "trials":trials,"selected":selected,"evaluations":evaluations,"active_model_changed":False}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf8")
if __name__=="__main__":main()

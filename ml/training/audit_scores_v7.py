"""Retrospective score-only audit. Never writes the active model or official threshold."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from ml.evaluation import metrics as M
from ml import config

def scores_report(y, s):
    return {**M.ranking_metrics(y, s), "log_loss": float(log_loss(y, np.clip(s, 1e-15, 1-1e-15), labels=[0,1]))}

def point(y,s,t):
    m=M.threshold_metrics(y,s,t)
    p,r=m["precision"],m["recall"]
    return {**m,"f2":5*p*r/(4*p+r) if p+r else 0., "hypothetical_cost":5*m["fp"]+120*m["fn"]}

def thresholds(y,s):
    # Exact observed scores: tied scores always move together.
    order=np.argsort(-s,kind="stable")
    v=np.asarray(s)[order]; labels=np.asarray(y)[order]
    ends=np.flatnonzero(np.r_[v[:-1]!=v[1:],True])
    tp=np.cumsum(labels)[ends]; fp=ends+1-tp; fn=labels.sum()-tp
    f1=2*tp/np.maximum(1,2*tp+fp+fn)
    f2=5*tp/np.maximum(1,5*tp+fp+4*fn)
    cost=5*fp+120*fn
    return {k:point(y,s,float(v[ends[i]])) for k,i in
            (("f1",np.argmax(f1)),("f2",np.argmax(f2)),("cost",np.argmin(cost)))}

def logit(s):
    s=np.clip(np.asarray(s),1e-8,1-1e-8)
    return np.log(s/(1-s)).reshape(-1,1)

def compare(validation,test,official,score_column="score"):
    y=validation.y.to_numpy();s=validation.score.to_numpy();mid=len(y)//2
    if len(set(y[:mid]))!=2 or len(set(y[mid:]))!=2:
        raise ValueError("Both chronological validation blocks require both labels")
    lr=LogisticRegression(C=1.,max_iter=1000).fit(logit(s[:mid]),y[:mid])
    iso=IsotonicRegression(out_of_bounds="clip").fit(s[:mid],y[:mid])
    methods={"raw":lambda x:np.asarray(x),"sigmoid":lambda x:lr.predict_proba(logit(x))[:,1],"isotonic":iso.predict}
    comparisons={}
    for name,transform in methods.items():
        v=transform(s[mid:])
        comparisons[name]={"metrics":scores_report(y[mid:],v),"thresholds":thresholds(y[mid:],v)}
    chosen=min(comparisons,key=lambda n: comparisons[n]["metrics"]["log_loss"])
    test_y,test_s=test.y.to_numpy(),test[score_column].to_numpy()
    transformed=methods[chosen](test_s)
    t=comparisons[chosen]["thresholds"]["f2"]["threshold"]
    return {"fit_rows":mid,"fit_frauds":int(y[:mid].sum()),"selection_rows":len(y)-mid,"selection_frauds":int(y[mid:].sum()),
            "validation":comparisons,"selected_calibration":chosen,"selection_rule":"minimum log loss; threshold selected by F2 independently on second validation block",
            "official_validation_full":point(y,s,official),"official_validation_sweep":[point(y,s,t) for t in [.15,.25,.35,.5,.7,.9]],
            "test_rows":len(test_y),"test_frauds":int(test_y.sum()),
            "test_raw_official":{**scores_report(test_y,test_s),**point(test_y,test_s,official)},
            "test_selected":{**scores_report(test_y,transformed),**point(test_y,transformed,t)},
            "test_periods":[{"row_start":int(i[0]),"row_end":int(i[-1])+1,"frauds":int(test_y[i].sum()),
                             **point(test_y[i],transformed[i],t),**(scores_report(test_y[i],transformed[i]) if len(set(test_y[i]))==2 else {})}
                            for i in np.array_split(np.arange(len(test_y)),4)],
            "selected_parameters":{"sigmoid_coefficient":float(lr.coef_[0,0]),"sigmoid_intercept":float(lr.intercept_[0]),
                                   "isotonic_x":iso.X_thresholds_.tolist(),"isotonic_y":iso.y_thresholds_.tolist()}}

def main():
    r=config.REPORTS
    active=pd.read_csv(config.DATA_DIR/"validation_scores.csv")
    historical=pd.read_csv(r/"retraining_retrospective/test_scores.csv")
    # This CSV contains scores of the active historical model on the original test partition.
    stored=json.loads((r/"metrics.json").read_text(encoding="utf8"))
    raw=M.ranking_metrics(historical.y,historical.historical_score)
    if abs(raw["average_precision"]-stored["models"]["Random Forest"]["test"]["average_precision"])>1e-6:
        raise ValueError("Historical score provenance check failed")
    strict_v=pd.read_csv(r/"retraining_strict/validation_scores.csv")
    strict_t=pd.read_csv(r/"retraining_strict/test_scores.csv")
    strict_meta=json.loads((r/"retraining_strict.json").read_text(encoding="utf8"))
    official=float(stored["official_threshold"])
    report={"status":"retrospective; same ULB dataset, no independent external validation; no automatic promotion",
            "active_model_changed":False,"validation_order":"archived row order (chronological per training scripts); timestamps absent",
            "cost_assumptions":"5 per false positive, 120 per false negative; hypothetical",
            "active":compare(active,historical,official,"historical_score"),
            "strict_candidate":compare(strict_v,strict_t,float(strict_meta["validation"]["threshold"]))}
    (r/"audit_scores_v7.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf8")
    for n in ("active","strict_candidate"):
        x=report[n];print(n,x["selected_calibration"],"raw",x["test_raw_official"],"selected",x["test_selected"])
if __name__=="__main__":main()

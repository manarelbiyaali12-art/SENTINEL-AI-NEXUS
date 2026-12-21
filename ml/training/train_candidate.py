"""Reproducible candidate selection. No use of the previously inspected final test; no auto-promotion."""
import argparse, hashlib, json, time
from pathlib import Path
import joblib, numpy as np, pandas as pd, sklearn
from sklearn.metrics import average_precision_score
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from ml import config
from ml.training.selection import prepare, temporal_parts, temporal_folds
from ml.evaluation import metrics as M

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def xy(d):return d[config.FEATURES],d.Class.astype(int)
def prob(m,d):return m.predict_proba(d[config.FEATURES])[:,1]
def evaluate(m,d,t):return {**M.ranking_metrics(d.Class,prob(m,d)),**M.threshold_metrics(d.Class,prob(m,d),t)}
def make(name,params):
    if name=='RF':return RandomForestClassifier(**params,random_state=42,n_jobs=2)
    if name=='HGB':return HistGradientBoostingClassifier(**params,random_state=42,early_stopping=False)
    if name=='LR':return make_pipeline(StandardScaler(),LogisticRegression(**params,max_iter=500,random_state=42))
    return make_pipeline(StandardScaler(),MLPClassifier(**params,max_iter=40,random_state=42,early_stopping=False))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--csv',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--fixture-only',action='store_true',help='Synthetic integration smoke test; never eligible for deployment');a=p.parse_args()
    if a.out.exists() or a.out.resolve().is_relative_to(config.MODEL_PATH.parent.resolve()):raise SystemExit('Use a new candidate directory outside active models.')
    raw=pd.read_csv(a.csv); data=prepare(raw)
    if not a.fixture_only and (len(raw)!=284807 or int(raw.Class.sum())!=492):
        raise SystemExit('Expected complete historical ULB benchmark (284807 rows, 492 frauds). No substitute dataset.')
    # Train 60%, calibration 10%, threshold selection 10%, historical test 20% never scored.
    train,cal,valid,closed=temporal_parts(data,[.6,.7,.8]);folds=temporal_folds(train)
    grids=[('RF',dict(n_estimators=150,max_depth=d,min_samples_leaf=l,max_features='sqrt',class_weight=w)) for d,l in [(6,10),(8,5),(12,5),(16,10)] for w in [None,'balanced_subsample']]
    grids += [('HGB',dict(max_leaf_nodes=k,l2_regularization=1,max_iter=100)) for k in [15,31]]
    grids += [('LR',dict(C=c,class_weight='balanced')) for c in [.1,1.0]]
    grids += [('MLP',dict(hidden_layer_sizes=h,alpha=.01)) for h in [(32,),(64,32)]]
    trials=[];start=time.perf_counter();a.out.mkdir(parents=True)
    for name,params in grids:
        vals=[];fits=[]
        for tr,va in folds:
            m=make(name,params).fit(*xy(tr));vals.append(float(average_precision_score(va.Class,prob(m,va))));fits.append(float(average_precision_score(tr.Class,prob(m,tr))))
        trial={'family':name,'params':params,'cv_ap':float(np.mean(vals)),'cv_std':float(np.std(vals)),'cv_train_ap':float(np.mean(fits)),'cv_gap':float(np.mean(fits)-np.mean(vals)),'fold_ap':vals};trials.append(trial);print(trial,flush=True)
        (a.out/'trials.json').write_text(json.dumps(trials,indent=2))
    # Random Forest remains mandated; alternatives are reported, not silently deployed.
    candidates=[t for t in trials if t['family']=='RF'];best=max(t['cv_ap'] for t in candidates)
    chosen=min((t for t in candidates if t['cv_ap']>=best-.005),key=lambda t:(t['cv_gap'],-t['cv_ap']))
    m=make('RF',chosen['params']).fit(*xy(train))
    # Platt-style calibration on separate chronological calibration set. Retain raw RF scores for SHAP.
    calibrator=LogisticRegression(C=1.0).fit(prob(m,cal).reshape(-1,1),cal.Class)
    calibrated=calibrator.predict_proba(prob(m,valid).reshape(-1,1))[:,1];raw_scores=prob(m,valid)
    threshold=M.best_threshold_f2(valid.Class,raw_scores)
    tr_ap=float(average_precision_score(train.Class,prob(m,train)));va_ap=float(average_precision_score(valid.Class,raw_scores))
    model=a.out/'candidate.joblib';joblib.dump({'model':m,'features':config.FEATURES,'threshold':threshold,'calibrator':calibrator,'version':'fixture-only' if a.fixture_only else 'candidate-not-promoted','training_source_sha256':digest(a.csv),'last_seen_time':float(valid.Time.max())},model)
    report={'fixture_only':a.fixture_only,'dataset_sha256':digest(a.csv),'model_sha256':digest(model),'sklearn':sklearn.__version__,'raw_rows':len(raw),'clean_rows':len(data),'parts':[{'rows':len(x),'frauds':int(x.Class.sum()),'first':float(x.Time.min()),'last':float(x.Time.max())} for x in (train,cal,valid,closed)],'historical_test_scored':False,'chosen':chosen,'trials':trials,'train_ap':tr_ap,'validation_ap':va_ap,'gap':tr_ap-va_ap,'validation_raw':evaluate(m,valid,threshold),'validation_calibrated':M.ranking_metrics(valid.Class,calibrated),'calibration_bins_raw':M.calibration_bins(valid.Class,raw_scores),'calibration_bins_calibrated':M.calibration_bins(valid.Class,calibrated),'threshold':threshold,'duration_s':time.perf_counter()-start,'status':'candidate only; evaluate on independent later data, then perform controlled integration; no promotion'}
    (a.out/'candidate_report.json').write_text(json.dumps(report,indent=2));print('Candidate saved; active model unchanged.')
if __name__=='__main__':main()

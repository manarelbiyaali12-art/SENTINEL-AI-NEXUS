"""Platinum candidate-only benchmark: chronological CV, calibration, cost policy, no promotion.
Full mode requires original ULB CSV; smoke mode is exclusively synthetic integration.
"""
import argparse, json, time, platform
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.ensemble import VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.base import clone
from ml import config
from ml.training.selection import prepare, temporal_parts, temporal_folds, strict_feature_parts
from ml.training.train_candidate import make, digest
from ml.evaluation import metrics as M
from ml.evaluation.business import business_policy


from ml.training.adapters import CatBoostAdapter

def models(fixture=False):
    """All preprocessing lives in estimator pipelines; never fitted globally."""
    from xgboost import XGBClassifier
    from lightgbm import LGBMClassifier
    n=25 if fixture else 150
    result=[('RF_shallow','RF',make('RF',dict(n_estimators=n,max_depth=6,min_samples_leaf=10,max_features='sqrt',class_weight='balanced_subsample'))),
            ('RF_regular','RF',make('RF',dict(n_estimators=n,max_depth=12,min_samples_leaf=5,max_features='sqrt',class_weight=None))),
            ('LR','LR',make('LR',dict(C=.1,class_weight='balanced'))),
            ('HGB','HGB',make('HGB',dict(max_leaf_nodes=15,l2_regularization=2,max_iter=n))),
            ('MLP','MLP',make('MLP',dict(hidden_layer_sizes=(32,),alpha=.01))),
            ('XGB','XGB',XGBClassifier(n_estimators=n,max_depth=3,learning_rate=.05,subsample=.8,colsample_bytree=.8,reg_lambda=5,random_state=42,n_jobs=2,eval_metric='logloss')),
            ('LGBM','LGBM',LGBMClassifier(n_estimators=n,num_leaves=15,learning_rate=.05,min_child_samples=30,reg_lambda=5,random_state=42,n_jobs=2,verbosity=-1)),
            ('CAT','CAT',CatBoostAdapter(iterations=n))]
    if not fixture:
        result.extend([('RF_deep','RF',make('RF',dict(n_estimators=n,max_depth=16,min_samples_leaf=10,max_features='sqrt',class_weight='balanced_subsample'))),('LR_unweighted','LR',make('LR',dict(C=1,class_weight=None))),('HGB_wide','HGB',make('HGB',dict(max_leaf_nodes=31,l2_regularization=5,max_iter=n))),('MLP_deep','MLP',make('MLP',dict(hidden_layer_sizes=(64,32),alpha=.05)))])
    return result

def xy(d):return d[config.FEATURES],d.Class.astype(int)
def score(model,d):return model.predict_proba(d[config.FEATURES])[:,1]
def calibrate(calibrator,raw):return calibrator.predict_proba(raw.reshape(-1,1))[:,1]

def exact_f2_threshold(y,scores):
    """Find F2 at observed score values, even for rare-event calibrated probabilities."""
    p,r,t=precision_recall_curve(y,scores)
    den=4*p[:-1]+r[:-1]
    f=np.divide(5*p[:-1]*r[:-1],den,out=np.zeros_like(den),where=den>0)
    return float(t[np.flatnonzero(f==f.max())[-1]])


def benchmark(csv,out,fixture=False):
    if out.exists() or out.resolve().is_relative_to(config.MODEL_PATH.parent.resolve()):raise ValueError('New candidate directory outside active models required.')
    raw=pd.read_csv(csv)
    if not fixture and (len(raw)!=284807 or int(raw.Class.sum())!=492):raise ValueError('Expected complete ULB historical benchmark; never substitute generated data.')
    data=prepare(raw);train,cal,valid,closed=strict_feature_parts(data,[.6,.7,.8]); folds=temporal_folds(train)
    before=digest(config.MODEL_PATH);out.mkdir(parents=True);start=time.perf_counter();trials=[];registry={}
    def record(name,family,est):
        cv=[]
        for tr,va in folds:
            m=clone(est).fit(*xy(tr));tr_ap=float(average_precision_score(tr.Class,score(m,tr)));va_ap=float(average_precision_score(va.Class,score(m,va)));cv.append({'train_ap':tr_ap,'validation_ap':va_ap,'train_rows':len(tr),'validation_rows':len(va)})
        vals=[x['validation_ap'] for x in cv];fits=[x['train_ap'] for x in cv];t={'name':name,'family':family,'cv_ap':float(np.mean(vals)),'cv_std':float(np.std(vals)),'cv_gap':float(np.mean(fits)-np.mean(vals)),'folds':cv}
        trials.append(t);registry[name]=est;(out/'trials.json').write_text(json.dumps(trials,indent=2));print(json.dumps(t),flush=True)
    for name,family,est in models(fixture):record(name,family,est)
    # Fixed ensemble composition, declared before inspecting CV results. Avoids reusing the same CV to choose its members.
    ensemble=VotingClassifier(estimators=[(n,clone(registry[n])) for n in ('RF_shallow','LR','HGB','XGB','LGBM','CAT')],voting='soft',n_jobs=1)
    record('SoftVote','Ensemble',ensemble)
    def select(items):
        high=max(x['cv_ap'] for x in items);return min((x for x in items if x['cv_ap']>=high-.005),key=lambda x:(abs(x['cv_gap']),-x['cv_ap'],x['cv_std']))
    best=select(trials);rf=select([x for x in trials if x['family']=='RF']);summary={}
    for key,choice in [('best_candidate',best),('compatible_rf_candidate',rf)]:
        est=clone(registry[choice['name']]).fit(*xy(train));raw_cal=score(est,cal);raw_valid=score(est,valid);raw_train=score(est,train)
        # Calibration is learned only on the second partition. Validation is used for threshold selection, not tuning models.
        calibrator=LogisticRegression(C=1.0).fit(raw_cal.reshape(-1,1),cal.Class);cal_valid=calibrate(calibrator,raw_valid)
        threshold=exact_f2_threshold(valid.Class,raw_valid);cal_threshold=exact_f2_threshold(valid.Class,cal_valid)
        payload={'model':est,'features':config.FEATURES,'threshold':threshold,'calibrated_threshold':cal_threshold,'calibrator':calibrator,'version':'fixture-only' if fixture else 'platinum-candidate-not-promoted','training_source_sha256':digest(csv),'last_seen_time':float(valid.Time.max())}
        path=out/(key+'.joblib');joblib.dump(payload,path)
        summary[key]={'selection':choice,'file':path.name,'sha256':digest(path),'train_ap':float(average_precision_score(train.Class,raw_train)), 'validation_raw':{**M.ranking_metrics(valid.Class,raw_valid),**M.threshold_metrics(valid.Class,raw_valid,threshold)},'validation_calibrated':{**M.ranking_metrics(valid.Class,cal_valid),**M.threshold_metrics(valid.Class,cal_valid,cal_threshold)},'calibration_bins_raw':M.calibration_bins(valid.Class,raw_valid),'calibration_bins_calibrated':M.calibration_bins(valid.Class,cal_valid),'cost_scenario':business_policy(valid.Class,raw_valid,valid.Amount,threshold,5,100,1,200)['recommended']}
        summary[key]['gap']=summary[key]['train_ap']-summary[key]['validation_raw']['average_precision']
    assert digest(config.MODEL_PATH)==before
    report={'status':'fixture integration only' if fixture else 'historical candidate benchmark only; independent evaluation required','fixture_only':fixture,'dataset_sha256':digest(csv),'raw_rows':len(raw),'clean_rows':sum(len(x) for x in (train,cal,valid,closed)),'strict_feature_dedup':True,'parts':[{'rows':len(x),'frauds':int(x.Class.sum()),'first':float(x.Time.min()),'last':float(x.Time.max())} for x in (train,cal,valid,closed)],'historical_test_scored':False,'active_model_sha256':before,'active_model_changed':False,'python':platform.python_version(),'sklearn':sklearn.__version__,'trials':trials,'candidates':summary,'elapsed_s':time.perf_counter()-start}
    (out/'platinum_report.json').write_text(json.dumps(report,indent=2));return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--csv',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--fixture-only',action='store_true');a=p.parse_args();benchmark(a.csv,a.out,a.fixture_only)
if __name__=='__main__':main()

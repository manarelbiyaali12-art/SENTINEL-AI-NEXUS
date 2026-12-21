"""Fixed-config, chronological benchmark on the user-supplied ULB-format CSV.
No search on the reserved last 20%; candidate artifacts are never deployed automatically.
"""
import argparse, json, time, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import joblib, sklearn, xgboost, lightgbm, catboost
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss
from ml import config
from ml.training.selection import prepare, strict_feature_parts
from ml.training.train_platinum import exact_f2_threshold
from ml.evaluation.metrics import threshold_metrics

def sha(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def metrics(y,p):
    return {'ap':float(average_precision_score(y,p)), 'auc':float(roc_auc_score(y,p)), 'brier':float(brier_score_loss(y,p))}

def run(csv,out):
    if out.resolve().is_relative_to(config.MODEL_PATH.parent.resolve()): raise ValueError('Candidate output must be outside active models')
    raw=pd.read_csv(csv)
    if len(raw)!=284807 or int(raw.Class.sum())!=492: raise ValueError('Unexpected ULB-format dataset size/labels')
    data=prepare(raw); del raw
    tr,cal,va,closed=strict_feature_parts(data,[.6,.7,.8]); del data
    parts=[tr,cal,va,closed]; hashes=[set(pd.util.hash_pandas_object(x[config.FEATURES],index=False)) for x in parts]
    assert all(not hashes[i]&hashes[j] for i in range(4) for j in range(i+1,4)); del hashes
    out.mkdir(parents=True,exist_ok=False); active_sha=sha(config.MODEL_PATH); dataset_sha=sha(csv)
    report={'scope':'Retrospective validation on supplied historical ULB-format CSV; not independent external validation; reserved final block not scored','dataset_sha256':dataset_sha,'raw_rows':284807,'raw_frauds':492,'splits':{n:{'rows':len(d),'frauds':int(d.Class.sum()),'first_time':float(d.Time.min()),'last_time':float(d.Time.max())} for n,d in zip(['train','calibration','validation','reserved'],parts)},'strict_feature_dedup':True,'cross_partition_feature_hash_overlap':0,'reserved_scored':False,'active_model_sha256':active_sha,'versions':{'sklearn':sklearn.__version__,'xgboost':xgboost.__version__,'lightgbm':lightgbm.__version__,'catboost':catboost.__version__},'results':{}}
    train=tr[config.FEATURES]; c=cal[config.FEATURES]; v=va[config.FEATURES]
    specs=[('Dummy',DummyClassifier(strategy='prior')),('XGBoost',xgboost.XGBClassifier(n_estimators=60,max_depth=3,learning_rate=.08,subsample=.8,colsample_bytree=.8,reg_lambda=5,random_state=42,n_jobs=2,tree_method='hist',eval_metric='logloss')),('LightGBM',lightgbm.LGBMClassifier(n_estimators=60,num_leaves=15,learning_rate=.08,min_child_samples=30,reg_lambda=5,random_state=42,n_jobs=2,verbosity=-1)),('CatBoost',catboost.CatBoostClassifier(iterations=60,depth=4,learning_rate=.08,l2_leaf_reg=5,random_seed=42,thread_count=2,verbose=False,allow_writing_files=False))]
    for name,m in specs:
        start=time.monotonic(); m.fit(train,tr.Class); p_tr=m.predict_proba(train)[:,1];p_cal=m.predict_proba(c)[:,1];p_v=m.predict_proba(v)[:,1]
        scaler=LogisticRegression(C=1).fit(p_cal.reshape(-1,1),cal.Class); p_cv=scaler.predict_proba(p_v.reshape(-1,1))[:,1]
        threshold=exact_f2_threshold(va.Class,p_v)
        path=out/(name+'.joblib');joblib.dump({'model':m,'features':config.FEATURES,'threshold':threshold,'calibrator':scaler,'version':'rc3-experimental-not-promoted','sklearn':sklearn.__version__,'training_source_sha256':dataset_sha,'last_seen_time':float(va.Time.max())},path,compress=3)
        restored=joblib.load(path);np.testing.assert_allclose(restored['model'].predict_proba(v.iloc[:100])[:,1],p_v[:100],rtol=0,atol=1e-10)
        mt=metrics(tr.Class,p_tr);mv=metrics(va.Class,p_v)
        result={'train':mt,'validation':mv,'validation_calibrated':metrics(va.Class,p_cv),'ap_gap':mt['ap']-mv['ap'],'threshold_exploratory_on_validation':threshold,'validation_threshold_metrics':threshold_metrics(va.Class,p_v,threshold),'model_file':path.name,'sha256':sha(path),'seconds':time.monotonic()-start}
        report['results'][name]=result
        print(name,json.dumps(result),flush=True);(out/'report.json').write_text(json.dumps(report,indent=2))
    report['selected_on_validation_ap']=max(report['results'],key=lambda n:report['results'][n]['validation']['ap']);report['active_model_unchanged']=sha(config.MODEL_PATH)==active_sha;assert report['active_model_unchanged']; (out/'report.json').write_text(json.dumps(report,indent=2));print('COMPLETE',report['selected_on_validation_ap'],flush=True)
    for name, result in report['results'].items():
        mdir=out/'evaluation_manifests'/name;mdir.mkdir(parents=True)
        (mdir/'candidate_report.json').write_text(json.dumps({'fixture_only':False,'dataset_sha256':dataset_sha,'model_sha256':result['sha256'],'parts':[{'first':x['first_time'],'last':x['last_time'],'rows':x['rows'],'frauds':x['frauds']} for x in report['splits'].values()],'status':report['scope']},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--csv',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.csv,a.out)

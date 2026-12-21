"""Full dataset retrospective benchmark. Selection on chronological training folds only."""
import argparse,json,time,hashlib,warnings
from pathlib import Path
import numpy as np,pandas as pd,sklearn,joblib
from sklearn.ensemble import RandomForestClassifier,HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score
from sklearn.dummy import DummyClassifier
from ml import config
from ml.preprocessing import data as D
from ml.training.selection import prepare,temporal_parts
from ml.evaluation import metrics as M

def main():
 p=argparse.ArgumentParser();p.add_argument('--csv',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--strict',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
 raw=pd.read_csv(a.csv);clean=prepare(raw);assert len(raw)==284807 and raw.Class.sum()==492
 tr,va,te=D.chronological_split(clean)
 original_clean=len(clean)
 if a.strict:
  # Keep the first occurrence of an identical feature vector, regardless of label/time.
  # Preserve original temporal boundaries, not percentages after removal.
  filtered=clean.drop_duplicates(subset=config.FEATURES,keep='first')
  tr,va,te=[filtered.loc[filtered.Time.between(x.Time.min(),x.Time.max())] for x in (tr,va,te)]
  clean=filtered
 print('DATA',len(raw),len(clean),[(len(x),int(x.Class.sum()),x.Time.min(),x.Time.max()) for x in (tr,va,te)],flush=True)
 f1,f2,f3=temporal_parts(tr,[.5,.75]);folds=[(f1,f2),(pd.concat([f1,f2]),f3)]
 specs=[('RF regularized',dict(n_estimators=30,max_depth=8,min_samples_leaf=12,max_features='sqrt',class_weight='balanced_subsample')),('RF moderate',dict(n_estimators=30,max_depth=12,min_samples_leaf=5,max_features='sqrt',class_weight='balanced_subsample')),('RF shallow',dict(n_estimators=30,max_depth=5,min_samples_leaf=20,max_features='sqrt',class_weight='balanced_subsample')),('HGB',dict(max_iter=60,max_leaf_nodes=15,l2_regularization=2.,early_stopping=False)),('LR',dict(C=.1,class_weight='balanced',max_iter=400)),('MLP',dict(hidden_layer_sizes=(32,),alpha=.01,max_iter=20,early_stopping=False,batch_size=512)),('Dummy',{})]
 def make(n,k):
  if n.startswith('RF'):return RandomForestClassifier(**k,n_jobs=4,random_state=42)
  if n=='HGB':return HistGradientBoostingClassifier(**k,random_state=42)
  if n=='LR':return make_pipeline(StandardScaler(),LogisticRegression(**k,random_state=42))
  if n=='MLP':return make_pipeline(StandardScaler(),MLPClassifier(**k,random_state=42))
  return DummyClassifier(strategy='prior')
 def scores(m,d):return m.predict_proba(d[config.FEATURES])[:,1]
 def ap(m,d):return float(average_precision_score(d.Class,scores(m,d)))
 trials=[];start=time.monotonic()
 for n,k in specs:
  vals=[];fits=[];w=[];t=time.monotonic()
  for x,y in folds:
   with warnings.catch_warnings(record=True) as ww:
    warnings.simplefilter('always');m=make(n,k).fit(*D.xy(x))
   w.extend(str(v.message) for v in ww);vals.append(ap(m,y));fits.append(ap(m,x))
  r=dict(name=n,params=k,fold_ap=vals,fold_train_ap=fits,cv_ap=float(np.mean(vals)),cv_gap=float(np.mean(fits)-np.mean(vals)),warnings=w,seconds=time.monotonic()-t);trials.append(r);print(r,flush=True);(a.out/'trials.json').write_text(json.dumps(trials,indent=2))
 rf=[x for x in trials if x['name'].startswith('RF')];top=max(x['cv_ap'] for x in rf);chosen=min([x for x in rf if x['cv_ap']>=top-.01],key=lambda x:x['cv_gap']);print('CHOSEN',chosen,flush=True)
 k={**chosen['params'],'n_estimators':150};m=make(chosen['name'],k);t=time.monotonic();m.fit(*D.xy(tr));fit_seconds=time.monotonic()-t;m.n_jobs=1
 s_tr,s_va,s_te=[scores(m,d) for d in (tr,va,te)];thr=M.best_threshold_f2(va.Class,s_va)
 def evaluate(d,s):return {**M.ranking_metrics(d.Class,s),**M.threshold_metrics(d.Class,s,thr)}
 from ml.inference import integrity
 integrity.verify(config.MODEL_PATH);old=joblib.load(config.MODEL_PATH);old_scores=scores(old['model'],te)
 old_te={**M.ranking_metrics(te.Class,old_scores),**M.threshold_metrics(te.Class,old_scores,old['threshold'])}
 pair=M.paired_bootstrap_ap_difference(te.Class,s_te,old_scores,n=200)
 hashes=[set(pd.util.hash_pandas_object(d[config.FEATURES],index=False)) for d in (tr,va,te)]
 overlaps={'train_validation':len(hashes[0]&hashes[1]),'train_test':len(hashes[0]&hashes[2]),'validation_test':len(hashes[1]&hashes[2])}
 bundle={'model':m,'features':config.FEATURES,'threshold':thr,'version':'rf-fusion-strict-1.0' if a.strict else 'rf-fusion-retrain-1.0','sklearn':sklearn.__version__};joblib.dump(bundle,a.out/'candidate.joblib',compress=3)
 pd.DataFrame({'y':va.Class.values,'score':s_va,'amount':va.Amount.values}).to_csv(a.out/'validation_scores.csv',index=False)
 pd.DataFrame({'y':te.Class.values,'score':s_te,'historical_score':old_scores}).to_csv(a.out/'test_scores.csv',index=False)
 report={'strict_feature_dedup':a.strict,'exact_clean_rows':original_clean,'raw_rows':len(raw),'raw_frauds':int(raw.Class.sum()),'clean_rows':len(clean),'clean_frauds':int(clean.Class.sum()),'sha256':hashlib.file_digest(a.csv.open('rb'),'sha256').hexdigest(),'splits':{n:{'rows':len(d),'frauds':int(d.Class.sum()),'first':float(d.Time.min()),'last':float(d.Time.max())} for n,d in zip(['train','validation','test'],[tr,va,te])},'feature_hash_overlap':overlaps,'trials':trials,'chosen':chosen,'final_params':k,'train_ap':float(average_precision_score(tr.Class,s_tr)),'validation':evaluate(va,s_va),'test':evaluate(te,s_te),'historical_test':old_te,'paired_ap_delta_ci95':pair,'test_ap_interval':M.bootstrap_ap_interval(te.Class,s_te,n=200),'fit_seconds':fit_seconds,'duration_s':time.monotonic()-start,'sklearn':sklearn.__version__,'status':'Retrospective same-dataset benchmark; not an independent external validation; not auto-promoted.'}
 (a.out/'report.json').write_text(json.dumps(report,indent=2));
 metadata={'fixture_only':False,'dataset_sha256':report['sha256'],'model_sha256':hashlib.file_digest((a.out/'candidate.joblib').open('rb'),'sha256').hexdigest(),'parts':list(report['splits'].values()),'status':report['status']}
 (a.out/'candidate_report.json').write_text(json.dumps(metadata,indent=2));print('FINAL',json.dumps({k:v for k,v in report.items() if k!='trials'}),flush=True)
if __name__=='__main__':main()

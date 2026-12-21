"""One-shot evaluation on an operator-attested, independently collected later cohort.
Never promotes, never modifies the active model; never load untrusted joblib files.
"""
import argparse, json
from pathlib import Path
import joblib
import pandas as pd
import numpy as np
from ml import config
from ml.training.selection import prepare
from ml.training.train_candidate import digest, prob
from ml.evaluation import metrics as M


def verify_cohort(reference, cohort, expected_digest, reference_path):
    """Reject resampled rows even when timestamps or labels have been changed."""
    if digest(reference_path)!=expected_digest:
        raise ValueError('Original benchmark fingerprint mismatch.')
    ref=prepare(reference); new=prepare(cohort)
    if len(new)==0 or new.Class.nunique()!=2:
        raise ValueError('Both classes are required.')
    if float(new.Time.min())<=float(ref.Time.max()):
        raise ValueError('Independent cohort must be later on the documented common time coordinate.')
    # Match numeric feature vectors, not timestamps or labels, using a compact hash.
    # A hash match is conservatively rejected; absence of a match does not establish independence.
    # Round to eight decimal places to catch ordinary CSV serialization changes.
    a=pd.util.hash_pandas_object(ref[config.FEATURES].round(8),index=False).to_numpy()
    b=pd.util.hash_pandas_object(new[config.FEATURES].round(8),index=False).to_numpy()
    if np.isin(b,a).any():
        raise ValueError('Possible overlap with original benchmark feature vectors; independent evaluation rejected.')
    return new


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate-dir',type=Path,required=True)
    p.add_argument('--csv',type=Path,required=True)
    p.add_argument('--platinum-choice',choices=['best_candidate','compatible_rf_candidate'])
    p.add_argument('--candidate-file',type=Path,help='Local candidate artifact if stored outside report directory')
    p.add_argument('--reference-csv',type=Path,required=True,help='Original full benchmark used to create candidate; verifies fingerprint and feature overlap')
    p.add_argument('--provenance',type=Path,required=True,help='JSON attestation: source, cohort, time_origin, independent, same_schema')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.out.exists() or a.out.resolve().is_relative_to(config.MODEL_PATH.parent.resolve()): raise SystemExit('Use a new evaluation path outside active models.')
    report=json.loads((a.candidate_dir/('platinum_report.json' if a.platinum_choice else 'candidate_report.json')).read_text())
    if report.get('fixture_only'): raise SystemExit('Synthetic fixture is not an eligible candidate.')
    choice=report['candidates'][a.platinum_choice] if a.platinum_choice else {'file':'candidate.joblib','sha256':report['model_sha256']}
    mpath=a.candidate_file or a.candidate_dir/choice['file']
    if digest(mpath)!=choice['sha256']: raise SystemExit('Candidate hash mismatch.')
    # Local trusted artifact only; hash is integrity, not authentication.
    provenance=json.loads(a.provenance.read_text())
    if not all(provenance.get(k) for k in ('source','cohort','time_origin')) or provenance.get('independent') is not True or provenance.get('same_schema') is not True:
        raise SystemExit('Explicit independent-cohort provenance and compatible feature schema are required.')
    h=digest(a.csv)
    if h==report['dataset_sha256']: raise SystemExit('Training dataset reuse forbidden.')
    m=joblib.load(mpath)
    d=verify_cohort(pd.read_csv(a.reference_csv),pd.read_csv(a.csv),report['dataset_sha256'],a.reference_csv)
    if len(d)==0 or d.Class.nunique()!=2:raise SystemExit('Both classes are required.')
    # A relative Time column from the original dataset is not globally comparable.
    # Require a shared documented time origin and a cohort after the entire benchmark.
    if float(d.Time.min())<=report['parts'][-1]['last']:raise SystemExit('Cohort must start after the entire historical benchmark in the same time coordinate.')
    raw=prob(m['model'],d); calibrated=m['calibrator'].predict_proba(raw.reshape(-1,1))[:,1] if m.get('calibrator') is not None else None
    from ml.inference.predictor import FraudPredictor
    champion=FraudPredictor(); champion_scores=champion.scores(d)
    output={'champion':{'version':champion.version,'sha256':champion.sha256,'metrics':{**M.ranking_metrics(d.Class,champion_scores),**M.threshold_metrics(d.Class,champion_scores,champion.threshold)}},'paired_ap_candidate_minus_champion':M.paired_bootstrap_ap_difference(d.Class,raw,champion_scores),'status':'evaluation only; no promotion','provenance_operator_attested_not_independently_verified':provenance,'csv_sha256':h,'candidate_sha256':digest(mpath),'rows':len(d),'frauds':int(d.Class.sum()),'raw':{**M.ranking_metrics(d.Class,raw),**M.threshold_metrics(d.Class,raw,m['threshold'])},'calibrated_ranking':M.ranking_metrics(d.Class,calibrated) if calibrated is not None else None,'calibration_bins':M.calibration_bins(d.Class,calibrated if calibrated is not None else raw),'calibrator_present':calibrated is not None,'ap_interval_95':M.bootstrap_ap_interval(d.Class,raw),'reference_overlap_check':'No matching rounded feature vector against original benchmark; provenance still operator-attested', 'note':'No hyperparameter or threshold tuning on this cohort. Do not rerun selection using these results.'}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open('x',encoding='utf-8') as f:json.dump(output,f,indent=2)
    print(a.out)
if __name__=='__main__':main()

"""Acquire the original ULB benchmark through OpenML. No synthetic fallback."""
import argparse, hashlib, json
from pathlib import Path
import pandas as pd
from sklearn.datasets import fetch_openml
from ml import config
from ml.preprocessing.data import validate

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=config.RAW_CSV);args=p.parse_args()
    if args.out.exists():raise SystemExit('File already exists; no overwrite.')
    d=fetch_openml(data_id=1597,as_frame=True)
    f=d.data.copy(); f.columns=[str(c) for c in f.columns]; f['Class']=pd.to_numeric(d.target)
    if not set(['Time',*config.FEATURES,'Class']).issubset(f.columns):
        raise SystemExit('OpenML schema does not include the original timestamps/features. Download the original Kaggle CSV manually; never fabricate Time.')
    f=f[['Time',*config.FEATURES,'Class']].apply(pd.to_numeric)
    validate(f)
    if len(f)!=284807 or int(f.Class.sum())!=492:raise SystemExit('Unexpected ULB benchmark row/class count.')
    args.out.parent.mkdir(parents=True,exist_ok=True);temp=args.out.with_suffix('.part.csv')
    f.to_csv(temp,index=False);temp.replace(args.out)
    h=hashlib.file_digest(args.out.open('rb'),'sha256').hexdigest()
    args.out.with_suffix('.provenance.json').write_text(json.dumps({'source':'https://www.openml.org/search?id=1597&type=data','dataset_id':1597,'rows':len(f),'frauds':int(f.Class.sum()),'local_csv_sha256':h,'note':'OpenML serialization may differ from original Kaggle bytes.'},indent=2))
    print(args.out,h)
if __name__=='__main__':main()

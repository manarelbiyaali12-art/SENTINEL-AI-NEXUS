"""Build the private demonstration set. Only past events feed historical features."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ml.behavior.experiment import history
from ml.config import ROOT

SOURCE_SHA = '61f44875c0b688d646a0ed944092e9c13c6d6ccf28f48db396450d8a5cf19194'
BINS = {'Value':[0,1000,5000,10000,50000,200000,1000000],
        'count_300':[0,1,2,3,5,10], 'past_count':[0,1,5,10,50,100,500]}


def make(source):
    if hashlib.sha256(source.read_bytes()).hexdigest()!=SOURCE_SHA:
        raise ValueError('Unexpected Xente file. Use the pinned dataset revision.')
    d=pd.read_parquet(source).sort_values('ts',kind='stable').reset_index(drop=True)
    seconds=d.ts.dt.as_unit('s').astype('int64').to_numpy()
    fields=json.loads((ROOT/'ml/behavior/categories.json').read_text())
    x=d[list(fields)+['Amount','Value']].copy()
    for col,categories in fields.items():
        x[col]=pd.Index(categories).get_indexer(x[col])
    x['hour_bin']=seconds//3600%24
    h=history(d.user_id,seconds,d.Value.abs(),{c:d[c] for c in ['ProductId','ChannelId','ProviderId']})
    feature_table=pd.concat([x,h],axis=1)
    train=feature_table[d.split=='train']
    ref={name:np.histogram(train[name],bins=edges+[np.inf])[0].tolist() for name,edges in BINS.items()}
    replay=feature_table[d.split=='test'].copy()
    replay['time']=seconds[replay.index]
    replay['profile']=pd.factorize(d.loc[replay.index,'user_id'])[0]+1
    replay['truth']=d.loc[replay.index,'label'].astype(int)
    dest=ROOT/'apps/api/data'
    replay.to_csv(dest/'xente.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    (dest/'xente_reference.json').write_text(json.dumps(ref,indent=2))
    print(len(replay), 'operations,',replay.profile.nunique(),'profiles')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    make(parser.parse_args().source)

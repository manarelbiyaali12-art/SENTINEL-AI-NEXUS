"""Replay Xente transactions using the fixed CatBoost model and threshold."""
from functools import lru_cache
from pathlib import Path
from threading import Lock
import hashlib
import json
import math

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, Pool

from ml.behavior.prepare import BINS
from ml.config import ROOT

MODEL_SHA = 'c971be19f29e3b08a09c181b9ee61494e9ee8191513c1049250bc3a0eac7914c'
LAB = ROOT/'ml/behavior'
DATA = ROOT/'apps/api/data'


def psi(reference, observed):
    """Population stability index with a half-count correction for empty bins."""
    def proportions(values):
        smooth = np.asarray(values, dtype=float) + .5
        return smooth / smooth.sum()
    p, q = proportions(reference), proportions(observed)
    return float(((q - p) * np.log(q / p)).sum())


def summary(y, flagged):
    tp = int(np.sum(y & flagged))
    alerts, total = int(flagged.sum()), int(y.sum())
    return dict(n=len(y), tp=tp, alerts=alerts, fp=alerts-tp, fn=total-tp,
                recall=tp/total if total else None, precision=tp/alerts if alerts else None)


class BehavioralModel:
    def __init__(self):
        path = ROOT/'models/xente.cbm'
        if hashlib.sha256(path.read_bytes()).hexdigest() != MODEL_SHA:
            raise RuntimeError('Invalid Xente model checksum')
        self.lock = Lock()
        self.model = CatBoostClassifier().load_model(str(path))
        self.categories = json.loads((LAB/'categories.json').read_text())
        self.limit = json.loads((LAB/'Xente.json').read_text())['behavior']['threshold']
        data = pd.read_csv(DATA/'xente.csv.gz', float_precision='round_trip')
        self.time = data.pop('time').to_numpy(dtype=int)
        self.profile = data.pop('profile').to_numpy(dtype=int)
        self.y = data.pop('truth').to_numpy(dtype=bool)
        if list(data.columns) != self.model.feature_names_ or (np.diff(self.time)<0).any():
            raise ValueError('Invalid replay schema or chronology')
        self.x = data
        self.scores = self.model.predict_proba(data, thread_count=2)[:, 1]
        self.flags = self.scores >= self.limit
        self.rows = [self.event(i) for i in range(len(data))]
        self.groups = {int(k):v.to_numpy() for k,v in pd.Series(range(len(data))).groupby(self.profile)}
        self.masks = {'all':np.ones(len(data),dtype=bool), 'alerts':self.flags,
                      'missed':self.y & ~self.flags, 'false':~self.y & self.flags}
        self.report = self.monitor()

    def event(self, i):
        return dict(id=int(i)+1, at=int(self.time[i]), profile=int(self.profile[i]),
                    value=float(self.x.Value.iat[i]), score=float(self.scores[i]),
                    alert=bool(self.flags[i]), truth=bool(self.y[i]))

    def monitor(self):
        ref = json.loads((DATA/'xente_reference.json').read_text())
        drift = {}
        for name, edges in BINS.items():
            observed = np.histogram(self.x[name], bins=edges+[np.inf])[0]
            drift[name] = psi(ref[name], observed)
        days = self.time//86400
        trend = []
        for day in np.unique(days):
            mask = days==day
            trend.append(dict(at=int(day*86400), **summary(self.y[mask],self.flags[mask])))
        windows = [v['test'] for v in json.loads((LAB/'stability.json').read_text()).values()]
        return dict(**summary(self.y,self.flags), profiles=len(self.groups),
                    threshold=self.limit, daily=trend, drift=drift,
                    windows=[dict(recall=x['recall'], precision=x['precision']) for x in windows])

    def page(self, mode, offset, size, profile):
        mask = self.masks[mode]
        if profile is not None:
            mask = mask & (self.profile==profile)
        indices = np.flatnonzero(mask)
        return dict(total=len(indices), rows=[self.rows[i] for i in indices[offset:offset+size]])

    def detail(self, i):
        row = self.x.iloc[i]
        ids = self.groups[int(self.profile[i])]
        past = ids[self.time[ids] < self.time[i]]
        category = int(row.ProductCategory)
        return dict(**self.rows[i], count=int(row.past_count), avg=float(row.past_mean),
                    count5=int(row.count_300), count60=int(row.count_3600), count24=int(row.count_86400),
                    gap=int(row.gap_seconds), new_channel=int(row.new_ChannelId),
                    product=self.categories['ProductCategory'][category] if category>=0 else 'Autre',
                    previous=[self.rows[j] for j in past[-10:][::-1]])

    def simulate(self, i, amount):
        """Re-score one payment, preserving sign, previous history and other fields."""
        frame = self.x.iloc[[i]].copy()
        if amount is not None:
            frame['Amount'] = math.copysign(amount, frame.Amount.iat[0])
            frame['Value'] = amount
            frame['relative_amount'] = np.log1p(amount)-np.log1p(frame.past_mean)
        with self.lock:
            pool = Pool(frame, cat_features=list(self.categories), thread_count=1)
            score = float(self.model.predict_proba(pool,thread_count=1)[0,1])
            shap = self.model.get_feature_importance(pool,type='ShapValues',thread_count=1)[0]
        top = np.argsort(-np.abs(shap[:-1]))[:5]
        return dict(score=score,alert=score>=self.limit,threshold=self.limit,
                    base=float(shap[-1]),logit=float(shap.sum()),
                    effects=[dict(name=frame.columns[j],value=float(shap[j])) for j in top])


@lru_cache(maxsize=1)
def get_behavior():
    return BehavioralModel()

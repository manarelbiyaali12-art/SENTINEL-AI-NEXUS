"""Strict candidate-only temporal split and validation helpers."""
import numpy as np
import pandas as pd
from ml import config

def prepare(raw):
    cols=['Time',*config.FEATURES,'Class']
    if len(raw.columns)!=len(cols) or set(raw.columns)!=set(cols):raise ValueError('Expected exact original benchmark columns.')
    frame=raw[cols].apply(pd.to_numeric,errors='raise')
    if not np.isfinite(frame.to_numpy(dtype=float)).all():raise ValueError('Non-finite values.')
    if not set(frame.Class.unique())<={0,1} or (frame.Time<0).any() or (frame.Amount<0).any():raise ValueError('Invalid labels, timestamps or amounts.')
    keys=['Time',*config.FEATURES]
    if frame.groupby(keys,sort=False).Class.nunique().gt(1).any():raise ValueError('Conflicting labels for identical transactions.')
    return frame.drop_duplicates(subset=keys).sort_values('Time',kind='stable').reset_index(drop=True)

def temporal_parts(frame,fractions):
    cuts=[0];times=frame.Time.to_numpy()
    for f in fractions:
        if not 0<f<1:raise ValueError('Invalid fraction')
        cuts.append(int(np.searchsorted(times,times[int(len(times)*f)],side='left')))
    cuts.append(len(frame)); parts=[frame.iloc[a:b] for a,b in zip(cuts,cuts[1:])]
    if any(len(p)==0 or p.Class.nunique()!=2 for p in parts):raise ValueError('Every chronological split needs both classes and nonempty rows.')
    return parts

def temporal_folds(frame):
    parts=temporal_parts(frame,[.25,.50,.75]);return [(pd.concat(parts[:i]),parts[i]) for i in range(1,4)]


def strict_feature_parts(frame, fractions):
    """Fix chronological boundaries first, then keep earliest feature vector.
    Removes exact feature overlaps across folds/partitions without inspecting scores.
    """
    original=temporal_parts(frame,fractions)
    filtered=frame.drop_duplicates(subset=config.FEATURES,keep='first')
    parts=[filtered.loc[filtered.Time.between(p.Time.min(),p.Time.max())] for p in original]
    if any(p.empty or p.Class.nunique()!=2 for p in parts):
        raise ValueError('Strict feature deduplication left an invalid temporal partition.')
    return parts

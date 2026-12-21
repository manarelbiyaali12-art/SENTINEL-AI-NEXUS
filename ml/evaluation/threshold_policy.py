"""Exact validation-only cost minimisation over legal score thresholds."""
import numpy as np
from ml.evaluation.metrics import threshold_metrics

def optimal_cost(y, scores, official, cost_fp, cost_fn):
    y, s = np.asarray(y), np.asarray(scores, dtype=float)
    if len(y) != len(s) or not len(y) or not np.isfinite(s).all() or not ((s>=0)&(s<=1)).all() or not np.isin(y,[0,1]).all():
        raise ValueError("Invalid validation scores")
    order = np.argsort(s, kind="stable")
    ss, yy = s[order], y[order]
    # Include official value and both legal boundaries. Equal scores are indivisible.
    ts = np.unique(np.r_[0., 1., official, ss])
    idx = np.searchsorted(ss, ts, side="left")
    prefix = np.r_[0, np.cumsum(yy)]
    fn = prefix[idx]; fp = len(y)-idx-(prefix[-1]-fn)
    costs = fp*cost_fp + fn*cost_fn
    best = np.lexsort((ts, np.abs(ts-official), costs))[0]
    m = threshold_metrics(y,s,float(ts[best]))
    return {**m, "cost": float(costs[best]), "evaluated_thresholds":len(ts)}

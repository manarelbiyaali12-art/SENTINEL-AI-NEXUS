"""Validation-only exact score operating points. All costs are hypothetical."""
import numpy as np


def operating_points(y, scores, amount):
    y, s, a = map(np.asarray, (y, scores, amount))
    if not (y.ndim == s.ndim == a.ndim == 1 and len(y) == len(s) == len(a) and len(y)
            and np.isfinite(s).all() and np.isfinite(a).all() and set(np.unique(y)) <= {0,1}
            and np.all((s >= 0) & (s <= 1)) and np.all(a >= 0)):
        raise ValueError('Invalid operating-point input')
    order = np.argsort(-s, kind='stable'); y, s, a = y[order], s[order], a[order]
    ends = np.flatnonzero(np.r_[s[:-1] != s[1:], True]); positives = int(y.sum())
    fraud_amount = float(a[y == 1].sum())
    tp = np.r_[0, np.cumsum(y)[ends]].astype(int)
    alerts = np.r_[0, ends + 1]; fp = alerts - tp; fn = positives - tp
    missed = np.maximum(0, fraud_amount - np.r_[0, np.cumsum(a*y)[ends]])
    return {'threshold': np.r_[np.nextafter(1., 2.), s[ends]], 'alerts': alerts, 'tp': tp,
            'fp': fp, 'fn': fn, 'missed_amount': missed, 'positives': positives, 'rows': len(y)}


def business_policy(y, scores, amount, official, review_cost, missed_penalty, loss_fraction, capacity):
    if not (np.isfinite([official, review_cost, missed_penalty, loss_fraction, capacity]).all()
            and 0 <= official <= 1 and review_cost >= 0 and missed_penalty >= 0
            and 0 <= loss_fraction <= 1 and int(capacity) == capacity and capacity >= 0):
        raise ValueError('Invalid policy parameters')
    p = operating_points(y, scores, amount)
    cost = p['alerts'] * review_cost + p['fn'] * missed_penalty + p['missed_amount'] * loss_fraction
    allowed = np.flatnonzero(p['alerts'] <= capacity)
    best = int(allowed[np.argmin(cost[allowed])])  # fewer alerts win ties (descending thresholds)
    current = int(np.count_nonzero(p['threshold'] >= official)-1)
    def row(i):
        tp, alerts = int(p['tp'][i]), int(p['alerts'][i])
        return {'threshold': None if i == 0 else float(p['threshold'][i]), 'no_alerts': i == 0,
                'alerts': alerts, 'tp': tp, 'fp': int(p['fp'][i]), 'fn': int(p['fn'][i]),
                'precision': tp/alerts if alerts else None, 'recall': tp/p['positives'] if p['positives'] else None,
                'missed_amount': float(p['missed_amount'][i]), 'hypothetical_cost': float(cost[i]),
                'within_capacity': alerts <= capacity}
    # Return a bounded curve, preserving both selected points, not all 56k rows.
    sample = sorted(set(np.linspace(0,len(cost)-1,min(121,len(cost)),dtype=int).tolist()+[best,current]))
    official_row = row(current); official_row['threshold'] = float(official)
    return {'source':'historical validation; hypothetical economic assumptions; not deployment advice',
            'rows':p['rows'], 'frauds':p['positives'], 'policy':{'review_cost':review_cost,'missed_penalty':missed_penalty,'loss_fraction':loss_fraction,'capacity':capacity},
            'official':official_row,'recommended':row(best),'curve':[row(i) for i in sample],
            'evaluated_operating_points':len(cost),'active_model_changed':False}

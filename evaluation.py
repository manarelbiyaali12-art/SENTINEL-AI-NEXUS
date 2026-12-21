"""Évaluation du modèle livré, sans ajuster son seuil sur le test."""
import argparse
import json
from ml.preprocessing.data import load_raw, clean, chronological_split, xy
from ml.inference.predictor import FraudPredictor
from sklearn.metrics import confusion_matrix, average_precision_score

def evaluate(source):
    data = clean(load_raw(source))
    train, valid, test = chronological_split(data)
    x, y = xy(test)
    predictor = FraudPredictor()
    scores = predictor.scores(x)
    tn, fp, fn, tp = map(int, confusion_matrix(y, scores >= predictor.threshold, labels=[0, 1]).ravel())
    return dict(model=predictor.version, sha256=predictor.sha256, threshold=predictor.threshold,
                train=len(train), validation=len(valid), test=len(test), detected=tp, missed=fn,
                false_alarms=fp, true_negatives=tn, recall=tp/max(1,tp+fn),
                precision=tp/max(1,tp+fp), average_precision=float(average_precision_score(y,scores)))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", help="creditcard.csv ou archive ZIP contenant ce seul fichier")
    print(json.dumps(evaluate(parser.parse_args().source), indent=2))

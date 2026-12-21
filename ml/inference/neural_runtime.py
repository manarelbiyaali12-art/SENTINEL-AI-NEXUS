"""Portable numeric neural inference; no executable model deserialisation."""
import json
import numpy as np
from ml import config

ARTIFACT = config.MODEL_PATH.parent / "neural_v8.json"

def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -500, 500)))

def forward(bundle, kind, values):
    model = bundle["models"][kind]
    x = np.array([values[f] for f in bundle["features"]],dtype=float)
    z = (x-np.array(bundle["mean"]))/np.array(bundle["scale"])
    a = z
    layers = [a.tolist()]
    for i,(w,b) in enumerate(zip(model["weights"],model["biases"])):
        a = a @ np.asarray(w) + np.asarray(b)
        if i < len(model["weights"])-1:
            a = np.maximum(a,0)
        elif kind == "mlp":
            a = sigmoid(a)
        layers.append(a.tolist())
    score = float(a[0]) if kind=="mlp" else float(np.mean((a-z)**2))
    return {"kind":kind,"score":score,"threshold":model["threshold"],"alert":score>=model["threshold"],
            "layers":layers,"score_type":"probability-like classifier score" if kind=="mlp" else "standardised reconstruction MSE",
            "source":"experimental neural model; no operational alert generated"}

def load():
    if not ARTIFACT.is_file(): return None
    from ml.inference.integrity import verify
    verify(ARTIFACT)
    bundle=json.loads(ARTIFACT.read_text(encoding="utf8"))
    if bundle["features"]!=config.FEATURES: raise ValueError("Invalid neural feature order")
    return bundle

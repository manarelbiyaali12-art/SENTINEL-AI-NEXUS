import tempfile, unittest, warnings
from pathlib import Path
import numpy as np,pandas as pd
from ml import config
from ml.evaluation.threshold_policy import optimal_cost
from ml.evaluation.metrics import threshold_metrics
from ml.training.audit_drift_v7 import psi
from ml.training.train_neural_v8 import train
from ml.inference.neural_runtime import forward

class SmokeV8(unittest.TestCase):
    def test_exact_cost(self):
        y=np.array([0,1,0,1,1,0]);s=np.array([0,.22223,.22222,.22223,.5,1])
        for a,b in [(0,0),(5,120),(120,5)]:
            m=optimal_cost(y,s,.35,a,b)
            costs=[a*x["fp"]+b*x["fn"] for t in [0,1,.35,*s] for x in [threshold_metrics(y,s,t)]]
            self.assertEqual(m["cost"],min(costs))
        self.assertEqual(optimal_cost(y,s,.35,0,0)["threshold"],.35)
    def test_constant_drift(self):
        self.assertGreater(psi(np.ones(100),np.ones(100)*2),.25)
        self.assertGreater(psi(np.ones(100),np.zeros(100)),.25)
    def test_archived_cost(self):
        v=pd.read_csv(config.DATA_DIR/"validation_scores.csv")
        m=optimal_cost(v.y,v.score,.35,5,120)
        self.assertEqual((m["tp"],m["fp"],m["fn"]),(46,67,11))
        n=optimal_cost(v.y,v.score,.35,5,100)
        self.assertEqual(n["threshold"],.35)
    def test_neural_end_to_end_synthetic_only(self):
        # Synthetic fixture tests correctness, never generates deliverable performance.
        rng=np.random.default_rng(13);n=300
        data=pd.DataFrame(rng.normal(size=(n,len(config.FEATURES))),columns=config.FEATURES)
        data.Amount=data.Amount.abs();data["Time"]=np.arange(n);data["Class"]=(np.arange(n)%12==0).astype(int)
        with tempfile.TemporaryDirectory() as d,warnings.catch_warnings():
            warnings.simplefilter("ignore")
            path=Path(d)/"fixture.csv";data.to_csv(path,index=False)
            artifact=Path(d)/"model.json";bundle=train(path,artifact)
            for kind in ("mlp","ae"):
                r=forward(bundle,kind,data.iloc[-1].to_dict())
                self.assertTrue(np.isfinite(r["score"]))
                self.assertTrue(artifact.with_suffix(".json.sha256").is_file())
                self.assertEqual(len(r["layers"][0]),29)
            self.assertLess(bundle["splits"][0]["time_max"],bundle["splits"][1]["time_min"])
            self.assertLess(bundle["splits"][1]["time_max"],bundle["splits"][2]["time_min"])
if __name__=="__main__":unittest.main(verbosity=2)

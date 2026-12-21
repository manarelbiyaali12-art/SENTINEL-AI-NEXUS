import unittest,warnings
import numpy as np,pandas as pd
from ml.training.audit_drift_v7 import psi
from ml.training.audit_scores_v7 import thresholds
from apps.api.app.permissions import can
from ml.inference.predictor import FraudPredictor
from ml import config

class SmokeV7(unittest.TestCase):
    def test_permission_separation(self):
        self.assertTrue(can("administrator","alerts:generate"))
        self.assertTrue(can("administrator","data:read"))
        for p in ("alerts:create","alerts:work_own","alerts:work_any","predict"):
            self.assertFalse(can("administrator",p))
        self.assertFalse(can("viewer","alerts:generate"))
    def test_psi(self):
        x=np.arange(100)
        self.assertAlmostEqual(psi(x,x),0)
        self.assertGreater(psi(x,x+100),.25)
        self.assertAlmostEqual(psi(np.ones(100),np.ones(100)),0)
    def test_exact_threshold(self):
        p=thresholds(np.array([0,1,1,0]),np.array([.1,.7,.7,.2]))
        self.assertEqual(p["f2"]["threshold"],.7)
        self.assertEqual(p["f2"]["tp"],2)
        self.assertEqual(p["f2"]["fp"],0)
    def test_actual_model(self):
        with warnings.catch_warnings(record=True) as caught:
            model=FraudPredictor()
        demo=pd.read_csv(config.DATA_DIR/"demo_transactions.csv")
        s=model.scores(demo)
        self.assertEqual(len(s),1583)
        self.assertEqual(int((s>=model.threshold).sum()),65)
        for i in [int(np.argmax(s)),int(np.argmin(s))]:
            tx=model.predict_one(demo.iloc[i][model.features].to_dict())
            self.assertAlmostEqual(tx["score"],s[i],places=10)
        if caught: print("Model version warning:",str(caught[0].message))
if __name__=="__main__":unittest.main(verbosity=2)

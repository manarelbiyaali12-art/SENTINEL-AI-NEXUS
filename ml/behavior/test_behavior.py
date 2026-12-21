import unittest
import numpy as np
import pandas as pd
from ml.behavior.experiment import history,threshold

class TemporalTests(unittest.TestCase):
    def check(self,ids,times,amounts,attrs):
        return history(ids,np.asarray(times),pd.Series(amounts),{'device':pd.Series(attrs)})

    def test_simultaneous(self):
        h=self.check(['A','A','A','A','B'],[1,301,301,302,302],[10,20,30,40,90],['x','y','y','x','x'])
        self.assertEqual(h.count_300.tolist(),[0,1,1,2,0])
        self.assertEqual(h.sum_300.tolist(),[0,10,10,50,0])
        self.assertEqual(h.new_device.tolist(),[-1,1,1,0,-1])
        self.assertEqual(h.past_mean.tolist(),[0,10,10,20,0])

    def test_no_future(self):
        a=self.check(['a','b','a'],[1,2,3],[2,3,4],['x','z','t'])
        b=self.check(['a','b','a','a'],[1,2,3,3],[2,3,4,999],['x','z','t','t'])
        pd.testing.assert_frame_equal(a,b.iloc[:3])

    def test_order(self):
        with self.assertRaises(ValueError):
            self.check(['a','a'],[4,2],[3,5],['x','y'])

    def test_threshold(self):
        self.assertEqual(threshold([0,1,1],[.2,.6,.7]),(.6,'precision_floor'))
        self.assertEqual(threshold([1,0],[.2,.8])[1],'fallback_f2')

if __name__=='__main__':
    unittest.main()

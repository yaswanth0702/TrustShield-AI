import unittest
import numpy as np
import torch
from voice_v2 import features,VoiceResidual
from calibration import fit,apply,select
from train import metrics
class Tests(unittest.TestCase):
    def test_features_and_backward(self):
        torch.set_num_threads(2)
        raw=(np.sin(np.arange(32000)*.1)*12000).astype("<i2").tobytes()
        x=features(raw)
        self.assertEqual(x.shape,(2,64,512))
        np.testing.assert_array_equal(x,features(raw))
        self.assertTrue(np.isfinite(features(raw,True)).all())
        net=VoiceResidual()
        pred=net(torch.from_numpy(np.stack([x,x])))
        self.assertEqual(tuple(pred.shape),(2,))
        pred.sum().backward()
        self.assertTrue(all(torch.isfinite(p.grad).all() for p in net.parameters() if p.grad is not None))
    def test_calibration(self):
        p=np.array([.05,.15,.2,.35,.65,.8,.9,.95]);y=np.array([0,0,0,0,1,1,1,1])
        c=fit(p,y);q=apply(p,c)
        self.assertTrue(np.all(np.diff(q)>0))
        lo,hi=select(q,y,metrics)
        self.assertLess(lo,hi)
        self.assertGreaterEqual(metrics(q,y,lo,hi)["specificity"],.75)
    def test_silence(self):
        with self.assertRaises(ValueError):features(bytes(32000))
if __name__=="__main__":unittest.main()

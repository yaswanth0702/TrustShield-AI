import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
import numpy as np
from voice_features import features,apply
from neural_voice import assess,pcm,validate
class Tests(unittest.TestCase):
    def test_disabled(self):
        with patch.dict(os.environ,{"MEDIA_NEURAL_VOICE_ENABLED":"0"}):
            self.assertIsNone(assess("missing",{}))
    def test_pointer(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"MEDIA_NEURAL_VOICE_ENABLED":"1","MEDIA_AUTH_MODELS":d}):
            root=Path(d)/"neural-voice";root.mkdir()
            self.assertIsNone(assess("missing",{}))
            (root/"voice-neural.active").write_text("../bad")
            with self.assertRaises(ValueError):assess("missing",{})
    def test_pcm_features(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"clip"
            raw=(np.sin(np.arange(32000)*.1)*12000).astype("<i2").tobytes()
            with wave.open(str(path),"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(raw)
            self.assertEqual(pcm(path),raw)
            x=features(raw);self.assertEqual(x.shape,(2,64,512))
            self.assertTrue(np.isfinite(x).all())
            self.assertAlmostEqual(float(apply(.5,{"slope":1,"intercept":0})),.5)
            with self.assertRaises(ValueError):features(bytes(32000))
    def test_validation(self):
        m=dict(tp=40,tn=40,fp=5,fn=5,abstainedPositive=5,abstainedNegative=5)
        meta=dict(schema=1,task="synthetic_voice",architecture="lfcc-logmel-residual-v2",
                  preprocessVersion="media-neural-voice-v2",fixture=False,researchOnly=True,
                  validation=m,test=m,independent=m,thresholds=[.5,.55],maxLogitError=.0001,
                  calibration={"slope":1,"intercept":0},externalDataset="test",externalLicense="test")
        validate(meta)
        meta["fixture"]=True
        with self.assertRaises(ValueError):validate(meta)
if __name__=="__main__":unittest.main()

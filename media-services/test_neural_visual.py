import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from neural_visual import assess,input_tensor,validate

class Tests(unittest.TestCase):
    def test_disabled(self):
        with patch.dict(os.environ,{"MEDIA_NEURAL_FACE_ENABLED":"0","MEDIA_NEURAL_VIDEO_ENABLED":"0"}):
            for task in ("face_manipulation","video_manipulation"):
                self.assertIsNone(assess("missing",{},task))
    def test_face_shape(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sample.png"
            Image.new("RGB",(128,128)).save(p)
            self.assertEqual(input_tensor(p,"face_manipulation").shape,(1,3,128,128))
            Image.new("RGB",(32,32)).save(p)
            with self.assertRaises(ValueError):input_tensor(p,"face_manipulation")
    def test_invalid_pointer(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"MEDIA_NEURAL_VIDEO_ENABLED":"1","MEDIA_AUTH_MODELS":d}):
            root=Path(d)/"neural-video";root.mkdir()
            self.assertIsNone(assess("missing",{},"video_manipulation"))
            (root/"video-neural.active").write_text("../bad")
            with self.assertRaises(ValueError):assess("missing",{},"video_manipulation")
    def test_gate(self):
        m=dict(tp=40,tn=40,fp=5,fn=5,abstainedPositive=5,abstainedNegative=5)
        meta=dict(schema=1,task="face_manipulation",architecture="efficientnet-b0",preprocessVersion="media-neural-v1",
                  fixture=False,researchOnly=True,validation=m,test=m,independent=m,thresholds=[.4,.6],
                  maxLogitError=.0001,externalDataset="fixture",externalLicense="fixture")
        validate(meta,"face_manipulation")
        meta["fixture"]=True
        with self.assertRaises(ValueError):validate(meta,"face_manipulation")
if __name__=="__main__":unittest.main()

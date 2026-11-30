"""Random-weight fixture parity, no registry artifacts and no accuracy claims."""
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
import torch
import onnx
import onnxruntime as ort
from models import build
from voice_v2 import features as train_features
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"media-services"))
from voice_features import features as runtime_features

class Tests(unittest.TestCase):
    def test_preprocessing(self):
        raw=(np.sin(np.arange(32000)*.1)*12000).astype("<i2").tobytes()
        np.testing.assert_array_equal(train_features(raw),runtime_features(raw))
    def test_export(self):
        torch.set_num_threads(2);torch.manual_seed(42)
        for task,arch,name,shape in (("image_generated",None,"image",(1,3,32,32)),
                 ("synthetic_voice","lfcc-logmel-residual-v2","audio",(1,2,64,512)),
                 ("face_manipulation",None,"visual",(1,3,128,128)),
                 ("video_manipulation",None,"visual",(1,6,3,64,64)),
                 ("image_generated","efficientnet-b0-highpass-v3","image",(1,3,224,224)),
                 ("video_manipulation","resnet18-face-lstm-v2","visual",(1,6,3,112,112))):
            with self.subTest(task=task),tempfile.TemporaryDirectory() as d:
                model=build(task,arch).eval()
                x=torch.randn(shape);path=Path(d)/"fixture.onnx"
                torch.onnx.export(model,x,str(path),input_names=[name],output_names=["logit"],
                                  opset_version=17,dynamo=False,external_data=False)
                onnx.checker.check_model(str(path))
                opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
                session=ort.InferenceSession(str(path),sess_options=opts,providers=["CPUExecutionProvider"])
                with torch.no_grad():expected=model(x).numpy()
                actual=session.run(["logit"],{name:x.numpy()})[0]
                np.testing.assert_allclose(actual,expected,rtol=1e-3,atol=1e-3)
if __name__=="__main__":unittest.main()

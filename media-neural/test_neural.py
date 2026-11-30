import argparse
import csv
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
import torch
from safetensors.torch import load_file
from models import build
from data import logmel,manifest,features
from train import metrics,threshold,train
from inspect_candidate import read_candidate

class Tests(unittest.TestCase):
    def test_model_shapes(self):
        torch.set_num_threads(2)
        for task,shape in [("image_generated",(2,3,32,32)),("face_manipulation",(2,3,128,128)),
                           ("synthetic_voice",(2,1,64,512)),("video_manipulation",(2,6,3,64,64))]:
            model=build(task).eval()
            with torch.no_grad():out=model(torch.zeros(shape))
            self.assertEqual(tuple(out.shape),(2,))
            self.assertTrue(torch.isfinite(out).all())
    def test_audio(self):
        pcm=(np.sin(np.arange(32000)*.1)*16000).astype("<i2").tobytes()
        x=logmel(pcm)
        self.assertEqual(x.shape,(1,64,512))
        self.assertTrue(np.isfinite(x).all())
        with self.assertRaises(ValueError):logmel(bytes(32000))
    def test_abstention(self):
        p=np.array([.9,.1,.5,.9]);y=np.array([1,0,1,0])
        m=metrics(p,y,.4,.6)
        self.assertEqual(m["recall"],.5)
        self.assertEqual(m["coverage"],.75)
        self.assertEqual(m["accuracy"],.5)
        self.assertIn(threshold(p,y),((.25,.75),(.35,.65),(.4,.6),(.45,.55),(.30,.55),(.45,.70),(.20,.50),(.50,.80)))
    def fixture(self,root):
        path=root/"manifest.csv"
        with path.open("w",newline="") as f:
            writer=csv.writer(f);writer.writerow(["path","label","group","split"])
            for i,split in enumerate(("train","validation","test")):
                for label in (0,1):
                    for n in range(2):
                        name=f"{i}-{label}-{n}.png"
                        Image.new("RGB",(32,32),(i*30+n+1,50+label*100,n)).save(root/name)
                        writer.writerow([name,label,name,split])
        return path
    def test_training_fixture_and_weights(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);path=self.fixture(root)
            a=argparse.Namespace(task="image_generated",root=root,manifest=path,output=root/"candidate",
                dataset="Synthetic test only",license="Test fixture",fixture=True,seed=42,epochs=1,batch=4,patience=1,device="cpu")
            result=train(a)
            self.assertFalse(result["minimumResearchGate"])
            self.assertFalse(result["activated"])
            model=build(a.task);model.load_state_dict(load_file(str(a.output/"weights.safetensors")))
            with self.assertRaisesRegex(ValueError,"Fixture"):read_candidate(a.output)
            m,loaded=read_candidate(a.output,allow_fixture=True)
            self.assertEqual(m["task"],a.task)
            with torch.no_grad():torch.testing.assert_close(loaded.eval()(torch.zeros(1,3,32,32)),model.eval()(torch.zeros(1,3,32,32)))
            with (a.output/"weights.safetensors").open("ab") as out:out.write(b"tamper")
            with self.assertRaisesRegex(ValueError,"hash"):read_candidate(a.output,allow_fixture=True)
            self.assertEqual(features(root/"0-0-0.png",a.task).shape,(3,32,32))
    def test_manifest_group_overlap(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);path=self.fixture(root)
            s=path.read_text().replace("2-1-1.png,1,2-1-1.png,test","2-1-1.png,1,0-0-0.png,test")
            path.write_text(s)
            with self.assertRaisesRegex(ValueError,"Group leakage"):manifest(root,path,"image_generated",True)
if __name__=="__main__":unittest.main()

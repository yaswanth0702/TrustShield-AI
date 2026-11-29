import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image
from authenticity import TASKS,VERSION,assess,audio_vector,digest,image_vector,load,score,validate
from train_authenticity import fit,metrics,load_examples,auc_scored

class Tests(unittest.TestCase):
    def candidate(self,task="image_generated"):
        n=TASKS[task]
        rows=[(np.full(n,-1.+i/1000),0) for i in range(60)]+[(np.full(n,1.+i/1000),1) for i in range(60)]
        m=fit(rows,task)
        m.update(low=.25,high=.75,fixture=False,researchOnly=True,manifestSha256="a"*64,dataset="TEST ONLY",license="TEST ONLY")
        m["validation"]=metrics(m,rows);m["test"]=metrics(m,rows)
        return m
    def test_feature_sizes(self):
        self.assertEqual(image_vector(Image.new("RGB",(32,32),"red")).shape,(16,))
        x=(np.sin(np.arange(32000)*.1)*16000).astype("<i2")
        self.assertEqual(audio_vector(x.tobytes()).shape,(24,))
        with self.assertRaises(ValueError):audio_vector(bytes(32000))
    def test_training_and_abstention(self):
        model=self.candidate()
        self.assertLess(score(model,np.full(16,-1)),.25)
        self.assertGreater(score(model,np.full(16,1)),.75)
        self.assertIsNone(score(model,np.full(16,999)))
        self.assertGreater(model["test"]["f1"],.9)
    def test_fixture_and_bad_metrics_rejected(self):
        model=self.candidate();validate(model,"image_generated")
        model["fixture"]=True
        with self.assertRaises(ValueError):validate(model,"image_generated")
        model["fixture"]=False;model["test"]["tp"]=0
        with self.assertRaises(ValueError):validate(model,"image_generated")
    def test_registry_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIsNone(load("image_generated",folder))
            model=self.candidate()
            raw=json.dumps(model,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
            p=Path(folder)/"image_generated.active.json"
            p.write_text(json.dumps({"model":model,"sha256":digest(raw)}))
            self.assertEqual(load("image_generated",folder)[1],digest(raw))
            model["bias"]=99
            p.write_text(json.dumps({"model":model,"sha256":digest(raw)}))
            with self.assertRaises(ValueError):load("image_generated",folder)
    def test_inactive_and_failure_no_score(self):
        with patch("authenticity.load",return_value=None):
            out=assess("missing",{"format":"PNG"})
            self.assertEqual(len(out),2)
            self.assertTrue(all(a["status"]=="MODEL_NOT_ACTIVE" and a["score"] is None for a in out))
        with patch("authenticity.load",side_effect=ValueError):
            self.assertEqual(assess("missing",{"format":"WAV","audioSampleSeconds":2})[0]["status"],"UNAVAILABLE")
    def test_auc_ties_and_missing_classes(self):
        self.assertEqual(auc_scored([(0.5,0),(0.5,1)]),.5)
        self.assertEqual(auc_scored([(0.1,0),(0.9,1)]),1.)
        self.assertEqual(auc_scored([(0.9,0),(0.1,1)]),0.)
        self.assertIsNone(auc_scored([(0.1,0)]))
    def test_video_feature_vector(self):
        import subprocess
        from authenticity import media_vector
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"clip.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=128x128:d=2",
                "-c:v","libx264","-threads","1","-y",str(path)],check=True,timeout=15)
            vector=media_vector(path,"video_manipulation",{"format":"MP4","durationSeconds":2,"videoFramesSampled":1})
            self.assertEqual(vector.shape,(34,))
            self.assertTrue(np.isfinite(vector).all())
    def test_group_leakage(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for i in range(2):(root/f"{i}.png").write_bytes(bytes([i+1]))
            manifest=root/"data.csv";manifest.write_text("path,label,group,split\n0.png,0,g,train\n1.png,1,g,test\n")
            with patch("train_authenticity.inspect",return_value={"format":"PNG"}),patch("train_authenticity.media_vector",return_value=np.zeros(16)):
                with self.assertRaisesRegex(ValueError,"Group leakage"):load_examples(root,manifest,"image_generated")
if __name__=="__main__":unittest.main()

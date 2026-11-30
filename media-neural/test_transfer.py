import csv,tempfile,unittest
from pathlib import Path
import torch
from models import build
from transfer_manifest import external_domains
from transfer_features import IMAGE_ARCH,VIDEO_ARCH,SHAPES

class Tests(unittest.TestCase):
    def test_models(self):
        torch.set_num_threads(2)
        for task,arch in (("image_generated",IMAGE_ARCH),("video_manipulation",VIDEO_ARCH)):
            model=build(task,arch).eval()
            with torch.no_grad():self.assertEqual(tuple(model(torch.zeros(SHAPES[arch])).shape),(1,))
    def test_external_domains(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"old.csv";q=Path(d)/"new.csv"
            p.write_text("path,label,group,split,domain\na,1,g1,train,gen1\n")
            q.write_text("path,label,group,split,domain\nb,1,g2,test,gen2\n")
            self.assertEqual(external_domains(p,q),["gen2"])
            q.write_text("path,label,group,split,domain\nb,1,g2,test,gen1\n")
            with self.assertRaises(ValueError):external_domains(p,q)
if __name__=="__main__":unittest.main()

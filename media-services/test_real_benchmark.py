import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from PIL import Image
from prepare_real_benchmark import prepare, asv_rows
from train_real_authenticity import choose,extract
from train_authenticity import fit, metrics
import numpy as np
import csv
import json

class Tests(unittest.TestCase):
    def test_cifake_archive_partition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sample.zip"
            with zipfile.ZipFile(archive,"w") as z:
                for s in ("train","test"):
                    for label in ("REAL","FAKE"):
                        for i in range(5):
                            out=io.BytesIO()
                            Image.new("RGB",(32,32),(i+1,30 if s=="train" else 90,100 if label=="FAKE" else 180)).save(out,format="PNG")
                            z.writestr(f"{s}/{label}/{i}.png",out.getvalue())
                z.writestr("../../escape","bad")
            dest=root/"out";prepare(archive,dest,"cifake",2,42,fixture=True)
            with (dest/"manifest.csv").open() as f:rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),12)
            for row in rows:
                with Image.open(dest/row["path"]) as im:
                    self.assertEqual(im.getpixel((0,0))[1],90 if row["split"]=="test" else 30)
                    self.assertEqual(im.getpixel((0,0))[2],100 if row["label"]=="1" else 180)
            self.assertFalse((root/"escape").exists())
            self.assertTrue(json.loads((dest/"manifest.provenance.json").read_text())["fixture"])
            with self.assertRaises(FileExistsError):prepare(archive,dest,"cifake",2,42,fixture=True)
    def test_asv_protocol_group_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"a.zip"
            with zipfile.ZipFile(archive,"w") as z:
                for split,letter,suffix in (("train","T","trn"),("dev","D","trl"),("eval","E","trl")):
                    uid=f"LA_{letter}_000001"
                    z.writestr(f"LA/ASVspoof2019_LA_cm_protocols/ASVspoof2019.LA.cm.{split}.{suffix}.txt",f"LA_0001 {uid} - - bonafide\n")
                    z.writestr(f"LA/ASVspoof2019_LA_{split}/flac/{uid}.flac",b"fake")
            with zipfile.ZipFile(archive) as z:
                with self.assertRaisesRegex(ValueError,"Speaker overlap"):asv_rows(z)
    def test_feature_parity(self):
        from authenticity import image_vector,media_vector
        from inspect_media import inspect
        import wave
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);image=root/"image.png";Image.new("RGB",(32,32),"red").save(image)
            with Image.open(image) as im:
                np.testing.assert_allclose(extract(image,"image_generated"),image_vector(im))
            audio=root/"sample.wav"
            with wave.open(str(audio),"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
                w.writeframes((np.sin(np.arange(32000)*.1)*16000).astype("<i2").tobytes())
            report=inspect(str(audio),include_auth=False)
            np.testing.assert_allclose(extract(audio,"synthetic_voice"),media_vector(audio,"synthetic_voice",report),rtol=1e-6,atol=1e-8)
    def test_validation_threshold(self):
        rows=[(np.full(16,-1+i*.001),0) for i in range(60)]+[(np.full(16,1+i*.001),1) for i in range(60)]
        model=fit(rows,"image_generated");low,high=choose(model,rows)
        self.assertLess(low,high)
        self.assertGreater(metrics(dict(model,low=low,high=high),rows)["f1"],.9)
if __name__=="__main__":unittest.main()

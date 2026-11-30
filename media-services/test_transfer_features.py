import tempfile,unittest,random,io,json
from unittest.mock import patch
from pathlib import Path
import numpy as np
from PIL import Image
from transfer_features import image_tensor,IMAGE_ARCH,VIDEO_ARCH,SHAPES,video_tensor

class Tests(unittest.TestCase):
    def test_image(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"image.png";Image.new("RGB",(240,180),(10,120,200)).save(p)
            x=image_tensor(p);self.assertEqual(list(x.shape),SHAPES[IMAGE_ARCH][1:])
            self.assertEqual(x.dtype,np.float32);self.assertTrue(np.isfinite(x).all())
            np.testing.assert_array_equal(x,image_tensor(p))
            self.assertEqual(image_tensor(p,random.Random(42)).shape,x.shape)
            Image.new("RGB",(32,32)).save(p)
            with self.assertRaises(ValueError):image_tensor(p)
    def test_no_face_is_unsupported(self):
        raw=io.BytesIO();Image.new("RGB",(240,180)).save(raw,format="PNG")
        meta=json.dumps({"format":{"duration":"2"},"streams":[{"codec_type":"video","width":240,"height":180}]}).encode()
        with patch("transfer_features.command",side_effect=[meta,raw.getvalue()]):
            with self.assertRaises(ValueError):video_tensor(Path("fixture.mp4"))
    def test_video_shape(self):
        self.assertEqual(SHAPES[VIDEO_ARCH],[1,6,3,112,112])
if __name__=="__main__":unittest.main()

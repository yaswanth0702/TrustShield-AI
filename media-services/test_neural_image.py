import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from neural_image import assess,gate
class Tests(unittest.TestCase):
    def test_disabled(self):
        with patch.dict(os.environ,{"MEDIA_NEURAL_IMAGE_ENABLED":"0"}):
            self.assertIsNone(assess("missing"))
    def test_invalid_pointer(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"MEDIA_NEURAL_IMAGE_ENABLED":"1","MEDIA_AUTH_MODELS":tmp}):
            folder=Path(tmp)/"neural-image";folder.mkdir()
            self.assertIsNone(assess("missing"))
            (folder/"image-neural.active").write_text("../unsafe")
            with self.assertRaises(ValueError):assess("missing")
    def test_gate(self):
        m=dict(tp=40,tn=35,fp=5,fn=5,abstainedPositive=5,abstainedNegative=10)
        self.assertTrue(gate(m))
        m["tn"]=34;m["abstainedNegative"]=11
        self.assertFalse(gate(m))
if __name__=="__main__":unittest.main()

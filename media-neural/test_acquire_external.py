import io,tempfile,unittest,zipfile
from pathlib import Path
from acquire_external import voice_rows

class Tests(unittest.TestCase):
    def archive(self,metadata,extras=None):
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w") as z:
            z.writestr("release/meta.csv",metadata)
            z.writestr("release/1.wav",b"audio")
            for name,data in (extras or {}).items():z.writestr(name,data)
        stream.seek(0)
        return zipfile.ZipFile(stream)
    def test_metadata_and_bytes(self):
        with self.archive("file,speaker,label\n1.wav,Speaker A,bona-fide\n") as z:
            rows,read=voice_rows(z)
            self.assertEqual(rows[0]["label"],"0")
            self.assertEqual(rows[0]["group"],"itw:Speaker A")
            self.assertEqual(read(rows[0]),(b"audio",".wav"))
    def test_unsafe_member(self):
        with self.archive("file,speaker,label\n1.wav,A,spoof\n",{"../bad.wav":b"x"}) as z:
            with self.assertRaises(ValueError):voice_rows(z)
    def test_unknown_label(self):
        with self.archive("file,speaker,label\n1.wav,A,unknown\n") as z:
            with self.assertRaises(ValueError):voice_rows(z)
if __name__=="__main__":unittest.main()

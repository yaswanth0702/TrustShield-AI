import csv
from datetime import datetime,timedelta,timezone
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from data_pipeline.acquire import bounded_copy,digest,extract_member
from data_pipeline.features import redact_text,url_features
from data_pipeline.prepare import clean,prepare,split,sha
from data_pipeline.synthetic import generate
from data_pipeline.feed import import_hosts

class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def test_privacy_and_lexical_features(self):
        text=redact_text("Contact test@example.invalid at +1 555 555 5555 or https://example.invalid/a")
        self.assertIn("<email>",text);self.assertIn("<number>",text);self.assertIn("<url>",text)
        self.assertNotIn("example.invalid",text)
        f,group=url_features("https://sub.example.com/a?x=2")
        self.assertEqual(group,"example.com");self.assertEqual(f["https"],1)
        self.assertEqual(f["digit_count"],1)
        self.assertEqual(url_features("http://[::1]:8080/")[0]["ip_host"],1)
        for url in ("file:///x","https://","https://a..example","https://example.com/\x00"):
            with self.assertRaises(ValueError):url_features(url)

    def test_sms_dedup_conflicts(self):
        path=self.root/"sms.tsv"
        path.write_text("ham\tHello world\nham\t HELLO WORLD \nspam\tbad one\nham\tbad one\nspam\tbad one\ninvalid\tother\nham\t  \n")
        rows,stats=clean("sms",path)
        self.assertEqual(len(rows),1)
        self.assertEqual(stats,{"input":7,"duplicates":1,"conflicting_keys":1,"conflicting_rows":3,"invalid":2,"accepted":1})

    def test_url_polarity_and_group(self):
        path=self.root/"url.csv"
        path.write_text("URL,label,LeakyField\nhttps://a.example.com/a,0,99\nhttps://b.example.com/b,1,0\nhttps://other.example/a,1,1\n")
        rows,_=clean("url",path)
        a=next(r for r in rows if r["id"]==sha("https://a.example.com/a"))
        b=next(r for r in rows if r["id"]==sha("https://b.example.com/b"))
        self.assertEqual((a["label"],b["label"]),(1,0))
        self.assertEqual(a["group"],b["group"])
        self.assertNotIn("LeakyField",a["features"])
        self.assertNotIn("text",a)

    def test_job_transitive_grouping(self):
        path=self.root/"jobs.csv"
        with path.open("w",newline="") as f:
            w=csv.writer(f);w.writerow(["title","description","company_profile","fraudulent"])
            w.writerows([["one","description alpha","Company A","0"],["two","description beta","Company A","0"],
                         ["three","description beta","Company B","1"],["four","description gamma","Company B","1"]])
        rows,_=clean("job",path)
        self.assertEqual(len(rows),4)
        self.assertEqual(len({r["group"] for r in rows}),1)
        with self.assertRaises(ValueError):prepare("job",path,self.root/"out")

    def test_reproducible_manifest_and_splits(self):
        path=self.root/"sms.tsv"
        # Avoid phone/URL normalization collapsing the unique short fixture suffixes.
        path.write_text("".join(f"{label}\tfixture {label} message {i}\n" for label in ("ham","spam") for i in range(300)))
        dest,m=prepare("sms",path,self.root/"out",fixture=True)
        self.assertTrue(m["fixture"])
        self.assertEqual(m["statistics"]["accepted"],600)
        groups=[]
        for name in ("train","validation","test"):
            rows=[json.loads(x) for x in (dest/(name+".jsonl")).read_text().splitlines()]
            self.assertEqual({r["label"] for r in rows},{0,1})
            groups.append({r["group"] for r in rows})
        self.assertFalse(groups[0]&groups[1] or groups[0]&groups[2] or groups[1]&groups[2])
        again,second=prepare("sms",path,self.root/"out",fixture=True)
        self.assertEqual((dest,m),(again,second))
        (dest/"test.jsonl").write_text("tampered")
        with self.assertRaises(ValueError):prepare("sms",path,self.root/"out",fixture=True)

    def test_split_rejects_missing_class(self):
        with self.assertRaises(ValueError):split([{"group":"a","label":0}])

    def test_archive_and_size_guard(self):
        archive=self.root/"a.zip";out=self.root/"out.txt"
        with zipfile.ZipFile(archive,"w") as z:
            z.writestr("../../SMSSpamCollection","fixture")
            z.writestr("../../outside.txt","never extract")
        extract_member(archive,out,"SMSSpamCollection")
        self.assertEqual(out.read_text(),"fixture")
        self.assertFalse((self.root/"outside.txt").exists())
        with self.assertRaises(ValueError):bounded_copy(io.BytesIO(b"abcdef"),io.BytesIO(),4)

    def test_synthetic_reproducibility(self):
        a,b=self.root/"a.csv",self.root/"b.csv"
        generate(a,100);generate(b,100)
        self.assertEqual(digest(a),digest(b))
        with a.open() as f:rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),100)
        self.assertEqual(len({r["id"] for r in rows}),100)
        self.assertTrue(all(r["fixture"]=="true" for r in rows))
        with self.assertRaises(FileExistsError):generate(a,100)

    def test_feed_expiry_and_validation(self):
        path=self.root/"hosts";out=self.root/"snapshot.json"
        now=datetime(2026,1,2,tzinfo=timezone.utc)
        path.write_text("# fixture\n127.0.0.1 risk.example\n0.0.0.0 RISK.EXAMPLE\n127.0.0.1 localhost\n")
        self.assertEqual(import_hosts(path,out,now.isoformat(),now),1)
        snapshot=json.loads(out.read_text())
        self.assertEqual(snapshot["source_sha256"],digest(path))
        self.assertEqual(snapshot["expires_at"],(now+timedelta(days=1)).isoformat())
        with self.assertRaises(ValueError):import_hosts(path,out,(now-timedelta(days=2)).isoformat(),now)
        path.write_text("https://risk.example/path\n")
        with self.assertRaises(ValueError):import_hosts(path,out,now.isoformat(),now)

if __name__=="__main__":unittest.main()

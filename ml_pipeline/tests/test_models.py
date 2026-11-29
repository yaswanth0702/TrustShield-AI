import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from ml_pipeline.runtime import FEATURES, assess, probability, validate, model_id, canonical
from ml_pipeline.train import candidate_models, sklearn_scores, predictions, evaluate, read_prepared
from ml_pipeline.activate import activate
from data_pipeline.features import url_features,redact_text

class ModelsTest(unittest.TestCase):
    def setUp(self):
        self.manifest={"input_sha256":"a"*64}

    def test_sms_training_export_parity(self):
        rows=[{"text":redact_text(t),"label":label} for label,t in
              [(0,"hello lunch meeting"),(0,"hello meeting today"),(0,"lunch today friend"),
               (1,"claim prize now"),(1,"claim cash prize"),(1,"cash prize now")]*4]
        values=["claim prize now","hello lunch meeting","unseenword"]
        count=0
        for name,params,model,est,vec in candidate_models("sms",self.manifest,rows):
            validate(model,"sms")
            # JSON roundtrip is the format served by the inference container.
            model=json.loads(canonical(model))
            actual=predictions(model,values)
            expected=sklearn_scores("sms",name,est,vec,values)
            for p,q in zip(actual[:2],expected[:2]):self.assertAlmostEqual(p,q,places=6)
            self.assertIsNone(actual[2])
            self.assertEqual(assess(model,"unseenword")["level"],"INCONCLUSIVE")
            count+=1
        self.assertEqual(count,6)

    def test_url_training_export_parity(self):
        rows=[{"features":url_features(url)[0],"label":label} for label,url in
              [(0,"https://example.invalid"),(0,"https://shop.example.invalid/about"),
               (1,"http://user@192.0.2.1/verify?code=1234"),(1,"http://192.0.2.2/login?x=99999")]*12]
        values=[r["features"] for r in rows[:4]]
        count=0
        for name,params,model,est,vec in candidate_models("url",self.manifest,rows):
            model=validate(json.loads(canonical(model)),"url")
            actual=predictions(model,values)
            expected=sklearn_scores("url",name,est,vec,values)
            np.testing.assert_allclose(actual,expected,atol=1e-6)
            self.assertTrue(assess(model,"https://example.invalid")["method"].startswith("url-ml-"))
            count+=1
        self.assertEqual(count,6)

    def test_metrics_count_abstention(self):
        m=evaluate(np.array([1,1,0,0]),[.9,None,.2,None])
        self.assertEqual((m["tp"],m["tn"],m["abstained_positive"],m["abstained_negative"]),(1,1,1,1))
        self.assertEqual(m["accuracy_all"],.5)
        self.assertEqual(m["recall_all"],.5)
        self.assertEqual(m["coverage"],.5)

    def test_reject_fixture_or_corrupt_tree(self):
        model={"schema":1,"kind":"url","fixture":True,"algorithm":"logistic","dataset_sha256":"a"*64}
        with self.assertRaises(ValueError):validate(model,"url")
        model.update(fixture=False,algorithm="forest",features=list(FEATURES),trees=[[[0,0,0,0,.5]]])
        with self.assertRaises(ValueError):validate(model,"url")

    def test_prepared_fixture_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            (p/"manifest.json").write_text(json.dumps({"dataset":"sms","fixture":True}))
            with self.assertRaises(ValueError):read_prepared(p,"sms")

    def test_activation_rejects_fixture_report(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            (p/"report.json").write_text(json.dumps({"task":"sms","fixture":True}))
            with self.assertRaises(ValueError):activate(p,p/"active")

if __name__=="__main__":unittest.main()

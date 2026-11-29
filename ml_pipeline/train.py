"""Fit on train, select on validation, evaluate the selected model on untouched test.
Outputs portable JSON weights and an evaluation report, never raw data or executable pickle.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import warnings
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.exceptions import ConvergenceWarning
from data_pipeline.acquire import digest
from .runtime import FEATURES, canonical, model_id, probability, validate

SEED=42
SPLITS=("train","validation","test")

def read_prepared(path,kind):
    path=Path(path)
    manifest=json.loads((path/"manifest.json").read_text())
    if (manifest.get("dataset")!=kind or manifest.get("fixture") is not False or
        manifest.get("pipeline_version")!="1" or manifest.get("provenance")!="catalogued_download"):
        raise ValueError("Expected nonfixture, catalogued Phase 8 dataset")
    data={};groups={};ids=set()
    for name in SPLITS:
        file=path/(name+".jsonl")
        if digest(file)!=manifest["files"][file.name]:raise ValueError("Split checksum mismatch")
        rows=[];group=set()
        with file.open(encoding="utf-8") as stream:
            for line in stream:
                r=json.loads(line)
                if type(r["label"])!=int or r["label"] not in (0,1) or r["id"] in ids:
                    raise ValueError("Invalid or repeated record")
                ids.add(r["id"]);group.add(r["group"])
                if kind=="sms":
                    if not isinstance(r["text"],str) or not r["text"]:raise ValueError("Invalid text")
                else:
                    if set(r["features"])!=set(FEATURES) or not all(type(v)==int and 0<=v<=2048 for v in r["features"].values()):
                        raise ValueError("Invalid lexical features")
                rows.append(r)
        counts=dict(Counter(str(r["label"]) for r in rows))
        if counts!=manifest["split_labels"][name] or set(counts)!={"0","1"}:raise ValueError("Split label count mismatch")
        if any(group & prior for prior in groups.values()):raise ValueError("Group leakage")
        groups[name]=group;data[name]=rows
    if len(ids)!=manifest["statistics"]["accepted"]:raise ValueError("Unexpected total")
    return manifest,data

def labels(rows):
    return np.array([r["label"] for r in rows],dtype=np.int8)

def evaluate(y,values):
    known=np.array([p is not None for p in values])
    probs=np.array([p if p is not None else 0.0 for p in values])
    pred=np.array([p is not None and round(100*p)>=50 for p in values])
    tp=int(np.sum(pred & (y==1)));fp=int(np.sum(pred & (y==0)))
    tn=int(np.sum(known & ~pred & (y==0)));fn=int(np.sum(known & ~pred & (y==1)))
    ap=int(np.sum(~known & (y==1)));an=int(np.sum(~known & (y==0)))
    precision=tp/(tp+fp) if tp+fp else 0
    recall=tp/(tp+fn+ap) if tp+fn+ap else 0
    f1=2*precision*recall/(precision+recall) if precision+recall else 0
    both=len(set(y[known]))==2
    return {"rows":len(y),"tp":tp,"fp":fp,"tn":tn,"fn":fn,"abstained_positive":ap,"abstained_negative":an,
            "coverage":float(known.mean()),"accuracy_all":(tp+tn)/len(y),"precision":precision,"recall_all":recall,
            "f1_all":f1,"roc_auc_covered":float(roc_auc_score(y[known],probs[known])) if both else None,
            "average_precision_covered":float(average_precision_score(y[known],probs[known])) if both else None}

def base(kind,manifest,algorithm):
    return {"schema":1,"kind":kind,"algorithm":algorithm,"fixture":False,"dataset_sha256":manifest["input_sha256"]}

def linear_sms(est,vectorizer,algorithm,manifest):
    if algorithm=="nb":
        weights=est.feature_log_prob_[1]-est.feature_log_prob_[0]
        bias=est.class_log_prior_[1]-est.class_log_prior_[0]
    else:
        weights=est.coef_[0];bias=est.intercept_[0]
    return {**base("sms",manifest,algorithm),"vocab":{k:int(v) for k,v in vectorizer.vocabulary_.items()},
            "idf":vectorizer.idf_.tolist(),"weights":weights.tolist(),"bias":float(bias)}

def forest_url(est,manifest):
    trees=[]
    for estimator in est.estimators_:
        t=estimator.tree_;nodes=[]
        for i in range(t.node_count):
            values=t.value[i][0]
            nodes.append([int(t.feature[i]),float(t.threshold[i]),int(t.children_left[i]),int(t.children_right[i]),float(values[1]/sum(values))])
        trees.append(nodes)
    return {**base("url",manifest,"forest"),"features":list(FEATURES),"trees":trees}

def candidate_models(kind,manifest,rows):
    y=labels(rows)
    if kind=="sms":
        vec=TfidfVectorizer(ngram_range=(1,2),min_df=2,max_features=30000,lowercase=False)
        x=vec.fit_transform([r["text"] for r in rows])
        for algorithm,params,est in [
            ("nb",{"alpha":.3},MultinomialNB(alpha=.3)),
            ("nb",{"alpha":1.0},MultinomialNB(alpha=1.0)),
            ("logistic",{"C":1},LogisticRegression(C=1,class_weight="balanced",max_iter=1500,random_state=SEED)),
            ("logistic",{"C":4},LogisticRegression(C=4,class_weight="balanced",max_iter=1500,random_state=SEED)),
            ("svm",{"C":.5},LinearSVC(C=.5,class_weight="balanced",max_iter=5000,random_state=SEED)),
            ("svm",{"C":2},LinearSVC(C=2,class_weight="balanced",max_iter=5000,random_state=SEED))]:
            est.fit(x,y)
            yield algorithm,params,linear_sms(est,vec,algorithm,manifest),est,vec
    else:
        x=np.array([[r["features"][k] for k in FEATURES] for r in rows],dtype=np.float64)
        scaler=StandardScaler().fit(x)
        for c in (.1,1):
            est=LogisticRegression(C=c,class_weight="balanced",max_iter=1500,random_state=SEED).fit(scaler.transform(x),y)
            w=est.coef_[0]/scaler.scale_
            model={**base("url",manifest,"logistic"),"features":list(FEATURES),"weights":w.tolist(),
                   "bias":float(est.intercept_[0]-np.dot(w,scaler.mean_))}
            yield "logistic",{"C":c},model,est,scaler
        for cls,name in [(RandomForestClassifier,"random_forest"),(ExtraTreesClassifier,"extra_trees")]:
            for depth in (6,9):
                est=cls(n_estimators=48,max_depth=depth,min_samples_leaf=4,class_weight="balanced",
                        random_state=SEED,n_jobs=2).fit(x,y)
                yield name,{"max_depth":depth,"n_estimators":48},forest_url(est,manifest),est,None

def inputs(kind,rows):
    return [r["text" if kind=="sms" else "features"] for r in rows]

def sklearn_scores(kind,algorithm,est,transformer,values):
    if kind=="sms":
        x=transformer.transform(values)
        if algorithm=="svm":
            d=est.decision_function(x)
            return 1/(1+np.exp(-np.clip(d,-40,40)))
        return est.predict_proba(x)[:,1]
    x=np.array([[v[k] for k in FEATURES] for v in values])
    if transformer is not None:x=transformer.transform(x)
    return est.predict_proba(x)[:,1]

def predictions(model,values):
    return [probability(model,value) for value in values]

def run(kind,prepared,output):
    manifest,data=read_prepared(prepared,kind)
    validation=inputs(kind,data["validation"]);vy=labels(data["validation"])
    results=[];best=None;rank=None
    warnings.filterwarnings("error",category=ConvergenceWarning)
    for name,params,model,est,transformer in candidate_models(kind,manifest,data["train"]):
        validate(model,kind)
        scores=predictions(model,validation)
        reference=sklearn_scores(kind,name,est,transformer,validation)
        parity=max((abs(p-float(q)) for p,q in zip(scores,reference) if p is not None),default=0)
        if parity>1e-6:raise ValueError("Portable model parity failed")
        metrics=evaluate(vy,scores)
        row={"candidate":name,"parameters":params,"validation":metrics,"max_export_error":parity}
        if kind=="url":
            importance=np.abs(est.coef_[0]) if transformer is not None else est.feature_importances_
            row["global_feature_importance"]={key:float(value) for key,value in zip(FEATURES,importance)}
        results.append(row)
        new_rank=(metrics["f1_all"],metrics["precision"],metrics["coverage"])
        if rank is None or new_rank>rank:
            best=(model,row);rank=new_rank
        print(name,params,"validation F1:",round(metrics["f1_all"],4),flush=True)
    model,selected=best
    test=evaluate(labels(data["test"]),predictions(model,inputs(kind,data["test"])))
    artifact=canonical(model);full_hash=hashlib.sha256(artifact).hexdigest()
    report={"task":kind,"model_id":model_id(model),"artifact_sha256":full_hash,
            "dataset_sha256":manifest["input_sha256"],"prepared_manifest_sha256":digest(Path(prepared)/"manifest.json"),
            "source":manifest["source"],"license":manifest["license"],"split_labels":manifest["split_labels"],
            "seed":SEED,"sklearn":sklearn.__version__,"numpy":np.__version__,"selection":"validation F1, then precision, then coverage; fixed rounded score cutoff 50",
            "candidates":results,"selected":selected,"test":test,"fixture":False,
            "limitations":"Historical group-disjoint holdout, not prospective validation. Scores uncalibrated. SVM uses sigmoid of margin, not calibrated probability. SMS abstentions count as failures in accuracy and positive abstentions in recall. AUC/AP computed only on covered rows."}
    if kind=="url":
        x=np.array([[r["features"][k] for k in FEATURES] for r in data["train"]],dtype=float)
        report["training_feature_baseline"]={key:{"mean":float(x[:,i].mean()),"std":float(x[:,i].std())}
                                             for i,key in enumerate(FEATURES)}
    else:
        report["training_text_baseline"]={"mean_redacted_length":float(np.mean([len(r["text"]) for r in data["train"]]))}
    destination=Path(output)/kind/(kind+"-"+full_hash)
    destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists():
        if digest(destination/"model.json")!=full_hash:raise ValueError("Existing artifact integrity failure")
        if json.loads((destination/"report.json").read_text())!=report:raise ValueError("Existing report differs; choose a new run output")
    else:
        with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
            stage=Path(tmp)/"stage";stage.mkdir()
            (stage/"model.json").write_bytes(artifact)
            (stage/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
            stage.rename(destination)
    print(json.dumps({"artifact":str(destination),"selected":selected["candidate"],"test":test},indent=2))
    return destination

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument("kind",choices=("sms","url"))
    parser.add_argument("--prepared",type=Path)
    parser.add_argument("--output",type=Path,default=Path("models/runs"))
    a=parser.parse_args()
    path=a.prepared
    if path is None:
        paths=sorted(Path("data/processed",a.kind).glob("source-*-v1"))
        if len(paths)!=1:parser.error("Pass --prepared for the intended dataset version")
        path=paths[0]
    run(a.kind,path,a.output)
if __name__=="__main__":main()

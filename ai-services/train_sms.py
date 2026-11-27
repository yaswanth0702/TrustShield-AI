"""Train from the UCI SMS Spam Collection TSV, never synthetic production data."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import random
import unicodedata
from sms_model import train, classify, LABELS

def read_rows(path):
    groups = defaultdict(set)
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        label, message = line.split("\t", 1)
        if label not in LABELS:
            raise ValueError("Unexpected dataset label")
        key = " ".join(unicodedata.normalize("NFKC", message).casefold().split())
        if key:
            groups[key].add(label)
    # Drop conflicting exact duplicates and keep duplicates in one group.
    return [(next(iter(labels)), message) for message, labels in sorted(groups.items())
            if len(labels) == 1]

def split_rows(rows, seed=42):
    rng = random.Random(seed)
    training, testing = [], []
    for label in LABELS:
        group = [row for row in rows if row[0] == label]
        if len(group) < 2:
            raise ValueError("Each class needs at least two distinct messages")
        rng.shuffle(group)
        n = max(1, min(len(group)-1, round(len(group)*0.2)))
        testing.extend(group[:n])
        training.extend(group[n:])
    return training, testing

def evaluate(model, rows):
    tp = fp = tn = fn = abstained = 0
    for label, message in rows:
        result = classify(model, message)
        if result is None:
            abstained += 1
            continue
        predicted = result["score"] >= 50
        if predicted and label == "spam": tp += 1
        elif predicted: fp += 1
        elif label == "spam": fn += 1
        else: tn += 1
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    return {"tp":tp,"fp":fp,"tn":tn,"fn":fn,"abstained":abstained,
            "coverage":(len(rows)-abstained)/len(rows),
            "precision_covered":precision,"recall_covered":recall,
            "f1_covered":2*precision*recall/(precision+recall) if precision+recall else 0}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = read_rows(args.dataset)
    training, testing = split_rows(rows)
    model = train(training)
    report = {"dataset":"UCI SMS Spam Collection",
              "source":"https://archive.ics.uci.edu/dataset/228/sms+spam+collection",
              "sha256":hashlib.sha256(args.dataset.read_bytes()).hexdigest(),
              "seed":42,"train":len(training),"test":len(testing),
              "evaluation":evaluate(model, testing),
              "limitations":"Random grouped holdout; no independent recent fraud dataset or calibration."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(model, separators=(",", ":")), encoding="utf-8")
    args.output.with_suffix(".metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()

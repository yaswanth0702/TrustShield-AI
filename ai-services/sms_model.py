"""Multinomial naive Bayes with portable, non-executable JSON weights."""
from collections import Counter
import math
import re
import unicodedata

LABELS = ("ham", "spam")

def tokens(text):
    return re.findall(r"\b\w+\b", unicodedata.normalize("NFKC", text).casefold())

def train(rows, min_count=2):
    if min_count < 1:
        raise ValueError("min_count must be positive")
    counts = {label: Counter() for label in LABELS}
    docs = Counter()
    for label, text in rows:
        if label not in counts:
            raise ValueError("Unexpected label")
        counts[label].update(tokens(text))
        docs[label] += 1
    if any(not docs[label] for label in LABELS):
        raise ValueError("Both classes must be present")
    vocabulary = sorted(w for w, count in (counts["ham"] + counts["spam"]).items()
                        if count >= min_count)
    if not vocabulary:
        raise ValueError("Empty vocabulary")
    totals = {label: sum(counts[label][w] for w in vocabulary) + len(vocabulary)
              for label in LABELS}
    weights = {w: math.log((counts["spam"][w]+1)/totals["spam"]) -
                  math.log((counts["ham"][w]+1)/totals["ham"]) for w in vocabulary}
    return {"version": "sms-nb-v1", "bias": math.log(docs["spam"]/docs["ham"]),
            "weights": weights}

def classify(model, text):
    counts = Counter(tokens(text))
    contributions = [(w, count * model["weights"][w]) for w, count in counts.items()
                     if w in model["weights"]]
    if not contributions:
        return None
    logit = model["bias"] + sum(value for _, value in contributions)
    score = round(100 / (1 + math.exp(-max(-40, min(40, logit)))))
    return {"score": score, "level": "SPAM_SIGNALS" if score >= 50 else "LIMITED_SPAM_SIGNALS",
            "evidence": ["Uncalibrated spam classifier; spam is not equivalent to fraud."],
            "method": model["version"]}

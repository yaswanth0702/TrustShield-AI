"""Compare messages with a tiny, authored set of illustrative scam templates."""
from collections import Counter
import re
from algorithms import normalize
from structures import cosine

TEMPLATES = (
    "your account has been suspended confirm your identity immediately to restore access",
    "you have been selected for a remote job send a processing fee before onboarding",
    "your package could not be delivered pay a redelivery charge to receive it",
)
def vector(text):
    return Counter(re.findall(r"\b\w+\b",normalize(text)))
VECTORS=tuple(vector(t) for t in TEMPLATES)

def resembles_template(text):
    query=vector(text)
    # Require sufficient context; this is illustrative similarity, not a learned fraud classifier.
    if len(query)<8:
        return False
    return any(cosine(query,ref)>=0.85 for ref in VECTORS)

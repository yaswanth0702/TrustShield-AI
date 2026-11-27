"""Small, independently testable algorithms used by detection rules."""
from collections import deque
import unicodedata

def normalize(text):
    return unicodedata.normalize("NFKC", text).casefold()

class PhraseMatcher:
    """Aho-Corasick automaton with whole-word matching and overlapping matches."""
    def __init__(self, phrases):
        self.edges = [{}]
        self.fail = [0]
        self.output = [[]]
        for phrase in sorted(set(normalize(p) for p in phrases)):
            if not phrase:
                raise ValueError("Empty phrase")
            node = 0
            for ch in phrase:
                if ch not in self.edges[node]:
                    self.edges[node][ch] = len(self.edges)
                    self.edges.append({})
                    self.fail.append(0)
                    self.output.append([])
                node = self.edges[node][ch]
            self.output[node].append(phrase)
        queue = deque(self.edges[0].values())
        while queue:
            node = queue.popleft()
            for ch, child in self.edges[node].items():
                queue.append(child)
                failure = self.fail[node]
                while failure and ch not in self.edges[failure]:
                    failure = self.fail[failure]
                self.fail[child] = self.edges[failure].get(ch, 0)
                self.output[child].extend(self.output[self.fail[child]])

    def find(self, text):
        text = normalize(text)
        node = 0
        found = set()
        def word(ch):
            return ch.isalnum() or ch == "_"
        for end, ch in enumerate(text):
            while node and ch not in self.edges[node]:
                node = self.fail[node]
            node = self.edges[node].get(ch, 0)
            for phrase in self.output[node]:
                start = end - len(phrase) + 1
                if start and word(text[start - 1]):
                    continue
                if end + 1 < len(text) and word(text[end + 1]):
                    continue
                found.add(phrase)
        return found

def edit_distance(a, b):
    """Levenshtein distance, O(m*n) time and O(min(m,n)) memory."""
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(current[-1]+1, previous[j]+1, previous[j-1]+(x != y)))
        previous = current
    return previous[-1]

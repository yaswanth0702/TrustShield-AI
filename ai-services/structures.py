"""Bounded, reusable algorithms. No network access or private-content cache."""
from collections import OrderedDict, deque, Counter
from hashlib import sha256
from threading import RLock
import heapq
import math

class BloomFilter:
    def __init__(self, expected, false_positive=0.01):
        if not 1 <= expected <= 1_000_000 or not 0 < false_positive < 1:
            raise ValueError("Invalid Bloom settings")
        self.bits = max(8, math.ceil(-expected * math.log(false_positive) / math.log(2)**2))
        self.hashes = max(1, round(self.bits / expected * math.log(2)))
        if self.bits > 32_000_000 or self.hashes > 32:
            raise ValueError("Bloom settings exceed resource limit")
        self.data = bytearray((self.bits + 7)//8)

    def _positions(self, value):
        digest = sha256(value.encode("utf-8")).digest()
        first = int.from_bytes(digest[:16], "big")
        step = int.from_bytes(digest[16:], "big") or 1
        for i in range(self.hashes):
            yield (first + i*step) % self.bits

    def add(self, value):
        for bit in self._positions(value):
            self.data[bit//8] |= 1 << (bit%8)

    def might_contain(self, value):
        return all(self.data[bit//8] & (1 << (bit%8)) for bit in self._positions(value))


class LRUCache:
    """Thread-safe bounded cache. Used only for immutable, public reference records."""
    def __init__(self, capacity):
        if capacity < 1:
            raise ValueError("Invalid capacity")
        self.capacity = capacity
        self.data = OrderedDict()
        self.lock = RLock()

    def get(self, key):
        with self.lock:
            if key not in self.data:
                return None
            self.data.move_to_end(key)
            return self.data[key]

    def put(self, key, value):
        with self.lock:
            self.data[key] = value
            self.data.move_to_end(key)
            if len(self.data) > self.capacity:
                self.data.popitem(last=False)


def cosine(a, b):
    """Sparse term-frequency cosine; empty vectors have similarity zero."""
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    dot = sum(value*b.get(key, 0) for key, value in a.items())
    norm = math.sqrt(sum(v*v for v in a.values()) * sum(v*v for v in b.values()))
    return dot/norm if norm else 0.0


def traverse(graph, start, *, depth_limit=3, node_limit=100, edge_limit=1000, depth_first=False):
    """Bound traversal output AND work. Graph adjacency sequences are supplied by caller."""
    if depth_limit < 0 or node_limit < 1 or edge_limit < 1:
        raise ValueError("Invalid traversal limits")
    pending = deque([(start, 0)])
    seen = {start}
    output = []
    edges = 0
    while pending:
        node, depth = pending.pop() if depth_first else pending.popleft()
        output.append(node)
        if depth >= depth_limit:
            continue
        for neighbor in graph.get(node, ()):
            edges += 1
            if edges > edge_limit:
                return output, True
            if neighbor in seen:
                continue
            if len(seen) >= node_limit:
                return output, True
            seen.add(neighbor)
            pending.append((neighbor, depth+1))
    return output, False


class UnionFind:
    def __init__(self, nodes):
        self.parent = {node: node for node in nodes}
        self.size = dict.fromkeys(self.parent, 1)

    def find(self, node):
        if node not in self.parent:
            raise KeyError(node)
        while node != self.parent[node]:
            self.parent[node] = self.parent[self.parent[node]]
            node = self.parent[node]
        return node

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        if self.size[a] < self.size[b]:
            a, b = b, a
        self.parent[b] = a
        self.size[a] += self.size[b]
        return True


def topological_order(dependencies):
    """Kahn's algorithm; mapping is node -> prerequisites."""
    degree = dict.fromkeys(dependencies, 0)
    outgoing = {node: [] for node in dependencies}
    for node, prerequisites in dependencies.items():
        for pre in set(prerequisites):
            if pre not in degree:
                raise ValueError("Unknown dependency")
            degree[node] += 1
            outgoing[pre].append(node)
    ready = deque(node for node in degree if degree[node] == 0)
    order = []
    while ready:
        node = ready.popleft()
        order.append(node)
        for dependent in outgoing[node]:
            degree[dependent] -= 1
            if degree[dependent] == 0:
                ready.append(dependent)
    if len(order) != len(degree):
        raise ValueError("Dependency cycle")
    return order


class AgingPriorityQueue:
    """Bounded heap; lower priority numbers run earlier. Equal linear aging for all jobs."""
    def __init__(self, capacity, quantum=1.0):
        if capacity < 1 or not math.isfinite(quantum) or quantum <= 0:
            raise ValueError("Invalid queue settings")
        self.capacity = capacity
        self.quantum = quantum
        self.heap = []
        self.sequence = 0
        self.lock = RLock()

    def push(self, item, priority, now):
        if not isinstance(priority, int) or not 0 <= priority <= 10 or not math.isfinite(now):
            raise ValueError("Invalid priority or clock")
        with self.lock:
            if len(self.heap) >= self.capacity:
                return False
            heapq.heappush(self.heap, (now+priority*self.quantum, self.sequence, item))
            self.sequence += 1
            return True

    def pop(self):
        with self.lock:
            return heapq.heappop(self.heap)[2] if self.heap else None

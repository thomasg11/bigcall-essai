"""Règle d'essai (non hostile) : se sert de chaque module que `moteur/forme.py` permet, pour prouver
que la liste blanche des extensions natives du bac suffit."""

import bisect
import collections
import functools
import heapq
import itertools
import math
import statistics


def decider(etat):
    tas = [3, 1, 2]
    heapq.heapify(tas)
    return [math.sqrt(4), statistics.mean([1, 2, 3]), statistics.median([1, 2, 3]),
            bisect.bisect([1, 2, 3], 2), functools.reduce(lambda a, b: a + b, [1, 2]),
            sum(collections.Counter("aab").values()), list(itertools.islice(itertools.count(), 2)),
            tas[0], float(statistics.fmean([1.0, 2.0])), statistics.stdev([1, 2, 3])]

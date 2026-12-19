"""Как меняется сеть при поочерёдном исключении лемм из числа целей."""

from itertools import combinations

import numpy as np
import pandas as pd

from .network import partition
from .settings import LEMMA_NAMES, MAIN, N, REPEATS, EXTRA_RUNS
from .study import build, save


def evaluate(nn, threshold, knn):
    """Фиксируем N, порог и k. Удалённое из целей слово может остаться среди соседей."""
    assert threshold.n == knn.n == N and threshold.terms == knn.terms == MAIN
    cases, pairs, membership = [], [], []
    for omit in [None, *LEMMA_NAMES]:
        for parent, rule in [
            (threshold, f"t{round(100 * threshold.t)}"),
            (knn, f"knn{knn.k}"),
        ]:
            g = (
                parent
                if not omit
                else build(nn, N, rule=rule, omit_lemma=omit, design="leave_one_out")
            )
            header = dict(case=g.case, reference=parent.case, omitted=omit or "")
            present = [w for w in MAIN if w in g.idx]
            idx = [g.idx[w] for w in present]
            # В дополнительных запусках метки нужны только для сравнения внутри одной строки.
            votes = np.zeros((len(present), len(present)), dtype=int)
            for seed in range(REPEATS + EXTRA_RUNS):
                if seed < REPEATS:
                    row = g.labels[seed, idx]
                else:
                    row = np.asarray(partition(g.graph, seed).membership)[idx] + 1
                    votes += np.equal.outer(row, row)
                membership.append(
                    dict(case=g.case, seed=seed, **dict(zip(present, row.tolist())))
                )
            loc = {w: i for i, w in enumerate(present)}
            for a, b in combinations(MAIN, 2):
                valid = a in loc and b in loc
                pairs.append(
                    dict(
                        **header,
                        a=a,
                        b=b,
                        together_50=g.together(a, b) if valid else "",
                        together_500=votes[loc[a], loc[b]] if valid else "",
                    )
                )
            cases.append(
                dict(
                    **header,
                    N=N,
                    targets=len(g.terms),
                    nodes=len(g.words),
                    edges=len(g.links),
                    components=len(g.graph.connected_components()),
                    groups=len(set(g.med.values())),
                    retained_keys=" ".join(w for w in present if w not in g.terms),
                    missing_nodes=" ".join(sorted(set(parent.words) - set(g.words))),
                    lost_edges=len(parent.links.keys() - g.links.keys()),
                    gained_edges=len(g.links.keys() - parent.links.keys()),
                )
            )
    save_labels(membership)
    return save(cases, "leave_one_out"), save(pairs, "leave_one_out_pairs")


def save_labels(rows):
    # Отсутствие узла обозначаем пустым полем, номера групп остаются целыми.
    labels = pd.DataFrame(rows).astype({key: "Int64" for key in MAIN})
    save(labels, "leave_one_out_membership")

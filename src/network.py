"""Пороговые сети, сети ближайших соседей и серии разбиений."""

import numpy as np
import igraph as ig
import leidenalg as la

from .settings import GRID, REPEATS, ITERATIONS


def graph_for(nn, terms, n, rule, drop, reference_edges, drop_nodes=()):
    words = nn.nodes(terms, n, drop)
    if drop_nodes:
        assert set(drop_nodes) <= set(words) - set(terms)
        words = sorted(set(words) - set(drop_nodes))
    x = nn.x[[nn.idx[w] for w in words]]
    sim = x @ x.T
    np.fill_diagonal(sim, -np.inf)
    t = k = None
    sweep = []
    if rule.startswith("knn"):
        # Внутри общего словаря. При равенстве — алфавитный порядок узлов.
        order = np.argsort(-sim, axis=1, kind="stable")
        ranks = np.argsort(order, axis=1) + 1
        first = np.minimum(ranks, ranks.T)
        edge_counts = np.bincount(
            first[np.triu_indices(len(words), 1)], minlength=len(words)
        ).cumsum()
        k = (
            min(range(1, len(words)), key=lambda i: (abs(edge_counts[i] - reference_edges), i))
            if rule == "knnclosest"
            else int(rule[3:])
        )
        mask = first <= k
        sweep = [
            dict(k=i, edges=int(edge_counts[i]), selected=int(i == k)) for i in range(1, len(words))
        ]
    else:
        if rule == "auto":
            from scipy.sparse.csgraph import connected_components

            for b in GRID:
                mask = sim >= b / 100
                nc, component = connected_components(mask, directed=False)
                sweep.append(
                    dict(
                        threshold=b / 100,
                        edges=int(mask.sum() // 2),
                        components=nc,
                        largest=int(np.bincount(component).max()),
                        fraction=float(np.bincount(component).max() / len(words)),
                        density=float(mask.sum() / (len(words) * (len(words) - 1))),
                    )
                )
            t = max(a["threshold"] for a in sweep if a["components"] == 1)
        else:
            t = int(rule[1:]) / 100
        mask = sim >= t
    rows, cols = np.where(np.triu(mask, 1))
    edges = list(zip(rows.tolist(), cols.tolist()))
    weights = sim[rows, cols].tolist()
    assert min(weights) > 0 and np.all(mask == mask.T) and not np.trace(mask)
    g = ig.Graph(n=len(words), edges=edges, directed=False)
    g.vs["name"] = words
    g.es["weight"] = weights
    return words, g, t, k, sweep


# %% Разбиения Лейдена и выбор медоида
def series(words, g, terms):
    # Номера сообществ внутри каждого запуска назначаются в порядке целевых слов.
    # Числа в разных запусках сравниваются только через совместную принадлежность.
    idx = {w: i for i, w in enumerate(words)}
    order = [idx[w] for w in terms] + list(range(len(words)))
    labels = []
    qs = []
    for seed in range(REPEATS):
        part = la.find_partition(
            g,
            la.ModularityVertexPartition,
            weights=g.es["weight"],
            seed=seed,
            n_iterations=ITERATIONS,
        )
        p = part.membership
        q = g.modularity(p, weights="weight")
        assert abs(q - part.quality()) < 1e-10
        assert all(g.induced_subgraph(c).is_connected() for c in part)
        numbering = {}
        for i in order:
            numbering.setdefault(p[i], len(numbering) + 1)
        labels.append([numbering[j] for j in p])
        qs.append(q)
    labels = np.array(labels, dtype=np.int16)
    i, j = np.triu_indices(len(words), 1)
    pairs = labels[:, i] == labels[:, j]
    # Для каждой пары считаем, сколько раз её статус отличается от выбранного.
    votes = pairs.sum(axis=0)
    distances = np.where(pairs, REPEATS - votes, votes).mean(axis=1) / REPEATS
    median = np.median(qs)
    best = min(
        range(REPEATS), key=lambda s: (round(float(distances[s]), 12), abs(qs[s] - median), s)
    )
    counts = np.full((len(words), len(words)), REPEATS, dtype=int)
    counts[i, j] = counts[j, i] = votes
    return labels, qs, distances, best, counts

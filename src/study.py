"""Сети по словнику статьи, таблицы и сопоставления."""

from itertools import combinations
from collections import defaultdict
from dataclasses import dataclass
import networkx as nx
import pandas as pd
import numpy as np
from .network import graph_for, series
from .settings import (
    MAIN,
    CONTROL,
    SIZES,
    LEXICON,
    N,
    REPEATS,
    LOCAL,
    MIN_FREQUENCY,
    TABLES,
    LEMMA,
    BLOCKS,
    LOOKUP,
)


def save(data, name):
    TABLES.mkdir(parents=True, exist_ok=True)
    data = pd.DataFrame(data)
    data.to_csv(
        TABLES / (name + ".csv"), encoding="utf-8-sig", index=False, lineterminator="\n"
    )
    return data


def background(nn):
    # Верхний треугольник без диагонали. Не храним квадратную матрицу всей модели.
    m = len(nn.keys)
    values = np.empty(m * (m - 1) // 2)
    loc = 0
    for start in range(0, m, 256):
        block = nn.x[start : start + 256] @ nn.x.T
        for i, row in enumerate(block, start):
            count = m - i - 1
            values[loc : loc + count] = row[i + 1 :]
            loc += count
    assert loc == len(values)
    q = np.percentile(values, [0.1, 5, 50, 95, 99, 99.9], overwrite_input=True)
    result = dict(
        pairs=len(values),
        mean=values.mean(),
        sd=values.std(),
        p001=q[0],
        p05=q[1],
        median=q[2],
        p95=q[3],
        p99=q[4],
        p999=q[5],
    )
    save([result], "cosine_background")
    heights, bounds = np.histogram(values, bins=300, density=True)
    return result, save(
        dict(left=bounds[:-1], right=bounds[1:], density=heights), "cosine_histogram"
    )


def neighbours(nn):
    lex = save(LEXICON.assign(count=LEXICON.key.map(nn.counts)), "lexicon")
    rows = [
        dict(
            target=a,
            rank=i,
            neighbor=b,
            cosine=nn.sim(a, b),
            count=nn.counts[b],
            reverse_rank=nn.rank(b, a),
        )
        for a in MAIN
        for i, b in enumerate(nn.top(a, N), 1)
    ]
    return lex, save(rows, "top15_neighbors")


def similarity(nn, a, b):
    return dict(
        a=a,
        b=b,
        cosine=round(nn.sim(a, b), 9),
        rank_b_in_a=nn.rank(a, b),
        rank_a_in_b=nn.rank(b, a),
    )


@dataclass
class Network:
    case: str
    scope: str
    n: int
    terms: list
    words: list
    graph: object
    t: float | None
    k: int | None
    scan: list
    change: str
    design: str

    def analyse(self):
        self.idx = {w: i for i, w in enumerate(self.words)}
        self.links = {
            (self.words[i], self.words[j]): w
            for (i, j), w in zip(self.graph.get_edgelist(), self.graph.es["weight"])
        }
        self.labels, self.q, self.dist, self.seed, self.votes = series(
            self.words, self.graph, self.terms
        )
        self.med = dict(zip(self.words, self.labels[self.seed].tolist()))
        return self

    def together(self, a, b):
        if a in self.idx and b in self.idx:
            return int(self.votes[self.idx[a], self.idx[b]])
        return None

    def matrix(self, order):
        idx = [self.idx[w] for w in order]
        return pd.DataFrame(self.votes[np.ix_(idx, idx)], index=order, columns=order)

    def nx_graph(self):
        graph = nx.Graph()
        graph.add_nodes_from(self.words)
        graph.add_weighted_edges_from((a, b, w) for (a, b), w in self.links.items())
        return graph

    def overview(self, reference=None):
        components = sorted(self.graph.connected_components(), key=len, reverse=True)
        return dict(
            case=self.case,
            scope=self.scope,
            N=self.n,
            method="threshold" if self.t else "union_knn",
            threshold=self.t,
            k=self.k,
            remove=self.change,
            design=self.design,
            lemmas=len({LEMMA[t] for t in self.terms}),
            targets=len(self.terms),
            nodes=len(self.words),
            edges=len(self.links),
            common_with_threshold=len(self.links.keys() & reference.links.keys())
            if reference
            else None,
            density=self.graph.density(),
            components=len(components),
            largest=len(components[0]),
            outside_largest=" ".join(self.words[i] for p in components[1:] for i in p),
            groups=len(set(self.med.values())),
            seed=self.seed,
            Q=self.q[self.seed],
            distance=self.dist[self.seed],
            medoid_repeats=int(
                np.all(self.labels == self.labels[self.seed], axis=1).sum()
            ),
            partitions=len(set(map(tuple, self.labels))),
        )

    def communities(self):
        for c in sorted(set(self.med.values())):
            members = [w for w in self.words if self.med[w] == c]
            yield dict(
                case=self.case,
                group=c,
                size=len(members),
                targets=" ".join(w for w in self.terms if w in members),
                others=" ".join(w for w in members if w not in self.terms),
            )

    def export(self, nn, data):
        for seed, labels in enumerate(self.labels):
            data["runs"].append(
                dict(
                    case=self.case,
                    seed=seed,
                    groups=int(labels.max()),
                    Q=self.q[seed],
                    distance=self.dist[seed],
                    medoid=int(seed == self.seed),
                )
            )
        data["communities"].extend(self.communities())
        for i, w in enumerate(self.words):
            data["nodes"].append(
                dict(
                    case=self.case,
                    word=w,
                    target=int(w in self.terms),
                    count=nn.counts[w],
                    group=self.med[w],
                    degree=self.graph.degree(i),
                    strength=self.graph.strength(i, weights="weight"),
                )
            )
            data["membership"].append(
                dict(
                    case=self.case,
                    word=w,
                    **{f"s{j:02}": v for j, v in enumerate(self.labels[:, i])},
                )
            )
        for (a, b), v in self.links.items():
            data["edges"].append(
                dict(
                    case=self.case,
                    a=a,
                    b=b,
                    weight=round(v, 12),
                    medoid_same=int(self.med[a] == self.med[b]),
                )
            )
        if self.scan:
            data["k_selection" if self.k else "threshold_scan"].extend(
                dict(case=self.case, **r) for r in self.scan
            )
        if self.scope == "main":
            for key, words in BLOCKS.items():
                selected = [w for w in words.split() if w in self.terms]
                z = self.labels[:, [self.idx[w] for w in selected]]
                data["blocks"].append(
                    dict(
                        case=self.case,
                        block=key,
                        words=" ".join(selected),
                        together=int((z == z[:, [0]]).all(axis=1).sum()),
                    )
                )


def build(
    nn,
    n=N,
    scope="main",
    rule="auto",
    reference=None,
    change="",
    design="standard",
    omit_lemma=None,
):
    """Подбор связей и повторная оптимизация. Правила t43 и knn10 фиксируют параметр."""
    targets = MAIN if scope == "main" else CONTROL
    # При исключении леммы её написания остаются допустимыми соседями.
    if omit_lemma is not None and omit_lemma not in {LEMMA[w] for w in targets}:
        raise ValueError(f"Нет такой целевой леммы: {omit_lemma}")
    terms = [w for w in targets if w != change and LEMMA[w] != omit_lemma]
    blocked = (
        [change]
        if change in ("servio", "seruio")
        else (["obtemperaris"] if change == "exclude_obtemperaris" else [])
    )
    words, g, t, k, scan = graph_for(
        nn, terms, n, rule, blocked, len(reference.links) if reference else None
    )
    if change.startswith("trim_") or change in ("rare", "rare_except_innato"):
        # Удаление вершин из уже готового графа, без пополнения списков.
        if change.startswith("trim_"):
            keep = [i for i, w in enumerate(words) if w != change.removeprefix("trim_")]
        else:
            keep = [
                i
                for i, w in enumerate(words)
                if w in terms
                or nn.counts[w] >= MIN_FREQUENCY
                or (w == "innato" and change == "rare_except_innato")
            ]
        g = g.induced_subgraph(keep)
        words = g.vs["name"]
    assert not set(blocked) & set(words)
    param = f"t{round(t * 100):03}" if t else f"knn{k}"
    name = f"{scope}_N{n}_{param}"
    if omit_lemma:
        name += "_without_" + omit_lemma
    if change:
        name += "_" + ("omit_" + change if change in ("servio", "seruio") else change)
    return Network(
        name, scope, n, terms, words, g, t, k, scan, change, design
    ).analyse()


def write_tables(data, prefix=""):
    for name, rows in data.items():
        frame = pd.DataFrame(rows)
        if "k" in frame:
            frame["k"] = frame.k.astype("Int64")
        save(frame, prefix + name)


def main_tables(nn, net, stats):
    rows = defaultdict(list)
    net.export(nn, rows)
    rows.pop("blocks")
    rows["summary"] = [net.overview(net)]
    for row in rows["nodes"]:
        row["among_top15_of"] = " ".join(
            t for t in net.terms if row["word"] in nn.top(t, N)
        )
    write_tables(rows, "main_")
    pairs = []
    for a, b in combinations(net.terms, 2):
        pairs.append(
            dict(
                **similarity(nn, a, b),
                z=(nn.sim(a, b) - stats["mean"]) / stats["sd"],
                edge=int(tuple(sorted((a, b))) in net.links),
                together=net.together(a, b),
                medoid_same=int(net.med[a] == net.med[b]),
            )
        )
    order = sorted(net.terms, key=net.med.get)
    sim = pd.DataFrame(
        [[nn.sim(a, b) for b in order] for a in order], index=order, columns=order
    )
    for matrix, name in [(sim, "similarity"), (net.matrix(order), "together")]:
        save(matrix.rename_axis("key").reset_index(), "main_" + name + "_matrix")
    return save(pairs, "pairwise_similarity"), sim


def local_graphs(nn, net):
    first, second = LOCAL
    graphs = {}
    rows = defaultdict(list)
    for a in net.terms:
        graph = nx.Graph()
        graph.add_node(a, level=0)
        direct = nn.top(a, first)
        for b in direct:
            graph.add_node(b, level=1)
            graph.add_edge(a, b, weight=nn.sim(a, b), relation="first")
            for c in nn.top(b, second, exclude=[a]):
                if c not in graph:
                    graph.add_node(c, level=2)
                graph.add_edge(b, c, weight=nn.sim(b, c), relation="second")
                rows["choices"].append(
                    dict(center=a, first=b, second=c, rank_in_first=nn.rank(b, c))
                )
        for w in graph:
            rows["nodes"].append(
                dict(
                    center=a,
                    word=w,
                    level=graph.nodes[w]["level"],
                    main_group=net.med.get(w, ""),
                )
            )
        for u, v, d in graph.edges(data=True):
            rows["edges"].append(dict(center=a, a=u, b=v, **d))
        rows["networks"].append(
            dict(
                center=a,
                nodes=len(graph),
                edges=graph.number_of_edges(),
                first=" ".join(direct),
                other_targets=" ".join(w for w in net.terms if w != a and w in graph),
                outside_main=sum(w not in net.med for w in graph),
            )
        )
        graphs[a] = graph
    write_tables(rows, "local_")
    return graphs, pd.DataFrame(rows["networks"])


def standard(nn, scope):
    thresholds = [build(nn, n, scope) for n in SIZES]
    return thresholds + [build(nn, g.n, scope, "knnclosest", g) for g in thresholds]


def higher(nn, net):
    extra = build(
        nn, net.n, net.scope, "t" + str(round(net.t * 100) + 1), design="higher"
    )
    largest = max(extra.graph.connected_components(), key=len)
    core = {extra.words[i] for i in largest}
    lost = [
        dict(
            case=net.case,
            threshold=net.t,
            next_threshold=extra.t,
            outside=b if a in core else a,
            inside=a if a in core else b,
            weight=w,
        )
        for (a, b), w in net.links.items()
        if (a in core) != (b in core)
    ]
    return extra, lost


def filter_tests(nn, t, k):
    return [
        build(nn, N, "main", rule, change=change, design="filter")
        for change in ["servio", "seruio", "rare"]
        for rule in [f"t{round(t * 100)}", f"knn{k}"]
    ]


def diagnostic(nn):
    """Соседние значения k, фиксированные параметры и чувствительность к отдельным узлам."""
    for scope, n, k in [
        ("main", 10, 5),
        ("main", 20, 12),
        ("control", 10, 5),
        ("control", 15, 8),
        ("control", 20, 12),
    ]:
        yield build(nn, n, scope, f"knn{k}", design="diagnostic")
    for n, rule, change in [
        (10, "t43", ""),
        (20, "t43", ""),
        (10, "knn8", ""),
        (15, "knn8", ""),
        (20, "knn8", ""),
        (15, "knn9", ""),
        (15, "knn11", ""),
        (10, "knn4", ""),
        (15, "knn7", ""),
        (15, "knn12", ""),
        (15, "knn13", ""),
        (10, "knn6", "trim_obtemperaris"),
        (10, "knn6", "exclude_obtemperaris"),
        (10, "knn5", "trim_obtemperaris"),
        (10, "knn5", "exclude_obtemperaris"),
        (15, "t43", "trim_innato"),
        (15, "t43", "rare_except_innato"),
        (15, "t45", ""),
    ]:
        yield build(nn, n, "main", rule, change=change, design="diagnostic")


def compare(nn, nets):
    refs = {(g.scope, g.n): g for g in nets if g.t and g.design == "standard"}
    assert len(set(g.case for g in nets)) == len(nets)
    data = defaultdict(list)
    compare = []
    for a, b in combinations(MAIN, 2):
        # Если ключ встречается лишь как сосед, результат также определён.
        record = similarity(nn, a, b)
        for g in nets:
            value = g.together(a, b)
            record[g.case] = "" if value is None else value
        compare.append(record)
    data["pair_comparison"] = compare
    for g in nets:
        g.export(nn, data)
        data["summary"].append(g.overview(refs[g.scope, g.n]))
        if g.design in ("standard", "fixed"):
            for a, lst in LOOKUP.items():
                for b in lst.split():
                    present = a in g.idx and b in g.idx
                    data["reading_pairs"].append(
                        dict(
                            case=g.case,
                            targets=len(set(LEMMA[t] for t in g.terms)),
                            N=g.n,
                            comparison=g.design,
                            method="threshold" if g.t else "kNN",
                            threshold=g.t,
                            k=g.k,
                            nodes=len(g.words),
                            edges=len(g.links),
                            **similarity(nn, a, b),
                            a_present=int(a in g.idx),
                            b_present=int(b in g.idx),
                            edge=int(tuple(sorted((a, b))) in g.links)
                            if present
                            else "",
                            together=g.together(a, b) if present else "",
                            runs=REPEATS,
                        )
                    )
    write_tables(data)
    return pd.DataFrame(compare), pd.DataFrame(data["summary"])


def dictionary_check(nets):
    rows = []
    for a, b in combinations(CONTROL, 2):
        rows.append(dict(a=a, b=b, **{g.case: g.together(a, b) for g in nets}))
    return save(rows, "dictionary_comparison")

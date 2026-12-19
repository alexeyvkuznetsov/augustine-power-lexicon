"""Данные для статей и отдельная проверка вклада соседей administratio."""

from itertools import combinations
import numpy as np
import pandas as pd
import leidenalg as la
from .settings import ITERATIONS, REPEATS, BLOCKS, ROOT
from .study import build, save, similarity

GOV = "administratio gubernatio rego administro guberno providentia".split()
PAIRS = [
    "impero obtempero",
    "impero oboedio",
    "impero servio",
    "impero seruio",
    "impero dominor",
    "dominatio dominor",
    "impero dominatio",
    "impero imperium",
    "imperium dominatio",
    "imperium regnum",
    "regnum regno",
    "potestas principatus",
    "rego gubernatio",
    "imperium seruitium",
    "seruitus seruitium",
    "impero consulo",
    "administratio gubernatio",
    "administratio rego",
    "administratio providentia",
    "rego impero",
    "rego subdo",
    "rego dominor",
]


def paper(nn, main):
    rows = [
        dict(a=a, b=b, **{g.case: g.together(a, b) for g in main})
        for a, b in (p.split() for p in PAIRS)
    ]
    gov = [
        dict(**similarity(nn, a, b), **{g.case: g.together(a, b) for g in main})
        for a, b in combinations(GOV, 2)
    ]
    return save(rows, "article_pairs"), save(gov, "providence_pairs")


def pilot():
    data = pd.read_csv(ROOT / "contexts/providence/pilot.csv")
    assert list(data["№"]) == list(range(1, 53)) and set(data["Лемма"]) == set(GOV)
    counts = (
        data.groupby(
            ["Сочинение", data["Место"].str.split(",").str[0].rename("Книга"), "Лемма"], sort=False
        )
        .size()
        .unstack(fill_value=0)[GOV]
    )
    counts["Пять лемм управления"] = counts[GOV[:-1]].sum(axis=1)
    assert counts["Пять лемм управления"].sum() == 39 and counts.providentia.sum() == 13
    return save(counts.reset_index(), "providence_by_book")


def same(g, words):
    a = g.labels[:, [g.idx[w] for w in words]]
    return int((a == a[:, [0]]).all(axis=1).sum())


def previous(nn, main, all_nets):
    """Сопоставление предыдущих и принятых словников. Метки групп напрямую не сравниваются."""
    current = {g.case: g for g in all_nets}
    old_t = [build(nn, g.n, omit_seed="administratio") for g in main[:3]]
    old = old_t + [
        build(nn, g.n, rule="knnclosest", reference=g, omit_seed="administratio") for g in old_t
    ]
    assert all("administratio" in g.idx and "administratio" not in g.terms for g in old)
    comparisons = [("standard", g, h) for g, h in zip(old, main)]
    for g, h in zip(old[3:], main[3:]):
        if g.k != h.k:
            other = build(nn, g.n, rule=f"knn{h.k}", omit_seed="administratio")
            comparisons.extend([("fixed_k", g, current[g.case]), ("fixed_k", other, h)])
    rows = []
    for mode, g, h in comparisons:
        row = dict(
            mode=mode,
            before=g.case,
            after=h.case,
            new_nodes=" ".join(sorted(set(h.words) - set(g.words))),
            retained=len(g.links.keys() & h.links.keys()),
            lost=len(g.links.keys() - h.links.keys()),
            gained=len(h.links.keys() - g.links.keys()),
            changed_target_pairs=sum(
                (g.med[a] == g.med[b]) != (h.med[a] == h.med[b])
                for a, b in combinations(g.terms, 2)
            ),
        )
        for tag, z in [("before", g), ("after", h)]:
            row.update(
                {
                    tag + "_nodes": len(z.words),
                    tag + "_edges": len(z.links),
                    tag + "_groups": len(set(z.med.values())),
                    tag + "_Q": z.q[z.seed],
                    tag + "_obedience": same(z, BLOCKS["obedience"].split()),
                }
            )
            for pair in PAIRS:
                row[tag + "_" + pair.replace(" ", "_")] = z.together(*pair.split())
        rows.append(row)
    for name, g, h in [("threshold", old[1], main[1]), ("knn", old[4], main[4])]:
        save(
            [
                dict(
                    word=w,
                    before=g.med.get(w, ""),
                    after=h.med[w],
                    degree_before=g.graph.degree(g.idx[w]) if w in g.idx else "",
                    degree_after=h.graph.degree(h.idx[w]),
                )
                for w in h.words
            ],
            name + "_revision_nodes",
        )
        save(
            [
                dict(
                    a=a,
                    b=b,
                    cosine=nn.sim(a, b),
                    change="added" if (a, b) in h.links else "removed",
                )
                for a, b in sorted(g.links.keys() ^ h.links.keys())
            ],
            name + "_edge_changes",
        )
    return old, save(rows, "lexicon_revision")


def drop_new(nn, old, main):
    extra = sorted(set(main[1].words) - set(old[1].words))
    rows = []
    for skip in [[], *[[w] for w in extra], ["uniuersitas", "universitas"], extra]:
        for rule, idx in [("t43", 1), ("knn10", 4)]:
            g = build(nn, 15, rule=rule, drop_nodes=skip) if skip else main[idx]
            if skip == extra:
                assert old[idx].words == g.words and np.array_equal(old[idx].labels, g.labels)
            rows.append(
                dict(
                    rule=rule,
                    excluded=" ".join(skip) or "none",
                    nodes=len(g.words),
                    edges=len(g.links),
                    rego_gubernatio=g.together("rego", "gubernatio"),
                    rego_impero=g.together("rego", "impero"),
                    rego_subdo=g.together("rego", "subdo"),
                    administratio_gubernatio=g.together("administratio", "gubernatio"),
                    impero_obtempero=g.together("impero", "obtempero"),
                    impero_consulo=g.together("impero", "consulo"),
                    rego_ordinatio_link=int(("ordinatio", "rego") in g.links),
                )
            )
    return save(rows, "remove_new_nodes")


def more_runs(old, main):
    """Серия с начальными значениями 50–549 не участвует в выборе медоида."""
    rows = []
    for version, nets in [("before", old), ("after", main)]:
        for g in [nets[1], nets[4]]:
            for seed in range(REPEATS, REPEATS + 500):
                labels = la.find_partition(
                    g.graph,
                    la.ModularityVertexPartition,
                    weights=g.graph.es["weight"],
                    seed=seed,
                    n_iterations=ITERATIONS,
                ).membership

                def together(*words):
                    return int(len({labels[g.idx[w]] for w in words}) == 1)

                rows.append(
                    dict(
                        version=version,
                        case=g.case,
                        seed=seed,
                        rego_gubernatio=together("rego", "gubernatio"),
                        rego_impero=together("rego", "impero"),
                        rego_subdo=together("rego", "subdo"),
                        rego_dominor=together("rego", "dominor"),
                        administratio_gubernatio=together("administratio", "gubernatio"),
                        impero_consulo=together("impero", "consulo"),
                        obedience=together(*BLOCKS["obedience"].split()),
                    )
                )
    data = save(rows, "additional_runs")
    return save(
        data.drop(columns=["seed"]).groupby(["version", "case"], sort=False).sum().reset_index(),
        "additional_500",
    )

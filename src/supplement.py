"""Тематические выборки из общих результатов и сводка по контекстам."""

from itertools import combinations
import pandas as pd
from .settings import ROOT
from .study import save, similarity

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
            ["Сочинение", data["Место"].str.split(",").str[0].rename("Книга"), "Лемма"],
            sort=False,
        )
        .size()
        .unstack(fill_value=0)[GOV]
    )
    counts["Пять лемм управления"] = counts[GOV[:-1]].sum(axis=1)
    assert counts["Пять лемм управления"].sum() == 39 and counts.providentia.sum() == 13
    return save(counts.reset_index(), "providence_by_book")

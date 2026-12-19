"""Данные для обеих тетрадей. Порядок строк словника задаёт нумерацию сообществ."""

import pandas as pd
from .analysis import ROOT

LEXICON = pd.read_csv(ROOT / "inputs/lexicon.csv")
MAIN = list(LEXICON.key)
CONTROL = list(LEXICON.loc[LEXICON.in_control == 1, "key"])
LEMMA = dict(zip(MAIN, LEXICON.lemma))
N = 15
SIZES = (10, N, 20)
GRID = range(30, 81)  # в сотых
REPEATS = 50
ITERATIONS = 2
MIN_FREQUENCY = 20
LOCAL = (6, 4)
SEED = 42  # только для рисунков
TABLES = ROOT / "tables"
FIGURES = ROOT / "figures"
assert len(MAIN) == len(set(MAIN)) == 21 and len(set(LEMMA.values())) == 20 and len(CONTROL) == 12
LEMMA_NAMES = list(dict.fromkeys(LEMMA.values()))
EXTRA_RUNS = 500

BLOCKS = {
    "governance": "administratio gubernatio rego",
    "obedience": "impero servio seruio oboedio obtempero",
    "with_seruitus": "impero servio seruio oboedio obtempero seruitus",
    "with_subdo": "impero servio seruio oboedio obtempero seruitus subdo",
    "without_variants": "impero oboedio obtempero",
    "imperium_group": "imperium dominatio seruitium",
    "service_freedom": "seruitus seruitium libertas",
}
LOOKUP = {
    "impero": "oboedio obtempero servio seruio consulo dominor imperium auctoritas subdo",
    "consulo": "prospicio utilitas utilis officium inquiro praesideo expedio neglego obtempero servio seruio",
    "imperium": "dominatio seruitium regnum",
    "seruitus": "libertas dominatio",
    "regnum": "regno rego",
    "gubernatio": "administratio rego providentia",
    "administratio": "administro rego providentia imperium impero consulo",
    "rego": "administro subdo dominor impero guberno",
    "potestas": "principatus auctoritas",
    "dominor": "dominatio",
}

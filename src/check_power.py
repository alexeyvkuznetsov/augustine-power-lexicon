"""Сводки по 22 книгам из проверенного указателя. Python 3.10+, стандартная библиотека."""

from pathlib import Path
import argparse, csv, hashlib, json, re
from collections import Counter, defaultdict
from itertools import combinations

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "contexts" / "power"
T = ROOT / "tables"
L = "imperium dominatio dominor regnum regno potestas principatus".split()
KEYS = [130, 33, 87, 279, 163, 199, 14]
EXPECTED = [130, 33, 83, 328, 173, 199, 14]
PAT = re.compile("^(?:imperi|potesta|principat|domina|dominor|regn|inperi)")


def classify(locus, w):
    if not PAT.match(w):
        return
    w = re.sub("(que|ve)$", "", w)
    if w in (
        "potestas",
        "potestatis",
        "potestatem",
        "potestates",
        "potestati",
        "potestate",
        "potestatum",
        "potestatibus",
    ):
        return "potestas"
    if w.startswith("principat"):
        return "principatus"
    if w in ["imperium", "imperio", "imperii", "imperia", "imperiis", "imperiorum"]:
        return "imperium"
    if (locus, w) == ("XVII, 16, 1", "regna"):
        return "regno"
    if w in ("regnum", "regni", "regno", "regna", "regnis", "regnorum"):
        return "regnum"
    if w == "regnator":
        return "regnator"
    if w.startswith("regn"):
        return "regno"
    if w.startswith("dominatio"):
        return "dominatio"
    if w in ("dominatu", "dominatus", "dominatui"):
        return "dominatus"
    if w.startswith("dominator"):
        return "dominator"
    if w in ["dominae", "domina", "dominam"]:
        return "domina"
    if w == "dominorum":
        return "dominus"
    if w.startswith("domina"):
        return "dominor"
    if w.startswith("imperios"):
        return "imperiosus"
    if w.startswith("imperitia"):
        return "imperitia"
    if w.startswith("imperit"):
        return "imperitus"
    raise ValueError(w)


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def rows(name):
    return read(P / (name + ".csv"))


def output(name, data, write):
    if write:
        with (P / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=data[0])
            writer.writeheader()
            writer.writerows(data)
    assert rows(name) == [{k: str(v) for k, v in row.items()} for row in data], name


def check_text(path, secs, data, omitted, detail):
    # Проверка по внешнему тексту, разделённому на нумерованные параграфы.
    original = json.loads(Path(path).read_text(encoding="utf-8"))
    assert set(original) == {r["locus"] for r in secs}
    counts = Counter()
    for r in data + omitted:
        counts[r["locus"], r["form"]] += 1
    observed = Counter()
    for key, body in original.items():
        words = re.findall(r"[a-z]+", body.lower())
        candidates = [w for w in words if PAT.match(w)]
        observed.update((key, w) for w in candidates)
        for q in detail:
            if key != q["locus"]:
                continue
            target = data[int(q["id"][1:]) - 1]
            ind = [j for j, x in enumerate(words) if x == target["form"]][int(target["form_no"]) - 1]
            offsets = [j - ind for j, w in enumerate(words) if w.startswith("potesta")]
            assert str(min(offsets, key=abs) if offsets else "") == q["nearest_offset"]
    assert observed == counts, (observed - counts, counts - observed)
    classified = [
        (x["locus"], w, classify(x["locus"], w))
        for x in secs
        for w in re.findall(r"[a-z]+", original[x["locus"]].lower())
        if PAT.match(w)
    ]
    assert [r for r in classified if r[-1] in L] == [
        (r["locus"], r["form"], r["lemma"]) for r in data
    ]
    assert [r for r in classified if r[-1] not in L] == [
        (r["locus"], r["form"], r["excluded_as"]) for r in omitted
    ]
    # Контроль порядка совпадений.
    accepted = {(r["locus"], r["form"]) for r in data}
    sequence = [
        (x["locus"], w)
        for x in secs
        for w in re.findall(r"[a-z]+", original[x["locus"]].lower())
        if (x["locus"], w) in accepted
    ]
    assert sequence == [(a["locus"], a["form"]) for a in data]
    print("Проверено 1 020 совпадений с исходным текстом и расстояния до potestas.")


def check(tokens=None, segments=None, regenerate=False):
    data = rows("occurrences")
    secs = rows("sections")
    omitted = rows("excluded")
    details = rows("principatus_check")
    ids = {r["id"]: r for r in data}
    assert len(data) == len(ids) == 960 and len(omitted) == 60
    assert len(secs) == len(set(s["locus"] for s in secs)) == 1023
    assert len({(s["book"], s["section"].split(".")[0]) for s in secs}) == 665
    sd = {s["locus"]: (s["book"], s["section"]) for s in secs}
    for r in data + omitted:
        assert sd[r["locus"]] == (r["book"], r["section"]) and PAT.match(r["form"])
    c = Counter()
    w = Counter()
    for i, r in enumerate(data, 1):
        key = r["locus"]
        assert r["id"] == f"C{i:03}" and r["lemma"] in L
        c[key] += 1
        w[key, r["form"]] += 1
        assert (r["ordinal"], r["form_no"]) == (str(c[key]), str(w[key, r["form"]]))
    assert len(c) == 350
    assert all(classify(t["locus"], t["form"]) == t["lemma"] for t in data)
    assert all(classify(t["locus"], t["form"]) == t["excluded_as"] for t in omitted)
    assert [r["id"] for r in data if r["form"] == "regna" and r["lemma"] == "regno"] == ["C618"]
    assert all(r["lemma"] == "regnum" for r in data if r["form"] in ["regno", "regnoque"])
    book = defaultdict(Counter)
    refs = defaultdict(set)
    for x in data:
        book[x["book"]][x["lemma"]] += 1
        refs[x["lemma"]].add(x["locus"])
    total = sum(book.values(), Counter())
    assert [total[a] for a in L] == EXPECTED
    prev = read(ROOT / "contexts/latin/xix_occurrences.csv")
    assert [
        (r["locus"].replace("XIX, ", ""), r["lemma"], r["form"]) for r in prev if r["lemma"] in L
    ] == [(r["section"].replace(".", ", "), r["lemma"], r["form"]) for r in data if r["book"] == "19"]
    output(
        "by_book",
        [
            dict(book=k, **{a: b[a] for a in L}, total=sum(b.values()))
            for k, b in [(str(i), book[str(i)]) for i in range(1, 23)] + [("all", total)]
        ],
        regenerate,
    )
    if tokens:
        assert (
            hashlib.sha256(Path(tokens).read_bytes()).hexdigest()
            == "922a1cca16c895d14b81f444abb7f675492a8bfeab58eddcf1c8bbe277b500f8"
        )
        from_table = Counter()
        with open(tokens, encoding="utf-8-sig", newline="") as f:
            for t in csv.DictReader(f):
                if t["Forkortelse"].strip() == "ciu.":
                    from_table[t["tokens"]] += int(t["counts"])
        assert [from_table[a] for a in L] == KEYS
    output(
        "crosscheck",
        [
            dict(
                lemma=a,
                text=total[a],
                sections=len(refs[a]),
                token_table_ciu=b,
                text_minus_key=total[a] - b,
            )
            for a, b in zip(L, KEYS)
        ],
        regenerate,
    )
    use = {r["word"]: r for r in read(T / "membership.csv") if r["case"] == "main_N15_t043"}
    pairs = []
    for r in read(T / "pair_comparison.csv"):
        a, b = r["a"], r["b"]
        if a not in L or b not in L:
            continue
        count = sum(use[a][f"s{i:02}"] == use[b][f"s{i:02}"] for i in range(50))
        assert count == int(r["main_N15_t043"])
        pairs.append(
            dict(
                a=a,
                b=b,
                cosine=r["cosine"],
                rank_b_in_a=r["rank_b_in_a"],
                rank_a_in_b=r["rank_a_in_b"],
                same_of_50=count,
                sections_a=len(refs[a]),
                sections_b=len(refs[b]),
                both=len(refs[a] & refs[b]),
            )
        )
    assert len(set(frozenset((r["a"], r["b"])) for r in pairs)) == len(list(combinations(L, 2)))
    output("pairs", pairs, regenerate)
    rare = rows("rare")
    near = rows("imperium_regnum")
    assert [r["id"] for r in rare] == [
        r["id"] for r in data if r["lemma"] in ("principatus", "dominatio")
    ]
    for r in rare:
        assert all(r[k] == ids[r["id"]][k] for k in ("lemma", "form", "note", "locus"))
    assert len(near) == 28 and {r["locus"] for r in near} == refs["imperium"] & refs["regnum"]
    for r in near:
        for l in ["imperium", "regnum"]:
            assert int(r[l]) == sum(x["lemma"] == l and x["locus"] == r["locus"] for x in data)
    assert [r["id"] for r in details] == [r["id"] for r in data if r["lemma"] == "principatus"]
    for r in details:
        assert sum(t["locus"] == r["locus"] and t["lemma"] == "potestas" for t in data) == int(
            r["potestas_forms"]
        )
    assert len(refs["potestas"] & refs["principatus"]) == 6
    assert sum(bool(d["nearest_offset"]) for d in details) == 7
    assert sum(bool(d["nearest_offset"]) and abs(int(d["nearest_offset"])) <= 2 for d in details) == 4
    assert rows("dates_xviii") == [
        r for r in data if r["book"] == "18" and r["form"] in ("regnante", "regnantibus")
    ]
    assert sum(r["note"].startswith("Обстоятельство") for r in rows("dates_xviii")) == 27
    assert len(rows("readings")) == 50 and all(
        r["url"].startswith("https:") for r in rows("readings")
    )
    assert len(rows("sources")) == 28
    if segments:
        check_text(segments, secs, data, omitted, details)
    print(
        "Проверены 22 книги, 960 употреблений, 21 пара, 47 разборов, 28 сопоставлений и 50 карточек."
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--segments", help="JSON с очищенным текстом по разделам")
    a.add_argument("--tokens", help="Файл token_table.csv")
    a.add_argument(
        "--regenerate", action="store_true", help="Записать сводки by_book, crosscheck, pairs"
    )
    check(**vars(a.parse_args()))

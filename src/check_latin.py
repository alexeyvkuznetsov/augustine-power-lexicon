"""Проверка указателя и агрегатов. Только стандартная библиотека Python 3.10+."""

from pathlib import Path
import argparse, csv, re, hashlib, json
from collections import Counter, defaultdict
from itertools import combinations

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "contexts/latin"
RX = re.compile(
    r"^(?:administratio|imper|obtemper|obo?edi|obædi|obae?di|serv|seru|consul|liber|auctor|gubern|principa|potesta|domina|dominor|reg|rex|rect|subd|sudd)",
    re.I,
)


def read(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


LEXICON = read(ROOT / "inputs/lexicon.csv")
LEMMAS = list(dict.fromkeys(r["lemma"] for r in LEXICON))


def save(p, rows):
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def run(tokens=None, segments=None, regenerate=False):
    sections = read(P / "xix_sections.csv")
    candidates = read(P / "xix_occurrences.csv")
    rejected = read(P / "xix_excluded.csv")
    lens = {r["locus"]: int(r["words"]) for r in sections}
    assert len(lens) == 43 and len(candidates) == 147 and len(rejected) == 63
    assert {int(r["chapter"]) for r in sections} == set(range(1, 29))
    seen = {}
    for row in candidates + rejected:
        loc, pos = row["locus"], int(row["position"])
        assert (
            1 <= pos <= lens[loc] and (loc, pos) not in seen and RX.match(row["form"])
        )
        seen[loc, pos] = row["form"]
    assert all(r["lemma"] in LEMMAS for r in candidates)
    assert not set(r["lemma"] for r in rejected) & set(LEMMAS)
    if segments:
        # Принимается JSON с нормализованными разделами, без номеров, заголовков и примечаний.
        data = json.loads(Path(segments).read_text(encoding="utf-8"))
        rebuilt = {}
        for sec, body in data.items():
            loc = "XIX, " + sec.replace(".", ", ")
            words = body if isinstance(body, list) else re.findall(r"[A-Za-z]+", body)
            assert len(words) == lens[loc], loc
            for i, word in enumerate(words, 1):
                if RX.match(word):
                    rebuilt[loc, i] = word.lower()
        assert len(data) == 43 and seen == rebuilt
        print("Формы и позиции сверены с предоставленными разделами XIX книги.")
    counts = {
        c: Counter(r["lemma"] for r in candidates if int(r["chapter"]) == c)
        for c in range(1, 29)
    }
    counts["all"] = sum(counts.values(), Counter())
    assert sum(counts["all"].values()) == 147 and len(LEMMAS) == 20
    assert {w: counts["all"][w] for w in LEMMAS if not counts["all"][w]} == {
        "gubernatio": 0,
        "libertas": 0,
        "servitium": 0,
    }
    assert [
        (r["locus"], r["form"], r["position"])
        for r in candidates
        if r["lemma"] == "administratio"
    ] == [("XIX, 1, 2", "administratione", "558")]
    assert seen["XIX, 1, 2", 560] == "regendisque"
    assert [counts[n]["consulo"] for n in [12, 14, 16]] == [1, 6, 3]
    rows = [
        dict(chapter=str(c), **{w: str(v[w]) for w in LEMMAS})
        for c, v in counts.items()
    ]
    if regenerate:
        save(P / "xix_counts.csv", rows)
    assert rows == read(P / "xix_counts.csv")
    forms = read(P / "audit_forms.csv")
    audit = read(P / "audit_totals.csv")
    assert len(audit) == 7
    source = defaultdict(Counter)
    if tokens:
        assert (
            hashlib.sha256(Path(tokens).read_bytes()).hexdigest()
            == "922a1cca16c895d14b81f444abb7f675492a8bfeab58eddcf1c8bbe277b500f8"
        )
        with open(tokens, encoding="utf-8-sig", newline="") as f:
            for t in csv.DictReader(f):
                source[t["Forkortelse"].strip()][t["tokens"]] += int(t["counts"])
        assert {
            k
            for k, t in source.items()
            if k.startswith(("s. ", "ep. ")) and t["obtemperaris"] >= 2
        } == {r["source_key"] for r in audit if r["selection"] != "контроль"}
    for work in audit:
        label = work["source_key"]
        observed = Counter(r["form"] for r in forms if r["source_key"] == label)
        for word in ("obtemperare", "obtemperaris"):
            assert observed[word] == int(work["latin_" + word])
        for prefix in ("obtemper", "consul"):
            assert sum(v for k, v in observed.items() if k.startswith(prefix)) == int(
                work["latin_" + prefix + "_prefix"]
            )
        if tokens:
            for item in ("obtemperaris", "obtempero", "consul", "consulo"):
                assert source[label][item] == int(work["table_" + item])
    if tokens:
        print("Проверены отбор шести текстов и данные семи рубрик token_table.csv.")
    cards = read(P / "passages.csv")
    assert len(cards) == len({r["id"] for r in cards}) == 56 and all(
        r["url"].startswith("https://") and all(r.values()) for r in cards
    )
    # Считаем разделы XIX книги по леммам, независимо от орфографии ключей модели.
    locations = {w: {r["locus"] for r in candidates if r["lemma"] == w} for w in LEMMAS}
    pairs = []
    for a, b in combinations(LEMMAS, 2):
        together = locations[a] & locations[b]
        pairs.append(
            dict(
                a=a,
                b=b,
                sections_a=str(len(locations[a])),
                sections_b=str(len(locations[b])),
                both=str(len(together)),
                loci=" | ".join(x for x in lens if x in together),
            )
        )
    assert len(pairs) == 190
    if regenerate:
        save(P / "pairs.csv", pairs)
    assert pairs == read(P / "pairs.csv")
    print(
        "Книга XIX. Проверены 28 глав, 147 форм, 63 исключения, 56 карточек и 190 пар лемм."
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--tokens", help="Путь к исходной таблице token_table.csv")
    a.add_argument(
        "--segments", help="Нормализованный текст XIX книги в JSON по разделам"
    )
    a.add_argument(
        "--regenerate", action="store_true", help="Обновить xix_counts.csv и pairs.csv"
    )
    run(**vars(a.parse_args()))

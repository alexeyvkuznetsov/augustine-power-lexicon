"""Проверка готового комплекта. Запуск из корня проекта без модели и без доступа к сети."""

from collections import defaultdict
from itertools import combinations
from pathlib import Path
import base64, csv, hashlib, json, re, sys
import numpy as np
from bs4 import BeautifulSoup
from PIL import Image
import nbformat

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.settings import REPEATS, MAIN, CONTROL, N, LEMMA, LOCAL
from src import check_latin, check_power


def read(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def table(name):
    return read("tables/" + name + ".csv")


def by_case(name):
    result = defaultdict(list)
    for row in table(name):
        result[row["case"]].append(row)
    return result


def digest(data):
    return hashlib.sha256(
        json.dumps(data, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def norm_edges(data):
    return sorted(
        [min(r["a"], r["b"]), max(r["a"], r["b"]), round(float(r["weight"]), 12)]
        for r in data
    )


def canon(rows):
    # Номера сообществ произвольны, поэтому сравниваем списки их участников.
    result = []
    for i in range(REPEATS):
        groups = defaultdict(list)
        for r in rows:
            groups[r[f"s{i:02}"]].append(r["word"])
        result.append(sorted(sorted(v) for v in groups.values()))
    return result


def check_data():
    for line in (ROOT / "inputs/SHA256SUMS").read_text(encoding="ascii").splitlines():
        sha, path = line.split("  ", 1)
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
    rows = read("contexts/episodes.csv")
    assert [r["Код"] for r in rows] == [f"E{i:02}" for i in range(1, 50)]
    assert all(len(r) == 10 and all(r.values()) for r in rows)
    for r in table("lexicon"):
        episode = rows[int(r["episode"][1:]) - 1]
        assert episode["Латинский текст"] == r["source"]
        assert episode["Произведение и место"] == r["locus"]
        assert r["form"] in episode["Латинские формы (выборочно)"].split(", ")
    assert len(set(LEMMA.values())) == 20 and len(MAIN) == 21 and len(CONTROL) == 12
    top = table("top15_neighbors")
    assert len(top) == len(MAIN) * N
    for w in MAIN:
        near = [r for r in top if r["target"] == w]
        assert [int(r["rank"]) for r in near] == list(range(1, N + 1))
        assert all(
            float(r["cosine"]) >= float(s["cosine"]) for r, s in zip(near, near[1:])
        )
        assert len({r["neighbor"] for r in near} - {w}) == N
    assert {r["neighbor"] for r in top} | set(MAIN) == {
        r["word"] for r in table("main_nodes")
    }
    assert int(table("cosine_background")[0]["pairs"]) == 9563 * 9562 // 2
    assert len(read("contexts/contexts.csv")) == 16
    check_latin.run()
    check_power.check()


def check_supplement():
    from src.supplement import GOV, PAIRS
    from src.settings import LOOKUP
    from collections import Counter

    summary = table("summary")
    primary = [
        r["case"] for r in summary if r["scope"] == "main" and r["design"] == "standard"
    ]
    assert primary == [
        "main_N10_t048",
        "main_N15_t043",
        "main_N20_t042",
        "main_N10_knn6",
        "main_N15_knn10",
        "main_N20_knn13",
    ]
    assert all(
        int(r["lemmas"]) == (12 if r["scope"] == "control" else 20) for r in summary
    )
    assert "administratio" in CONTROL and set(CONTROL) <= set(MAIN)
    assert {r["lemma"] for r in table("lexicon")} == set(check_latin.LEMMAS)
    assert (
        len({frozenset((a, b)) for a, items in LOOKUP.items() for b in items.split()})
        == 44
    )
    assert [r["a"] + " " + r["b"] for r in table("article_pairs")] == PAIRS
    labels = by_case("membership")

    def matrix(k):
        return {
            r["word"]: np.array([int(r[f"s{i:02}"]) for i in range(REPEATS)])
            for r in labels[k]
        }

    def same(m, words):
        a, *rest = words
        return int(np.logical_and.reduce([m[a] == m[b] for b in rest]).sum())

    for k in primary:
        m = matrix(k)
        for row in table("article_pairs") + table("providence_pairs"):
            assert int(row[k]) == same(m, [row["a"], row["b"]])
        assert (
            same(
                m,
                ["administratio", "gubernatio", "administro", "guberno", "providentia"],
            )
            == 50
        )
        assert (
            same(m, ["impero", "consulo"]) == 0
            and same(m, ["impero", "obtempero"]) == 50
        )
    for k, items in by_case("blocks").items():
        m = matrix(k)
        for r in items:
            assert same(m, r["words"].split()) == int(r["together"])
    assert (
        sum(
            int(r["together"])
            for r in table("blocks")
            if r["case"] in primary and r["block"] == "obedience"
        )
        == 299
    )
    article = {
        (r["a"], r["b"]): [int(r[k]) for k in primary] for r in table("article_pairs")
    }
    assert article["imperium", "regnum"] == [0, 0, 0, 0, 0, 1]
    assert (
        article["administratio", "rego"]
        == article["rego", "gubernatio"]
        == [50, 50, 50, 4, 0, 25]
    )
    assert article["rego", "impero"] == [0, 0, 0, 46, 47, 25]
    comparison = next(
        r
        for r in table("dictionary_comparison")
        if {r["a"], r["b"]} == {"imperium", "impero"}
    )
    assert [
        comparison[k]
        for k in ("control_N15_t043", primary[1], "control_N15_knn10", primary[4])
    ] == ["40", "2", "33", "0"]
    assert len(table("providence_pairs")) == 15
    assert all(
        r["case"] in primary or r["case"].startswith("control")
        for r in table("reading_pairs")
    )
    rows = read("contexts/providence/pilot.csv")
    assert [int(r["№"]) for r in rows] == list(range(1, 53)) and all(
        all(r.values()) for r in rows
    )
    assert all(
        r["Латинский текст книги"].startswith("https://www.augustinus.it/")
        for r in rows
    )
    bybook = table("providence_by_book")
    assert len(bybook) == 4
    for row in bybook:
        subset = [
            r
            for r in rows
            if r["Сочинение"] == row["Сочинение"]
            and r["Место"].split(",")[0] == row["Книга"]
        ]
        observed = Counter(r["Лемма"] for r in subset)
        assert [observed[t] for t in GOV] == [int(row[t]) for t in GOV]
        assert sum(observed[t] for t in GOV[:-1]) == int(row["Пять лемм управления"])
    assert [
        (r["Место"], r["Лемма"], r["Форма"])
        for r in rows
        if r["Место"].startswith("XIX,") and r["Лемма"] in LEMMA
    ] == [
        (r["locus"], r["lemma"], r["form"])
        for r in read("contexts/latin/xix_occurrences.csv")
        if r["lemma"] in GOV
    ]
    groups = {r["word"]: int(r["group"]) for r in table("main_nodes")}
    assert [Counter(groups.values())[i] for i in range(1, 8)] == [
        45,
        15,
        13,
        47,
        26,
        17,
        15,
    ]
    links = Counter(
        tuple(sorted((groups[r["a"]], groups[r["b"]]))) for r in table("main_edges")
    )
    assert [links[i, i] for i in range(1, 8)] == [257, 33, 26, 263, 189, 104, 37]
    assert links[1, 4] == 118
    print("Сверены данные для двух статей и состав сообществ.")


def check_sensitivity():
    from src.settings import LEMMA_NAMES, EXTRA_RUNS

    scenarios = table("leave_one_out")
    pairs = by_case("leave_one_out_pairs")
    runs = by_case("leave_one_out_membership")
    reference = by_case("membership")
    baseline = table("pair_comparison")
    assert len(scenarios) == 2 * (1 + len(LEMMA_NAMES)) == len(runs) == len(pairs)
    expected = ["", *LEMMA_NAMES]
    assert (
        [r["omitted"] for r in scenarios[::2]]
        == [r["omitted"] for r in scenarios[1::2]]
        == expected
    )
    near = defaultdict(set)
    for r in table("top15_neighbors"):
        near[r["target"]].add(r["neighbor"])
    full = set(MAIN).union(*near.values())
    reference_cases = ["main_N15_t043", "main_N15_knn10"]
    for i, scenario in enumerate(scenarios):
        case, ref, omit = (scenario[k] for k in ("case", "reference", "omitted"))
        assert ref == reference_cases[i % 2]
        assert case == (ref + "_without_" + omit if omit else ref)
        targets = {w for w in MAIN if LEMMA[w] != omit}
        available = targets.union(*(near[w] for w in targets))
        assert set(scenario["missing_nodes"].split()) == full - available
        assert (
            set(scenario["retained_keys"].split()) == (available & set(MAIN)) - targets
        )
        assert int(scenario["nodes"]) == len(available)
        assert int(scenario["targets"]) == len(targets)
        assert int(scenario["edges"]) == (1216 if i % 2 == 0 else 1208) + int(
            scenario["gained_edges"]
        ) - int(scenario["lost_edges"])
        if i % 2 == 0:
            assert scenario["gained_edges"] == "0"
        rows = runs[case]
        assert [int(r["seed"]) for r in rows] == list(range(REPEATS + EXTRA_RUNS))
        membership = {
            w: np.array([int(r[w]) for r in rows]) for w in MAIN if w in available
        }
        assert all(r[w] == "" for w in set(MAIN) - available for r in rows)
        assert len(pairs[case]) == len(baseline)
        for row, original in zip(pairs[case], baseline):
            a, b = row["a"], row["b"]
            assert (a, b, ref, omit) == (
                original["a"],
                original["b"],
                row["reference"],
                row["omitted"],
            )
            if a in membership and b in membership:
                same = membership[a] == membership[b]
                assert row["together_50"] == str(same[:REPEATS].sum())
                assert row["together_500"] == str(same[REPEATS:].sum())
            else:
                assert row["together_50"] == row["together_500"] == ""
            if not omit:
                assert original[ref] == row["together_50"]
        if not omit:
            for row in reference[ref]:
                w = row["word"]
                if w in MAIN:
                    assert membership[w][:REPEATS].tolist() == [
                        int(row[f"s{j:02}"]) for j in range(REPEATS)
                    ]
    print(
        "Проверены все 20 исключений и полный состав, 42 графа и 8 820 сопоставлений пар."
    )


def check_graphs():
    reference = json.loads((ROOT / "tests/reference.json").read_text(encoding="utf-8"))
    summary = {r["case"]: r for r in table("summary")}
    edges, nodes, labels, runs, com = map(
        by_case, ["edges", "nodes", "membership", "runs", "communities"]
    )
    pairs = table("pair_comparison")
    assert len(reference) == len(summary) == 45 and len(pairs) == 210
    assert reference.keys() == summary.keys()
    assert [(r["a"], r["b"]) for r in pairs] == list(combinations(MAIN, 2))
    t, k = "main_N15_t043", "main_N15_knn10"
    for name in ["edges", "membership", "communities", "runs", "threshold_scan"]:
        assert table("main_" + name) == by_case(name)[t]
    assert int(summary[t]["seed"]) == 1 and int(summary[k]["seed"]) == 2
    assert (
        len(
            set(map(tuple, norm_edges(edges[t])))
            & set(map(tuple, norm_edges(edges[k])))
        )
        == 964
    )
    assert len(table("rare_removed")) == 25
    assert {r["outside"] for r in table("threshold_bridges")} == {"initium", "onus"}
    for case, meta in summary.items():
        current = labels[case]
        idx = {r["word"]: i for i, r in enumerate(current)}
        assert len(idx) == int(meta["nodes"]) == len(nodes[case])
        assert len(edges[case]) == int(meta["edges"])
        assert len(runs[case]) == REPEATS
        assert [r["seed"] for r in runs[case] if int(r["medoid"])] == [meta["seed"]]
        med = {r["word"]: r["group"] for r in nodes[case]}
        assert med == {r["word"]: r["s" + meta["seed"].zfill(2)] for r in current}
        assert len(com[case]) == int(meta["groups"])
        for group in com[case]:
            assert set((group["targets"] + " " + group["others"]).split()) == {
                w for w in med if med[w] == group["group"]
            }
        if case in reference:
            assert digest(norm_edges(edges[case])) == reference[case]["edges"], case
            assert digest(canon(current)) == reference[case]["partitions"], case
        codes = np.array(
            [[r[f"s{i:02}"] for i in range(REPEATS)] for r in current], dtype=int
        )
        for row in pairs:
            a, b = row["a"], row["b"]
            value = (
                str(np.sum(codes[idx[a]] == codes[idx[b]]))
                if a in idx and b in idx
                else ""
            )
            assert row[case] == value, (case, a, b)
        if meta["design"] == "standard":
            if meta["k"]:
                values = by_case("k_selection")[case]
                other = next(
                    d
                    for d in summary.values()
                    if d["scope"] == meta["scope"]
                    and d["N"] == meta["N"]
                    and d["design"] == "standard"
                    and d["threshold"]
                )
                optimum = min(
                    values,
                    key=lambda x: (
                        abs(int(x["edges"]) - int(other["edges"])),
                        int(x["k"]),
                    ),
                )
                assert optimum["k"] == meta["k"] and optimum["edges"] == meta["edges"]
            else:
                scan = by_case("threshold_scan")[case]
                assert max(
                    float(x["threshold"]) for x in scan if x["components"] == "1"
                ) == float(meta["threshold"])
    for a in MAIN:
        choices = [r for r in table("local_choices") if r["center"] == a]
        assert len(choices) == LOCAL[0] * LOCAL[1] and all(
            r["second"] != a for r in choices
        )
        assert len({r["first"] for r in choices}) == LOCAL[0]
    groups = {r["word"]: r["group"] for r in nodes[t]}
    assert all(
        r["main_group"] == groups.get(r["word"], "") for r in table("local_nodes")
    )
    assert len(table("dictionary_comparison")) == 66
    assert len(table("reading_pairs")) == 616
    matrix = {r["key"]: r for r in table("main_together_matrix")}
    for r in pairs:
        assert r[t] == matrix[r["a"]][r["b"]] == matrix[r["b"]][r["a"]]
    print(
        "Сверены 45 сетей, 2 250 разбиений и 210 пар. Все результаты совпали с образцами."
    )
    return nodes, edges, pairs


def check_files(nodes, edges, pairs):
    html = (ROOT / "html/dashboard.html").read_text(encoding="utf-8")
    data = json.JSONDecoder().raw_decode(html.split("const values=")[1])[0]
    assert data == pairs
    doc = BeautifulSoup(html, "html.parser")
    assert "{" not in doc.get_text() and "Параметры всех 45 серий" in doc.get_text()
    assert len(doc.select(".group")) == 7
    assert {b["data-lemma"] for b in doc.select("[data-lemma]")} == set(LEMMA.values())
    for name, expected in [
        ("lexicon", {r["key"]: r for r in table("lexicon")}),
        ("neighbours", table("top15_neighbors")),
        ("occurrences", read("contexts/latin/xix_occurrences.csv")),
        ("joint", read("contexts/latin/pairs.csv")),
        ("variants", table("leave_one_out")),
    ]:
        assert (
            json.JSONDecoder().raw_decode(html.split(f"const {name}=")[1])[0]
            == expected
        )
    block = defaultdict(list)
    for r in table("leave_one_out_pairs"):
        block[r["a"] + "|" + r["b"]].append([r["together_50"], r["together_500"]])
    assert json.JSONDecoder().raw_decode(html.split("const omitCounts=")[1])[0] == block
    for link in doc.select('a[href^="#"]'):
        assert doc.find(id=link["href"][1:])
    for tag in doc.select("a[download]"):
        assert (
            base64.b64decode(tag["href"].split(",")[1])
            == (ROOT / "tables" / tag["download"]).read_bytes()
        )
    for case in ["main_N15_t043", "main_N15_knn10"]:
        panel = doc.find(id=case)
        shown = {g["data-word"]: g["data-gr"] for g in panel.select("g[data-word]")}
        assert shown == {r["word"]: r["group"] for r in nodes[case]}
        links = [
            dict(a=r["data-a"], b=r["data-b"], weight=r["data-w"])
            for r in panel.select("line[data-a]")
        ]
        assert norm_edges(links) == norm_edges(edges[case])
    for name, count in [("01_main_analysis", 33), ("02_robustness", 6)]:
        nb = nbformat.read(ROOT / "notebooks" / (name + ".ipynb"), as_version=4)
        nbformat.validate(nb)
        doc = BeautifulSoup(
            (ROOT / "html" / (name + ".html")).read_text(encoding="utf-8"),
            "html.parser",
        )
        code = [c for c in nb.cells if c.cell_type == "code"]
        assert [c.execution_count for c in code] == list(range(1, len(code) + 1))
        outs = [o for c in code for o in c.outputs]
        assert not any(
            o.output_type == "error" or o.get("name") == "stderr" for o in outs
        )
        pictures = [
            o.data["image/png"] for o in outs if "image/png" in o.get("data", {})
        ]
        assert len(pictures) == count == len(doc.select("img"))
        assert all(
            base64.b64decode(a) == base64.b64decode(b["src"].split(",")[1])
            for a, b in zip(pictures, doc.select("img"))
        )
        assert not doc.select("script[src]")
        for a in doc.select("nav a"):
            assert doc.find(id=a["href"][1:])
    figs = list((ROOT / "figures").rglob("*.png"))
    assert len(figs) == 39
    assert len(list((ROOT / "figures/communities").glob("*.png"))) == 7
    assert {
        f.stem.removeprefix("local_")
        for f in (ROOT / "figures/local_networks").glob("*.png")
    } == set(MAIN)
    for path in figs:
        with Image.open(path) as im:
            assert all(round(x) == 300 for x in im.info["dpi"])
            im.verify()
    for path in [*ROOT.glob("*.md"), *ROOT.glob("[!.]*/*.md")]:
        if any(part.startswith(".") for part in path.relative_to(ROOT).parts):
            continue
        for ref in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if not ref.startswith(("http", "#")):
                assert (path.parent / ref.split("#")[0]).exists(), (path, ref)
    print(
        "Сверены HTML, встроенные CSV и оба графа дашборда. Проверены 39 PNG и локальные ссылки."
    )


if __name__ == "__main__":
    check_data()
    check_supplement()
    check_sensitivity()
    check_files(*check_graphs())

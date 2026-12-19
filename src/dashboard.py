"""Сборка автономного HTML из таблиц, созданных второй тетрадью."""

from tempfile import TemporaryDirectory
from .settings import MAIN as FOCUS, LEMMA, LEMMA_NAMES, ROOT, TABLES
from .dashboard_visuals import prepare, PRIMARY
from pathlib import Path
import base64, json, csv
from html import escape


T = TABLES
tmp = TemporaryDirectory()
F = Path(tmp.name)
prepare(T, F)


def rows(name):
    with open(name, encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def read(name):
    return rows(T / (name + ".csv"))


def enc(p):
    return base64.b64encode(p.read_bytes()).decode()


def picture(name, title):
    return (
        '<img loading="lazy" src="data:image/svg+xml;base64,'
        + enc(F / (name + ".svg"))
        + '" alt="'
        + escape(title)
        + '">'
    )


def textfile(name, title):
    return f'<a download="{name}.csv" href="data:text/csv;base64,{enc(T / (name + ".csv"))}">{title} ↓ CSV</a>'


def table(head, body, cls=""):
    def cells(cols, tag):
        return "<tr>" + "".join(f"<{tag}>{v}</{tag}>" for v in cols) + "</tr>"

    return (
        '<div class="scroll"><table class="'
        + cls
        + '"><thead>'
        + cells(head, "th")
        + "</thead><tbody>"
        + "".join(cells(r, "td") for r in body)
        + "</tbody></table></div>"
    )


def sub(title, body, opened=False):
    return (
        "<details"
        + (" open" if opened else "")
        + "><summary>"
        + title
        + "</summary>"
        + body
        + "</details>"
    )


def comma(num, digits=4):
    return f"{float(num):.{digits}f}".replace(".", ",")


sm = {r["case"]: r for r in read("summary")}
pc = read("pair_comparison")
com = read("communities")
members = read("nodes")
edges = read("edges")
lay = {r["word"]: r for r in read("dashboard_layout")}

assert len(sm) == 45 and len(pc) == 210


def graphic(case):
    ns = {r["word"]: r for r in members if r["case"] == case}
    links = [e for e in edges if e["case"] == case]
    path = []

    def color(w):
        return lay[w][case + "_color"]

    def coords(w):
        return float(lay[w]["x"]), float(lay[w]["y"])

    for e in links:
        a, b = e["a"], e["b"]
        x, y = coords(a)
        u, v = coords(b)
        w = float(e["weight"])
        between = e["medoid_same"] == "0"
        shade = "#496078" if between else color(a)
        alpha = min(0.65, 0.17 + max(0, w - 0.39) * (0.85 if between else 1.65))
        path.append(
            f'<line data-a="{a}" data-b="{b}" data-w="{w}" x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{shade}" stroke-width="{0.62 + max(0, w - 0.38) * 2.7:.2f}" opacity="{alpha:.2f}"/>'
        )
    for word in sorted(ns, key=lambda w: w in FOCUS):
        r = ns[word]
        x, y = coords(word)
        w = 12 * len(word) + 23
        isfocus = word in FOCUS
        label = f"{word} · {r['degree']} связей · группа {r['group']}"
        attrs = 'tabindex="0" role="button"' if isfocus else ""
        node = (
            f'<rect width="{w}" height="31" x="{-w / 2}" y="-15.5" rx="6"/><text y="6">{word}</text>'
            if isfocus
            else '<circle r="7.1"/>'
        )
        path.append(
            f'<g data-word="{word}" data-gr="{r["group"]}" data-n="{r["count"]}" {attrs} aria-label="{label}" fill="{color(word)}" transform="translate({x} {y})"><title>{label}</title>{node}</g>'
        )
    return (
        f'<svg class="graph" viewBox="0 0 1330 893" aria-label="Сеть {case}" xmlns="http://www.w3.org/2000/svg">'
        + "".join(path)
        + "</svg>"
    )


def group_table(case):
    t = []
    for r in com:
        if r["case"] != case:
            continue
        targets = r["targets"].split()
        others = [w for w in r["others"].split() if w not in targets]
        color = lay[targets[0]][case + "_color"]
        title = f'<span style="color:{color}">●</span> <b>{r["group"]}</b> <i>{", ".join(targets)}</i>'
        t.append([title, r["size"], ", ".join(others)])
    return table(["Цели", "Узлы", "Остальные ключи"], t, "groups")


def net(case, caption):
    return (
        '<div class="network" id="'
        + case
        + '"><h3>'
        + caption
        + "</h3>"
        + graphic(case)
        + sub("Все ключи по сообществам", group_table(case))
        + "</div>"
    )


def options(words, initial=""):
    return "".join(
        f"<option {'selected' if w == initial else ''}>{w}</option>" for w in words
    )


def variant(c):
    p = sm[c]
    way = "k = " + p["k"] if p["k"] else "порог " + comma(p["threshold"], 2)
    return (p["lemmas"] + " лемм · ") + "N = " + p["N"] + ", " + way


labels = {c: variant(c) for c in sm}
for c, r in sm.items():
    text = {
        "servio": "без servio",
        "seruio": "без seruio",
        "rare": "без 25 редких соседей",
        "trim_obtemperaris": "удалено obtemperaris",
        "exclude_obtemperaris": "заменено obtemperaris",
        "trim_innato": "без innato",
        "rare_except_innato": "оставлено innato из 25 редких",
    }.get(r["remove"])
    if text:
        labels[c] += " · " + text


def overview():
    out = []
    for n in (10, 15, 20):
        i = (10, 15, 20).index(n)
        t, k = sm[PRIMARY[i]], sm[PRIMARY[i + 3]]
        out.append(
            [
                n,
                t["nodes"],
                comma(t["threshold"], 2),
                t["edges"],
                k["k"],
                k["edges"],
                k["common_with_threshold"],
                t["groups"] + " / " + k["groups"],
            ]
        )
    return table(
        [
            "N",
            "Узлы",
            "Порог",
            "Рёбра по порогу",
            "k",
            "Рёбра k-NN",
            "Общие рёбра",
            "Группы¹",
        ],
        out,
        "nums",
    )


def pairs_table():
    out = []
    for p in sorted(pc, key=lambda p: -float(p["cosine"])):
        out.append(
            [f"<i>{p['a']} – {p['b']}</i>", comma(p["cosine"])]
            + [p[k] for k in PRIMARY]
        )
    return table(
        ["Пара", "Косинус", "П10", "П15", "П20", "Б10", "Б15", "Б20"], out, "nums pairs"
    )


def controls():
    return table(
        ["Проверка", "Узлы", "Рёбра", "Группы", "Q", "Повторов²"],
        [
            [
                labels[c],
                r["nodes"],
                r["edges"],
                r["groups"],
                comma(r["Q"]),
                r["medoid_repeats"],
            ]
            for c, r in sm.items()
        ],
        "nums",
    )


def matrices():
    return "".join(
        sub(
            labels[c],
            picture("matrix_" + c, "Совместная принадлежность для " + labels[c]),
        )
        for c in PRIMARY
    )


def source(name):
    return Path(__file__).with_name(name).read_text(encoding="utf-8")


lex = {r["key"]: r for r in read("lexicon")}
near = read("top15_neighbors")
latin = rows(ROOT / "contexts/latin/xix_occurrences.csv")
sections = rows(ROOT / "contexts/latin/pairs.csv")
scenarios = read("leave_one_out")
tests = read("leave_one_out_pairs")
assert list(lex) == FOCUS and len(near) == 315 and len(scenarios) == 42


def lemma_index():
    groups = []
    visited = set()
    for r in com:
        if r["case"] != PRIMARY[1]:
            continue
        targets = r["targets"].split()
        shade = lay[targets[0]][PRIMARY[1] + "_color"]
        buttons = []
        for word in targets:
            lemma = LEMMA[word]
            if lemma not in visited:
                buttons.append(
                    f'<button data-lemma="{lemma}" aria-pressed="false">{lemma}</button>'
                )
                visited.add(lemma)
        groups.append(
            f'<div class="group" style="--shade:{shade}"><div class="index">{r["group"]}</div>'
            f'<div class="keys">{"".join(buttons)}</div><span class="size">{r["size"]} узлов</span></div>'
        )
    assert visited == set(LEMMA_NAMES)
    return "".join(groups)


def bundle():
    # Графики, карточки и таблицы работают также при открытии через file://.
    omitted = {}
    for r in tests:
        key = r["a"] + "|" + r["b"]
        omitted.setdefault(key, []).append([r["together_50"], r["together_500"]])
    items = dict(
        values=pc,
        titles=labels,
        lexicon=lex,
        neighbours=near,
        occurrences=latin,
        joint=sections,
        variants=scenarios,
        omitCounts=omitted,
    )
    return "\n".join(
        "const "
        + k
        + "="
        + json.dumps(v, ensure_ascii=False).replace("</", "<\\/")
        + ";"
        for k, v in items.items()
    )


def downloads():
    material = [
        ("lexicon", "Словник"),
        ("top15_neighbors", "Ближайшие соседи"),
        ("pair_comparison", "Все пары"),
        ("summary", "Параметры сетей"),
        ("blocks", "Группы слов"),
        ("dictionary_comparison", "Контрольная выборка"),
        ("leave_one_out", "Состав сетей при исключении лемм"),
        ("leave_one_out_pairs", "Исключение лемм по парам"),
        ("article_pairs", "Повеление и служение"),
        ("providence_pairs", "Управление и Провидение"),
    ]
    return "".join(textfile(k, v) for k, v in material)


def sensitivity_table():
    out = []
    for t, k in zip(scenarios[::2], scenarios[1::2]):
        assert t["omitted"] == k["omitted"] and t["nodes"] == k["nodes"]
        out.append(
            [
                t["omitted"] or "Полный состав",
                t["retained_keys"] or "—",
                t["nodes"],
                t["edges"],
                k["edges"],
            ]
        )
    return table(
        [
            "Исключена из целей",
            "Остались соседями",
            "Узлы",
            "Рёбра · 0,43",
            "Рёбра · k = 10",
        ],
        out,
        "nums",
    )


assert list(sm)[:6] == PRIMARY
style = source("dashboard.css")
script = bundle() + "\n" + source("dashboard.js")
content = f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Лексика власти и управления у Августина</title><style>{style}</style></head>
<body><article>
<header><span class="kicker">Аврелий Августин &nbsp; / &nbsp; Корпус сочинений</span>
<h1>Лексика власти и управления</h1>
<nav><a href="#lexicon">Словник</a><a href="#graph">Сеть</a><a href="#pair">Сравнение пар</a><a href="#checks">Устойчивость</a><a href="#method">Методика</a><a href="#data">Таблицы CSV</a></nav></header>
<section id="lexicon"><h2>20 лемм в семи сообществах</h2>
<p>Выберите лемму, чтобы увидеть её ближайших соседей в корпусе и употребления в XIX книге «О граде Божьем». Число справа учитывает все слова сообщества.</p>
<div class="catalog">{lemma_index()}</div>
<div id="profile" hidden><div class="bar"><h3 id="lemmaName"></h3><span id="spell"></span>
<button id="closeProfile">Закрыть</button></div>
<div id="metrics"></div><p id="reason"></p>
<div class="bar"><a id="goGraph" href="#graph">Показать в сети</a><a id="goPair" href="#pair">Сопоставить с другим словом</a></div>
<h4>15 ближайших соседей и косинусное сходство</h4><ol id="ranks"></ol>
<details id="passages"><summary id="passageTitle"></summary><div id="examples"></div></details>
</div>
<p class="note">Двадцати леммам соответствует 21 вектор, поскольку модель различает написания <i>servio</i> и <i>seruio</i>. На графах и в таблицах сохранены ключи модели, в том числе <i>seruitus</i> и <i>seruitium</i>.</p>
<noscript>Для выбора слов и пар включите JavaScript. Иллюстрации и сводные таблицы доступны ниже.</noscript>
</section>
<section id="graph"><h2>Две сети при N = 15</h2>
<p>Порог 0,43 и выбор десяти ближайших соседей дают соответственно 1 216 и 1 208 связей, из них 964 общие. В пороговой сети выделено семь групп, в альтернативной — шесть. При переключении сети сохраняется выделение выбранного узла.</p>
<div class="bar aux"><button data-net="main_N15_t043" aria-pressed="true">Порог 0,43</button><button data-net="main_N15_knn10" aria-pressed="false">10 соседей</button>
<select aria-label="Выбрать узел" id="focus"><option value="">Все узлы ({len(lay)})</option><optgroup label="Целевые слова">{options(FOCUS)}</optgroup><optgroup label="Другие ключи">{options([w for w in lay if w not in FOCUS])}</optgroup></select><button id="reset">Сбросить</button></div>
<div class="aux" id="brief" aria-live="polite"></div>
{net("main_N15_t043", "Пороговая сеть · Q = 0,5428 · семь сообществ")}
{net("main_N15_knn10", "Сеть ближайших соседей · Q = 0,5791 · шесть сообществ")}
<p class="note">Цвет обозначает сообщество в медоиде. Для двух рисунков подобраны соответствия по максимальному суммарному пересечению групп. Линии показывают прямые связи. Координаты фиксированы, подписи целей расставлены для читаемости. Расстояния между узлами на рисунке не измеряют косинусного сходства.</p>
<p>Полное разбиение 178 узлов, показанное на первом рисунке, встретилось в 10 запусках из 50. Во второй серии медоид воспроизвёлся 30 раз.</p>
</section>
<section id="pair"><h2>Сравнение пар</h2>
<div id="pairBox" class="picker">
<div class="bar"><label>Первое слово <select id="left">{options(FOCUS, FOCUS[0])}</select></label><label>Второе слово <select id="right">{options(FOCUS, FOCUS[1])}</select></label></div>
<div aria-live="polite"><div id="pairText"></div><div class="six" id="six"></div></div>
<p id="inText"></p><p class="note">N — число соседей каждого целевого ключа в полной модели. В ячейках указано, сколько раз из 50 оба слова вошли в одно сообщество.</p>
<details><summary>Посмотреть все {len(sm)} серий для выбранной пары</summary><div class="scroll" id="allControls"><table class="nums"><thead><tr><th>Вариант</th><th>Из 50</th></tr></thead><tbody id="controlBody"></tbody></table></div><p class="note">Прочерк означает, что хотя бы одного слова нет среди узлов. Ключ, попавший в сеть только как сосед, учитывается. Ноль означает, что оба слова присутствовали, но во всех 50 разбиениях оказывались в разных сообществах.</p></details>
<details id="impact"><summary>Как влияет исключение каждой леммы</summary>
<p class="note">При N = 15 сравниваем два графа и две серии запусков. Первая строка показывает результаты полного словника. Прочерк означает отсутствие хотя бы одного из двух узлов.</p>
<div class="scroll"><table class="nums"><thead><tr><th>Исключена из целей</th><th>Порог · из 50</th><th>k = 10 · из 50</th><th>Порог · из 500</th><th>k = 10 · из 500</th></tr></thead><tbody id="loo"></tbody></table></div></details></div>
{sub("Общая таблица для всех пар", '<p class="note">П — пороговая сеть, Б — сеть ближайших соседей. Число обозначает N.</p>' + pairs_table())}
{sub("Шесть матриц совместной принадлежности", '<p class="note">Порядок и цвет подписей везде соответствуют пороговой сети при N = 15. Цвет ячейки передаёт число запусков, в которых пара вошла в одно сообщество.</p>' + matrices())}

</section>
<section id="checks"><h2>Устойчивость результатов</h2>
<p>Для каждой цели берём N ближайших соседей из полной модели. На каждом из трёх наборов узлов строим две сети. В первой сохраняем связи по порогу сходства. Во второй каждый узел выбирает k соседей из того же набора. Связь проводится и при одностороннем выборе.</p>
{overview()}
<p class="note">¹ Число сообществ в пороговой сети и сети ближайших соседей. Для каждого N выбрано k, при котором общее число рёбер ближе всего к числу рёбер пороговой сети.</p>
<h3>Состав словника</h3>
<p>Чтобы оценить вклад каждой из двадцати лемм, по очереди исключаем её из числа целей. Если у леммы два написания, исключаем оба. Слово может остаться в графе среди соседей других целей. Порог 0,43 и k = 10 постоянны. В разделе <a href="#pair">сравнения пар</a> для каждого такого графа приведены результаты 50 основных и 500 дополнительных разбиений.</p>
{sensitivity_table()}
<h3>Другие проверки</h3>
<p>В контрольной выборке отбираем соседей для двенадцати обозначений власти и управления. Отдельно проверяем чувствительность разбиений к числу связей, частоте соседей и наличию двух вариантов написания. В таблице приведены все 45 серий. Результаты для каждой пары можно посмотреть в разделе сравнения.</p>
{sub("Параметры всех 45 серий", controls() + '<p class="note">² Сколько раз за серию воспроизведено полное разбиение медоида, включая сам выбранный запуск.</p>')}
</section>
<section id="method"><h2>Как читать результаты</h2>
<p>У каждого из 9 563 ключей <a href="https://github.com/eehvrangbaek/aug_will_love/tree/a69268c6aaa0e6bf29557959432f8a592e4aa8c3/dat">модели Word2Vec</a> один вектор. Косинус угла между векторами выражает сходство контекстов. Место соседа определено по всему словарю модели. После объединения списков для всех узлов заново вычислено попарное сходство. Порог — наибольшее из значений от 0,30 до 0,80 с шагом 0,01, при котором граф остаётся связным.</p>
<p>Алгоритм Лейдена оптимизирует взвешенную модулярность. В каждой основной серии 50 запусков по две итерации с начальными значениями от 0 до 49. Для изображения выбирается медоид — разбиение с наименьшей средней долей расхождений по совместной принадлежности пар. При равенстве выбирается ближайшая к медиане модулярность, затем меньший номер запуска. Дополнительная серия с номерами от 50 до 549 учитывается отдельно.</p>
<p>Совместную принадлежность к группе в сети и употребление слов в одном разделе книги можно сопоставить для любой пары. Для <a href="https://www.augustinus.it/latino/cdd/cdd_19_libro.htm">XIX книги</a> учтены 147 употреблений в 43 разделах. Единица подсчёта — нумерованный параграф или целая глава при отсутствии деления. Варианты написания одной леммы в текстовом указателе объединены.</p></section>
<section id="data"><h2>Таблицы CSV</h2><div class="downloads">{downloads()}</div>
<p class="note">Таблицы сохранены в кодировке UTF-8. Разделитель полей — запятая. Дашборд открывается без подключения к сети. Для перехода к изданию латинского текста потребуется интернет.</p>
<a href="#lexicon">Вернуться к словнику</a></section>
</article><script>{script}</script></body></html>"""
out = ROOT / "html/dashboard.html"
out.parent.mkdir(exist_ok=True, parents=True)
out.write_text(content, encoding="utf-8", newline="\n")
tmp.cleanup()
print(out.name, out.stat().st_size)

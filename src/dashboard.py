"""Сборка автономного HTML из таблиц, созданных второй тетрадью."""

from tempfile import TemporaryDirectory
from .settings import MAIN as FOCUS, ROOT, TABLES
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
wide = {(p["a"], p["b"]): p for p in pc}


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
        title = (
            f'<span style="color:{color}">●</span> <b>{r["group"]}</b> <i>{", ".join(targets)}</i>'
        )
        t.append([title, r["size"], ", ".join(others)])
    return table(["Цели", "Узлы", "Остальные ключи"], t, "groups")


style = """
:root{--ink:#192e40;--green:#006762;--brown:#994022;--line:#d5dedf;--wash:#edf5f3}
*{box-sizing:border-box}body{margin:0 auto;color:var(--ink);background:#f8f8f5;font:17px/1.57 system-ui,Arial,sans-serif}
article{background:white;max-width:1160px;margin:auto;padding:3.2em clamp(18px,5vw,65px) 5em}
header{border-top:5px solid var(--green);padding-top:1.55em}
h1,h2,h3{font-family:Georgia,'Times New Roman',serif;line-height:1.18;font-weight:500;letter-spacing:-.018em;text-wrap:balance}
h1{font-size:clamp(34px,5.1vw,56px);margin:.42em 0 .45em}
h2{font-size:clamp(28px,3.8vw,39px);border-top:1px solid var(--line);margin:1.6em 0 .6em;padding-top:.83em}
h3{font-size:1.54em;margin:1.3em 0 .5em}
span.kicker,nav{font-size:.77em;font-weight:650;letter-spacing:.07em;color:var(--green)}
span.kicker{text-transform:uppercase}nav{display:flex;flex-wrap:wrap;gap:8px 18px;font-size:.88em;letter-spacing:0;border-bottom:1px solid var(--line);padding:.9em 0 1.05em}
p,li{max-width:82ch}p{margin:.75em 0 1em}i,em{font-family:Georgia,serif;font-size:1.1em}
.lead{font:1.33em/1.45 Georgia,serif;max-width:74ch}.lead i{font-size:1em}
.note,.caption,figcaption{font-size:.88em;color:#435b6c;line-height:1.52}
figcaption{margin:.8em 0 1.25em}strong{color:var(--green)}a{color:var(--green);text-underline-offset:3px}
.callout{border-left:4px solid var(--green);background:var(--wash);padding:1em 1.3em;margin:1.3em 0}
table{width:100%;border-collapse:collapse;font-size:.86em;font-variant-numeric:tabular-nums;line-height:1.47}
th,td{text-align:left;padding:.6em .7em;border-bottom:1px solid var(--line);vertical-align:top}
th{color:#34505c;background:#eef3f4;font-weight:600;white-space:nowrap}td:first-child{font-weight:550}
.scroll{overflow-x:auto;margin:1em 0;max-width:100%}.groups td:last-child{min-width:290px;font:italic 1.06em/1.5 Georgia,serif}
.nums td:not(:first-child),.nums th:not(:first-child){text-align:center}
.pairs td:first-child{white-space:nowrap}.pairs td:nth-child(4){background:var(--wash);font-weight:bold}
tr:hover td{background:#f2f8f7}
details{border-bottom:1px solid var(--line);padding:.1em 0}
summary{cursor:pointer;color:var(--green);font-weight:600;padding:.72em .05em}
summary::marker{font-size:.84em}details[open] summary{color:var(--brown)}
summary:focus-visible,button:focus-visible,select:focus-visible{outline:2px solid #c15942}
img,svg.graph{display:block;width:100%;max-width:1050px;height:auto;margin:auto}
img[alt^="Совместная"]{max-width:720px}
.stats{display:grid;grid-template-columns:repeat(4,1fr);margin:1.6em 0 .45em;padding:1.2em 0;border-block:1px solid var(--line);gap:10px}
.stats b{display:block;font:2.1em/1.1 Georgia,serif;color:var(--green);margin-bottom:.2em}
.stats div{font-size:.91em;color:#435766}
.bar{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:.9em 0 0}
button,select{cursor:pointer;color:var(--green);background:white;border:1px solid #8aafa9;border-radius:6px;padding:.65em .8em;font:600 .88em system-ui}
button[aria-pressed=true]{color:white;background:var(--green)}
#focus{margin-left:auto}#brief{background:var(--wash);padding:.85em 1em;font-size:.91em;border-radius:5px;margin-top:1em}
.graph g{cursor:pointer}.graph line{pointer-events:none}
.graph text{fill:white;font:italic bold 19px Georgia,serif;text-anchor:middle}
.graph rect,.graph circle{stroke:white;stroke-width:1.45}
.graph g.active rect,.graph g.active circle,.graph g:hover rect,.graph g:hover circle,.graph g:focus rect{stroke:#172f47;stroke-width:3}
.graph .faint{opacity:.07}.graph line.faint{opacity:.04}.graph line.chosen{opacity:.98;stroke-width:2.8}
.js .network:not(.visible){display:none}
.js .network h3{margin:.75em 0 0;font:600 .86em/1.48 system-ui;color:#445b69}
.aux{display:none}.js .aux{display:flex}.js #brief{display:block}
.local summary{font-family:Georgia,serif;font-size:1.13em;font-weight:500}.tag{font:normal .72em system-ui;color:#506376;float:right}
@media(max-width:680px){article{padding-top:1.4em}body{font-size:16px}.stats{grid-template-columns:1fr 1fr}.bar{gap:7px}#focus{margin-left:0}button,select{font-size:.83em}.tag{float:none;margin-left:10px}summary{font-size:.94em}}
@media print{body{font-size:11pt}article{padding:0}h2,h3,summary{break-after:avoid}svg,img,tr,.stats,figure{break-inside:avoid}a{color:inherit}nav,.bar,#brief,.downloads{display:none!important}.js .network{display:block!important}.graph g,.graph line.chosen{opacity:1}.graph line.faint{opacity:.3}details{break-inside:auto}}
"""
script = """
const D=document, panels=[D.getElementById('main_N15_t043'),D.getElementById('main_N15_knn10')];
let panel=panels[0];
const focusPick=D.getElementById('focus'), brief=D.getElementById('brief');
const q=(p,sel)=>Array.from(p.querySelectorAll(sel));
function render(){
  const word=focusPick.value;
  panels.forEach(p=>{
    p.classList.toggle('visible',p===panel);
    if(p!==panel) q(p,'.active,.faint,.chosen').forEach(x=>x.classList.remove('active','faint','chosen'));
  });
  q(D,'button[data-net]').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.net===panel.id)));
  const selected=q(panel,'g').find(x=>x.dataset.word===word), near=new Set([word]), links=[];
  q(panel,'line').forEach(l=>{
    const a=l.dataset.a,b=l.dataset.b,hit=(word===a||word===b);
    if(hit){let other=word===a?b:a;near.add(other);links.push([other,+l.dataset.w]);}
    l.classList.toggle('faint',!!word&&!hit);l.classList.toggle('chosen',hit);
  });
  const nodes=q(panel,'g');
  nodes.forEach(x=>{
    x.classList.toggle('active',x===selected);
    x.classList.toggle('faint',!!word&&!near.has(x.dataset.word));
  });
  if(!selected){
    brief.textContent='Выберите слово на схеме или в списке. Подсветятся его прямые связи, в том числе с другими группами.';
    return;
  }
  links.sort((a,b)=>b[1]-a[1]);
  const inGroup=nodes.filter(x=>x.dataset.gr===selected.dataset.gr);
  const related=inGroup.filter(x=>x.hasAttribute('tabindex')).map(x=>x.dataset.word).join(', ');
  const strongest=links.slice(0,6).map(([v,w])=>v+' ('+w.toFixed(3).replace('.',',')+')').join(', ');
  brief.textContent=word+'  ·  Частота в модели '+selected.dataset.n+'  ·  Связей '+links.length+'  ·  Группа '+selected.dataset.gr+' ('+inGroup.length+'). Целевые слова группы — '+related+'. Ближайшие в этой сети — '+strongest+'.';
}
q(D,'button[data-net]').forEach(x=>x.addEventListener('click',()=>{panel=D.getElementById(x.dataset.net);render()}));
focusPick.addEventListener('change',render);
q(D,'.graph g').forEach(x=>{
  function choose(){focusPick.value=focusPick.value===x.dataset.word?'':x.dataset.word;render()}
  x.addEventListener('click',choose);
  x.addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();choose()}});
});
D.getElementById('reset').addEventListener('click',()=>{focusPick.value='';render()});
render();D.documentElement.classList.add('js');
"""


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
    return "".join(f"<option {'selected' if w == initial else ''}>{w}</option>" for w in words)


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
        ["N", "Узлы", "Порог", "Рёбра по порогу", "k", "Рёбра k-NN", "Общие рёбра", "Группы¹"],
        out,
        "nums",
    )


def pairs_table():
    out = []
    for p in sorted(pc, key=lambda p: -float(p["cosine"])):
        out.append([f"<i>{p['a']} – {p['b']}</i>", comma(p["cosine"])] + [p[k] for k in PRIMARY])
    return table(["Пара", "Косинус", "П10", "П15", "П20", "Б10", "Б15", "Б20"], out, "nums pairs")


def contrast():
    cases = [
        "control_N15_t043",
        "main_N15_t043",
        "control_N15_t045",
        "main_N15_t045",
        "control_N15_knn10",
        "main_N15_knn10",
    ]
    pairs = [
        ("imperium", "impero"),
        ("gubernatio", "administratio"),
        ("impero", "rego"),
        ("rego", "gubernatio"),
        ("impero", "dominor"),
        ("imperium", "dominatio"),
        ("potestas", "principatus"),
    ]
    return table(
        ["Пара", "12 · 0,43", "20 · 0,43", "12 · 0,45", "20 · 0,45*", "12 · k = 10", "20 · k = 10"],
        [["<i>" + " – ".join(p) + "</i>"] + [wide[p][c] for c in cases] for p in pairs],
        "nums",
    )


def controls():
    return table(
        ["Проверка", "Узлы", "Рёбра", "Группы", "Q", "Повторов²"],
        [
            [labels[c], r["nodes"], r["edges"], r["groups"], comma(r["Q"]), r["medoid_repeats"]]
            for c, r in sm.items()
        ],
        "nums",
    )


def matrices():
    return "".join(
        sub(labels[c], picture("matrix_" + c, "Совместная принадлежность для " + labels[c]))
        for c in PRIMARY
    )


def blocks():
    rec = {(r["case"], r["block"]): r["together"] for r in read("blocks")}
    result = []
    for c in [
        "main_N15_t043",
        "main_N15_t043_omit_servio",
        "main_N15_t043_omit_seruio",
        "main_N15_knn10",
        "main_N15_knn10_omit_servio",
        "main_N15_knn10_omit_seruio",
    ]:
        result.append(
            [labels[c], rec[c, "obedience"], rec[c, "with_seruitus"], rec[c, "with_subdo"]]
        )
    return table(["Серия", "Базовая группа", "С seruitus", "С seruitus и subdo"], result, "nums")


def downloads():
    return " &nbsp; ".join(
        textfile(k, v)
        for k, v in [
            ("pair_comparison", "Сравнение пар"),
            ("summary", "Сводка"),
            ("blocks", "Наборы слов"),
            ("article_pairs", "Пары для статьи"),
            ("providence_pairs", "Лексика управления"),
            ("lexicon_revision", "Словники из 19 и 20 лемм"),
            ("additional_500", "Дополнительные запуски"),
        ]
    )


assert [wide["seruitus", "seruitium"][k] for k in PRIMARY] == ["10", "2", "0", "1", "0", "7"]
assert (
    list(sm)[:6] == PRIMARY
    and sm["main_N15_t043"]["edges"] == "1216"
    and sm["main_N15_knn10"]["common_with_threshold"] == "964"
)
assert (
    sm["main_N15_t043"]["medoid_repeats"] == "10" and sm["main_N15_knn10"]["medoid_repeats"] == "30"
)
style += """
.picker{border-block:1px solid #c2d5d5;background:#f4f8f7;padding:14px 18px 10px;margin:12px 0}
#pairBox{display:none}.js #pairBox{display:block}
#pairText{font-size:.94em;margin-top:1em}.bar label{font-size:.93em}
.six{display:grid;grid-template-columns:repeat(6,1fr);gap:5px;margin:14px 0}
.six div{padding:10px 0;text-align:center;border-radius:4px;font-size:.81em}
.six b{font:2em Georgia,serif;display:block;margin-top:3px}
#allControls{max-height:480px;overflow:auto}#allControls th{position:sticky;top:0}
@media(max-width:670px){.six{grid-template-columns:repeat(3,1fr)}.picker{padding:8px}.graph{min-width:800px}.network{max-width:100%;overflow:auto}}
"""
script += (
    "const values="
    + json.dumps(pc, ensure_ascii=False)
    + "; const titles="
    + json.dumps(labels, ensure_ascii=False)
    + ";"
)
script += """
const left=D.getElementById('left'),right=D.getElementById('right');
function compare(){
 const a=left.value,b=right.value;
 const r=values.find(p=>(p.a===a&&p.b===b)||(p.a===b&&p.b===a));
 const score=D.getElementById('pairText'),six=D.getElementById('six'),full=D.getElementById('controlBody');
 six.replaceChildren(); full.replaceChildren();
 if(!r){score.textContent='Выберите два разных ключа.';return;}
 const ra=a===r.a?r.rank_b_in_a:r.rank_a_in_b, rb=a===r.a?r.rank_a_in_b:r.rank_b_in_a;
 score.textContent='Косинус '+Number(r.cosine).toFixed(4).replace('.',',')+'. В списке '+a+' слово '+b+' занимает место '+ra+'. В списке '+b+' слово '+a+' занимает место '+rb+'.';
 Object.keys(titles).forEach((key,i)=>{
   const val=r[key];
   if(i<6){
     const x=D.createElement('div'),s=D.createElement('b');
     x.style.backgroundColor='hsl(177,41%,'+(96-val*1.50)+'%)'; x.style.color=val>28?'white':'#183847';
     x.textContent=['Порог · 10','Порог · 15','Порог · 20','k-NN · 10','k-NN · 15','k-NN · 20'][i];
     s.textContent=val;x.append(s);six.append(x);
   }
   const tr=full.insertRow();tr.insertCell().textContent=titles[key];tr.insertCell().textContent=val===''?'—':val;
 });
}
left.addEventListener('change',compare);right.addEventListener('change',compare);compare();
"""
content = f"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Лексика власти у Августина</title><style>{style}</style></head>
<body><article>
<header><span class="kicker">Августин Блаженный · Лексика власти · 19 декабря 2026 г.</span>
<h1>Повеление, служение и управление</h1>
<p class="lead">Как соотносятся повеление, повиновение и забота о другом? Какие слова сближают управление людьми и управление сотворённым миром?</p>
<nav><a href="#stability">Шесть сетей</a><a href="#pair">Сравнение пар</a><a href="#graph">Два графа</a><a href="#checks">Проверки</a><a href="#governance">Управление</a><a href="#base">12 и 20 лемм</a><a href="#method">Методика</a></nav>
</header>
<section id="stability"><h2>Что сохраняется при смене сети</h2>
<p>Основной словарь включает 12 лемм контрольной выборки и ещё восемь слов — <i>servio / seruio, oboedio, obtempero, consulo, seruitus, libertas, subdo</i> и <i>seruitium</i>. Векторная модель различает два написания <i>servio</i>. Поэтому 20 лемм представлены 21 ключом. У этих ключей 210 пар.</p>
<p>Каждый столбец рисунка обобщает 50 запусков алгоритма Лейдена. Число в ячейке показывает, сколько раз два слова попали в одно сообщество. N задаёт длину списка соседей каждой цели по всей модели. Для каждого N справа показана вторая сеть на том же наборе узлов. Здесь каждый узел выбирает k соседей внутри этого набора.</p>
{picture("stability", "Совместная принадлежность 20 пар в шести вариантах")}
<div class="callout"><strong>Во всех 300 разбиениях шести сетей <i>impero</i> и <i>obtempero</i> входят в одно сообщество.</strong> Столь же устойчива пара <i>gubernatio – administratio</i>. У <i>rego</i> состав группы меняется в зависимости от того, как выбраны связи.</div>
{overview()}
<p class="note">¹ Число сообществ в медоидах пороговой сети и сети ближайших соседей соответственно. Из всех значений k выбрано то, которое даёт наименьшее расхождение в числе рёбер при данном N.</p>
</section>
<section id="pair"><h2>Любая из 210 пар</h2>
<div id="pairBox" class="picker">
<div class="bar"><label>Первое слово <select id="left">{options(FOCUS, "administratio")}</select></label><label>Второе слово <select id="right">{options(FOCUS, "gubernatio")}</select></label></div>
<div aria-live="polite"><div id="pairText"></div><div class="six" id="six"></div></div>
<p class="note">Число рядом с названием метода означает N. В каждой ячейке показано число совместных попаданий из 50.</p>
<details><summary>Посмотреть все {len(sm)} серий для выбранной пары</summary><div class="scroll" id="allControls"><table class="nums"><thead><tr><th>Вариант</th><th>Из 50</th></tr></thead><tbody id="controlBody"></tbody></table></div><p class="note">Прочерк означает, что хотя бы одного слова нет среди узлов. Ключ, попавший в сеть только как сосед, учитывается. Ноль означает, что оба слова присутствовали, но во всех 50 разбиениях оказывались в разных сообществах.</p></details></div>
{sub("Общая таблица для всех пар", '<p class="note">П — пороговая сеть, Б — сеть ближайших соседей. Число обозначает N.</p>' + pairs_table())}
{sub("Шесть матриц совместной принадлежности", '<p class="note">Порядок и цвет подписей везде соответствуют пороговой сети при N = 15. Цвет ячейки передаёт число запусков, в которых пара вошла в одно сообщество.</p>' + matrices())}
<p class="downloads">{downloads()}</p>
</section>
<section id="graph"><h2>Две сети при N = 15</h2>
<p>Порог 0,43 и выбор десяти ближайших соседей дают соответственно 1 216 и 1 208 связей, из них 964 общие. В пороговой сети выделено семь групп, в альтернативной — шесть. Выберите <i>rego</i> и переключите граф. У этого глагола меняется принадлежность к группе, хотя прямая связь с <i>administratio</i> сохраняется.</p>
<div class="bar aux"><button data-net="main_N15_t043" aria-pressed="true">Порог 0,43</button><button data-net="main_N15_knn10" aria-pressed="false">10 соседей</button>
<select aria-label="Выбрать узел" id="focus"><option value="">Все узлы ({len(lay)})</option><optgroup label="Целевые слова">{options(FOCUS)}</optgroup><optgroup label="Другие ключи">{options([w for w in lay if w not in FOCUS])}</optgroup></select><button id="reset">Сбросить</button></div>
<div class="aux" id="brief" aria-live="polite"></div>
{net("main_N15_t043", "Пороговая сеть · Q = 0,5428 · семь сообществ")}
{net("main_N15_knn10", "Сеть ближайших соседей · Q = 0,5791 · шесть сообществ")}
<p class="note">Цвет обозначает сообщество в медоиде. Для двух рисунков подобраны соответствия по максимальному суммарному пересечению групп. Линии показывают прямые связи. Координаты фиксированы, подписи целей расставлены для читаемости. Расстояния между узлами на рисунке не измеряют косинусного сходства.</p>
<p>Полное разбиение 178 узлов, показанное на первом рисунке, встретилось в 10 запусках из 50. Во второй серии медоид воспроизвёлся 30 раз. Слова <i>potestas</i> и <i>principatus</i> оказывались вместе 50 и 46 раз соответственно.</p>
</section>
<section id="checks"><h2>Что меняют состав словаря и отбор связей</h2>
<h3>Оба написания <i>servio</i></h3>
<p>Сначала проверим, как часто оказываются в одном сообществе <i>impero, oboedio, obtempero</i> и все оставленные написания <i>servio</i>. Затем добавим к этому условию присутствие в той же группе <i>seruitus</i> и, наконец, <i>subdo</i>. Другие слова в группе допускаются.</p>
{blocks()}
<p>Исключённое написание убиралось из словника и из списков соседей, которые пополнялись до 15. Во всех четырёх проверках с одним написанием базовая группа сохраняется в 48–50 разбиениях. При двух написаниях все семь ключей, включая <i>seruitus</i> и <i>subdo</i>, входят в одну группу в 50 разбиениях пороговой сети и в 47 разбиениях сети ближайших соседей.</p>
<h3><i>Seruitus</i> и <i>seruitium</i></h3>
<p>Сходство двух существительных составляет 0,3866. В списке <i>seruitus</i> ключ <i>seruitium</i> занимает 43-е место, в обратном направлении — 225-е. В трёх пороговых сетях они входят в одну группу 10, 2 и 0 раз соответственно, в сетях ближайших соседей — 1, 0 и 7 раз.</p>
<p>При N = 15 в обеих сетях <i>seruitus</i> объединяется с <i>impero</i> во всех 50 запусках, а <i>seruitium</i> — с <i>imperium</i> во всех пятидесяти. При этом прямое сходство с <i>impero</i> выше у <i>seruitium</i> (0,5927 против 0,4171). При пороге 0,43 между <i>seruitus</i> и <i>impero</i> даже нет ребра. Результат зависит от окружения обоих слов.</p>
<p class="note">В словаре модели у <i>seruitium</i> всего 27 употреблений, у <i>seruitus</i> — 544. Частотный фильтр исключал только нецелевые ключи с частотой ниже 20. Надёжность самого вектора <i>seruitium</i> эта проверка не устанавливает.</p>
<h3>Положение <i>libertas</i></h3>
<p>Для <i>libertas</i> ближайший сосед — <i>seruitus</i>, в обратном направлении ранг равен двум. Сходство составляет 0,5460. При N = 15 в пороговой сети <i>libertas</i> объединяется с <i>seruitus</i> 17 раз, с <i>seruitium</i> — 24. В сети ближайших соседей получаем 44 и 6 соответственно. В медоиде пороговой сети <i>libertas</i> находится с <i>imperium</i> и <i>dominatio</i>, хотя это расположение меняется при другом правиле отбора рёбер.</p>
<p>Второй сосед <i>libertas</i> — ключ <i>innato</i> с частотой 13. В дополнительной проверке при N = 15 и пороге 0,43 удаление только этого узла снижает число объединений <i>seruitus – libertas</i> с 17 до 4. При удалении всех 25 редких соседей оно равно 9, при сохранении среди них одного <i>innato</i> — 25. Этот опыт показывает чувствительность разбиения. Для толкования формы нужна сверка с текстами.</p>
<h3>В каких случаях <i>consulo</i> объединяется с <i>impero</i></h3>
<p>При N = 15 сообщество <i>consulo</i> в пороговой сети насчитывает 15 узлов, включая <i>expedio, utilitas, officium</i> и <i>inquiro</i>. Среди исходных слов в эту группу вошло только <i>consulo</i>.</p>
<p>Сходство <i>impero</i> и <i>consulo</i> равно 0,2842. Взаимные ранги — 344 и 702. Совместных попаданий в шести основных сетях нет. При N = 10 выбрано k = 6. В дополнительных проверках с меньшим числом соседей результат меняется.</p>
{table(["Проверка при N = 10", "Узлы", "Рёбра", "impero – consulo"], [[label, sm[c]["nodes"], sm[c]["edges"], wide["impero", "consulo"][c]] for c, label in [("main_N10_knn4", "k = 4"), ("main_N10_knn5", "k = 5"), ("main_N10_knn6", "k = 6"), ("main_N10_knn5_trim_obtemperaris", "k = 5, удалён узел obtemperaris"), ("main_N10_knn5_exclude_obtemperaris", "k = 5, списки пополнены без obtemperaris")]], "nums")}
<p>Все четыре кратчайших пути по числу рёбер между этими словами при N = 10 и k = 5 проходят через <i>obtemperaris</i>. После исключения ключа с пересборкой графа и без неё совместная принадлежность исчезает. При других значениях k могут измениться и сами пути.</p>
</section>
<section id="governance"><h2>Управление и Провидение</h2>
<p>У <i>administratio</i> на первом месте находится <i>administro</i>, на втором — <i>gubernatio</i>. У <i>rego</i> за <i>administro</i> следует <i>subdo</i>. В таблице показано, сколько раз из 50 обе леммы оказались в одной группе. Столбцы П относятся к пороговым сетям, Б — к сетям ближайших соседей. Число обозначает N.</p>
{table(["Пара", "Косинус", "П10", "П15", "П20", "Б10", "Б15", "Б20"], [[f"<i>{r['a']} – {r['b']}</i>", comma(r["cosine"])] + [r[k] for k in PRIMARY] for r in read("providence_pairs")], "nums")}
<h3>Роль соседей <i>administratio</i></h3>
<p>В прежней выборке из 19 лемм <i>administratio</i> присутствует как сосед <i>rego</i> и <i>gubernatio</i>. Отбор соседей самого <i>administratio</i> добавляет семь узлов при N = 15. Для проверки влияния этих узлов выполнено ещё 500 разбиений каждого графа с другими начальными значениями. Ниже приведены только эти дополнительные запуски.</p>
{table(["Леммы", "Метод", "rego – gubernatio", "rego – impero", "impero – consulo"], [["19" if r["version"] == "before" else "20", "Порог 0,43" if r["case"].endswith("t043") else "k = 10", r["rego_gubernatio"], r["rego_impero"], r["impero_consulo"]] for r in read("additional_500")], "nums")}
<p>В <a href="https://www.augustinus.it/latino/cdd/cdd_19_libro.htm">«О граде Божьем» XIX, 1, 2</a> управление государством упомянуто рядом с ведением человеческих дел. В <a href="https://www.augustinus.it/latino/genesi_lettera/genesi_lettera_04_libro.htm">толковании Книги Бытия IV, 12, 22</a> Бог продолжает управлять тем, что сотворил. Сообщество слов само по себе не указывает, кому приписано действие.</p>
</section>
<section id="base"><h2>Что изменило добавление лексики подчинения</h2>
<p>При N = 15 сравним контрольный и основной словари при одинаковом пороге и при одинаковом k. В заголовках указаны число лемм и значение параметра.</p>
{contrast()}
<p class="note">* При пороге 0,45 в основной сети отделяется <i>onus</i>. Все цели остаются в главной компоненте. Числа отражают совместную принадлежность из 50 запусков.</p>
<p>При пороге 0,43 число совпадений <i>imperium</i> и <i>impero</i> при расширении словника с 12 до 20 лемм падает с 40 до 2. При k = 10 оно сокращается с 33 до 0. При этом <i>consulo</i> отсутствует во всех контрольных сетях, в том числе при N = 20.</p>
</section>
<section id="method"><h2>Методика и границы вывода</h2>
<p>Использованы 9 563 ключа <a href="https://github.com/eehvrangbaek/aug_will_love/tree/a69268c6aaa0e6bf29557959432f8a592e4aa8c3/dat">модели корпуса Августина</a>. Процедура согласована с <a href="https://github.com/alexeyvkuznetsov/aquinas-power-lexicon">исследованием лексики власти у Фомы Аквинского</a>. После объединения списков без повторов косинусы вычислены для всех пар. Порог связности выбирался на сетке от 0,30 до 0,80 с шагом 0,01. Для k-NN достаточно выбора в одну сторону. Вес ребра равен косинусу.</p>
<p>Для каждой из {len(sm)} серий выполнено 50 запусков Лейдена с оптимизацией взвешенной модулярности, seed от 0 до 49 и двумя итерациями. Для каждой пары узлов учитывалось, совпало ли в двух разбиениях решение об отнесении их к одной группе. Медоид — разбиение с наименьшей средней долей расхождений по всем парам. При равенстве выбиралась модулярность ближе к медиане, затем меньший seed.</p>
{sub(f"Параметры всех {len(sm)} серий", controls() + '<p class="note">² Сколько раз за серию воспроизведено полное разбиение медоида, включая сам выбранный запуск. При N = 20 и пороге 0,43 отделяется diffidentia. При N = 15 от основной сети отделяется onus при порогах 0,44 и 0,45, а от контрольной при 0,46 отделяется initium.</p>')}
<p>Шесть сетей составляют главное сравнение. Для дополнительных проверок порог или k фиксировались. При исключении редких ключей сохранялись все рёбра между оставшимися узлами. Варианты с <i>obtemperaris</i>, <i>innato</i>, соседними значениями k при N = 10 и сопоставимыми параметрами для двух словарей добавлены по результатам первого просмотра графов.</p>
<div class="callout">Один запуск описывает одно разбиение сети. Числа в таблицах не показывают, сколько раз слова встречаются рядом в текстах. Все варианты получены на одной обученной модели. Для перехода к исторической интерпретации особенно важна проверка употреблений малочастотного <i>seruitium</i> и форм, от которых зависит положение <i>consulo</i> и <i>libertas</i>.</div>
</section></article><script>{script}</script></body></html>"""
out = ROOT / "html/augustine_extended.html"
out.parent.mkdir(exist_ok=True, parents=True)
out.write_text(content, encoding="utf-8")
tmp.cleanup()
print(out.name, out.stat().st_size)

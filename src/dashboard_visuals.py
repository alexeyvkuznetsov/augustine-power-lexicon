"""Оформление из рабочего дашборда. Эти SVG не используются как рисунки статьи."""

import matplotlib as mpl
from .settings import MAIN as FULL

PRIMARY = [
    "main_N10_t048",
    "main_N15_t043",
    "main_N20_t042",
    "main_N10_knn6",
    "main_N15_knn10",
    "main_N20_knn13",
]


def export(fig, folder, name):
    fig.savefig(folder / (name + ".svg"), metadata={"Date": None})
    plt.close(fig)


import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from scipy.optimize import linear_sum_assignment

PALETTE = {
    0: "#76808c",
    1: "#bc512c",
    2: "#3276a7",
    3: "#8b599c",
    4: "#007e77",
    5: "#97701d",
    6: "#527f34",
    7: "#3f4b8c",
}
INK = "#192f42"
ANCHORS = {
    "regnum": (149, 194),
    "regno": (323, 265),
    "imperium": (379, 408),
    "dominatio": (484, 302),
    "principatus": (566, 101),
    "potestas": (733, 134),
    "impero": (813, 472),
    "dominor": (684, 329),
    "rego": (1006, 269),
    "gubernatio": (1170, 159),
    "administratio": (1090, 211),
    "auctoritas": (176, 681),
    "servio": (709, 571),
    "seruio": (840, 601),
    "oboedio": (965, 555),
    "obtempero": (1011, 436),
    "consulo": (635, 762),
    "seruitus": (693, 469),
    "libertas": (521, 540),
    "subdo": (844, 340),
    "seruitium": (470, 462),
}
CENTERS = {
    1: (421, 387),
    2: (137, 164),
    3: (654, 123),
    4: (840, 475),
    5: (1114, 211),
    6: (201, 701),
    7: (657, 757),
}


def positions(nodes, edges):
    # Фиксируем подписи целей. Остальным узлам задаём слабое притяжение к своей группе.
    names = nodes.word.tolist()
    loc = {w: i for i, w in enumerate(names)}
    mid = np.array([CENTERS[g] for g in nodes.group], float)
    rng = np.random.default_rng(42)
    p = mid + rng.normal(0, 55, mid.shape)
    A = np.zeros((len(p), len(p)))
    for a, b, w in edges[["a", "b", "weight"]].itertuples(index=False, name=None):
        i, j = loc[a], loc[b]
        A[i, j] = A[j, i] = w * (1 if nodes.group.iloc[i] == nodes.group.iloc[j] else 0.15)
    for w, xy in ANCHORS.items():
        p[loc[w]] = xy
    fixed = [loc[w] for w in ANCHORS]
    for step in range(540):
        delta = p[:, None] - p[None, :]
        d = np.maximum(0.01, np.linalg.norm(delta, axis=2))
        force = 1850 * np.exp(-d / 100) / d**2 - 0.004 * A * d
        drift = (delta * force[:, :, None]).sum(axis=1) + (mid - p) * 1.5
        # Зоны для подписи и точки каждой цели.
        for w, xy in ANCHORS.items():
            offset = p - np.array(xy)
            r = np.sqrt(
                (offset[:, 0] / (max(54, len(w) * 6.5 + 30))) ** 2 + (offset[:, 1] / 41) ** 2
            )
            drift += offset * np.maximum(0, 1.22 - r[:, None]) * 80
        limit = 9 * (1 - step / 540) + 0.01
        drift[fixed] = 0
        p += drift * limit / np.maximum(np.linalg.norm(drift, axis=1, keepdims=True), limit)
        p = np.clip(p, [25, 20], [1302, 869])
    return {w: tuple(xy) for w, xy in zip(names, p)}


def align(main, other):
    # Привязка цветов двух медоидов по наибольшему суммарному пересечению групп.
    c = pd.crosstab(main, other)
    i, j = linear_sum_assignment(-c.to_numpy())
    return other.map({c.columns[b]: c.index[a] for a, b in zip(i, j)})


HIGHLIGHTS = [
    ("impero", "obtempero"),
    ("impero", "oboedio"),
    ("impero", "servio"),
    ("impero", "seruio"),
    ("impero", "subdo"),
    ("impero", "seruitus"),
    ("impero", "seruitium"),
    ("impero", "consulo"),
    ("impero", "libertas"),
    ("imperium", "seruitium"),
    ("dominatio", "seruitium"),
    ("seruitus", "seruitium"),
    ("seruitus", "libertas"),
    ("libertas", "seruitium"),
    ("gubernatio", "administratio"),
    ("rego", "administratio"),
    ("rego", "gubernatio"),
    ("impero", "rego"),
    ("rego", "subdo"),
    ("potestas", "principatus"),
]


def chart(pairs, out):
    frame = pairs.set_index(["a", "b"])
    mat = frame.loc[HIGHLIGHTS, PRIMARY].to_numpy(dtype=int)
    fig, ax = plt.subplots(figsize=(12.2, 10.1))
    fig.subplots_adjust(left=0.32, right=0.985, top=0.886, bottom=0.02)
    cmap = LinearSegmentedColormap.from_list("sea", ["#edf3f6", "#b8ddd8", "#43918f", "#00464b"])
    ax.imshow(mat, vmin=0, vmax=50, cmap=cmap, aspect="auto")
    ax.set_xticks(
        range(6),
        ["N = 10", "N = 15", "N = 20", "N = 10", "N = 15", "N = 20"],
        fontsize=12,
        color=INK,
    )
    ax.xaxis.tick_top()
    ax.set_yticks(
        range(len(mat)),
        [" – ".join(k) for k in HIGHLIGHTS],
        fontsize=12.4,
        color=INK,
        style="italic",
    )
    ax.tick_params(pad=9, length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    for x in range(1, 6):
        ax.axvline(x - 0.5, color="white", lw=6 if x == 3 else 1.7)
    for y in range(1, len(mat)):
        ax.axhline(y - 0.5, color="white", lw=4 if y in [5, 9, 11, 14] else 1.7)
    for (i, j), val in np.ndenumerate(mat):
        ax.text(
            j,
            i,
            str(val),
            ha="center",
            va="center",
            fontsize=13,
            weight="bold",
            color="white" if val >= 31 else INK,
        )
    for x, title, sub in [
        (0.25, "Порог сходства", "0,48                0,43                0,42"),
        (0.75, "Ближайшие соседи", "k = 6               k = 10               k = 13"),
    ]:
        ax.text(
            x,
            1.108,
            title,
            transform=ax.transAxes,
            ha="center",
            va="center",
            size=14,
            weight="bold",
            color="#005556",
        )
    for j, cap in enumerate(["0,48", "0,43", "0,42", "k = 6", "k = 10", "k = 13"]):
        ax.text(
            (j + 0.5) / 6,
            1.068,
            cap,
            transform=ax.transAxes,
            ha="center",
            va="center",
            size=11,
            color="#466171",
        )
    export(fig, out, "stability")


def matrix(pairs, colors, case, out):
    words = sorted(FULL, key=lambda w: colors[w])
    pos = {w: i for i, w in enumerate(words)}
    m = np.full((len(words), len(words)), np.nan)
    for a, b, v in pairs[["a", "b", case]].itertuples(index=False, name=None):
        i, j = pos[a], pos[b]
        m[i, j] = m[j, i] = v
    fig, ax = plt.subplots(figsize=(11.3, 10.65))
    fig.subplots_adjust(left=0.17, bottom=0.16, right=0.99, top=0.985)
    cmap = LinearSegmentedColormap.from_list("sea", ["#edf3f6", "#b8ddd8", "#43918f", "#00464b"])
    ax.imshow(m, vmin=0, vmax=50, cmap=cmap, aspect="auto")
    ax.set_xticks(
        range(len(words)),
        words,
        rotation=53,
        ha="right",
        rotation_mode="anchor",
        fontsize=11.2,
        style="italic",
    )
    ax.set_yticks(range(len(words)), words, fontsize=11.2, style="italic")
    for ticks in [ax.get_xticklabels(), ax.get_yticklabels()]:
        for w, t in zip(words, ticks):
            t.set_color(PALETTE[colors[w]])
    ax.tick_params(length=0, pad=6)
    for sp in ax.spines.values():
        sp.set_visible(False)
    for i in range(len(words) - 1):
        lw = 3 if colors[words[i]] != colors[words[i + 1]] else 1
        ax.axhline(i + 0.5, color="white", lw=lw)
        ax.axvline(i + 0.5, color="white", lw=lw)
    for (i, j), v in np.ndenumerate(m):
        if i != j:
            ax.text(
                j,
                i,
                str(int(v)),
                ha="center",
                va="center",
                fontsize=10,
                color="white" if v >= 31 else INK if v else "#667986",
                weight="bold" if v > 0 else "normal",
            )
    export(fig, out, "matrix_" + case)


def prepare(folder, out):
    def read(name):
        return pd.read_csv(folder / (name + ".csv"))

    nodes, edges, pairs = map(read, ["nodes", "edges", "pair_comparison"])
    main = nodes[nodes.case == "main_N15_t043"].copy()
    colors = main.set_index("word").group
    pos = positions(main, edges[edges.case == "main_N15_t043"])
    alternative = align(colors, nodes[nodes.case == "main_N15_knn10"].set_index("word").group)
    pd.DataFrame(
        [
            dict(
                word=w,
                x=round(x, 4),
                y=round(y, 4),
                main_N15_t043_color=PALETTE[colors[w]],
                main_N15_knn10_color=PALETTE[alternative[w]],
            )
            for w, (x, y) in pos.items()
        ]
    ).to_csv(
        folder / "dashboard_layout.csv", index=False, encoding="utf-8-sig", lineterminator="\n"
    )
    with mpl.rc_context({"svg.hashsalt": "augustine", "font.family": "DejaVu Sans"}):
        chart(pairs, out)
        for case in PRIMARY:
            matrix(pairs, colors, case, out)

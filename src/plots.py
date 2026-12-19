"""Рисунки статьи. Оформление по 01_main_analysis.ipynb проекта aquinas-power-lexicon
(d6bfce20e3be2e64f565ec8c9b82d1a049010bb7). Координаты влияют только на рисунок.
"""

import io
import textwrap
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
import seaborn as sns
import networkx as nx
from .settings import FIGURES, MAIN as TARGET_TERMS, SEED, REPEATS as N_LEIDEN_RUNS

FIG_DPI = 300  # разрешение сохраняемых PNG
TITLE_SIZE = 16  # заголовки всех рисунков сетей
EDGE_COLOR = "#555555"  # рёбра и контуры обычных узлов
LABEL_COLOR = "#171717"  # подписи узлов
NETWORK_FONT = {"target": 16}  # общая сеть: подписаны только целевые леммы
COMMUNITY_FONT = {"target": 14, "other": 11}  # отдельные сообщества
LOCAL_FONT = {0: 24, 1: 17, 2: 14}  # локальные сети: целевая лемма, 1-й и 2-й уровень
HEATMAP_CMAP = "Greens"  # матрицы совместной принадлежности

sns.set_style("white")
plt.rcParams.update(
    {
        "figure.dpi": 120,
        "font.family": "DejaVu Sans",
        "font.size": 12,
        "axes.titlesize": TITLE_SIZE,
        "axes.labelsize": 13,
        "xtick.labelsize": 11,
        "ytick.labelsize": 11,
        "legend.fontsize": 11,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
    }
)


def show(fig, name, inline=True):
    path = FIGURES / (name + ".png")
    path.parent.mkdir(exist_ok=True, parents=True)
    fig.savefig(path, dpi=FIG_DPI, bbox_inches="tight", pad_inches=0.16, facecolor="white")
    if inline:
        from IPython.display import display, Image

        preview = io.BytesIO()
        fig.savefig(preview, dpi=92, bbox_inches="tight", pad_inches=0.16, facecolor="white")
        display(
            Image(data=preview.getvalue(), width=min(1030, int(fig.get_figwidth() * 85)), alt=name)
        )
    plt.close(fig)


def phrase(number, forms):
    i = (
        2
        if 11 <= number % 100 <= 14
        else (0 if number % 10 == 1 else 1 if 2 <= number % 10 <= 4 else 2)
    )
    return f"{number} {forms[i]}"


def size(graph, inner=False):
    edges = (
        ("внутреннее ребро", "внутренних ребра", "внутренних рёбер")
        if inner
        else ("ребро", "ребра", "рёбер")
    )
    return (
        phrase(len(graph), ("узел", "узла", "узлов"))
        + " · "
        + phrase(graph.number_of_edges(), edges)
    )


def space_labels(ax, pos, labels, markers):
    """Раздвигаем только перекрывающиеся подписи вместе с узлами в координатах холста."""
    ax.margins(0.095, 0.115)
    ax.figure.canvas.draw()
    tr = ax.transData
    nodes = list(pos)
    coords = tr.transform([pos[w] for w in nodes])

    renderer = ax.figure.canvas.get_renderer()
    dim = np.array([labels[w].get_window_extent(renderer).size for w in nodes])
    diam = np.sqrt(np.array(markers))[:, None] * ax.figure.dpi / 72
    boxes = np.maximum(dim + np.array([13, 10]), diam + 4)
    lo = ax.bbox.min + boxes / 2
    hi = ax.bbox.max - boxes / 2
    for _ in range(250):
        moves = 0
        for i in range(len(nodes) - 1):
            delta = coords[i] - coords[i + 1 :]
            gap = (boxes[i] + boxes[i + 1 :]) / 2 - np.abs(delta)
            for k in np.flatnonzero((gap > 0).all(axis=1)):
                d = gap[k].argmin()
                shift = (gap[k, d] + 0.6) * (0.51 if delta[k, d] > 0 else -0.51)
                coords[i, d] += shift
                coords[i + 1 + k, d] -= shift
                moves += 1
        coords = np.clip(coords, lo, hi)
        if not moves:
            break
    for w, xy in zip(nodes, tr.inverted().transform(coords)):
        pos[w] = xy
        labels[w].set_position(xy)
    ax.set_autoscale_on(False)


def place_nodes(ax, pos):
    """Резервируем место для надписи над каждым целевым узлом. Веса сети не меняются."""
    ax.update_datalim(np.array(list(pos.values())))
    ax.margins(0.105, 0.12)
    ax.figure.canvas.draw()
    tr = ax.transData
    nodes = list(pos)
    scale = ax.figure.dpi / 72
    xy = tr.transform([pos[w] for w in nodes]) / scale
    target = np.array([w in TARGET_TERMS for w in nodes])
    # Прямоугольник включает узел и его подпись над центром.
    size = np.array(
        [[max(len(w) * 13.8 + 12, 88), 72] if w in TARGET_TERMS else [17, 17] for w in nodes]
    )
    xy[target, 1] += 13
    lo = ax.bbox.min / scale + size / 2 + 6
    hi = ax.bbox.max / scale - size / 2 - 6
    i, j = np.triu_indices(len(nodes), 1)
    margin = (size[i] + size[j]) / 2
    for _ in range(500):
        delta = xy[i] - xy[j]
        gap = margin - np.abs(delta)
        k = np.where((gap > 0).all(axis=1))[0]
        if len(k) == 0:
            break
        d = np.argmin(gap[k] / margin[k], axis=1)
        shift = (gap[k, d] + 0.6) * np.where(delta[k, d] > 0, 0.39, -0.39)
        steps = np.zeros_like(xy)
        np.add.at(steps, (i[k], d), shift)
        np.add.at(steps, (j[k], d), -shift)
        xy = np.clip(xy + np.clip(steps, -9, 9), lo, hi)
    xy[target, 1] -= 13
    ax.set_autoscale_on(False)
    return dict(zip(nodes, tr.inverted().transform(xy * scale)))


def annotate_targets(ax, graph, pos):
    for w in TARGET_TERMS:
        xy = ax.transData.transform(pos[w]) + [0, ax.figure.dpi / 72 * 28]
        draw_label(
            ax, ax.transData.inverted().transform(xy), w.upper(), NETWORK_FONT["target"], True, 4
        )


def community_colors(membership):
    # Цвета сообществ: одна палитра для всех рисунков пороговых и k-NN сетей.
    groups = sorted(set(membership.values()))
    palette = sns.color_palette("tab10" if len(groups) <= 10 else "tab20", len(groups))
    return {c: palette[i] for i, c in enumerate(groups)}


def orient(positions, anchor):
    # Отражает раскладку так, чтобы указанная лемма оказалась слева внизу:
    # рисунки остаются сопоставимыми между запусками.
    xs = np.array([p[0] for p in positions.values()])
    ys = np.array([p[1] for p in positions.values()])
    x_mid, y_mid = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    fx = 1 if positions[anchor][0] <= x_mid else -1
    fy = 1 if positions[anchor][1] <= y_mid else -1
    return {
        n: ((p[0] - x_mid) * fx + x_mid, (p[1] - y_mid) * fy + y_mid) for n, p in positions.items()
    }


def layout(graph, anchor, k, iterations=500):
    return orient(
        nx.spring_layout(graph, k=k, iterations=iterations, weight="weight", seed=SEED), anchor
    )


def layout_communities(graph, membership, anchor, k=1.2, inter=0.1, iterations=500):
    # Та же раскладка spring_layout, но рёбра между сообществами медоида при раскладке
    # тянут в 1 / inter раз слабее (по умолчанию в 10 раз). Узлы одного сообщества
    # собираются вместе, и рисунок повторяет медоидное разбиение. Рёбра на рисунке
    # и их толщина остаются прежними: ослабление влияет только на положение узлов.
    h = nx.Graph()
    h.add_nodes_from(graph)
    for u, v, d in graph.edges(data=True):
        factor = 1.0 if membership[u] == membership[v] else inter
        h.add_edge(u, v, layout_weight=d["weight"] * factor)
    pos = nx.spring_layout(h, k=k, iterations=iterations, weight="layout_weight", seed=SEED)
    return orient(pos, anchor)


def draw_edges(ax, graph, pos, width, alpha, top=None, extra=None):
    # Толщина и насыщенность ребра растут с косинусным сходством.
    # width и alpha — пары (минимум, прирост); top — сходство, принимаемое за максимум
    # (по умолчанию наибольшее в графе); extra — добавка к толщине для отдельных рёбер.
    weights = [d["weight"] for _, _, d in graph.edges(data=True)]
    if not weights:
        return
    low = min(weights)
    span = max((max(weights) if top is None else top) - low, 1e-6)
    for u, v, d in graph.edges(data=True):
        f = (d["weight"] - low) / span
        ax.plot(
            [pos[u][0], pos[v][0]],
            [pos[u][1], pos[v][1]],
            color=EDGE_COLOR,
            alpha=alpha[0] + alpha[1] * f,
            linewidth=width[0] + width[1] * f + (extra(d) if extra else 0.0),
            zorder=1,
        )


def draw_label(ax, xy, text, size, bold, outline):
    label = ax.text(
        *xy,
        text,
        fontsize=size,
        fontweight="bold" if bold else "normal",
        ha="center",
        va="center",
        zorder=6,
        color=LABEL_COLOR,
    )
    label.set_path_effects([pe.withStroke(linewidth=outline, foreground="white")])
    return label


def finish_network(ax, title):
    ax.set_title(title, fontsize=TITLE_SIZE, pad=16)
    ax.axis("off")


# ---------------------------------------------------------------------------
# Рисунок сети целиком (основная сеть и сеть ближайших соседей)
# ---------------------------------------------------------------------------
def draw_network(graph, membership, title):
    # Подписаны только целевые леммы; функция annotate_targets размещает подписи, не меняя положения узлов.
    # Раскладка повторяет медоидное разбиение: см. layout_communities.
    colors = community_colors(membership)
    pos = layout_communities(graph, membership, TARGET_TERMS[0])
    fig, ax = plt.subplots(figsize=(20, 15))
    # Сжимаем длинные промежутки между группами, чтобы освободить место для подписей.
    center = np.median(list(pos.values()), axis=0)
    pos = {w: np.arcsinh((np.array(p) - center) * 4.0) for w, p in pos.items()}
    pos = place_nodes(ax, pos)
    draw_edges(ax, graph, pos, width=(0.45, 1.20), alpha=(0.15, 0.28), top=1.0)
    for node in graph.nodes:
        target = node in TARGET_TERMS
        ax.scatter(
            *pos[node],
            s=900 if target else 160,
            c=[colors[membership[node]]],
            alpha=0.92,
            zorder=4 if target else 3,
            edgecolors="black" if target else EDGE_COLOR,
            linewidths=2.2 if target else 0.5,
        )
    legend = [
        Line2D(
            [0],
            [0],
            marker="o",
            color="w",
            label=label,
            markerfacecolor="white",
            markeredgecolor="black",
            markeredgewidth=width,
            markersize=size,
        )
        for label, width, size in [("Исходный ключ", 2.2, 18), ("Ближайший сосед", 0.5, 9)]
    ]
    for c in sorted(colors):
        targets = [t for t in TARGET_TERMS if membership[t] == c]
        legend.append(
            mpatches.Patch(
                facecolor=colors[c],
                edgecolor="#333333",
                label=textwrap.fill(
                    f"Сообщество {c}" + (f" ({', '.join(targets)})" if targets else ""),
                    width=37,
                    break_long_words=False,
                ),
            )
        )
    ax.legend(
        handles=legend,
        loc="upper left",
        bbox_to_anchor=(1.0, 1.0),
        framealpha=0.96,
        title="Обозначения",
        title_fontsize=13,
        borderpad=1,
        labelspacing=0.9,
        fontsize=10.5,
    )

    finish_network(ax, title)

    annotate_targets(ax, graph, pos)
    return fig


def overview(net):
    param = f"θ = {net.t:.2f}" if net.t else f"k = {net.k}"
    title = (
        "Сеть косинусного сходства лексики власти и подчинения"
        if net.t
        else "Сеть ближайших соседей лексики власти и подчинения"
    )
    nodes = phrase(len(net.words), ("узел", "узла", "узлов"))
    edges = phrase(len(net.links), ("ребро", "ребра", "рёбер")).replace(
        str(len(net.links)), f"{len(net.links):,}".replace(",", " ")
    )
    return draw_network(
        net.nx_graph(),
        net.med,
        title + "\n" + f"{nodes} · {param} · {edges} · Q = {net.q[net.seed]:.3f}",
    )


def detail(graph, membership, anchor, community=None):
    """У локальных сетей и графов сообществ цвет всегда из основной сети."""
    colors = community_colors(membership)
    local = community is None
    if local:
        pos = layout(graph, anchor, k=1.35, iterations=600)
        title = f"Локальная сеть {anchor.upper()} по схеме 6–4"
    else:
        pos = layout(graph, anchor, k=1.6 if len(graph) <= 25 else 1.2)
        targets = [t for t in TARGET_TERMS if t in graph]
        title = f"Сообщество {community} · {', '.join(targets)}"
    fig, ax = plt.subplots(figsize=(15, 11))
    labels = {}
    markers = []
    for w in graph:
        target = w in TARGET_TERMS
        if local:
            level = graph.nodes[w]["level"]
            radius = {0: 4200, 1: 2400, 2: 1000}[level]
            size_text = LOCAL_FONT[level]
            big, bold = level == 0, level <= 1
        else:
            radius = 1900 if target else 260 + 22 * graph.degree[w]
            size_text = COMMUNITY_FONT["target" if target else "other"]
            big = bold = target
        markers.append(radius)
        labels[w] = draw_label(
            ax, pos[w], w.upper() if big else w, size_text, bold, 3 if bold else 2
        )
    finish_network(ax, title + "\n" + size(graph, not local))
    ax.update_datalim(np.array(list(pos.values())))
    space_labels(ax, pos, labels, markers)
    if local:
        draw_edges(
            ax,
            graph,
            pos,
            width=(0.8, 2.2),
            alpha=(0.35, 0.55),
            extra=lambda d: 0.8 if d["relation"] == "first" else 0.0,
        )
    else:
        draw_edges(ax, graph, pos, width=(0.8, 2.5), alpha=(0.35, 0.50))
    for w, radius in zip(graph, markers):
        big = w == anchor if local else w in TARGET_TERMS
        ax.scatter(
            *pos[w],
            s=radius,
            c=[colors.get(membership.get(w), "#c6c9cd")],
            alpha=0.92,
            zorder=3,
            edgecolors="black" if big else EDGE_COLOR,
            linewidths=2.2 if big else 1.0 if local else 0.6,
        )
    return fig


def groups(net):
    graph = net.nx_graph()
    for c in sorted(set(net.med.values())):
        # Сохраняем порядок вершин исходного графа независимо от хеширования строк.
        sub = nx.Graph()
        sub.add_nodes_from(w for w in net.words if net.med[w] == c)
        sub.add_weighted_edges_from(
            (a, b, v) for (a, b), v in net.links.items() if a in sub and b in sub
        )
        anchor = next(
            (t for t in TARGET_TERMS if t in sub), max(sub.degree, key=lambda item: item[1])[0]
        )
        yield f"communities/community_{c}_{anchor}", detail(sub, net.med, anchor, c)


def distribution(stats, hist):
    mean_sim, p95, p99 = stats["mean"], stats["p95"], stats["p99"]

    fig, ax = plt.subplots(figsize=(12, 7))
    ax.bar(
        hist.left,
        hist.density,
        width=hist.right - hist.left,
        align="edge",
        color="#9ecae1",
        edgecolor="white",
        linewidth=0.25,
    )
    ax.axvline(mean_sim, color="#1d3557", linewidth=2.5, label=f"Среднее = {mean_sim:.3f}")
    ax.axvline(
        p95, color="#2a9d8f", linewidth=2, linestyle="--", label=f"95-й перцентиль = {p95:.3f}"
    )
    ax.axvline(
        p99, color="#e63946", linewidth=2, linestyle=":", label=f"99-й перцентиль = {p99:.3f}"
    )
    ax.set_xlabel("Косинусное сходство")
    ax.set_ylabel("Плотность")
    ax.set_title("Распределение косинусного сходства\nвсех пар ключей модели Августина", pad=15)
    ax.grid(True, linestyle="--", alpha=0.25)
    ax.legend(frameon=False)
    ax.set_xlim(stats["p001"], stats["p999"])
    return fig


def threshold(net, stats):
    import pandas as pd

    scan = pd.DataFrame(net.scan).rename(
        columns={
            "threshold": "Порог",
            "edges": "Рёбер",
            "fraction": "Доля лемм в крупнейшей компоненте",
        }
    )
    THRESHOLD = net.t
    THRESHOLD_GRID = scan["Порог"].tolist()
    p99 = stats["p99"]
    fig, ax1 = plt.subplots(figsize=(14, 8))
    ax2 = ax1.twinx()
    ax1.axvspan(THRESHOLD_GRID[0], THRESHOLD, color="#2a9d8f", alpha=0.10)
    ax1.plot(
        scan["Порог"],
        scan["Рёбер"],
        color="#1d3557",
        marker="o",
        markersize=3,
        linewidth=2.3,
        label="Число рёбер",
    )
    ax2.plot(
        scan["Порог"],
        scan["Доля лемм в крупнейшей компоненте"],
        color="#e76f51",
        linestyle="-.",
        linewidth=3,
        label="Доля узлов в крупнейшей компоненте",
    )
    ax1.axvline(
        THRESHOLD, color="#e63946", linewidth=2.8, label=f"Выбранный порог = {THRESHOLD:.2f}"
    )
    ax1.axvline(
        p99, color="#6a4c93", linestyle=":", linewidth=2.0, label=f"99-й перцентиль = {p99:.3f}"
    )
    ax1.set_xlabel("Порог косинусного сходства")
    ax1.set_ylabel("Число рёбер", color="#1d3557")
    ax2.set_ylabel("Доля узлов в крупнейшей компоненте", color="#e76f51")
    ax2.set_ylim(-0.03, 1.05)
    ax1.grid(True, linestyle="--", alpha=0.3)
    ax1.set_title("Выбор порога по сохранению связности сети", pad=15)
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    fig.legend(
        h1 + h2, l1 + l2, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.08)
    )
    return fig


def similarity(matrix, net, stats):
    mean_sim = stats["mean"]
    order = matrix.index
    membership = net.med
    boundaries = [
        i for i in range(1, len(order)) if membership[order[i]] != membership[order[i - 1]]
    ]
    fig, ax = plt.subplots(figsize=(14, 12))
    sns.heatmap(
        matrix,
        cmap="RdBu_r",
        center=mean_sim,
        vmin=-0.2,
        vmax=1.0,
        annot=True,
        fmt=".2f",
        annot_kws={"size": 9},
        linewidths=0.5,
        linecolor="white",
        square=True,
        cbar_kws={"label": "Косинусное сходство (центр шкалы — среднее по модели)", "shrink": 0.8},
        ax=ax,
    )
    for boundary in boundaries:
        ax.axhline(boundary, color="black", linewidth=2)
        ax.axvline(boundary, color="black", linewidth=2)
    ax.set_title("Косинусное сходство исходных ключей", pad=15)
    ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha="right")
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
    return fig


def draw_co_membership(counts, order, title, ax=None, colorbar=True):
    # Число запусков из N_LEIDEN_RUNS, в которых две целевые леммы оказались в одном сообществе.
    fig = None
    if ax is None:
        fig, ax = plt.subplots(figsize=(13, 11))
    sns.heatmap(
        counts.loc[order, order],
        cmap=HEATMAP_CMAP,
        vmin=0,
        vmax=N_LEIDEN_RUNS,
        annot=True,
        fmt="d",
        annot_kws={"size": 9},
        linewidths=0.4,
        linecolor="white",
        square=True,
        cbar=colorbar,
        cbar_kws={"label": f"Запусков из {N_LEIDEN_RUNS}", "shrink": 0.8},
        ax=ax,
    )
    ax.set_title(title, pad=15)
    ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha="right")
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
    return fig

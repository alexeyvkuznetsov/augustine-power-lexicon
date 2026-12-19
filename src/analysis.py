"""Чтение модели Августина и отбор ближайших соседей."""

from hashlib import sha256
from pathlib import Path
import io
import os
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
import pickle
import numpy as np

HASH = {
    "word2vec.model": "a3a336148d8dbfa53778c3ea911aa285797b7e3902acba35edde98bedf6ea105"
}
ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models/word2vec.model"
COMMIT = "a69268c6aaa0e6bf29557959432f8a592e4aa8c3"
URL = f"https://raw.githubusercontent.com/eehvrangbaek/aug_will_love/{COMMIT}/dat/word2vec.model"


def verified(path, name):
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != HASH[name]:
        raise ValueError(
            f"Контрольная сумма {path} не совпала. Проверьте версию модели. "
            "Существующий файл оставлен без изменений."
        )
    return raw


def ensure_model(path=None):
    """Сначала ищем файл на диске. Явно заданный путь предназначен только для чтения."""
    chosen = path or os.environ.get("AUGUSTINE_MODEL")
    target = Path(chosen).expanduser() if chosen else MODEL
    if target.is_file():
        return target
    if chosen:
        raise FileNotFoundError(f"Модель не найдена по заданному пути {target}")
    if target.exists() or target.is_symlink():
        raise FileExistsError(
            f"Путь к модели {target} занят. Проверьте содержимое папки."
        )
    target.parent.mkdir(exist_ok=True, parents=True)
    print(
        "Первый запуск. Загружаем models/word2vec.model из репозитория разработчиков.",
        flush=True,
    )
    try:
        with urlopen(URL, timeout=60) as response:
            data = response.read()
    except OSError as exc:
        raise RuntimeError(
            f"Не удалось загрузить модель. Проверьте подключение или поместите файл в {target}."
        ) from exc
    if sha256(data).hexdigest() != HASH[MODEL.name]:
        raise ValueError("Получена иная версия модели. Файл не сохранён.")
    # Закрываем временный файл перед переименованием, в том числе в Windows.
    with NamedTemporaryFile(dir=target.parent, suffix=".part", delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(data)
        try:
            if os.name == "nt":
                temp.rename(target)
            else:
                os.link(temp, target)
        except FileExistsError:
            # Параллельный запуск успел записать файл. Его проверит model().
            pass
    finally:
        temp.unlink(missing_ok=True)
    return target


def load(path=None):
    """Чтение каждой локальной копии начинается со сверки SHA-256."""
    return Neighbors(*model(ensure_model(path)))


# %% Извлечение векторов из опубликованного файла Gensim 3
class Record:
    def __init__(self, *args):
        pass


class ModelReader(pickle.Unpickler):
    """Только для указанной выше версии файла, после проверки его SHA-256."""

    def find_class(self, module, name):
        if module.startswith("gensim.") or module == "numpy.random._pickle":
            return Record
        if (module, name) in {
            ("numpy", "dtype"),
            ("numpy", "ndarray"),
            ("numpy.core.multiarray", "_reconstruct"),
            ("_codecs", "encode"),
            ("__builtin__", "long"),
            ("__builtin__", "hash"),
            ("collections", "defaultdict"),
        }:
            return super().find_class(module, name)
        raise pickle.UnpicklingError((module, name))


def model(path):
    obj = ModelReader(io.BytesIO(verified(path, "word2vec.model"))).load()
    w = obj.wv
    vocab = list(w.index2word)
    counts = {s: int(w.vocab[s].count) for s in vocab}
    assert all(w.vocab[s].index == i for i, s in enumerate(vocab))
    x = w.vectors.astype(np.float64)
    assert (
        x.shape == (9563, 50) and len(counts) == len(x) and min(counts.values()) == 10
    )
    assert np.isfinite(x).all() and np.all(np.linalg.norm(x, axis=1) > 0)
    return vocab, counts, x / np.linalg.norm(x, axis=1, keepdims=True)


class Neighbors:
    def __init__(self, keys, counts, x):
        self.keys, self.counts, self.x = keys, counts, x
        self.idx = {w: i for i, w in enumerate(keys)}
        self.orders = {}
        self.ranks = {}

    def sim(self, a, b):
        return float(self.x[self.idx[a]] @ self.x[self.idx[b]])

    def order(self, key):
        if key not in self.orders:
            i = self.idx[key]
            # При равном сходстве берём исходный порядок ключей файла.
            order = np.argsort(-(self.x @ self.x[i]), kind="stable")
            order = order[order != i]
            ranks = np.zeros(len(self.keys), dtype=int)
            ranks[order] = np.arange(1, len(self.keys))
            self.ranks[key] = ranks
            self.orders[key] = [self.keys[j] for j in order]
        return self.orders[key]

    def rank(self, a, b):
        self.order(a)
        return int(self.ranks[a][self.idx[b]])

    def top(self, a, n=15, exclude=()):
        seq = self.order(a)
        if not exclude:
            return seq[:n]
        return [s for s in seq[: n + len(exclude)] if s not in exclude][:n]

    def nodes(self, terms, n=15, exclude=()):
        return sorted(set(terms).union(*(self.top(a, n, exclude) for a in terms)))

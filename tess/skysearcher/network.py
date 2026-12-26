"""Küçük derin öğrenme ağı: bulunan aday gezegene mi benziyor, yoksa çift yıldıza veya gürültüye mi?

Ağ, `views.py` görünüşlerine bakan küçük bir evrişimli sinir ağıdır (CNN). Eğitim `train.py` içinde PyTorch ile bir kez yapılır ve
ağırlıklar `data/network.npz` dosyasına yazılır. Kullanırken PyTorch gerekmez: aşağıdaki hesap yalnızca numpy ister. Aynı biçimde
farklı başlangıçlarla eğitilmiş birkaç ağın ortalaması alınır.

Cevap ln(gezegen değil / gezegen): 0 kararsız, 2 yaklaşık sekizde bir olasılıkla gezegen demektir. Bu oran eğitim setinin
karışımına göredir (gezegen, çift yıldız ve gürültü eşit ağırlıkta), gökyüzündeki gerçek oran değildir.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import native
from .lightcurve import without
from .views import views

WEIGHTS = Path(__file__).resolve().parent.parent / "data" / "network.npz"
LIMIT = 1.0  # şüphesi bunu geçen aday gezegen sayılmaz


def _convolve(x, kernel, bias):
    """(kanal, uzunluk) girdisinde aynı uzunlukta evrişim ve ardından ReLU."""
    half = kernel.shape[-1] // 2
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(x, ((0, 0), (half, half))), kernel.shape[-1], axis=1)
    return np.maximum(np.einsum("clk,ock->ol", windows, kernel) + bias[:, None], 0)


def _pool(x, size):
    """Her `size` komşudan en büyüğü."""
    usable = x.shape[1] // size * size
    return x[:, :usable].reshape(len(x), -1, size).max(2)


def _dense(x, w, name):
    return np.maximum(w[name + ".weight"] @ x + w[name + ".bias"], 0)


def _forward(w, close, wide, numbers):
    def conv(x, name):
        return _convolve(x, w[name + ".weight"], w[name + ".bias"])

    parts = []
    for view in close:  # beş yakın görünüş aynı katmanlardan geçer
        x = _pool(conv(conv(view, "close1"), "close2"), 2)
        parts.append(_dense(_pool(conv(x, "close3"), 2).ravel(), w, "close4"))
    x = _pool(conv(wide, "wide1"), 4)
    parts.append(_dense(_pool(conv(x, "wide2"), 4).ravel(), w, "wide3"))
    parts.append((numbers - w["mean"]) / w["scale"])
    x = _dense(_dense(np.concatenate(parts), w, "join1"), w, "join2")
    return float((w["join3.weight"] @ x + w["join3.bias"])[0])


@lru_cache
def _networks(path):
    with np.load(path) as saved:
        columns = {name: saved[name] for name in saved.files}
    count = len(columns["mean"])  # her dizinin ilk ekseni ağın numarası
    return [{name: values[i] for name, values in columns.items()} for i in range(count)]


def doubt(lc, candidate, star, path=WEIGHTS):
    """ln(gezegen değil / gezegen). Artı değer çift yıldıza veya gürültüye, eksi değer gezegene işaret eder."""
    away = (lc.time - candidate.t0 + candidate.period / 2) % candidate.period - candidate.period / 2
    if not (np.abs(away) <= candidate.duration / 2).any():
        return np.nan  # bütün transitleri başka bir gezegeninkilerle birlikte atılmış
    seen = views(lc, candidate, star)
    return float(np.mean([_forward(w, *seen) for w in _networks(path)]))


def judged(lc, star, candidates):
    """Bir yıldızın adaylarına ağın şüphesini yazar. Adaya bakılırken yıldızın daha güçlü adaylarının transitleri atılır.

    Periyodu adayınkinin basit bir katı olanlar atılmaz: onlar çift yıldızın öteki tutulması olabilir.
    """
    for c in candidates:
        others = [
            o for o in candidates
            if o.score > c.score and all(abs(c.period * r / o.period - 1) > 0.01 for r in (1, 2, 3, 1 / 2, 1 / 3))
        ]
        c.doubt = doubt(without(lc, others) if others else lc, c, star)
    return candidates


def search(lc, star):
    """Aramanın adaylarından ağın gezegene benzettikleri. Sınavda bütün yöntem böyle ölçülür."""
    return [c for c in judged(lc, star, native.light(lc, star)) if c.doubt <= LIMIT]

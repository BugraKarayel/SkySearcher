"""Küçük derin öğrenme ağı: bulunan aday gezegene mi, çift yıldıza mı, gürültüye mi benziyor?

Ağ, `views.py` görünüşlerine bakan küçük bir evrişimli sinir ağıdır (CNN). Eğitim `train.py` içinde PyTorch ile bir kez yapılır ve
ağırlıklar `data/network.npz` dosyasına yazılır. Kullanırken PyTorch gerekmez: aşağıdaki hesap yalnızca numpy ister. Aynı biçimde
farklı başlangıçlarla eğitilmiş birkaç ağın ortalaması alınır.

Ağ iki soruya ayrı cevap verir, çünkü ikisinin kanıtı farklı yerdedir:

  binary : ln(çift yıldız / gezegen). Aramanın puanı burada işe yaramaz, güçlü bir sinyal de çift yıldızdan gelebilir.
           Bu yüzden kendi sınırı vardır (BINARY_LIMIT).
  noise  : ln(gürültü / gezegen). Aramanın puanı da aynı soruya bakar. İkisi tek sayıda birleşir: kanıt = puan - noise (EVIDENCE_LIMIT).
           Böylece biçimi çok düzgün olan zayıf bir sinyal geçebilir, puanı sınırda ve biçimi bozuk olan geçemez.

Sayılar (`views.NUMBERS`) ağa iki biçimde girer: ölçeklenmiş hâlleriyle ve kutulara bölünmüş olarak (arXiv:2203.05556). Bir sayının geçtiği
her kutu 1, içinde bulunduğu kutu 0 ile 1 arasında, sonrakiler 0 olur. Böylece ağ bir sayının değişik aralıklarına ayrı ayrı bakabilir.

Sıfır kararsızlık demektir, 2 yaklaşık sekizde bir olasılıkla gezegen. Oranlar eğitim setinin karışımına göredir (üç tür eşit
ağırlıkta), gökyüzündeki gerçek oranlar değildir.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import native
from .lightcurve import without
from .views import views

WEIGHTS = Path(__file__).resolve().parent.parent / "data" / "network.npz"
ANSWERS = ("planet", "binary", "noise")  # ağın üç çıkışı, bu sırayla
SCORE_LIMIT = 8.5  # aramanın puanı en az bu olmalı, ağ bundan zayıf sinyallerle eğitilmedi
EVIDENCE_LIMIT = 9.1  # puan - noise bunu geçmeli. İki sınırı birlikte `limit` yıldızlarının gezegensiz eğrilerinin %1,0'ı geçiyor
BINARY_LIMIT = 0.7  # binary bunu geçerse aday gezegen sayılmaz
SIBLING = 3.0  # ln 20. Gezegeni olan yıldızdaki sinyal yaklaşık 20 kat daha çok gezegendir (arXiv:2103.12538), sınır bu kadar gevşer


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
    full = np.clip((numbers[:, None] - w["low"]) / w["step"], 0, 1)  # her sayının kutuları
    parts.append(np.maximum(np.einsum("kb,kbd->kd", full, w["box1"]) + w["box0"], 0).ravel())
    x = _dense(_dense(np.concatenate(parts), w, "join1"), w, "join2")
    return w["join3.weight"] @ x + w["join3.bias"]


@lru_cache
def _networks(path):
    with np.load(path) as saved:
        columns = {name: saved[name] for name in saved.files}
    count = len(columns["mean"])  # her dizinin ilk ekseni ağın numarası
    return [{name: values[i] for name, values in columns.items()} for i in range(count)]


def ask(lc, candidate, star, path=WEIGHTS):
    """(binary, noise): çift yıldızın ve gürültünün gezegene oranının logaritması. Eksi değerler gezegene işaret eder."""
    away = (lc.time - candidate.t0 + candidate.period / 2) % candidate.period - candidate.period / 2
    if not (np.abs(away) <= candidate.duration / 2).any():
        return np.nan, np.nan  # bütün transitleri başka bir gezegeninkilerle birlikte atılmış
    seen = views(lc, candidate, star)
    planet, binary, noise = np.mean([_forward(w, *seen) for w in _networks(path)], 0)
    return float(binary - planet), float(noise - planet)


def judged(lc, star, candidates):
    """Bir yıldızın adaylarına ağın cevaplarını yazar. Adaya bakılırken yıldızın daha güçlü adaylarının transitleri atılır.

    Puanı SCORE_LIMIT'in altında kalan adaylara bakılmaz, cevapları boş kalır. Periyodu adayınkinin basit bir
    katı olanların transitleri atılmaz: onlar çift yıldızın öteki tutulması olabilir.
    """
    for c in candidates:
        if c.score <= SCORE_LIMIT:
            continue
        others = [
            o for o in candidates
            if o.score > c.score and all(abs(c.period * r / o.period - 1) > 0.01 for r in (1, 2, 3, 1 / 2, 1 / 3))
        ]
        c.binary, c.noise = ask(without(lc, others) if others else lc, c, star)
    return candidates


def accepted(c, siblings=0, elsewhere=0.0, evidence=EVIDENCE_LIMIT):
    """Aday gezegene benziyor mu? `c`: score, binary ve noise alanları olan aday veya tablo.

    `siblings`: yıldızın bilinen öteki gezegenlerinin sayısı. `elsewhere`: ışığın azaldığı yerin bir komşuya ne kadar uyduğu
    (`neighbours.py`). Arama bunları bilmez, yalnızca adayı tek tek inceleyen `vet.py` ve `real.py` verir.
    `evidence`: kanıt sınırı, `hosts.py` kendininkini verir.
    """
    limit = BINARY_LIMIT + SIBLING * (siblings > 0)
    return (c.score > SCORE_LIMIT) & (c.score - c.noise > evidence) & (c.binary + elsewhere <= limit)


def search(lc, star):
    """Aramanın adaylarından ağın gezegene benzettikleri. Sınavda bütün yöntem böyle ölçülür."""
    return [c for c in judged(lc, star, native.light(lc, star)) if accepted(c)]


search.fixed_limits = True  # sınırlar yukarıda sabit, evaluate.py ikinci bir eşik koymaz

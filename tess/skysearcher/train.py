"""Ağı eğitir. Yalnızca ağı yenilemek isteyen çalıştırır, taramada kullanmak için gerekmez.

    pip install torch
    python -m skysearcher.train --make 86000 --out egitim.npz              # örnekleri üretir (4 çekirdekte yaklaşık 2 saat)
    python -m skysearcher.train --make 7000 --splits dev tune --part b --seed 201 --out ayar.npz
    python -m skysearcher.train --fit egitim.npz --check ayar.npz          # ağları eğitir (4 dakika), data/network.npz yazar

Her örnek gerçek bir yıldızın ham eğrisine eklenir, temizlenir ve aranır. Ağa ancak aramanın bulduğu aday, aramanın verdiği
periyot ve süreyle gösterilir. Böylece ağ, kullanıldığı yerde göreceği şeyi görür. Eğitim yıldızları eski sınavların yıldızlarıdır.
"""
import argparse
import os
import time
from multiprocessing import get_context

import numpy as np

from . import binaries, native, shapes
from .cases import load_raw, load_tables, scramble
from .network import ANSWERS, WEIGHTS
from .views import views

TRAINING = ("test", "final", "final2", "final3")  # örneklerin eklendiği yıldızlar, `limit` ve sonraki sınavlar bilerek dışarıda
LOWEST = 8.5  # tarama eşiğinin (9,0) altındaki adaylar da örnektir, sayıları çoktur ve daha zordur
MIX = ("planet", "target", "noise", "planet", "blend", "planet", "shape", "planet", "short", "noise", "planet", "blend", "planet", "shape")
SHARE = dict(planet=1.0, target=0.27, blend=0.33, short=0.10, shape=0.30, noise=1.0)  # türlerin eğitimdeki ağırlığı
NETWORKS, EPOCHS, BATCH, RATE = 4, 16, 512, 2e-3
BOXES = 16  # her sayının kaç kutuya bölündüğü


def answers(kind):
    """Örneklerin doğru cevabı, `network.ANSWERS` içindeki sırayla: gezegen 0, çift yıldız 1, gürültü 2."""
    return np.select([kind == "planet", kind == "noise"], [0, 2], 1)


def example(job):
    """Bir örnek: (yakın görünüşler, geniş görünüş, sayılar, tür, puan). Arama bulamazsa None."""
    star, kind, seed, known = job
    raw, rng = load_raw(star["tic"]), np.random.default_rng([seed, int(star["tic"])])
    if kind == "noise":  # yıldızın kendi parçaları karıştırılır: gezegen kalmaz, gürültünün karakteri kalır
        lc = scramble(native.clean(raw), rng)
        best = max(native.light(lc, star), key=lambda c: c.score, default=None)
        return (*views(lc, best, star), kind, best.score) if best and best.score > LOWEST else None
    lc, truth = binaries.planet(raw, star, rng) if kind == "planet" else binaries.eclipses(raw, star, rng, kind, known)
    if lc is None:
        return None
    lc = native.clean(lc)
    near = star  # aralığı daraltmak yalnızca hız içindir: zemin yerel ölçüldüğü için puan neredeyse aynı kalır
    if kind != "short":
        near = star | dict(period_min=max(star["period_min"], truth[0] / 2.8), period_max=min(star["period_max"], truth[0] * 2.2))
    for c in native.light(lc, near):
        if c.score > LOWEST and binaries.caused(lc, c, truth):
            return *views(lc, c, star), kind, c.score
    return None


def make(count, splits, part, seed, out):
    stars, _ = load_tables()
    stars = stars[(stars.group == "quiet") & stars.split.isin(splits)].to_dict("records")
    known, pick = shapes.load(part), np.random.default_rng(seed)
    jobs = [(stars[pick.integers(len(stars))], MIX[i % len(MIX)], seed * 1_000_000 + i, known) for i in range(count)]
    with get_context("spawn").Pool(os.cpu_count()) as pool:
        rows = [r for r in pool.imap(example, jobs, chunksize=16) if r]
    close, wide, numbers, kind, score = (np.array(column) for column in zip(*rows))
    np.savez(out, close=close, wide=wide, numbers=numbers, kind=kind, score=score)
    print(f"{count} denemeden {len(rows)} örnek: {out}")


def network(numbers):
    """PyTorch ağı. Katman adları `network.py` içindeki numpy hesabıyla aynıdır.

    `numbers`: eğitim örneklerinin sayıları. Ortalamaları, yayılmaları ve kutuları buradan çıkar. Bir sayının kutuları
    örnekleri eşit sayıda paylaşır; her kutu, sayı onu geçtikçe 0'dan 1'e dolar (arXiv:2203.05556). Böylece tek bir doğrusal
    katman her aralıkta başka bir eğim öğrenebilir.
    """
    import torch
    from torch import nn
    from torch.nn import functional as f

    count, edges = numbers.shape[1], torch.quantile(numbers.double(), torch.linspace(0, 1, BOXES + 1).double(), dim=0).T.float()

    class Network(nn.Module):
        def __init__(self):
            super().__init__()
            self.close1, self.close2 = nn.Conv1d(2, 16, 5, padding=2), nn.Conv1d(16, 16, 5, padding=2)
            self.close3, self.close4 = nn.Conv1d(16, 24, 3, padding=1), nn.Linear(24 * 11, 24)
            self.wide1, self.wide2 = nn.Conv1d(2, 8, 5, padding=2), nn.Conv1d(8, 16, 5, padding=2)
            self.wide3 = nn.Linear(16 * 8, 16)
            self.join1, self.join2, self.join3 = nn.Linear(5 * 24 + 16 + count + count * 4, 64), nn.Linear(64, 32), nn.Linear(32, len(ANSWERS))
            self.drop = nn.Dropout(0.3)
            self.box1 = nn.Parameter(torch.randn(count, BOXES, 4) / BOXES**0.5)  # her sayının kendi küçük katmanı
            self.box0 = nn.Parameter(torch.zeros(count, 4))
            self.register_buffer("mean", numbers.mean(0))
            self.register_buffer("scale", numbers.std(0) + 1e-6)
            self.register_buffer("low", edges[:, :-1].clone())
            self.register_buffer("step", edges.diff().clamp(min=1e-6))

        def forward(self, close, wide, numbers):
            x = close.flatten(0, 1)  # beş görünüş aynı katmanlardan geçer
            x = f.max_pool1d(f.relu(self.close2(f.relu(self.close1(x)))), 2)
            x = f.relu(self.close4(f.max_pool1d(f.relu(self.close3(x)), 2).flatten(1))).reshape(len(close), -1)
            y = f.max_pool1d(f.relu(self.wide1(wide)), 4)
            y = f.relu(self.wide3(f.max_pool1d(f.relu(self.wide2(y)), 4).flatten(1)))
            full = ((numbers[:, :, None] - self.low) / self.step).clamp(0, 1)
            boxes = f.relu(torch.einsum("nkb,kbd->nkd", full, self.box1) + self.box0).flatten(1)
            z = self.drop(torch.cat([x, y, (numbers - self.mean) / self.scale, boxes], 1))
            return self.join3(self.drop(f.relu(self.join2(self.drop(f.relu(self.join1(z)))))))

    return Network()


def _load(paths):
    import torch

    files = [np.load(path) for path in paths]
    data = {name: np.concatenate([file[name] for file in files]) for name in files[0].files}
    weight = np.zeros(len(data["kind"]))
    for kind, share in SHARE.items():
        here = data["kind"] == kind
        weight[here] = share / max(1, here.sum())
    inputs = [torch.tensor(data[name]) for name in ("close", "wide", "numbers")]
    return inputs, torch.tensor(answers(data["kind"])), torch.tensor(weight / weight.mean(), dtype=torch.float32)


def _logits(net, inputs):
    import torch

    net.eval()
    with torch.no_grad():
        return torch.cat([net(*(x[i : i + 4096] for x in inputs)) for i in range(0, len(inputs[0]), 4096)])


def _fit_one(job):
    """Tek ağ, tek çekirdekte. Ağırlıkları ve ayar örneklerindeki kaybı döndürür."""
    import torch
    from torch.nn import functional as f

    seed, paths, check = job
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    inputs, answer, weight = _load(paths)
    net = network(inputs[2])
    rule = torch.optim.AdamW(net.parameters(), lr=RATE, weight_decay=1e-3)
    steps = len(answer) // BATCH
    pace = torch.optim.lr_scheduler.OneCycleLR(rule, RATE, total_steps=EPOCHS * steps + 1, pct_start=0.15)
    for _ in range(EPOCHS):
        net.train()
        order = torch.randperm(len(answer))
        for i in range(steps):
            pick = order[i * BATCH : (i + 1) * BATCH]
            close, wide, numbers = (x[pick] for x in inputs)
            if torch.rand(1) < 0.5:
                close = close.flip(-1)  # transit zamanda simetriktir
            loss = (f.cross_entropy(net(close, wide, numbers), answer[pick], reduction="none") * weight[pick]).mean()
            rule.zero_grad()
            loss.backward()
            rule.step()
            pace.step()
    loss = np.nan
    if check:
        inputs, answer, weight = _load(check)
        loss = float((f.cross_entropy(_logits(net, inputs), answer, reduction="none") * weight).mean())
    return {name: values.numpy().copy() for name, values in net.state_dict().items()}, loss


def fit(paths, check, out):
    states, start = [], time.time()
    with get_context("spawn").Pool(min(NETWORKS, os.cpu_count())) as pool:
        for state, loss in pool.imap(_fit_one, [(seed, paths, check) for seed in range(NETWORKS)]):
            states.append(state)
            print(f"ağ {len(states)}/{NETWORKS}: {time.time() - start:.0f} saniye, ayar kaybı {loss:.4f}", flush=True)
    np.savez_compressed(out, **{name: np.stack([s[name] for s in states]).astype(np.float32) for name in states[0]})
    print(f"yazıldı: {out}")


def main():
    parser = argparse.ArgumentParser(description="Aday ayıklayan ağı eğitir.")
    parser.add_argument("--make", type=int, help="üretilecek deneme sayısı")
    parser.add_argument("--splits", nargs="+", default=TRAINING, help="örneklerin ekleneceği yıldızlar")
    parser.add_argument("--part", default="a", help="gerçek tutulma biçimlerinin bölümü: a eğitim, b ayar, c sınav")
    parser.add_argument("--seed", type=int, default=101)
    parser.add_argument("--fit", nargs="+", help="eğitim dosyaları")
    parser.add_argument("--check", nargs="+", help="ayar dosyaları")
    parser.add_argument("--out")
    args = parser.parse_args()
    if args.make:
        make(args.make, args.splits, args.part, args.seed, args.out or "egitim.npz")
    if args.fit:
        fit(args.fit, args.check, args.out or WEIGHTS)


if __name__ == "__main__":
    main()

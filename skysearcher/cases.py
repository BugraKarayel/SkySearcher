"""Sınav soruları: gerçek ışık eğrilerinden cevabı bilinen örnekler üretir.

  empty    : gezegen sinyali olmayan eğri. index 0 yıldızın kendisi, sonrakiler onun
             parçaları karıştırılmış kopyalarıdır. Yanlış alarm eşiği bunlardan çıkar.
  injected : sakin bir yıldızın HAM eğrisine yapay transit eklenir, sonra temizlenir.
             Böylece temizlemenin transite verdiği zarar da ölçüye girer.
  planet   : gerçek gezegenli yıldız. Cevap NASA kataloğundan gelir.
  grazing  : sakin bir yıldızın ham eğrisine, yıldızın kenarını sıyıran bir çift yıldız eklenir.
  short    : aynısının 0,2-2 günlük periyotlu, sığ olanı. İkisinde de doğru cevap "gezegen yok"tur.
  decoy    : gezegen gibi görünen sahte sinyalli yıldız. Doğru cevap "gezegen yok"tur.

Her örnek yalnızca (kepid, tür, index) üçlüsüne bağlıdır, yani her bilgisayarda aynı çıkar.
"""
import shutil
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import batman
import numpy as np
import pandas as pd

from .catalog import HABITABLE, download, period_at
from .lightcurve import EXPOSURE_DAYS, LightCurve, clean, read_fits

DATA = Path(__file__).resolve().parent.parent / "data"
SEED = 2026
KINDS = ("empty", "injected", "planet", "decoy", "grazing", "short")  # sıra değişmez: rastgele tohum buna bağlı
RADIUS_RANGE = (0.7, 1.7)  # Dünya yarıçapı. Yaklaşık 1,6'nın üstü çoğunlukla kayalık değildir.
BINARY_RADIUS_RANGE = (0.8, 4.0)  # sıyıran tutulma, bu yarıçapta bir gezegen kadar derin görünür
SHORT_DEPTH = (5e-5, 2e-3)
SUN_RADIUS_IN_EARTHS = 109.076
AU_IN_SUN_RADII = 215.032


@dataclass
class Signal:
    """Aranan cevap. Süreler gün, derinlik milyonda bir (ppm), ışık ve yarıçap Dünya = 1."""

    period: float
    t0: float
    duration: float
    depth: float = np.nan
    radius: float = np.nan
    insolation: float = np.nan
    snr: float = np.nan  # beklenen sinyal/gürültü


@dataclass
class Case:
    kepid: int
    kind: str
    index: int
    star: dict
    lc: LightCurve
    signals: list = field(default_factory=list)


def load_tables(data=DATA):
    stars = pd.read_csv(Path(data) / "stars.csv")
    signals = pd.read_csv(Path(data) / "signals.csv")
    return stars, signals


def _fetch(kepid, data, path):
    """Yıldızı indirir ve `path` dosyasına saklar."""
    folder = download(kepid, Path(data) / "fits")
    try:
        lc = read_fits(folder)
    finally:
        shutil.rmtree(folder)  # okunamayan dosyalar da silinir, sonraki deneme yeniden indirsin
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_suffix(".tmp.npz")
    np.savez_compressed(draft, time=lc.time, flux=lc.flux.astype(np.float32), segment=lc.segment.astype(np.int16))
    draft.replace(path)  # yarım dosya kalmasın


def _read(path):
    with open(path, "rb") as file, np.load(file) as saved:  # np.load bozuk dosyayı açık bırakır, Windows açık dosyayı sildirmez
        return LightCurve(saved["time"], saved["flux"].astype(float), saved["segment"].astype(int))


def load_raw(kepid, data=DATA):
    """Ham eğriyi diskten okur. Yoksa veya dosyası bozuksa NASA arşivinden indirir ve küçük bir dosyaya saklar."""
    path = Path(data) / "raw" / f"{int(kepid):09d}.npz"
    if path.exists():
        try:
            return _read(path)
        except (EOFError, KeyError, ValueError, zipfile.BadZipFile, zlib.error):  # yarım kalmış veya bozuk dosya
            path.unlink()
    _fetch(kepid, data, path)
    return _read(path)


def transit_model(time, star, period, t0, radius, impact):
    """Transit sırasındaki bağıl parlaklık ve transit süresi (gün).

    Yıldız diskinin kenarı ortasından sönüktür (kenar kararması), batman bunu hesaba katar.
    Kepler 29,4 dakikalık poz kullandığı için model de aynı süre üzerinden ortalanır.
    """
    k = radius / (SUN_RADIUS_IN_EARTHS * star["radius"])
    distance = (star["mass"] * (period / 365.25) ** 2) ** (1 / 3) * AU_IN_SUN_RADII / star["radius"]
    inclination = np.arccos(impact / distance)
    chord = np.sqrt((1 + k) ** 2 - impact**2)
    duration = period / np.pi * np.arcsin(chord / (distance * np.sin(inclination)))

    params = batman.TransitParams()
    params.t0, params.per, params.rp, params.a = t0, period, k, distance
    params.inc, params.ecc, params.w = np.degrees(inclination), 0.0, 90.0
    params.limb_dark, params.u = "nonlinear", [star[f"ld{i}"] for i in (1, 2, 3, 4)]

    flux = np.ones(len(time))
    phase = (time - t0 + period / 2) % period - period / 2
    near = np.abs(phase) < duration / 2 + 2 * EXPOSURE_DAYS
    if near.any():
        model = batman.TransitModel(params, time[near], supersample_factor=11, exp_time=EXPOSURE_DAYS)
        flux[near] = model.light_curve(params)
    return flux, duration


def _blocked(distance, ratio, star):
    """Yarıçap oranı `ratio` olan karanlık bir disk, merkezler `distance` kadar ayrıyken ışığın ne kadarını keser?

    Yıldız diski ince halkalara bölünür. batman aynı işi yapar ama sıyıran büyük disklerde saniyeler sürer.
    """
    edges = np.sin(np.linspace(0, np.pi / 2, 1001))  # kenara doğru sıklaşan halkalar
    r = (edges[1:] + edges[:-1]) / 2
    mu = np.sqrt(1 - r**2)
    light = (1 - sum(star[f"ld{n}"] * (1 - mu ** (n / 2)) for n in (1, 2, 3, 4))) * r * np.diff(edges)
    d = np.maximum(np.abs(np.asarray(distance, float)), 1e-9)[..., None]
    covered = np.arccos(np.clip((d**2 + r**2 - ratio**2) / (2 * d * r), -1, 1)) / np.pi
    return covered @ light / light.sum()


def _eclipse(phase, period, star, ratio, impact):
    """Tutulmada kesilen ışık, 29,4 dakikalık poz üzerinden ortalanmış. Bir de tutulmanın süresi (gün)."""
    orbit = (star["mass"] * (period / 365.25) ** 2) ** (1 / 3) * AU_IN_SUN_RADII / star["radius"]
    exposure = phase[..., None] + EXPOSURE_DAYS * (np.arange(11) - 5) / 11
    angle = 2 * np.pi * exposure / period
    height = impact / orbit
    distance = orbit * np.sqrt(np.sin(angle) ** 2 + (height * np.cos(angle)) ** 2)
    reach = np.clip(((1 + ratio) ** 2 - impact**2) / (orbit**2 - impact**2), 0, 1)
    return _blocked(distance, ratio, star).mean(-1), period / np.pi * np.arcsin(np.sqrt(reach))


def inject_binary(raw, star, rng, short=False):
    """Kenarından sıyırarak tutulan bir çift yıldız ekler. Birinci tutulma küçük gezegen kadar sığdır.

    Eşin yarıçapı yıldızın 0,2-1 katı, kütlesi yıldızınkiyle orantılıdır. İkinci tutulma yarım periyot
    sonra gelir ve birincinin 0-1 katı derinliktedir.
    """
    while True:
        if short:
            period, depth = np.exp(rng.uniform(*np.log((0.2, 2.0)))), np.exp(rng.uniform(*np.log(SHORT_DEPTH)))
        else:
            period = np.exp(rng.uniform(*np.log((star["period_min"], star["period_max"]))))
            size = np.exp(rng.uniform(*np.log(BINARY_RADIUS_RANGE)))
            depth = (size / (SUN_RADIUS_IN_EARTHS * star["radius"])) ** 2
        ratio = rng.uniform(0.2, 1)
        pair = star | {"mass": star["mass"] * (1 + ratio)}
        tried = np.linspace(max(0, 1 - ratio), 1 + ratio, 2001)  # hangi uzaklıkta kesilen ışık `depth` kadar?
        impact = float(tried[np.argmin(np.abs(_blocked(tried, ratio, star) - depth))])
        half = min(period / 2, _eclipse(np.zeros(1), period, pair, ratio, impact)[1] / 2 + EXPOSURE_DAYS)
        grid = np.linspace(-half, half, 201)  # şekil bir kez hesaplanır, noktalara doğruyla aktarılır
        shape, duration = _eclipse(grid, period, pair, ratio, impact)
        t0, second = raw.time[0] + rng.uniform(0, period), rng.uniform(0, 1)
        phase = (raw.time - t0 + period / 2) % period - period / 2
        opposite = (raw.time - t0) % period - period / 2
        if (np.abs(phase) < duration / 2).sum() * EXPOSURE_DAYS / duration >= 3:
            lost = np.interp(phase, grid, shape) + second * np.interp(opposite, grid, shape)
            return LightCurve(raw.time, raw.flux * (1 - lost), raw.segment)


def inject(raw, star, rng, needed=3):
    """Yaşanabilir bölgeye rastgele bir gezegen koyar. En az `needed` transiti ölçülmüş olmalı."""
    while True:
        radius = np.exp(rng.uniform(*np.log(RADIUS_RANGE)))
        insolation = np.exp(rng.uniform(*np.log(HABITABLE)))
        impact = rng.uniform(0, 1)
        period = period_at(insolation, star)
        t0 = raw.time[0] + rng.uniform(0, period)
        model, duration = transit_model(raw.time, star, period, t0, radius, impact)
        phase = (raw.time - t0 + period / 2) % period - period / 2
        inside = np.abs(phase) < duration / 2
        covered = inside.sum() * EXPOSURE_DAYS / duration  # veriye düşen transit sayısı
        if covered >= needed:
            break
    depth = np.mean(1 - model[inside]) if inside.any() else 0.0
    noise = star["noise_3h"] * 1e-6 * np.sqrt(3 / (duration * 24))
    signal = Signal(period, t0, duration, 1e6 * depth, radius, insolation, depth / noise * np.sqrt(covered))
    return LightCurve(raw.time, raw.flux * model, raw.segment), signal


def scramble(lc, rng):
    """Boşluksuz parçaların sırasını karıştırır.

    Yıldızın gürültüsü aynen kalır ama haftalar boyunca düzenli tekrar eden bir sinyal
    varsa bozulur. Boşlukların uzunlukları ve sırası korunur.
    """
    starts = np.flatnonzero(np.r_[True, np.diff(lc.segment) != 0])
    ends = np.r_[starts[1:], len(lc.time)]
    gaps = np.r_[lc.time[starts[1:]] - lc.time[ends[:-1] - 1], 0.0]
    time, order, now = [], [], lc.time[0]
    for gap, j in zip(gaps, rng.permutation(len(starts))):
        piece = np.arange(starts[j], ends[j])
        time.append(lc.time[piece] - lc.time[piece[0]] + now)
        order.append(piece)
        now = time[-1][-1] + gap
    order = np.concatenate(order)
    segment = np.repeat(np.arange(len(time)), [len(t) for t in time])
    return LightCurve(np.concatenate(time), lc.flux[order], segment, lc.error[order])


def make_case(kepid, kind, index, star, signals=None, data=DATA):
    raw = load_raw(kepid, data)
    rng = np.random.default_rng([SEED, int(kepid), KINDS.index(kind), index])
    if kind == "injected":
        lc, signal = inject(raw, star, rng)
        return Case(kepid, kind, index, star, clean(lc), [signal])
    if kind in ("grazing", "short"):
        return Case(kepid, kind, index, star, clean(inject_binary(raw, star, rng, kind == "short")))
    lc = clean(raw)
    if kind == "empty" and index > 0:
        lc = scramble(lc, rng)
    known = []
    if kind == "planet":
        rows = signals[(signals.kepid == kepid) & signals.in_search & (signals.koi_disposition != "FALSE POSITIVE")]
        known = [
            Signal(r.koi_period, r.koi_time0bk, r.koi_duration / 24, r.koi_depth, r.koi_prad, r.koi_insol)
            for r in rows.itertuples()
        ]
    return Case(kepid, kind, index, star, lc, known)

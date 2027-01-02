"""Yayımlanan zayıf sinyalleri, aramanın hiç kullanmadığı tam kare sektörlerinde sınar.

    python -m skysearcher.heldout --prepare    # gereken eğrileri indirir (data/heldout/files.csv listesine göre)
    python -m skysearcher.heldout              # sınar, sonuç results/heldout.csv ve results/heldout_controls.csv
    python -m skysearcher.heldout --reselect   # ayrılmış sektörlerin listesini arşivden yeniden kurar

Tarama 27-81. sektörlerin tam kare eğrilerini kullandı. Arşivde 82-86. sektörler de var, ikinci taramanın listesinde ise 80 ve 81 eksik.
`results/vetted.csv` ve `results/new_vetted.csv` tablolarında incelemeyi geçen ("zayıf yeni sinyal") her sinyal için iki soru sorulur:

  1. Çukur, beklenen anda var mı? Periyot ve an yalnızca aramanın kullandığı ölçümlerden, hatalarıyla birlikte yeniden ölçülür (`ephemeris`).
     Yeni sektörlerdeki geçiş anları bundan hesaplanır, orada hiçbir şey aranmaz ve kaydırılmaz. Zaman hatası yıllar içinde büyür ve çukurun
     bir bölümünü kaçırtır: beklenen derinlik bu kadar azaltılır.
  2. Aynı temizlik, arama, ağ ve sınırlar yeni sektörler eklenince de sinyali buluyor mu?

Karar kuralı. Sonuç tabloları üretilmeden önce yazıldı, ama yöntem denenirken 15 kadar sinyalin ölçümü görülmüştü: kural kör değildir,
bu yüzden kendisi de denetimlerde sınanır. N, yeni sektörlerde en az bir geçişi ölçülmüş sinyallerin sayısıdır. Sınır 0,05 / N (Bonferroni),
çünkü N sinyal sınanınca birinin şansla geçmesi kolaylaşır.

  yeni sektör yok      : yıldızın kullanılmamış eğrisi yok
  yeni geçiş yok       : eğri var, ama hiçbir geçişin yarısı bile ölçülmemiş. Karar verilemez, oranlara katılmaz
  desteklendi          : hem derinlik / hata hem de rastgele başlangıç anları 0,05 / N sınırını geçiyor
  beklenen çukur yok   : derinlik, beklenenin YARISININ 1,645 hata altında. Yarısı, çünkü eşiği şansla aşan zayıf sinyal ilk
                         ölçümde olduğundan derin görünür (kazananın laneti). Gerçek gezegende ne sıklıkta olduğunu yapay gezegenler söyler
  kararsız             : ikisi de değil

"Desteklendi" gezegen demek değildir: çift yıldız veya komşu yıldız da her seferinde aynı anda kararır.

Denetimler (`heldout_controls.csv`, tohumlar sabit, her çalıştırmada aynı):

  planet   : tablolardaki bilinen gezegenler. 80-86. sektörlerin bütün ölçümleri aramadan saklanır, sonrakiler atılır
  injected : sınanan sinyallerin yıldızlarına eklenen yapay gezegenler. Aynı seçimden geçerler: eski ölçümlerde kabul edilmiş, puanı sınanan
             sinyallerin aralığında, yeni sektörlerde en az bir geçişi var. Yarıçap sinyalinkinin 0,6-1,6 katı, sığ olanlar şansla seçilir
  ghost    : aynı yapay gezegenler, ama yalnızca eski ölçümlerde. Yeni ölçümlerde tekrar etmeyen sahte sinyal böyle davranır
"""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import get_context
from types import SimpleNamespace

import numpy as np
import pandas as pd
import requests
from scipy.stats import binomtest, norm

from . import native, network
from .cases import DATA, Signal, load_raw, load_tables, raw_path, transit_model
from .catalog import file_url, get
from .evaluate import compare
from .lightcurve import EXPOSURE_DAYS, LightCurve, split_segments
from .recheck import depth_at, folded_depth, random_starts
from .vet import NEW, RESULTS

HELDOUT = DATA / "heldout"
SECTORS = range(27, 87)  # 10 dakikalık veya daha sık tam kare eğrisi yayımlanmış sektörler
SPAN = (3479.5, 3662.5)  # 80-86. sektörlerin zamanı (BTJD). Bilinen gezegenlerde bu aralık saklanır
SEED, ROUNDS, INJECTIONS, TRIES = 2027, 4000, 10, 100  # rastgele an sayısı, yıldız başına yapay gezegen ve en çok deneme
LEVEL, FAINT = 0.05, 1.645
STEP = 2 / 1440  # gün. Geçiş anı en az bu sıklıkta denenir
NO_SECTOR, NO_TRANSIT, SUPPORTED, ABSENT, OPEN = (
    "yeni sektör yok", "yeni geçiş yok", "desteklendi", "beklenen çukur yok", "kararsız")
SCANS = (("first", DATA, "vetted.csv"), ("second", DATA / "new", "new_vetted.csv"))


def published():
    """İki taramanın geçen sinyalleri ve bilinen gezegenleri, hangi taramadan oldukları `scan` sütununda."""
    found = pd.concat([pd.read_csv(RESULTS / table).assign(scan=name) for name, _, table in SCANS], ignore_index=True)
    return found[found.verdict == NEW], found[found.known_kind == "planet"]


def folder(scan):
    return next(data for name, data, _ in SCANS if name == scan)


def unused(tics, files, exists, sectors=SECTORS):
    """Listede (`files`) olmayan ama arşivde olan (`exists`) tam kare sektörleri: (tic, sector) satırları."""
    used = set(zip(files.tic, files.sector))
    wanted = [(int(tic), sector) for tic in sorted(set(tics)) for sector in sectors if (tic, sector) not in used]
    with ThreadPoolExecutor(16) as pool:
        rows = [pair for pair, there in zip(wanted, pool.map(lambda pair: exists(*pair), wanted)) if there]
    return pd.DataFrame(rows, columns=["tic", "sector"]).astype(np.int64)


def in_archive(tic, sector):
    """Yıldızın bu sektörde tam kare eğrisi var mı? Bağlantı hatası "yok" sayılmaz, program durur."""
    try:
        return bool(get(file_url(tic, sector, 0, 0), {"Range": "bytes=0-0"}))  # yalnızca ilk bayt
    except requests.HTTPError as error:
        if error.response.status_code != 404:
            raise
        return False


def reselect():
    """Ayrılmış sektörlerin listesini kurar: data/heldout/files.csv. Sütunları öteki files.csv dosyalarıyla aynı."""
    rows = []
    for name, data, _ in SCANS:
        tics = pd.concat(published()).query("scan == @name").tic
        rows.append(unused(tics, pd.read_csv(data / "files.csv"), in_archive).assign(start=0, code=0))
    table = pd.concat(rows).drop_duplicates(["tic", "sector"]).sort_values(["tic", "sector"])
    HELDOUT.mkdir(exist_ok=True)
    table[["start", "sector", "tic", "code"]].to_csv(HELDOUT / "files.csv", index=False)
    print(f"{table.tic.nunique()} yıldızın aramada kullanılmamış {len(table)} tam kare eğrisi var")


def needed():
    """Sınamanın istediği eğriler: (veri klasörü, yıldızlar) satırları. Aramanın eski eğrileri ve ayrılmış sektörler."""
    new, files = pd.read_csv(HELDOUT / "files.csv"), pd.concat([pd.read_csv(data / "files.csv") for _, data, _ in SCANS])
    signals, planets = published()
    late = set(new.tic) | set(files.tic[files.sector.between(80, 86)])
    for name, data, _ in SCANS:
        weak, known = (table.tic[table.scan == name] for table in (signals, planets))
        yield data, sorted({*weak[weak.isin(new.tic)], *known[known.isin(late)]})
    yield HELDOUT, sorted(set(new.tic))


def prepare():
    """Eski eğrileri data/raw ve data/new/raw içine, yenilerini data/heldout/raw içine indirir. Hazır olanları atlar."""
    from .prepare import download

    failures = [download(pd.DataFrame({"tic": tics}), data) for data, tics in needed()]
    raise SystemExit(any(failures))


def part(raw, keep):
    return LightCurve(raw.time[keep], raw.flux[keep], split_segments(raw.time[keep], raw.segment[keep]))


def joined(*raws):
    """Ham eğriler tek eğride. Parçalar birbirine karışmaz."""
    time, flux = (np.concatenate([getattr(r, n) for r in raws]) for n in ("time", "flux"))
    label = np.concatenate([r.segment + 10_000 * i for i, r in enumerate(raws)])
    order = np.argsort(time, kind="stable")
    return LightCurve(time[order], flux[order], split_segments(time[order], label[order]))


def ephemeris(lc, c):
    """Periyodu ve geçiş anını yalnızca bu eğriden, hatalarıyla birlikte ölçer.

    Yayımlanan değerlerin çevresinde, geçişlerin ortasına yakın bir an ve periyot için ki-kare tablosu kurulur. Biçim, kenarları 10 dakikalık
    ölçüme göre eğik bir kutudur, derinliği serbesttir. Sonuç, tablonun olasılık ağırlıklı ortalaması ve dağılımıdır. Tablonun adımı da hataya eklenir.
    """
    half, number = c.hours / 48, np.round((lc.time - c.t0) / c.period)
    near = np.abs(lc.time - c.t0 - number * c.period) < 5 * half + EXPOSURE_DAYS
    time, number, weight, dip = lc.time[near], number[near], 1 / lc.error[near] ** 2, 1 - lc.flux[near]
    inside = np.abs(time - c.t0 - number * c.period) < half + EXPOSURE_DAYS / 2
    middle = np.round(np.average(number[inside], weights=weight[inside]))
    number -= middle
    center = c.t0 + middle * c.period
    shifts = np.linspace(-2 * half, 2 * half, min(121, 1 + 2 * int(half / STEP)))
    orbits = max(1, np.abs(number[inside]).max())
    drifts, grain = shifts / orbits, (shifts[1] - shifts[0]) ** 2 / 12
    full, flat = half + EXPOSURE_DAYS / 2, max(half - EXPOSURE_DAYS / 2, 0.2 * half)
    gain = np.empty((len(drifts), len(shifts)))
    for i, drift in enumerate(drifts):
        away = np.abs((time - center - number * (c.period + drift))[None] - shifts[:, None])
        shape = np.clip((full - away) / (full - flat), 0, 1)
        gain[i] = np.maximum(shape @ (weight * dip), 0) ** 2 / np.maximum(shape**2 @ weight, 1e-9)
    chance = np.exp((gain - gain.max()) / 2)
    chance /= chance.sum()
    drift, shift = chance.sum(1) @ drifts, chance.sum(0) @ shifts
    return SimpleNamespace(
        tic=c.tic, hours=c.hours, period=c.period + drift, t0=center + shift,
        period_error=np.sqrt(chance.sum(1) @ (drifts - drift) ** 2 + grain / orbits**2),
        t0_error=np.sqrt(chance.sum(0) @ (shifts - shift) ** 2 + grain), together=(drifts - drift) @ chance @ (shifts - shift),
    )


def timing_error(e, number):
    """`number` yörünge sonraki geçişin an hatası (gün): uzaklaştıkça periyodun hatası birikir."""
    return np.sqrt(np.maximum(e.t0_error**2 + number**2 * e.period_error**2 + 2 * number * e.together, 0))


def caught(errors, hours):
    """An hatası yüzünden, ölçüm penceresine düşmesi beklenen çukur payı: 1 hatasız, 0 tamamen kaçmış."""
    z = np.linspace(-4, 4, 161)
    weight = norm.pdf(z) / norm.pdf(z).sum()
    return float(np.mean(np.clip(1 - np.abs(np.outer(errors, z)) * 24 / hours, 0, 1) @ weight))


def measure(old, new, c, rounds=ROUNDS, e=None):
    """Yalnızca eski eğriden (`old`) hesaplanan anlarda yeni eğrinin (`new`) derinliği. İkisi de temizlenmiş. Geçiş yoksa `covered` sıfırdır."""
    if not len(new.time):
        return dict(covered=0)
    e = e or ephemeris(old, c)
    numbers = np.arange(np.ceil((new.time[0] - e.t0) / e.period), (new.time[-1] - e.t0) / e.period + 1)
    numbers = np.array([k for k in numbers if depth_at(new, e.t0 + k * e.period, e.hours)])
    if not len(numbers):
        return dict(covered=0)
    points = new.time, new.flux, new.error, np.ones(len(new.time))  # bütün eğriler 10 dakikalık
    (depth, error, _), share = random_starts(points, e, rounds)
    errors = timing_error(e, numbers)
    before, before_error, _ = folded_depth(old.time, old.flux, old.error, np.ones(len(old.time)), e.period, e.t0, e.hours)
    table = random_starts(points, SimpleNamespace(tic=c.tic, period=c.period, t0=c.t0, hours=c.hours), rounds)
    return dict(
        covered=len(numbers), timing_hours=24 * np.sqrt(np.mean(errors**2)), expected=before * caught(errors, e.hours),
        expected_error=before_error, depth=depth, error=error, random_share=share, table_share=table[1] if table else np.nan,
    )


def decide(row, tested):
    """Karar kuralı, `tested`: en az bir yeni geçişi ölçülmüş sinyal sayısı."""
    if not row.get("new_sectors", "-"):
        return NO_SECTOR
    if not row["covered"]:
        return NO_TRANSIT
    limit = LEVEL / max(tested, 1)
    if row["depth"] / row["error"] > norm.isf(limit) and row["random_share"] <= limit:
        return SUPPORTED
    return ABSENT if row["depth"] + FAINT * row["error"] < row["expected"] / 2 else OPEN


def searched(raw, star, c):
    """Dondurulmuş temizlik, arama ve ağ. Aynı sinyal bulunduysa adayı, yoksa None."""
    lc = native.clean(raw)
    same = [q for q in network.judged(lc, star, native.light(lc, star)) if compare(lc, q, Signal(c.period, c.t0, c.hours / 24)) == "match"]
    return max(same, key=lambda q: q.score, default=None)


def rerun(before, after, siblings):
    """Yeni sektörlersiz (`before`) ve onlarla (`after`) aramanın sonucu. Bulunamayan sinyalin puanı boş kalır."""
    row = {}
    for name, q in (("old", before), ("new", after)):
        row |= {f"{name}_score": q.score if q else np.nan, f"{name}_evidence": q.score - q.noise if q else np.nan,
                f"{name}_accepted": bool(q and network.accepted(q, siblings))}
    return row


def curves(c):
    """Sinyalin yıldızının ham eğrileri: aramanın gördüğü ve ayrılmış olan (yoksa None). Bilinen gezegende 80-86. sektörler ayrılır."""
    old = load_raw(c.tic, folder(c.scan))
    new = [load_raw(c.tic, HELDOUT)] if raw_path(c.tic, HELDOUT).exists() else []
    if c.known_kind == "planet":
        hidden = (old.time > SPAN[0]) & (old.time < SPAN[1])
        new += [part(old, hidden)] if hidden.any() else []
        old = part(old, old.time <= SPAN[0])
    return old, joined(*new) if new else None


def injected(old, new, star, c, scores):
    """Aynı yıldızda aynı seçimden geçmiş yapay gezegenler ve hayaletleri. `scores`: sınanan sinyallerin puan aralığı."""
    rng, rows = np.random.default_rng([SEED, int(c.tic)]), []
    for _ in range(TRIES):
        if len(rows) == 2 * INJECTIONS:
            break
        period, radius = c.period * rng.uniform(0.8, 1.25), c.radius * np.exp(rng.uniform(*np.log((0.6, 1.6))))
        t0, impact = old.time[0] + rng.uniform(0, period), rng.uniform(0, 1)
        (early, duration), (late, _) = (transit_model(raw.time, star, period, t0, radius, impact) for raw in (old, new))
        fake = SimpleNamespace(tic=c.tic, period=period, t0=t0, hours=duration * 24)
        past = LightCurve(old.time, old.flux * early, old.segment)
        before = searched(past, star, fake)
        if before is None or not network.accepted(before) or not scores[0] <= before.score <= scores[1]:
            continue
        seen = SimpleNamespace(tic=c.tic, period=before.period, t0=before.t0, hours=before.hours)  # ölçüm, taramanın bulduğu değerlerle yapılır
        tidy, pair = native.clean(past), []
        e = ephemeris(tidy, seen)
        for kind, flux in (("injected", new.flux * late), ("ghost", new.flux)):
            future = LightCurve(new.time, flux, new.segment)
            found = measure(tidy, native.clean(future), seen, e=e)
            if not found["covered"]:
                break
            pair.append(dict(kind=kind, tic=c.tic, period=period, hours=seen.hours, radius=radius) | found
                        | rerun(before, searched(joined(past, future), star, fake), 0))
        rows += pair
    return rows


def _examine(job):
    """Bir sinyal: önce derinlik, sonra araması. `scores` verilmişse yıldızında yapay gezegenler de denenir."""
    c, star, scores = job
    old, new = curves(c)
    if scores:
        return injected(old, new, star, c, scores)
    found = measure(native.clean(old), native.clean(new), c)
    return found | rerun(searched(old, star, c), searched(joined(old, new), star, c), c.siblings)


def share(hits, total):
    """Oran ve %95 güven aralığı (Clopper-Pearson)."""
    if not total:
        return "ölçüm yok"
    low, high = binomtest(int(hits), int(total)).proportion_ci()
    return f"{hits}/{total} = %{100 * hits / total:.0f} (%{100 * low:.0f}-{100 * high:.0f})"


def real_part(kept, total, controls, false="ghost", rounds=10_000):
    """Yeni sektörlerle birlikte hâlâ kabul edilenlerin payından gerçek gezegen payı: tahmin ve %95 aralığı.

    Pay, gerçek (injected) ve sahte sinyallerin paylarının karışımı sayılır. Sahtelerinki `ghost` denetiminden alınır. `false=None` ise
    sahtelerin hepsi düşüyor sayılır, yani sonuç bir üst sınırdır. Aralık, denetim yıldızları yeniden örneklenerek bulunur: aynı yıldızdaki
    yapay gezegenler bağımsız değildir.
    """
    table = controls.assign(hit=controls.new_accepted.astype(float)).pivot_table(index="tic", columns="kind", values="hit")
    pairs = np.column_stack([table.injected, table[false] if false else np.zeros(len(table))])
    rng = np.random.default_rng(SEED)
    some = pairs[rng.integers(len(pairs), size=(rounds, len(pairs)))].mean(1)
    rates = rng.beta(kept + 0.5, total - kept + 0.5, rounds)

    def mixture(rate, real, wrong):
        return np.clip((rate - wrong) / (real - wrong), 0, 1)

    return float(mixture(kept / total, *pairs.mean(0))), *np.percentile(mixture(rates, *some.T), (2.5, 97.5))


def summary(table, controls):
    tested = table[table.covered > 0]
    print(f"{len(table)} sinyal. " + ", ".join(f"{name}: {count}" for name, count in table.verdict.value_counts().items()))
    groups = [("sinyaller", tested)] + [(kind, controls[controls.kind == kind]) for kind in ("planet", "injected", "ghost")]
    for name, rows in groups:
        print(f"\n{name}: yeni geçişi ölçülmüş {len(rows)}")
        for verdict in (SUPPORTED, ABSENT, OPEN):
            print(f"  {verdict:20} {share((rows.verdict == verdict).sum(), len(rows))}")
        before = rows[rows.old_accepted]
        print(f"  {'hâlâ kabul ediliyor':20} {share(before.new_accepted.sum(), len(before))}")
        ratio, weight = rows.depth / rows.expected, (rows.expected / rows.error) ** 2
        print(f"  derinlik / beklenen: birlikte {np.average(ratio, weights=weight):.2f} ± {weight.sum() ** -0.5:.2f}, ortanca {ratio.median():.2f}")
    before = tested[tested.old_accepted]
    kept, fakes = before.new_accepted.sum(), controls[controls.kind != "planet"]
    print("\nHâlâ kabul edilenlerin payına göre gerçek gezegen payı:")
    for name, false in (("sahtelerin hepsi düşüyorsa", None), ("sahteler hayaletler gibiyse", "ghost")):
        best, low, high = real_part(kept, len(before), fakes, false)
        print(f"  {name}: %{100 * best:.0f} (%{100 * low:.0f}-{100 * high:.0f})")


def run(workers=None):
    if missing := sorted({tic for data, tics in needed() for tic in tics if not raw_path(tic, data).exists()}):
        raise SystemExit(f"Eğrisi eksik yıldızlar: {missing}. Önce: python -m skysearcher.heldout --prepare")
    signals, planets = published()
    files = pd.read_csv(HELDOUT / "files.csv")
    sectors = files.groupby("tic").sector.agg(lambda s: " ".join(map(str, sorted(s))))
    stars = {name: load_tables(data)[0].set_index("tic", drop=False) for name, data, _ in SCANS}
    signals = signals.assign(new_sectors=signals.tic.map(sectors).fillna(""))
    columns = ["tic", "scan", "period", "hours", "radius", "score", "new_sectors"]

    def jobs(rows, scores=None):
        rows = [c for c in rows.itertuples() if raw_path(c.tic, folder(c.scan)).exists()]
        return [(SimpleNamespace(**c._asdict()), stars[c.scan].loc[c.tic].to_dict(), scores) for c in rows]

    have = signals.new_sectors != ""
    planets = planets[planets.tic.isin([c.tic for c, *_ in jobs(planets) if curves(c)[1] is not None])]
    with get_context("spawn").Pool(workers or os.cpu_count()) as pool:
        found = pool.map(_examine, jobs(signals[have]), chunksize=1)
        table = signals[columns].join(pd.DataFrame(found, index=signals.index[have]))
        table["covered"] = table.covered.fillna(0).astype(int)
        known = planets[columns[:-1]].join(pd.DataFrame(pool.map(_examine, jobs(planets), chunksize=1), index=planets.index))
        fresh = signals[table.covered > 0]
        scores = fresh.score.min(), fresh.score.max()
        rows = []
        for i, more in enumerate(pool.imap_unordered(_examine, jobs(fresh, scores), chunksize=1), 1):
            rows += more
            print(f"Yapay gezegenler: {i}/{len(fresh)} yıldız hazır", flush=True)
        fakes = pd.DataFrame(rows).sort_values(["tic", "kind"], kind="stable", ascending=[True, False])
    tested = len(fresh)
    controls = pd.concat([known[known.covered > 0].assign(kind="planet"), fakes], ignore_index=True)
    for rows in (table, controls):
        rows["verdict"] = [decide(row, tested) for row in rows.to_dict("records")]
    return table, controls


def main():
    parser = argparse.ArgumentParser(description="Zayıf sinyalleri aramada kullanılmayan tam kare sektörlerinde sınar.")
    parser.add_argument("--prepare", action="store_true", help="gereken ışık eğrilerini indir")
    parser.add_argument("--reselect", action="store_true", help="ayrılmış sektörlerin listesini arşivden yeniden kur")
    parser.add_argument("--workers", type=int, help="kullanılacak çekirdek sayısı (varsayılan: hepsi)")
    args = parser.parse_args()
    if args.reselect:
        return reselect()
    if args.prepare:
        return prepare()
    table, controls = run(args.workers)
    first = ["kind", "tic", "period", "hours", "radius", "covered"]
    table.to_csv(RESULTS / "heldout.csv", index=False, float_format="%.5g")
    rest = [name for name in controls if name not in [*first, "scan", "score"]]
    controls[first + rest].to_csv(RESULTS / "heldout_controls.csv", index=False, float_format="%.5g")
    summary(table, controls)


if __name__ == "__main__":
    main()

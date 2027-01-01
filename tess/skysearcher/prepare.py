"""Seti hazırlar: ışık eğrilerini indirir ve 10 dakikalık adımlara indirip küçük dosyalara çevirir.

    python -m skysearcher.prepare            # data/stars.csv içindeki yıldızları indir
    python -m skysearcher.prepare --exam     # yalnızca sınavda kullanılanları indir
    python -m skysearcher.prepare --reselect # yıldız listesini NASA arşivlerinden yeniden kur
    python -m skysearcher.prepare --data data/new  # ikinci taramanın 11.192 yıldızı

Yıldızın 2 dakikalık ölçümü olmayan sektörlerde tam kare görüntülerden çıkarılan eğri indirilir. Yıldız listesi
yeniden kurulduysa ardından `python -m skysearcher.shared` çalıştırılmalıdır. FITS dosyaları diske yazılmaz, bellekte küçültülür. Yarıda kesilirse yeniden çalıştırmak kaldığı
yerden devam eder.
"""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from .cases import DATA, load_tables, raw_path
from .catalog import add_final, add_final2, add_final3, add_final4, file_url, full_frame, get, select
from .lightcurve import join_sectors, read_sector


def _store(job):
    """Bir grup yıldızı indirir. İndirme iş parçacıklarında, hesap bu sürecin çekirdeğinde yapılır."""
    group, data = job
    failures = []

    def one(row):
        try:
            return get(file_url(row["tic"], row["sector"], row["start"], row["code"])), None
        except Exception as error:  # eksik bir sektör yıldızın kalanını engellemesin
            return None, repr(error)[:120]

    with ThreadPoolExecutor(12) as pool:
        for tic, rows in group:
            sectors = {}
            for row, (content, error) in zip(rows, pool.map(one, rows)):
                if error:
                    failures.append((tic, row["sector"], error))
                    continue
                sectors[row["sector"]] = read_sector(content)
            try:
                lc = join_sectors(sectors)
            except ValueError as error:
                failures.append((tic, 0, str(error)))
                continue
            path = raw_path(tic, data)
            draft = path.with_suffix(".tmp.npz")
            np.savez_compressed(draft, time=lc.time, flux=lc.flux.astype(np.float32), segment=lc.segment.astype(np.int16))
            draft.replace(path)  # yarım dosya kalmasın
    return len(group), failures


def download(stars, data=DATA):
    """`data` klasöründeki files.csv'ye göre yıldızların eğrilerini data/raw içine indirir. Hazır olanları atlar."""
    raw_path(0, data).parent.mkdir(parents=True, exist_ok=True)
    wanted = [tic for tic in stars.tic if not raw_path(tic, data).exists()]
    files = pd.read_csv(data / "files.csv")
    rows = {tic: part.to_dict("records") for tic, part in files[files.tic.isin(wanted)].groupby("tic")}
    jobs = [([(tic, rows[tic]) for tic in wanted[i : i + 10]], data) for i in range(0, len(wanted), 10)]
    done, failures = 0, []
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        for i, future in enumerate(as_completed([pool.submit(_store, job) for job in jobs]), 1):
            count, failed = future.result()
            done += count
            failures += failed
            if i % 10 == 0 or i == len(jobs):
                print(f"{done}/{len(wanted)} yıldız hazır", flush=True)
    for failure in failures:
        print("İnmedi:", *failure)


def main():
    parser = argparse.ArgumentParser(description="Yıldız setini indirir.")
    parser.add_argument("--reselect", action="store_true", help="yıldız listesini yeniden kur")
    parser.add_argument("--exam", action="store_true", help="yalnızca sınav yıldızları")
    parser.add_argument("--data", type=Path, default=DATA, help="başka bir yıldız setinin klasörü, örneğin data/new")
    args = parser.parse_args()
    if args.reselect and args.data != DATA:
        parser.error("--reselect yalnızca ana seti kurar, --data ile kullanılamaz")
    DATA.mkdir(exist_ok=True)
    if args.reselect:
        stars, signals, files = select()
        for add in (add_final, add_final2, add_final3, add_final4):
            stars = add(stars, signals)
        stars.to_csv(DATA / "stars.csv", index=False, float_format="%.6g")
        signals.to_csv(DATA / "signals.csv", index=False)
        full_frame(files).to_csv(DATA / "files.csv", index=False)
    stars, _ = load_tables(args.data)
    if args.exam:
        stars = stars[stars.group != ""]
    download(stars, args.data)


if __name__ == "__main__":
    main()

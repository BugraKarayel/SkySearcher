# SkySearcher TESS

**English** | [Türkçe](README.md)

SkySearcher looks for Earth-size planet candidates in and just inside the habitable zones of small, cool stars. This is the
version of the [Kepler algorithm](../README.en.md) adapted to light curves from NASA's TESS telescope.

When a planet passes in front of its star, the star dims very slightly. This is called a transit. Its depth gives
the planet's radius and its repetition gives the orbital period. A transit says nothing about life, so
whatever is found is called a candidate.

Code comments, command output and the names in the output tables are in Turkish.

## Results

5,650 stars were scanned in about 6 minutes on a 4-core cloud machine. The search now covers not only the habitable zone but also the warm
orbits just inside it: planets receiving 0.15 to 6 times the light Earth gets (for comparison: Venus 1.9, Mercury 6.7).

- 124 signals passed the threshold. 40 are known planets and 8 are known candidates, including TOI-700 d and e and TOI-715 b
  in the habitable zone. The search was not told where they are.
- **TOI-2433.01** has no period in NASA's candidate table. The search found 65.459 days and 1.54 Earth radii. An
  independent 2026 study also gives 65.459 days ([arXiv:2607.23781](https://arxiv.org/abs/2607.23781)).
- **No new planet has been proven.** 73 signals are not in NASA's lists, and noise alone would give about 60. 31 passed vetting, most of them
  close to the threshold and probably noise. Two are already known: TIC 355815567 is the GJ 3514 candidate announced by
  [another search](https://github.com/eumemic/exoplanets) in 2026, and the 2.75-day signal of TIC 181804752 is most likely the planet LP 791-18 d,
  with a period 0.05% off the catalogue value.

The four most notable signals that are not in the lists. None is confirmed, all are only worth observing again:

| Star | Period | Radius | Light received (Earth = 1) | Transits | Score | Status |
|---|---|---|---|---|---|---|
| TIC 189017508 | 5.67 days | 1.4 Earth | 5.7, hot | 26 | 19.4 | The strongest. Same depth from 2018 to 2026 |
| TIC 437259912 | 11.54 days | 1.2 Earth | 3.4, hot | 6 | 13.7 | Also seen at the predicted time in a sector the search did not use (523 ± 154 ppm) |
| TIC 20305594 | 2.63 days | 1.0 Earth | 4.4, hot | 33 | 13.4 | Faint star, too little new data so far |
| TIC 153065527 (TOI-406) | 21.54 days | 1.1 Earth | 1.4, inner edge of the habitable zone | 9 | 11.4 | Weak. The star has two known planets. A [2024 study](https://arxiv.org/abs/2409.11083) found no third transit |

A faint binary star at the same position could also cause such dips. Of the weak leads of the previous scan, TIC 286201103 (score 12.9) and
TIC 198207255 (11.3) are still there.

![Folded transits](results/sekiller/transitler.png)

*Grey dots are single 10-minute measurements, coloured dots are half-hour averages, and the shaded band is the transit.
Blue: a known planet. Orange: three signals that are not in the lists.*

## Quick start

```
cd tess                         work inside this folder of the repository
python -m venv .venv
source .venv/bin/activate       (Windows: .venv\Scripts\activate)
pip install -r requirements.txt
python -m pytest                needs no download
python -m skysearcher.build     compiles the C++ core (on Windows first: pip install ziglang)
python -m skysearcher.prepare   downloads the light curves: 70,467 files, 1.8 GB on disk
```

`prepare` reads from the public Amazon copy of the NASA archive and takes about 20 minutes in the cloud. Add `--exam`
to download only the exam stars. If `data/raw` is left over from the previous version, delete it and download again, otherwise the
full-frame data will be missing.

```
python -m skysearcher.scan 150428135          TOI-700: finds planets d and e
python -m skysearcher.scan --all --limit 0    every star in the list
python -m skysearcher.vet                     vets the signals, writes results/vetted.csv
python -m skysearcher.recheck --tic 259902632 tests a signal on data the search did not use
python -m skysearcher.shared                  recomputes the shared-dip moments (the list is included)
python -m skysearcher.figures                 draws the figures
```

## What changed from Kepler

- **Stars.** 84,192 cool dwarfs have 2-minute data. Using the noise NASA measured for each star, only the 5,650
  where a planet of 1.6 Earth radii at the inner edge of the habitable zone would give at least 3 transits
  and a signal-to-noise ratio above 7 are scanned.
- **Sampling.** 2-minute measurements are averaged to 10 minutes.
- **Full-frame data.** After sector 56 TESS stopped taking 2-minute data for most cool dwarfs, but it still sends down full images
  of the sky. NASA's light curves from those images (TESS-SPOC) add 13,186 sectors for 2,213 stars. On 87 known signals the
  transit depth is 0.99 times (median) the depth in the 2-minute data.
- **Shared dips.** A planet dims only its own star. The search found 570 moments when dozens of stars dimmed together
  (`shared.py`). They hold 2% of the data but 30% of the deep dips, and are left out for every star.
- **Gaps.** Most stars are observed for a month at a time, years apart. The C++ search skips the empty stretches.
- **Score.** (S/N - floor + 5) + 0.2 × height - 2 × |ln(duration / expected duration)|. The floor is the value noise alone reaches at
  that period. The height is how many sigma the signal stands above the floor measured after the signal is removed, because on
  sparsely observed stars a signal raises its own floor.
- **Fast rotators.** Some cool dwarfs turn once every day or two, and their spots make the brightness wave up and down. Before
  these waves were removed, the noise was more than 1.2 times NASA's value on 7.2% of 5,680 stars. Now it is 0.2%.

## Exam

The threshold of 10.6 lets through 1% of 10,000 shuffled, planet-free light curves of 1,000 `limit` stars. It was measured
again for the wider range and did not change (10.63).

### This version against the previous one

The range was tested once on 800 `final3` stars that had never been used. The same injected planets were searched twice: with the previous
range (up to 2.5 times Earth's light) and with this version (up to 6 times).

| | Previous range | This version |
|---|---|---|
| Habitable zone, 800 random planets | 27.6% | 27.4% |
| Habitable zone, 1,600 hard planets (signal-to-noise ratio of 5 to 12) | 49.4% | 49.4% |
| Just inside it (1.5 to 6 times Earth's light), 800 random planets | 12.1% | **44.5%** |
| Just inside it, 1,600 hard planets | 21.6% | **63.3%** |
| False alarms on 1,600 planet-free curves | 19 | 17 |
| Artificial binaries taken for planets, grazing | 19/800 | 43/800 |
| Artificial binaries taken for planets, short-period | 7/800 | 13/800 |

- **Nothing is lost in the habitable zone.** For random planets the difference is between -1.6 and +1.0 points (95% confidence).
- **Binaries are the price.** A binary whose two eclipses look alike resembles a single planet at half its true period, and the wider range
  includes those half periods. After the light curve tests in `vet.py`, 22 grazing and 7 short-period binaries are left (9 and 5 with the previous
  range). Before trusting a candidate in the new region, twice its period should be checked too.

![Recall by signal strength](results/sekiller/bulma_orani.png)

*Share of injected planets found with the previous range (grey) and by this version (blue), by signal-to-noise ratio. Left: habitable zone. Right:
just inside it. The number under each pair is how many were injected.*

### Third exam

Tuning used only the `dev` and `tune` stars. The version was then frozen and ran once on 800 `final2` stars that had never been used. The
same injected planets were searched four times: with the old and the new search, on the old data (2-minute only) and on the new data (with
full-frame light curves). Each used its own threshold for 1% false alarms, taken from the `limit` stars. Signal strength is always
computed from the 2-minute data.

| | Old search, old data | New search, old data | Old search, new data | New search, new data |
|---|---|---|---|---|
| Injected planets found, 800 random ones | 22.9% | 25.5% | 25.4% | **27.8%** |
| Hard range: 1,600 with a signal-to-noise ratio of 5 to 12 | 41.7% | 46.9% | 46.8% | **52.8%** |
| False alarms on 1,600 planet-free curves | 21 | 18 | 21 | 20 |
| Artificial binaries taken for planets, grazing | 31/800 | 24/800 | 27/800 | 25/800 |
| Artificial binaries taken for planets, short-period | 7/800 | 5/800 | 7/800 | 8/800 |

- **The gain is not luck.** It is 3.3 to 6.5 points for random planets and 9.2 to 13.1 points in the hard range (95% confidence). In the
  hard range 210 planets were gained and 33 lost. About half comes from the new search and half from the new data.
- **False alarms came out at 1.25% on these stars** (20 of 1,600). All four options are similar, so the comparison is not affected.
- **The share looks low by design.** 489 of the 800 random planets have a signal-to-noise ratio below 5, too weak to be seen.
- **Loosening the checks did not help.** On the tuning stars, 48 of the 98 missed planets with a signal-to-noise ratio above 7 were dropped
  by the search's own checks. Each check was loosened in turn, but false alarms rose too, the threshold moved up and the gain vanished, so the
  checks stayed as they were. The gain comes from measuring the score against the floor and leaving out shared dips.

### Second exam

An earlier version, which added the removal of fast-rotator waves, was compared with the first one on 800 `final` stars: recall rose from
22.8% to 24.5%, and the time per star fell from 282 to 168 ms.

### First exam

The first version, with a threshold of 11.0, ran once on 548 `test` stars.

| | `test` |
|---|---|
| Injected planets found, all | 21% (16-24%) |
| Real planets found | 11 of 14 |
| Known false signals accepted | 4 of 135 |
| Synthetic binaries accepted | grazing 15 of 400, short-period 2 of 400 |
| Peak memory | 259 MB |

The missed planets are LP 890-9 c, TOI-1806.01 and TOI-2285.01.

The `test`, `final`, `final2` and `final3` stars have now been seen, so any change to the algorithm needs new stars for an independent exam.

## How the algorithm works

The readable version is `skysearcher/lightcurve.py` (cleaning) and `skysearcher/light.py` (searching). `cpp/` does the same work faster.

**Cleaning.** A sliding parabola that ignores outliers follows the star's slow changes and is divided out. The window is shortened
from 3 towards 0.8 days until shortening it no longer helps. For a fast-rotating spotted star, up to six regular waves are
fitted and subtracted first, and the result is used only if it clearly lowers the noise.

**Searching.**

1. **Score once.** One pass answers, for every point in the light curve, how clear a transit there would be.
2. **Add up.** For each period, these ready-made scores are summed. The classic method (BLS) folds the whole curve again
   for every period, which is where the speed difference comes from.
3. **Refine.** Only the best periods are measured again in fine steps. Dips clearly longer than a central transit are not tried.
4. **Check.** Are the transits equally deep, is the rest of the orbit quiet, is the radius plausible, does the
   dip look like a grazing binary?
5. **Remove and repeat.** The signal is erased and the search looks for planets underneath it.

## Limitations

- **Weak signals that are not in any catalogue are not discoveries.** With 5,650 stars, even a one-in-a-thousand fluke is
  expected about 6 times.
- A transit gives only a radius and a period.
- Star radii and temperatures come from the TESS Input Catalog, and their errors carry over to the planet radius.
- A real planet crossing very close to the edge of its star can be mistaken for a grazing binary and dropped.
- At least three transits are needed. A planet with only two measured transits is not listed, however strong its signal is.
- On sparsely observed stars, multiples of the period can be impossible to tell apart.
- Only stars with 2-minute data in at least one sector were scanned.
- Full-frame light curves come from sectors 27 to 81. Older ones were taken every 30 minutes, newer ones are not in the public copy yet.

## Data, references and license

Light curves: TESS, NASA, through MAST and its public Amazon copy, full-frame light curves from TESS-SPOC
([arXiv:2011.05495](https://arxiv.org/abs/2011.05495)), and MIT's QLP. Known planets and candidates: NASA Exoplanet Archive.
Spacecraft jitter in sector 1: [arXiv:1812.05881](https://arxiv.org/abs/1812.05881). Vetting follows ideas from LEO-Vetter,
[arXiv:2509.10619](https://arxiv.org/abs/2509.10619). Not trusting transits that coincide with many other signals follows the Skye test of the Kepler DR25
catalogue, [arXiv:1710.06758](https://arxiv.org/abs/1710.06758). Removing the waves of fast rotators follows ideas from
[arXiv:2402.06835](https://arxiv.org/abs/2402.06835) and [arXiv:2609.15493](https://arxiv.org/abs/2609.15493). Uniform re-analysis of TESS cool dwarf candidates:
[arXiv:2607.23781](https://arxiv.org/abs/2607.23781).

The code is released under the [MIT license](../LICENSE).

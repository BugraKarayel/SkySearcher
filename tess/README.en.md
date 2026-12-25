# SkySearcher TESS

**English** | [Türkçe](README.md)

SkySearcher looks for Earth-size planet candidates in the habitable zones of small, cool stars. This is the
version of the [Kepler algorithm](../README.en.md) adapted to light curves from NASA's TESS telescope.

When a planet passes in front of its star, the star dims very slightly. This is called a transit. Its depth gives
the planet's radius and its repetition gives the orbital period. A transit says nothing about life, so
whatever is found is called a candidate.

Code comments, command output and the names in the output tables are in Turkish.

## Results

5,650 stars were scanned in about 4.5 minutes on a 4-core cloud machine.

- 69 signals passed the threshold. 14 are known planets and 3 are known candidates, including TOI-700 d and e and TOI-715 b
  in the habitable zone. The search was not told where they are.
- **TOI-2433.01** has no period in NASA's candidate table. The search found 65.459 days and 1.54 Earth radii. An
  independent 2026 study also gives 65.459 days ([arXiv:2607.23781](https://arxiv.org/abs/2607.23781)).
- **No new planet has been proven.** 44 signals are not in NASA's lists, and noise alone would give about 50. 13 weak ones passed vetting.
  For 6 of them some transits fall in QLP data the search had not used, and none shows up there with confidence.
- **Older leads got weaker.** One of the 4 transits of TIC 441503832, the habitable-zone lead of the previous scan, falls at a moment when many
  stars dimmed together. TIC 219704346 shows no transit in the new full-frame data. Neither counts as a lead any more.

The two most notable weak signals. Neither is confirmed, both are only worth observing again:

| Star | Period | Radius | Light received | Transits | Weak point |
|---|---|---|---|---|---|
| TIC 286201103 (TOI-6008) | 7.22 days | 0.94 Earth | 2.47 of Earth's, too hot | 31 | No independent new data |
| TIC 198207255 | 8.99 days | 1.34 Earth | 1.64 of Earth's, hot | 69 | New data point the same way but are unclear: random moments give the same result 7% of the time |

![Folded transits](results/sekiller/transitler.png)

*Grey dots are single 10-minute measurements, coloured dots are half-hour averages, and the shaded band is the transit.
Top: a known planet and a known candidate. Bottom: the two weak signals.*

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

The threshold of 10.6 lets through 1% of 10,000 shuffled, planet-free light curves of 1,000 `limit` stars.

### This version against the previous one

Tuning used only the `dev` and `tune` stars. The version was then frozen and ran once on 800 `final2` stars that had never been used. The
same injected planets were searched four times: with the old and the new search, on the old data (2-minute only) and on the new data (with
full-frame light curves). Each used its own threshold for 1% false alarms, taken from the `limit` stars. Signal strength is always
computed from the 2-minute data.

| | Old search, old data | New search, old data | Old search, new data | This version |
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

![Recall by signal strength](results/sekiller/bulma_orani.png)

*Share of injected planets found by the previous version (grey) and this one (blue), by signal-to-noise ratio. The number under each pair is how
many were injected.*

### Second exam

The previous version, which added the removal of fast-rotator waves, was compared with the first one on 800 `final` stars: recall rose from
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

The `test`, `final` and `final2` stars have now been seen, so any change to the algorithm needs new stars for an independent exam.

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

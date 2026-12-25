# SkySearcher TESS

**English** | [Türkçe](README.md)

SkySearcher looks for Earth-size planet candidates in the habitable zones of small, cool stars. This is the
version of the [Kepler algorithm](../README.en.md) adapted to light curves from NASA's TESS telescope.

When a planet passes in front of its star, the star dims very slightly. This is called a transit. Its depth gives
the planet's radius and its repetition gives the orbital period. A transit says nothing about life, so
whatever is found is called a candidate.

Code comments, command output and the names in the output tables are in Turkish.

## Results

5,650 stars were scanned in about 4 minutes on a 4-core cloud machine.

- 68 signals passed the threshold. 14 are known planets and 3 are known candidates, including TOI-700 d and e and TOI-715 b
  in the habitable zone. The search was not told where they are.
- **TOI-2433.01** has no period in NASA's candidate table. The search found 65.460 days and 1.57 Earth radii. An
  independent 2026 study gives 65.459 days ([arXiv:2607.23781](https://arxiv.org/abs/2607.23781)).
- No new planet has been proven. 5 weak signals passed vetting and are not in NASA's lists. Two (TIC 259902632 and TIC 219704346)
  did not show up in a measurement the search had not used. TIC 122574885 (61.09 days) is borderline: shuffled data of the same
  star reach its score in 9 of 1,000 trials. The other two are unconfirmed as well, and are only leads worth observing again:

| Star | Period | Radius | Light received | Transits | Weak point |
|---|---|---|---|---|---|
| TIC 441503832 | 22.14 days | 1.42 Earth | 0.78 of Earth's, in the habitable zone | 4 | Only 4 transits |
| TIC 286201103 (TOI-6008) | 7.22 days | 0.94 Earth | 2.47 of Earth's, too hot | 31 | Each transit alone is lost in the noise |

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
python -m skysearcher.prepare   downloads the light curves: 57,281 files, 1.5 GB on disk
```

`prepare` reads from the public Amazon copy of the NASA archive and took 13 minutes in the cloud. Add `--exam`
to download only the exam stars.

```
python -m skysearcher.scan 150428135          TOI-700: finds planets d and e
python -m skysearcher.scan --all --limit 0    every star in the list
python -m skysearcher.vet                     vets the signals, writes results/vetted.csv
python -m skysearcher.recheck --tic 259902632 tests a signal on data the search did not use
python -m skysearcher.figures                 draws the figures
```

## What changed from Kepler

- **Stars.** 84,192 cool dwarfs have 2-minute data. Using the noise NASA measured for each star, only the 5,650
  where a planet of 1.6 Earth radii at the inner edge of the habitable zone would give at least 3 transits
  and a signal-to-noise ratio above 7 are scanned.
- **Sampling.** 2-minute measurements are averaged to 10 minutes.
- **Gaps.** Most stars are observed for a month at a time, years apart. The C++ search skips the empty stretches.
- **Score.** Signal-to-noise plus the height of the peak above the periodogram floor. The floor is measured after the
  signal is removed, because on sparsely observed stars a signal raises its own floor. A dip much shorter or longer than
  expected loses points.
- **Fast rotators.** Some cool dwarfs turn once every day or two, and their spots make the brightness wave up and down. Before
  these waves were removed, the noise was more than 1.2 times NASA's value on 7.2% of 5,680 stars. Now it is 0.2%.
- **Vetting.** Dips that appear on many stars at the same moment come from the telescope and are not counted.

## Exam

The threshold of 10.8 lets through 1% of planet-free light curves on the `dev` and `tune` stars.

### This version against the first one

Both versions ran once on 800 `final` stars that had played no part in tuning. They saw the same 2,400 injected planets and
3,200 planet-free light curves. Each used its own threshold for 1% false alarms.

| | First version | This version |
|---|---|---|
| Injected planets found, all | 22.8% (547) | 24.5% (588) |
| Those with a signal-to-noise ratio of 7 to 10 | 65% | 70% |
| On the 59 fast rotators whose noise clearly dropped | 9/177 | 44/177 |
| Artificial binaries taken for planets | grazing 33/800, short-period 7/800 | grazing 31/800, short-period 4/800 |
| Cleaning and searching, per star | 282 ms | 168 ms |

- **The gain is real but small.** The difference is between 1.0 and 3.0 points (95% confidence). Of the 41 extra
  planets, 35 are on fast rotators.
- **The share looks low by design.** 1,464 of the 2,400 planets have a signal-to-noise ratio below 5, too weak to be seen.
- **One known planet was lost.** TOI-5716 b barely passed the old threshold (11.20). Its transit is shorter than expected, so its new
  score is 10.33, below the threshold.
- **The list is cleaner.** Signals above the threshold fell from 95 to 68. Known planets and candidates went from 18 to 17, and
  everything else from 77 to 51.

![Recall by signal strength](results/sekiller/bulma_orani.png)

*Share of injected planets found by this version, by signal-to-noise ratio. The number under each bar is how many were injected.*

### First exam

The first version, with a threshold of 11.0, ran once on 548 `test` stars.

| | `test` |
|---|---|
| Injected planets found, all | 21% (16-24%) |
| Real planets found | 11 of 14 |
| Known false signals accepted | 4 of 135 |
| Synthetic binaries accepted | grazing 15 of 400, short-period 2 of 400 |
| Peak memory | 259 MB |

The missed planets are LP 890-9 c, TOI-1806.01 and TOI-2285.01. This version finds the same number of known planets in `dev` and
`test` (17) and accepts 4 instead of 5 of the false signals there. Those stars had been seen before, so this is not independent evidence.

The `test` and `final` stars have now been seen, so any change to the algorithm needs new stars for an independent exam.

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
- Only stars with 2-minute data were scanned.

## Data, references and license

Light curves: TESS, NASA, through MAST and its public Amazon copy, and MIT's QLP. Known planets and candidates: NASA Exoplanet Archive.
Spacecraft jitter in sector 1: [arXiv:1812.05881](https://arxiv.org/abs/1812.05881). Vetting follows ideas from LEO-Vetter,
[arXiv:2509.10619](https://arxiv.org/abs/2509.10619). Removing the waves of fast rotators follows ideas from
[arXiv:2402.06835](https://arxiv.org/abs/2402.06835) and [arXiv:2609.15493](https://arxiv.org/abs/2609.15493). Uniform re-analysis of TESS cool dwarf candidates:
[arXiv:2607.23781](https://arxiv.org/abs/2607.23781).

The code is released under the [MIT license](../LICENSE).

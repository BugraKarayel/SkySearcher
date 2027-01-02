# SkySearcher

**English** | [Türkçe](README.md)

SkySearcher looks for Earth-size planet candidates in and around the habitable zones of small, cool
stars, using light curves from NASA's Kepler telescope. It is built to run fast on an ordinary laptop.

In its exam on 251 stars it found as many injected planets as the classic Box Least Squares (BLS) search
(54% each at a 1% false alarm rate), while the search step was about 100 times shorter.

All 5,496 cool stars that Kepler observed have now been searched. The search found 35 of the 39 known small planets and
candidates, no certain new planet, and four weak signals worth checking with other data. See the
[survey report](survey/README.en.md).

This page covers the Kepler version. A version for NASA's TESS telescope, with its own code, tests, results and
[documentation](tess/README.en.md), is in the `tess/` folder. It adds a small deep learning network that sorts out binary stars and noise,
a search for second planets around 180 known hosts, and a habitability assessment. Its two scans cover 16,842 stars. They found known planets
such as TOI-700 d and e without being told where they are, but proved no new planet: other researchers had already announced the strongest
new signals, and most of the rest cannot be told from noise. On sectors the search never used,
3 of 12 weak signals were supported and none is confirmed.

Code comments, command output and the names in the output tables are in Turkish. This page explains
them where they matter.

## Contents

- [What it does](#what-it-does)
- [Quick start](#quick-start)
- [Scanning stars](#scanning-stars)
- [How the algorithm works](#how-the-algorithm-works)
- [The C++ core](#the-c-core)
- [Star set](#star-set)
- [Results](#results)
- [Running the exam yourself](#running-the-exam-yourself)
- [Limitations](#limitations)
- [Project layout](#project-layout)
- [Data, references and license](#data-references-and-license)

## What it does

When a planet passes in front of its star, the star dims very slightly. This is called a transit. The
depth of the dip gives the planet's radius relative to the star, and the time between dips gives its
orbital period. The period, together with the star's properties, tells how much light the planet receives.

A transit says nothing about whether a planet has an atmosphere, water or life. Everything SkySearcher
reports is therefore a *candidate*, not a confirmed or habitable planet.

## Quick start

You need Python 3 with `pip`.

```
git clone https://github.com/BugraKarayel/SkySearcher.git
cd SkySearcher
python -m venv .venv
.venv\Scripts\activate          # Windows. On Linux and macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest                # works without downloading any data
```

The C++ core is optional, but it makes a scan 4 to 5 times faster on one core, and faster still on several:

```
pip install ziglang             # needed on Windows: provides the compiler
python -m skysearcher.build     # compiles the core for this computer's processor
python -m skysearcher.speed     # compares the Python and C++ versions on this computer
```

On Linux and macOS the build uses the system's `g++` or `clang++`, and falls back to `ziglang` if neither
exists. The compiled file is tuned to the processor it was built on, so build it again on each computer.
If the code in `cpp/` has changed since the core was built, the program says so. Build the core again then.

`speed` reads real light curves and downloads the ones it needs. To download the whole star set in advance:

```
python -m skysearcher.prepare   # about 11 GB of traffic, 720 MB on disk
python -m skysearcher.audit     # checks the set against the NASA catalogue
```

If `prepare` is interrupted, run it again and it continues where it stopped. A file that does not arrive is requested five times, with
growing pauses. A star that cannot be downloaded does not stop the others: it is listed at the end and the command ends with exit code 1.
A half-written or damaged light curve file is deleted and downloaded again.

## Scanning stars

Give one or more Kepler star numbers (`kepid`):

```
python -m skysearcher.scan 8120608 6497146
```

These two are Kepler-186 and Kepler-438. The output is:

```
  kepid  periyot (gün)  yarıçap  ışık (Dünya=1)  puan                                      sonuç
6497146         35.233     0.99            1.64  26.7 Dünya boyutunda, yaşanabilir bölge dışında
8120608         22.408     1.15            2.46  27.6 Dünya boyutunda, yaşanabilir bölge dışında
8120608        129.945     0.88            0.24  16.2       Dünya boyutunda, yaşanabilir bölgede
```

The last two rows are the known planets Kepler-186 e and f.

| Column | Meaning |
|---|---|
| `kepid` | Kepler star number |
| `periyot (gün)` | Orbital period in days |
| `yarıçap` | Radius, Earth = 1 |
| `ışık (Dünya=1)` | Light received from the star, Earth = 1 |
| `puan` | Score: how far the signal stands above the background, in sigma |
| `sonuç` | Summary. `Dünya boyutunda`: Earth-size (0.8 to 1.25 Earth radii). `yaşanabilir bölgede` / `dışında`: inside / outside the habitable zone (0.22 to 1.5 times Earth's light). `aday yok`: no candidate |

Only candidates scoring above 9.2 are listed. 1% of planet-free light curves pass that score on the `dev` stars, and
1.5% over all cool stars, so not everything on the list is a planet. The measured radius came out 3% too small (median) for
injected planets. For real stars, the error in the star's own radius comes on top of that.

Options:

- `--group quiet|planet|decoy` scans a whole group from the star set.
- `--workers N` limits the number of processor cores. By default the C++ core uses all of them.

A star outside the set also works if it is in Kepler's list of dwarfs cooler than 4,200 K. Missing light
curves are downloaded automatically. If a download fails, one line reports it, the other stars are still scanned, and the command
ends with exit code 1.

## How the algorithm works

The readable version is [`skysearcher/light.py`](skysearcher/light.py).

**Cleaning.** Stars change brightness by themselves, mostly because of spots and rotation. A sliding
parabola that ignores outliers follows this slow change and is divided out. The window is shortened from 3
towards 0.8 days until shortening it no longer helps, and the length that best preserves the signal-to-noise
ratio is kept for each star. Upward jumps such as flares are removed. Downward points are never removed, since
they may be transits.

No window is short enough for a spotted star that turns once every day or two. For such a star, up to six regular
waves are fitted and subtracted first. The result is used only if it clearly lowers the noise.

**Searching.**

1. **Score once.** For every point in the light curve, a single pass answers "how significant would a
   transit here be?"
2. **Add up.** For each trial period, these ready-made scores are added together. BLS instead refolds the
   whole light curve for every period. This is the main source of the speed difference.
3. **Refine.** Only the best 100 periods are measured again in fine steps.
4. **Check.** Are the transits of similar depth? Is the rest of the orbit quiet? Is the period a multiple
   of a faster inner planet's period? Is the radius below 4 Earth radii?
5. **Reject binary stars.** Two stars eclipsing each other can imitate a planet. There are three clues:
   - The dip is much shorter than a central transit would be, and looks V-shaped. This suggests a grazing binary.
   - Dips repeat between the transits with a period as short as 0.2 days. The signal is then a multiple of
     a short-period binary.
   - A second dip appears at the same period after the first signal is removed. This is a secondary
     eclipse, and the first signal is withdrawn as well.
6. **Remove and search again.** The data of an explained signal is erased, and the search is repeated for
   weaker planets hidden beneath it.

## The C++ core

Cleaning and searching are both implemented in [`cpp/`](cpp). Downloading, tables and the exam stay in
Python because they take no time during a scan. `scan` uses the core automatically once it is compiled.

Average over 94 stars on a 4-core cloud machine, measured before the binary-star checks were added:

| Per star | Python | C++ |
|---|---|---|
| Cleaning | 191 ms | 27 ms |
| Searching | 162 ms | 52 ms |
| Total, one core | 353 ms | 79 ms |
| Including file reading, 4 cores | | 22 ms (about 160,000 stars per hour) |

The current cleaning step skips short windows that cannot help. It takes 26 ms instead of 36 ms on the `final` stars.

The loops of the Python version were already compiled to machine code by numba. Most of the gain comes from
fitting the work to the processor, not from the language:

- **The median is found by counting, not sorting.** The previous window's median is a good first guess, and the
  processor counts the smaller values eight at a time.
- **The search adds 16-bit integers.** One instruction handles sixteen numbers instead of eight. The unit is
  chosen for each star so that sums cannot overflow.
- **32 neighbouring periods are processed together.** They read the same small part of memory, so the data
  stays in the fastest cache.
- **The refining step measures neighbouring start times together.**

Both versions agree. On all 377 stars of the first set, the candidates above the threshold matched. After
the binary-star checks were added, 681 of 682 `dev` and `tune` cases gave the same candidates, and the score
of the remaining one was right at the threshold (9.2003).

On every change, GitHub runs the tests on both Linux and Windows machines, compiles the core there and compares it with
the Python version (`.github/workflows/tests.yml`). If the core cannot be compiled there, the tests fail.
The Windows build was also tested on 21 stars under Wine.

## Star set

The set has 1,511 Kepler stars, listed in [`data/stars.csv`](data/stars.csv). Their known signals are in
[`data/signals.csv`](data/signals.csv). The light curves themselves are not in the repository, because
`prepare` can download them from the NASA archive.

There are three groups:

- **`quiet`**: randomly chosen stars with no known candidate. They measure false alarms, and artificial
  planets are injected into them.
- **`planet`**: stars with real planets or strong candidates near the habitable zone, such as Kepler-186 f and
  Kepler-1649 c.
- **`decoy`**: stars with false signals that look like planets, mostly eclipsing binaries.

| Split | Quiet | Planet | Decoy | Used for |
|---|---|---|---|---|
| `dev` | 100 | 10 | 16 | Tuning |
| `tune` | 0 | 5 | 51 | Tuning |
| `test` | 200 | 20 | 31 | First exam. Already seen, so no longer independent. |
| `fresh` | 200 | 11 | 102 | Exam of the binary-star checks. Also seen by now. |
| `tune2` | 200 | 0 | 40 | Tuning |
| `final` | 400 | 5 | 120 | Exam of the new cleaning step. Also seen by now. |

All stars in `dev` and `test`, and the `quiet` stars up to `tune2`, are cooler than 4,200 K. Almost all false signals on
such stars were used up by the first set, so later decoys and planets come from hotter stars: up to 5,000 K in `tune` and
`fresh`, up to 5,400 K in `tune2` and `final`. The full survey has seen every cool star, so half of the `quiet` stars in
`final` are between 4,200 and 4,500 K and had never been looked at.

Injected planets have 0.7 to 1.7 Earth radii and receive 0.22 to 1.5 times Earth's light. They are added to
the raw light curve before cleaning, so any damage done by cleaning is measured too.

**Rule:** only `dev`, `tune` and `tune2` may be used for tuning. An exam split is run once, at the very end. If the
algorithm changes again, it needs new stars.

An audit of the set found:

- All 52 known planets and candidates appear above 3 sigma in the cleaned light curves, at the times given
  by the catalogue.
- Cleaning keeps 89% of the depth of injected transits (median).
- 59% of the injected planets have an expected signal-to-noise ratio above 7. The rest were left hard on purpose.

## Results

### First exam: comparison with BLS and TLS

This exam used the version *before* the binary-star checks. It ran once on the 251 `test` stars, which had not
been used for tuning, with 200 injected planets, 400 planet-free light curves, 24 real planets or candidates
and 31 decoys. Times are for one core of a cloud machine. Ranges in brackets are 95% confidence intervals.
"Fast TLS" is this project's quicker form of Transit Least Squares.

| | SkySearcher | BLS | Fast TLS |
|---|---|---|---|
| Injected planets found at 1% false alarms | 54% (46-60%) | 54% (44-60%) | 52% (44-58%) |
| Real planets found | 22/24 | 17/24 | 19/24 |
| Decoys taken for planets | 8/31 | 17/31 | 17/31 |
| Search time per star | 0.11 s | 10.5 s | 16.6 s |
| Stars per hour, search only | 33,500 | 340 | 220 |
| Peak memory | 202 MB | 224 MB | 265 MB |

- **On injected planets the three methods are equal.** The difference between SkySearcher and BLS is between
  -2 and +6 points, which cannot be told apart from zero. The gain is speed.
- **Cleaning takes time too,** about 0.2 seconds per star in Python. Counting it, SkySearcher scans about 11,500 stars per
  hour and is about 34 times faster than BLS.
- **Signal strength sets the limit.** The Python version found 96% of planets with a signal-to-noise ratio above
  10, 65% between 7 and 10, and only 5% below 7.
- **The lead on real planets rests on a small number.** 24 signals are too few for a precise rate.

### Second exam: binary-star checks

This ran once on 313 `fresh` stars, after the thresholds were fixed, using the C++ version. Both versions saw the
same cases.

| | Before | After |
|---|---|---|
| Real decoys taken for planets | 8/102 | 2/102 |
| Artificial grazing binaries taken for planets | 204/400 (51%) | 14/400 (3.5%) |
| Artificial short-period binaries taken for planets | 23/400 (5.8%) | 3/400 (0.8%) |
| Injected planets found | 232/400 (58.0%) | 226/400 (56.5%) |
| Real planets found | 12/12 | 12/12 |

The cost is small: of every 100 injected planets the old version found, 2 or 3 are now rejected. The artificial binaries
are a simplified model with a dark companion on a circular orbit, so rates on real binaries may differ.

### Third exam: the new cleaning step

This ran once on the 525 `final` stars. Both versions saw the same 1,200 injected planets and 1,600 planet-free light
curves. Only the cleaning differs, the search is the same. Both had the same threshold (9.53 at 1% false alarms).

| | Old cleaning | New cleaning |
|---|---|---|
| Injected planets found | 501/1,200 (41.8%) | 503/1,200 (41.9%) |
| Real decoys taken for planets | 2/120 | 2/120 |
| Artificial grazing binaries taken for planets | 11/400 | 11/400 |
| Artificial short-period binaries taken for planets | 1/400 | 1/400 |
| Real planets found | 4/5 | 4/5 |
| Cleaning time per star | 36 ms | 26 ms |

- **For Kepler, the gain is speed only.** The share of planets found did not change, because removing waves did not lower the
  noise by more than 20% on any of these 400 stars. The new step is for fast-rotating spotted stars, which are rare in Kepler.
- **The share is lower than in earlier exams because of the stars.** Stars between 4,200 and 4,500 K are larger, so the same
  planet leaves a shallower dip. The share is 58% in the cool half and 26% in the hotter half.
- **The threshold is slightly loose.** On the `final` stars, 2.1% of planet-free curves pass 9.2, and 1.6% of those cooler
  than 4,200 K. The full survey also found 1.5%. Use 9.5 for a true 1%.

## Running the exam yourself

```
python -m skysearcher.evaluate skysearcher.detectors:bls --split dev --limit 4     # quick try
python -m skysearcher.evaluate skysearcher.detectors:bls --split dev               # full exam
python -m skysearcher.evaluate skysearcher.native:light --split dev --binaries 2   # with artificial binaries
```

The third command needs the compiled core. Use `skysearcher.light:light` for the Python version. Results are written to
`results/`, which is not in the repository. An interrupted exam continues when you repeat the command. Add
`--fresh` if you changed the method. With `--limit` the threshold comes from only a few light curves, so those
numbers only show that the code runs.

| Output | Meaning |
|---|---|
| `recall`, `recall_95` | Share of injected planets found at the score that 1% of planet-free curves pass, and its 95% confidence interval |
| `recall_by_snr` | The same share, split by signal-to-noise ratio |
| `alias_rate` | Planet seen, but at a multiple or fraction of its period |
| `real_planets_found`, `decoys_accepted` | Real planets found, and decoys taken for planets |
| `grazing_accepted`, `short_accepted` | Artificial binaries taken for planets |
| `stars_per_hour_per_core` | Search speed on one core |
| `peak_mb`, `search_mb` | Peak memory of the whole process, and the part due to the search |

To compare two methods on the same cases, run the exam for both and pass the two result files:

```
python -m skysearcher.report results/bls_dev.csv results/light_dev.csv
```

To try your own method, write a function `detector(lc, star)` that returns a list of `Candidate` objects, and
pass it as `module:function`. See [`skysearcher/detectors.py`](skysearcher/detectors.py) for examples.

## Limitations

- A real planet crossing very close to the star's edge cannot be told apart from a grazing binary and may be rejected.
- The expected transit length comes from the catalogued radius and mass of the star. If the catalogued
  radius is too large, a real planet's transit looks too short. A very elongated orbit can have the same effect.
- Star properties come from the Kepler DR25 catalogue, and some have been corrected since. The search range is
  wider than the habitable zone for this reason.
- The exam only covers false signals that can be recognised from the light curve. The `scan` command cannot spot light
  leaking in from a neighbouring star. `pixels.py` does that with image data.
- Every cool Kepler star has now been searched. If the algorithm changes again, an independent exam needs new stars hotter
  than 4,200 K.
- The [full survey](survey/README.en.md) was made with the old cleaning step. The new one changes only a very small number of
  restless stars, so the survey was not repeated.
- Artificial transits are added after Kepler's own corrections, so small losses in that step are not measured.
- Some "planet-free" light curves may contain an undiscovered planet. This makes the false alarm rate look
  slightly higher than it is.

## Project layout

| File | Contents |
|---|---|
| `skysearcher/catalog.py` | Star selection, downloads from the NASA archive |
| `skysearcher/lightcurve.py` | Reading FITS files, removing the star's own changes and rotation waves |
| `skysearcher/light.py` | The search algorithm, readable Python version |
| `skysearcher/scan.py` | The star scanning command |
| `skysearcher/survey.py`, `vet.py`, `pixels.py` | The full survey, vetting its signals, the pixel check |
| `skysearcher/publish.py`, `figures.py` | Tables and plots in `survey/` |
| `survey/` | Report, candidate list and plots of the full survey |
| `skysearcher/build.py`, `native.py`, `speed.py` | Compiling, calling and timing the C++ core |
| `skysearcher/detectors.py` | Reference methods: BLS and TLS |
| `skysearcher/cases.py` | Artificial transits and binaries, shuffled light curves, exam cases |
| `skysearcher/evaluate.py`, `report.py` | The exam, and comparing methods |
| `skysearcher/prepare.py`, `audit.py` | Preparing and checking the star set |
| `cpp/clean.cpp`, `cpp/search.cpp` | C++ cleaning and searching |
| `cpp/simd.hpp`, `cpp/api.cpp` | Vector registers, functions called from Python |
| `tests/` | Tests, including a check that Python and C++ agree |

## Data, references and license

Star and signal tables come from the [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/)
(Kepler DR25). Light curves come from [MAST](https://archive.stsci.edu/).

The reference methods are Box Least Squares (Kovács et al. 2002) and Transit Least Squares (Hippke and Heller
2019). The habitable zone limits are close to the optimistic limits of Kopparapu et al. (2013).

The code is released under the [MIT license](LICENSE).

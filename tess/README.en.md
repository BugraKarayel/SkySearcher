# SkySearcher TESS

**English** | [Türkçe](README.md)

SkySearcher looks for Earth-size planet candidates in and just inside the habitable zones of small, cool stars. This is the
version of the [Kepler algorithm](../README.en.md) adapted to light curves from NASA's TESS telescope.

When a planet passes in front of its star, the star dims very slightly. This is called a transit. Its depth gives
the planet's radius and its repetition gives the orbital period. A transit says nothing about life, so
whatever is found is called a candidate.

Code comments, command output and the names in the output tables are in Turkish.

## Results

5,650 stars were scanned on a 4-core cloud machine. The search covers orbits receiving 0.15 to 6 times the light Earth gets (for
comparison: Venus 1.9, Mercury 6.7). A small [deep learning network](#the-deep-learning-network) looks at every signal that was found and says whether
it resembles a planet, a binary star or noise.

- 102 signals passed the limits. 40 are known planets and 8 are known candidates, including TOI-700 d and e and TOI-715 b
  in the habitable zone. The search was not told where they are.
- TOI-1231 b is the only known planet the network wrongly dropped. LHS 1140 c, TOI-789 c and TOI-1266 c, which the previous version dropped, now pass.
- **TOI-2433.01** has no period in NASA's candidate table. The search found 65.459 days and 1.57 Earth radii. An
  independent 2026 study also gives 65.459 days ([arXiv:2607.23781](https://arxiv.org/abs/2607.23781)).
- **No new planet has been proven.** 53 signals are not in NASA's lists, and noise alone would give about 50. 25 passed
  vetting, and those with a score below 11 are probably noise.

The most notable signals that are not in the lists. None is confirmed, all are only worth observing again. "Binary / noise" are the two answers of the network: zero
means undecided and negative values look like a planet.

| Star | Period | Radius | Light received (Earth = 1) | Transits | Score | Binary / noise | Status |
|---|---|---|---|---|---|---|---|
| TIC 189017508 | 5.67 days | 1.4 Earth | 5.7, hot | 26 | 19.4 | -3.3 / -16.0 | The strongest. The same signal was [announced by Ronak Patel](https://github.com/ronak14p/tic-189017508-super-earth-candidate) in December 2026. The star itself dims |
| TIC 437259912 | 11.54 days | 1.2 Earth | 3.4, hot | 6 | 13.7 | -0.9 / -8.1 | Also in [Claybrook's list](https://github.com/AClaybrook/tess-planet-candidates). The star itself dims. Its position in Gaia wobbles slightly more than expected (RUWE 1.45), so it may have an unseen companion |
| TIC 20305594 | 2.63 days | 1.0 Earth | 4.4, hot | 33 | 13.4 | -1.2 / -7.3 | Not in the other lists we checked. The star itself dims, but the dip is a little long for this orbit |
| TIC 286201103 (TOI-6008) | 7.22 days | 0.9 Earth | 2.5, hot | 31 | 12.9 | -2.4 / -7.7 | The star has a known planet. Two faint stars 13 and 14 arcseconds away could not be ruled out |
| TIC 27305542 | 6.43 days | 1.5 Earth | 1.9, hot | 7 | 12.3 | -1.2 / -4.8 | The star itself dims. It was observed in only two sectors |
| TIC 153065527 (TOI-406) | 21.54 days | 1.1 Earth | 1.4, inner edge of the habitable zone | 9 | 11.4 | -0.1 / -0.5 | Weak, and the network is undecided too. A faint neighbour 5 arcseconds away could not be ruled out. A [2024 study](https://arxiv.org/abs/2409.11083) found no third transit |

Where the light drops was measured by comparing the pixels that dim during transit with the neighbours in the Gaia catalogue. TIC 355815567 and
TIC 417732194 in our list were also announced by [other](https://github.com/eumemic/exoplanets) [searches](https://github.com/AClaybrook/tess-planet-candidates).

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
python -m skysearcher.prepare   downloads the light curves: 78,647 files, 2 GB on disk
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
python -m skysearcher.real --prepare          downloads the curves of NASA's real signals (6,874 files)
python -m skysearcher.real                    tests the network on those signals, writes results/real.csv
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

A signal must meet three conditions to count as a planet: a score above 8.5, evidence (score minus the network's noise answer) above 9.2, and a
binary answer of at most 0.7. The limits were chosen together: 0.9% of 10,000 shuffled, planet-free light curves of 1,000 `limit` stars pass all three.

### This version against the previous one

The network used to give one answer: not a planet. It now answers separately for binary stars and for noise. The network and the limits were frozen
and then tested once on 800 `final5` stars that had never been scanned. The search is the same in both versions, so both rules were applied to the same
candidates from 9,600 questions.

| | Previous version (one answer) | This version (three answers) |
|---|---|---|
| Neighbouring binaries taken for planets | 153/800 | **132/800** |
| Eclipses with the shape of a real binary taken for planets | 247/800 | **223/800** |
| Grazing binaries taken for planets | 66/800 | 56/800 |
| Short-period binaries taken for planets | 7/800 | 12/800 |
| False alarms on 1,600 planet-free curves | 19 | 20 |
| Habitable zone, 800 random planets found | 6.1% | 6.5% |
| Habitable zone, 1,600 hard planets (signal-to-noise ratio of 5 to 12) | 33.9% | **36.1%** |
| Just inside it (1.5 to 6 times Earth's light), 800 random planets | 19.4% | 20.4% |
| Just inside it, 1,600 hard planets | 60.0% | **61.0%** |

- **More planets and fewer binaries at the same false alarm rate.** The gain is 1.0 to 2.2 points for hard planets, and binaries fall by 0.9 to 2.2
  points (95% confidence). It is small but not chance: 79 planets were gained and 28 lost.
- **The gain comes from weak signals.** A signal with a borderline score but a very clean shape can now pass.
- **Short-period binaries are unclear.** The rise from 7 to 12 may be chance, the numbers are small.
- **The rates are lower than in earlier exams.** These stars lie just below the scan limit, so they are noisier or were observed for less time. The
  comparison is fair because both versions saw the same stars, but the scanned stars do better.

![Binaries taken for planets](results/sekiller/cift_yildizlar.png)

*Share of artificial binaries taken for planets by the previous version (grey) and this one (blue), lower is better. From left to right:
neighbouring binaries, real eclipse shapes, grazing binaries, short-period binaries.*

![Recall by signal strength](results/sekiller/bulma_orani.png)

*Share of injected planets found by the previous version (grey) and by this one (blue), by signal-to-noise ratio. Left: habitable zone. Right:
just inside it. The number under each pair is how many were injected.*

### On real false positives

The binaries above are artificial. `real.py` also measures the network on real signals from NASA's table: confirmed planets, and candidates that
turned out to be false. None of them was used in training. Of the signals the search finds, the network rejects:

| | Previous version | This version | 95% interval of this version |
|---|---|---|---|
| Cool stars, false positives | 16/21 | 16/21 | 53-92% |
| Cool stars, planets (wrongly) | 7/207 | **5/208** | 1-6% |
| Hotter stars (4,500-7,500 K), false positives | 78/125 | **86/125** | 60-77% |
| Hotter stars, planets (wrongly) | 18/283 | **10/283** | 2-6% |

- **The limit is looser on stars with a known planet.** A new signal on such a star is about 20 times more likely to be real
  ([arXiv:2103.12538](https://arxiv.org/abs/2103.12538)), so `vet.py` raises the binary limit there by ln 20, or 3. Only one of the 146 real false
  positives is on such a star, and the network still rejects it. The rule brought back 11 of the planets the previous version had rejected.
- **There are few false positives around cool stars.** The search itself does not find 80 of the 102 in NASA's table, mostly because their dips are too
  deep for a small planet. That leaves 21, so the interval is wide.
- **Hotter stars are not what the search is for**, and the network was not trained on them. It still recognises two thirds of their false positives.

### Fifth exam

The first version of the network was tested once on 800 `final4` stars. The same 9,600 questions were searched with the hand-written shape test
(threshold 10.6) and with the network (threshold 9.0).

| | Hand-written test | First network |
|---|---|---|
| Neighbouring binaries taken for planets | 339/800 | **126/800** |
| Eclipses with the shape of a real binary taken for planets | 358/800 | **246/800** |
| Grazing binaries taken for planets | **35/800** | 62/800 |
| Short-period binaries taken for planets | 10/800 | 8/800 |
| False alarms on 1,600 planet-free curves | 19 | 12 |
| Habitable zone, 1,600 hard planets found | 51.2% | **52.8%** |
| Just inside it, 1,600 hard planets found | 66.1% | **70.4%** |

Grazing binaries were the price: the old test was better when the target star itself is the binary.

### Fourth exam

The wider range was tested once on 800 `final3` stars. The same injected planets were searched twice: with the narrow range (up to 2.5 times
Earth's light) and with the wide one (up to 6 times).

| | Narrow range | Wide range |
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
  includes those half periods. The network therefore also looks at twice the period.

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

The `test`, `final`, `final2`, `final3`, `final4` and `final5` stars have now been seen, so any change to the algorithm needs new stars for an independent exam.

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
4. **Check.** Are the transits equally deep, is the rest of the orbit quiet, is the radius plausible?
5. **Remove and repeat.** The signal is erased and the search looks for planets underneath it.
6. **Ask the network.** A small deep learning network looks at every candidate that was found.

## The deep learning network

Two stars that eclipse each other can cause dips as shallow as those of a small planet. The pair can be the target star itself or a faint
neighbour that falls on the same pixels. The previous version used a hand-written shape test: is the dip V-shaped and too short for this orbit?
It worked well when the target itself was the binary, but let most neighbouring binaries through. The network in `network.py` replaces it.

- **What it sees.** The shapes an expert would look at (`views.py`): all transits stacked, the deeper and the shallower transits separately, the
  clearest other dip in the orbit, the point half a period later, and the whole orbit, together with 17 numbers such as duration, depth and transit
  count. The horizontal axis is not days but the duration of a central planet transit on that orbit. The idea comes from
  [AstroNet-Triage-v2](https://arxiv.org/abs/2301.01371) and [ExoMiner++](https://arxiv.org/abs/2502.09790).
- **What it learned from.** Planets and binaries were added to the raw light curves of real stars (`binaries.py`), and each curve was cleaned and
  searched. The network was shown what the search found: 30,548 planets, 17,700 binaries and 9,607 noise signals from shuffled curves. A network
  trained only on its own synthetic binaries was [shown](https://arxiv.org/abs/2610.42009) to do no better than a coin toss on real false positives.
  For that reason part of the eclipse shapes come from 696 real binaries in the [TESS eclipsing binary catalogue](https://arxiv.org/abs/2110.13382) (`shapes.py`).
- **How big it is.** The average of four small networks with 23,800 weights each, in a 0.4 MB file. Training needs PyTorch (`train.py`), using it does
  not: numpy evaluates a candidate in a few milliseconds.
- **What the answer means.** It gives two numbers. `binary` is ln(binary / planet) and `noise` is ln(noise / planet). Zero means undecided and negative
  values look like a planet. The odds refer to the training set and are not a real probability on the sky.
- **Why two numbers.** A strong signal cannot be noise but can still be a binary. So `noise` is combined with the search score (evidence = score -
  `noise`), while `binary` keeps its own limit. Adding both to the score as one number was tried, and binaries taken for planets rose from 14% to 34%.

## Limitations

- **Weak signals that are not in any catalogue are not discoveries.** With 5,650 stars, even a one-in-a-thousand fluke is
  expected about 6 times.
- A transit gives only a radius and a period.
- Star radii and temperatures come from the TESS Input Catalog, and their errors carry over to the planet radius.
- A real planet crossing very close to the edge of its star can be mistaken for a binary and dropped.
- A flat-bottomed neighbouring binary with no visible second eclipse cannot be told from a planet by the light curve alone, and the network cannot do it
  either. That takes the pixels, Gaia data or new observations.
- At least three transits are needed. A planet with only two measured transits is not listed, however strong its signal is.
- On sparsely observed stars, multiples of the period can be impossible to tell apart.
- Only stars with 2-minute data in at least one sector were scanned.
- Full-frame light curves come from sectors 27 to 81. Older ones were taken every 30 minutes, newer ones are not in the public copy yet.

## Data, references and license

Light curves: TESS, NASA, through MAST and its public Amazon copy, full-frame light curves from TESS-SPOC
([arXiv:2011.05495](https://arxiv.org/abs/2011.05495)), and MIT's QLP. Known planets and candidates: NASA Exoplanet Archive.
Spacecraft jitter in sector 1: [arXiv:1812.05881](https://arxiv.org/abs/1812.05881). Deep learning network: AstroNet-Triage-v2
([arXiv:2301.01371](https://arxiv.org/abs/2301.01371)), ExoMiner++ ([arXiv:2502.09790](https://arxiv.org/abs/2502.09790)) and RAVEN ([arXiv:2509.17645](https://arxiv.org/abs/2509.17645)). Reliability of multi-planet
systems: [arXiv:2103.12538](https://arxiv.org/abs/2103.12538). Eclipsing binary
catalogue: [arXiv:2110.13382](https://arxiv.org/abs/2110.13382). Vetting follows ideas from LEO-Vetter,
[arXiv:2509.10619](https://arxiv.org/abs/2509.10619). Not trusting transits that coincide with many other signals follows the Skye test of the Kepler DR25
catalogue, [arXiv:1710.06758](https://arxiv.org/abs/1710.06758). Removing the waves of fast rotators follows ideas from
[arXiv:2402.06835](https://arxiv.org/abs/2402.06835) and [arXiv:2609.15493](https://arxiv.org/abs/2609.15493). Uniform re-analysis of TESS cool dwarf candidates:
[arXiv:2607.23781](https://arxiv.org/abs/2607.23781).

The code is released under the [MIT license](../LICENSE).

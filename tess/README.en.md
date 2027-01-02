# SkySearcher TESS

**English** | [Türkçe](README.md)

SkySearcher looks for Earth-size planet candidates in and just inside the habitable zones of small, cool stars. This is the
version of the [Kepler algorithm](../README.en.md) adapted to light curves from NASA's TESS telescope.

When a planet passes in front of its star, the star dims very slightly. This is called a transit. Its depth gives
the planet's radius and its repetition gives the orbital period. A transit says nothing about life, so
whatever is found is called a candidate.

Code comments, command output and the names in the output tables are in Turkish.

## Results

Two scans have looked at 16,842 stars in total. This section is about the first 5,650, the [second scan](#second-scan-11192-new-stars) is below. The scans ran on a 4-core cloud machine. The search covers orbits receiving 0.15 to 6 times the light Earth gets (for
comparison: Venus 1.9, Mercury 6.7). A small [deep learning network](#the-deep-learning-network) looks at every signal that was found and says whether
it resembles a planet, a binary star or noise.

- 102 signals passed the limits. 40 are known planets and 8 are known candidates, including TOI-700 d and e and TOI-715 b
  in the habitable zone. The search was not told where they are.
- TOI-1231 b is the only known planet the network wrongly dropped. LHS 1140 c, TOI-789 c and TOI-1266 c, which the previous version dropped, now pass.
- **TOI-2433.01** has no period in NASA's candidate table. The search found 65.459 days and 1.57 Earth radii. An
  independent 2026 study also gives 65.459 days ([arXiv:2607.23781](https://arxiv.org/abs/2607.23781)).
- **No new planet has been proven.** 53 signals are not in NASA's lists, and noise alone would give about 55. 22 passed
  vetting, and those with a score below 11 are probably noise.
- **The list hardly changed after the last updates.** No known planet or candidate was gained or lost. Among the weak signals that pass vetting three are new
  and six are gone, all with a score below 10.5.

The most notable signals that are not in the lists. None is confirmed, all are only worth observing again. "Binary / noise" are the two answers of the network: zero
means undecided and negative values look like a planet.

| Star | Period | Radius | Light received (Earth = 1) | Transits | Score | Binary / noise | Status |
|---|---|---|---|---|---|---|---|
| TIC 189017508 | 5.67 days | 1.4 Earth | 5.7, hot | 26 | 19.4 | -3.5 / -15.9 | The strongest. The same signal was [announced by Ronak Patel](https://github.com/ronak14p/tic-189017508-super-earth-candidate) in December 2026. The star itself dims. It was also seen at the expected time in sector 110, which the search did not use |
| TIC 437259912 | 11.54 days | 1.2 Earth | 3.4, hot | 6 | 13.7 | -0.7 / -8.9 | Also in [Claybrook's list](https://github.com/AClaybrook/tess-planet-candidates). The star itself dims. Its position in Gaia wobbles slightly more than expected (RUWE 1.45), so it may have an unseen companion |
| TIC 20305594 | 2.63 days | 1.0 Earth | 4.4, hot | 33 | 13.4 | -1.2 / -8.0 | Not in the other lists we checked. The star itself dims, but the dip is a little long for this orbit |
| TIC 286201103 (TOI-6008) | 7.22 days | 0.9 Earth | 2.5, hot | 31 | 12.9 | -2.6 / -8.8 | The star has a known planet. Two faint stars 13 and 14 arcseconds away could not be ruled out |
| TIC 27305542 | 6.43 days | 1.5 Earth | 1.9, hot | 7 | 12.3 | -1.5 / -5.8 | The star itself dims. It was observed in only two sectors |
| TIC 153065527 (TOI-406) | 21.54 days | 1.1 Earth | 1.4, inner edge of the habitable zone | 9 | 11.4 | -0.3 / -0.8 | Weak, and the network is undecided too. A faint neighbour 5 arcseconds away could not be ruled out. A [2024 study](https://arxiv.org/abs/2409.11083) found no third transit. The signal is in other candidate lists too |

Where the light drops was measured by comparing the pixels that dim during transit with the neighbours in the Gaia catalogue. TIC 355815567 and
TIC 417732194 in our list were also announced by [other](https://github.com/eumemic/exoplanets) [searches](https://github.com/AClaybrook/tess-planet-candidates).

![Folded transits](results/sekiller/transitler.png)

*Grey dots are single 10-minute measurements, coloured dots are half-hour averages, and the shaded band is the transit.
Blue: a known planet. Orange: three signals that are not in the lists.*

## Second scan: 11,192 new stars

The same algorithm, with no setting changed, was run on 11,192 cool dwarfs that had never been scanned (`data/new`). 1,597 of them have no 2-minute data, only
light curves from the full-frame images. What counts as a candidate was written down before looking at the results. **No new habitable planet was found.**

- 121 signals passed the limits. 30 of 3,000 scrambled curves, which hold no planet, pass too, so noise alone would give about 112.
- 61 were left after the quick checks and 33 after up to 1,000 scrambles. Other researchers had announced the strongest ones before us: 10 of the 33 are in
  public candidate lists. The search found them without being told where they are, but **the discoveries are theirs**.
- For 10 of the other 23 there is enough QLP data that the search did not use. In none of them does the expected dip stand out from random times. The rest could not
  be tested. Most of these signals are probably noise.

The two strong signals in the habitable zone. Both are unconfirmed candidates, and at this size they are probably not rocky:

| Star | Period | Radius | Light (Earth = 1) | Transits | Score | Announced before us by |
|---|---|---|---|---|---|---|
| TIC 38699429 | 11.72 d | 2.8 Earth | 0.66 | 36 | 36.6 | [Faschian, arXiv:2612.26493](https://arxiv.org/abs/2612.26493) and other lists |
| TIC 230091879 | 133.11 d | 2.1 Earth | 0.36 | 7 | 13.3 | [Skydex entry](https://github.com/macrogrants/skydex/pull/1126), December 2026 |

The strongest of the hotter ones is TIC 32032816 (8.14 d, 1.3 Earth radii, 3.4 times Earth's light). It is also in the candidate table of
[Lastovka et al.](https://arxiv.org/abs/2610.28518) TIC 434455902 (15.28 d, 0.78 times Earth's light) had not been announced and looked promising, but its dip showed
up neither in new QLP data nor in our own measurement from the raw images.

**Older signals were tested on new data too.** In sector 110, which the search never used, TIC 189017508 dimmed at the expected times and by the expected amount:
1,605 ± 401 parts per million, expected 1,626. TIC 43783348, a weak signal of the first scan, did not: 225 ± 332, expected 1,029.

All signals are in `results/new_vetted.csv`. `reached` and `scrambles` say in how many of how many scrambles the same evidence was reached, the `qlp_` columns hold the
QLP measurements and `announced` names who published the signal before. Scrambling stopped once the rate was clearly heading above 1%.

## Test on sectors the search never used

`heldout.py` tests the 55 weak signals that passed vetting in the two scans on full-frame sectors the search never saw. The light curves of sectors 82 to 86 are in NASA's
[archive itself](https://archive.stsci.edu/hlsps/tess-spoc/). Sectors 80 and 81 are missing from the file list of the second scan. 15 of the 55 stars have such data, 33 light
curves in all. The other 40 signals could not be tested.

There are two questions. Is the dip also in the new sector, at the time predicted from the old data alone? Does the same search, with no setting changed, still find and accept the
signal when the new sectors are added? "Random" is the share of random start times that give a dip at least as clear. Depths are in parts per million:

| Star | Period | New sectors | New transits | Expected | Measured | Random | Score, old → new | Outcome |
|---|---|---|---|---|---|---|---|---|
| TIC 417732194 | 5.31 d | 86 | 2 | 2,262 | 2,489 ± 631 | 0.0% | 11.7 → 11.7 | **supported** |
| TIC 198207255 | 8.99 d | 82, 83 | 6 | 2,920 | 4,556 ± 1,420 | 0.4% | 11.3 → 11.0 | **supported**, borderline |
| TIC 350733750 | 30.11 d | 80, 81 | 2 | 915 | 1,525 ± 381 | 0.0% | 10.6 → 11.8 | **supported** |
| TIC 229455248 | 7.54 d | 80, 81, 84, 85 | 11 | 10,494 | 3,330 ± 2,294 | 8.9% | 10.5 → not found | undecided |
| TIC 233128986 | 22.55 d | 83 | 1 | 687 | -329 ± 579 | 73.2% | 10.5 → not found | undecided |
| TIC 26432942 | 10.39 d | 86 | 1 | 575 | 570 ± 275 | 1.8% | 10.2 → 11.0 | undecided |
| TIC 233053168 | 5.28 d | 82, 83 | 9 | 1,269 | -24 ± 760 | 51.8% | 10.2 → 10.0, rejected | undecided |
| TIC 219773728 | 6.60 d | 80, 81, 82, 83, 84, 85, 86 | 24 | 4,854 | 905 ± 1,278 | 21.4% | 10.2 → not found | undecided |
| TIC 441723800 | 10.30 d | 82 | 2 | 2,937 | 1,242 ± 2,961 | 35.8% | 10.0 → 8.9, rejected | undecided |
| TIC 428888136 | 4.17 d | 86 | 2 | 1,244 | -154 ± 915 | 51.4% | 9.8 → not found | undecided |
| TIC 462619597 | 56.37 d | 80, 81, 82, 83, 86 | 2 | 1,080 | -168 ± 428 | 65.0% | 9.7 → not found | expected dip missing |
| TIC 103348849 | 21.10 d | 86 | 1 | 446 | 73 ± 128 | 31.7% | 9.2 → not found | undecided |
| TIC 230091879 | 133.11 d | 80, 81, 83 | 0 | - | - | - | 13.3 → 13.8 | no new transit |
| TIC 118391363 | 25.94 d | 85 | 0 | - | - | - | 12.1 → 10.6 | no new transit |
| TIC 456908559 | 48.72 d | 84 | 0 | - | - | - | 11.3 → not found | no new transit |

"Supported" needs a chance below 0.05 / 12, or 0.42%, both from the measurement error and from random times, because 12 signals were tested at once.
A random share of 0.0% in the table means none of the 4,000 times tried. The rule was written before the result tables were made, but measurements of most of
these signals had been seen while the method was being tried. So this is not a blind test.

The same rule was applied to known planets and to synthetic planets added to the same stars. For this, sectors 80 to 86 of the known planets were hidden from the
search. The synthetic planets were accepted on the old data with scores of 9.2 to 11.6. A "ghost" is the same synthetic planet added to the old data only, so a
signal that does not repeat. Brackets give 95% intervals, which treat synthetic planets on the same star as independent:

| | Signals | Known planets | Synthetic planets | Ghosts |
|---|---|---|---|---|
| With a new transit measured | 12 | 12 | 74 | 74 |
| Supported | 3, 25% (5-57%) | 12, 100% (74-100%) | 26, 35% (24-47%) | 0, 0% (0-5%) |
| Expected dip missing | 1, 8% (0-38%) | 0, 0% (0-26%) | 2, 3% (0-9%) | 23, 31% (21-43%) |
| Still accepted with the new sectors | 4, 33% (10-65%) | 12, 100% (74-100%) | 65, 88% (78-94%) | 37, 50% (38-62%) |
| Depth / expected, all together | 0.50 ± 0.11 | 1.03 ± 0.03 | 0.98 ± 0.05 | -0.02 ± 0.05 |

- **Some of the tested signals are most likely false.** If all were real planets, 10 or 11 of the 12 would still be accepted. 4 are. The evidence of the
  synthetic planets in the old data is a little stronger, but among the 44 with evidence below 14 the rate is still 84%. The combined depth of the dips is also half of what is
  expected (this ratio was not in the rule, it was computed afterwards).
- **None is confirmed.** In the three supported signals the dip repeats, but so does a binary star. Where the light drops was not measured in these sectors. Others had announced
  TIC 417732194 and TIC 350733750 before.
- **Two decisions are borderline.** The share of TIC 198207255 is 0.40% and the limit is 0.42%. With all start times tried half a minute apart the share is 0.36%. For
  TIC 462619597 the upper limit on the depth is 536 and half the expected depth is 540: a slightly larger error would have made it "undecided".
- **The random times are not independent.** They overlap: there are about 150 separate transit windows for TIC 417732194, 180 for TIC 198207255 and 330 for
  TIC 350733750. So the share alone cannot show a chance as small as 0.42%. The main support is the depth divided by its error: 3.9, 3.2 and 4.0 in that order. The
  errors look right: on these three stars the spread of that ratio at random times is 0.91 to 1.04, and with correct errors it should be 1.
- **The dip of TIC 350733750 is less clear in the QLP curve.** The same two transits give 693 ± 365 there, with a random share of 7.4%.
- **For weak signals this test often cannot decide.** Only 35% of the synthetic planets were supported as well: their expected depth is 1.9 times the error (median),
  while 2.6 times is needed to pass the limit. So "undecided" is not a rejection.
- **Being accepted again is not evidence by itself.** Half of the ghosts are still accepted too: the dips in the old data carry the score. The opposite
  happens too: TIC 456908559 has no new transit, yet the search no longer finds it with the new sector. For the same reason this rate does not tell well
  how many signals are real: 37% (14-69%) if every false one drops out, 0% (0-31%) if false ones behave like ghosts. The depth test is therefore the main measure.
- The known planets are stronger than the signals in this list (old scores 13.6 to 45.6). They show that the method finds the right times, not how well it works on weak signals.

The results are in `results/heldout.csv` and the controls in `results/heldout_controls.csv`. `expected` is the depth after removing the part likely to be missed because of the timing error,
`timing_hours` is that error, and `table_share` is the random share with the period from the table, without refitting. The search, the file lists and the published tables did not change.

## Deep search of stars with a known planet

`hosts.py` looks for a second planet around 180 cool dwarfs that have a planet or candidate in NASA's lists. 59 of them were not in the first scan. The positions of
the 247 known signals are first corrected from the light curve, then their transits are cut before cleaning. A candidate needs evidence that at most 1% of its own star's scrambled curves reach.

The method was tuned on 1,435 injected second planets (signal 5-12 times the noise) without looking at the real result. Under the same rule:

| | Path of the scan | Deep search |
|---|---|---|
| Second planets found, habitable zone | 39.7% | **43.5%** |
| Second planets found, just inside it (1.5-6 times Earth's light) | 54.2% | **58.3%** |

On separate scrambles the false alarm rate is 0.8% per star, about 1.4 false signals for 180 stars. **No new planet is proven.** Six signals are left:

| Star | Period | Radius | Light (Earth = 1) | Transits | Score | Chance | Status |
|---|---|---|---|---|---|---|---|
| Gliese 12 (TIC 52005579) | 9.648 d | 0.68 Earth | 2.8 | 8 | 10.8 | 1/1,000 | Also in the scan. No Gaia star around it could cause this dip. It is in other candidate lists too |
| TOI-6008 (TIC 286201103) | 7.220 d | 0.93 Earth | 2.5 | 30 | 12.1 | 0/1,000 | Also in the scan. Faint stars nearby could cause this dip |
| TOI-406 (TIC 153065527) | 21.536 d | 1.08 Earth | 1.4 | 9 | 12.0 | 1/1,000 | Also in the scan |
| TOI-6002 (TIC 102734241) | 6.010 d | 1.19 Earth | 4.1 | 30 | 12.1 | 0/1,000 | Also in the scan. The QLP curve shows a third of the expected depth, so it is doubtful |
| TOI-1215 (TIC 453260209) | 23.052 d | 1.4 Earth | 2.6 | 8 | 9.2 | 5/1,000 | Weak. NASA's pipeline (SPOC) also flagged it at the same period, but from the same measurements: not an independent observation. A star of nearly equal brightness 3.2 arcsec away: which one dims, and the radius, are uncertain |
| TOI-406 (TIC 153065527) | 7.809 d | 0.90 Earth | 5.3 | 20 | 10.3 | 4/1,000 | New, weak |

QLP is a light curve made from the same images with another method. It is not an independent observation and only catches processing errors. Every sector of these
stars was used in the search. The star list comes from NASA's tables of 2026-12-30.

## Habitability assessment

The search itself only looks at light and radius. `habitability.py` asks the other conditions of known planets, known candidates and signals that passed vetting. It does not
change the search or the scores and removes nothing: a signal with suitable conditions can still be noise.

| Condition | How it is checked | Kind |
|---|---|---|
| Light suitable for liquid water | Limits depend on the star's temperature ([arXiv:1404.5292](https://arxiv.org/abs/1404.5292)). Errors of the star are included and give a probability | Measured |
| Rocky | Is the radius below 1.6 Earth radii ([arXiv:1407.4457](https://arxiv.org/abs/1407.4457))? With a measured mass, the density decides | Estimated from the radius |
| Keeping an atmosphere | Is the planet's gravity enough for the star's lifetime X-ray and ultraviolet output ([arXiv:2504.01182](https://arxiv.org/abs/2504.01182))? | Theoretical estimate |
| Quiet star | Counts flares above 10³⁴ erg in the 2-minute data. More than 0.4 per day could destroy an ozone layer ([arXiv:1901.00443](https://arxiv.org/abs/1901.00443)) | Measured |
| Shape of the orbit | Smallest eccentricity needed if the transit is too long for a circular orbit. The limit is 0.6 ([arXiv:1604.06091](https://arxiv.org/abs/1604.06091)) | Lower limit only |
| Real atmosphere, water, mostly also mass | Transit data do not show them, the table says so in the `unknown` column | Unknown |

Of 265 signals on 198 stars, 12 have suitable light and size: 5 known planets, 2 known candidates and 5 unproven new signals. 241 are too hot, because most of the list is
known planets very close to their stars. "Probability" is the chance that light and size are suitable if the signal is real, not the chance that it is real.
NASA's candidate list gives four planets a second time with an outdated period, an exact multiple of the real one. These four rows are not counted.

| Signal | Period | Radius | Light (Earth = 1) | Probability | Atmosphere estimate |
|---|---|---|---|---|---|
| TIC 288953054, weak, probably noise | 10.07 d | 0.94 Earth | 0.82 | 100% | may be lost |
| TOI-700 d | 37.42 d | 1.15 Earth | 0.89 | 100% | unclear |
| TOI-2095.03, candidate | 57.69 d | 1.19 Earth | 0.75 | 100% | unclear |
| TIC 207492082, weak, probably noise | 44.14 d | 0.52 Earth | 0.58 | 100% | may be lost |
| LP 890-9 c | 8.46 d | 1.37 Earth | 0.91 | 100% | may be lost |
| TIC 233128986, new and weak | 22.55 d | 1.11 Earth | 1.19 | 92% | unclear |
| TOI-700 e | 27.81 d | 0.92 Earth | 1.32 | 79% | may be lost |
| TOI-715 b | 19.29 d | 1.55 Earth | 0.73 | 70% | unclear |
| TOI-406, unproven | 21.54 d | 1.08 Earth | 1.38 | 68% | unclear |
| LHS 1140 b | 24.74 d | 1.73 Earth | 0.47 | 67% | could be kept |
| TOI-6714.01, candidate | 4.77 d | 1.04 Earth | 1.36 | 67% | may be lost |
| TIC 118391363, unproven | 25.94 d | 1.56 Earth | 1.04 | 63% | could be kept |

- **None of the five new signals is proven.** In the QLP curve the dips of TIC 288953054 and TIC 207492082 are less than half as deep, while known planets show 0.86 times
  the depth (median). Others have also announced the TOI-406 and TIC 118391363 signals. Only TIC 233128986 has new data, and not enough to decide.
  With the [new sector](#test-on-sectors-the-search-never-used) added, the search no longer finds it.
- **The atmosphere is the hardest condition.** Only 2 of the 157 signals below 1.6 Earth radii could keep one by this estimate. Small stars send out strong radiation for a
  long time when young. The theory is not tested yet, so this estimate rejects nothing.
- **The stars are quiet.** None comes near the flare limit, the highest rate is 0.01 per day. The method was tried with artificial flares added to 120 stars: 97% of short
  flares of 10³⁴ erg were seen. The energy of flares lasting about an hour is measured about 20% too low.

## Transit forecast

The way to confirm a weak signal is to watch for the transit with another telescope at the right time. That needs the error of the period and of the transit
time, because the error adds up with every transit. `ephemeris.py` measures the period and time of the 55 signals that passed vetting, with errors
([ephemerides.csv](results/ephemerides.csv)), and lists the coming transits. It changes nothing in the search, the network or the list.

**These signals are unconfirmed and most of them may be noise.** The forecast says when the transit would happen if the signal is real. It does not say that it
will happen.

- **Time.** The listed time is the UTC moment when the light reaches Earth. The light curves use the time at the centre of mass of the solar system (BJD_TDB). The
  difference swings by up to 8.3 minutes either way through the year, plus about 69 seconds between the two clocks. Both are included, and the `bjd_tdb`
  column gives the unconverted time.
- **Error.** `error_minutes` is 1 sigma. In July 2027 the median of the 55 signals is 0.28 hours, the smallest 0.04, the largest 0.90 hours.
- **For 28 signals this error cannot be trusted.** The `note` column gives the reason in Turkish. For 23 signals another period fits the data almost as well
  (`periyot belirsiz`). For five of them the other period fits even better. For example, the four measured transits of TIC 102028746 are fully explained by
  a period twice as long. For 9 signals there is a second value close to the chosen period (`birden çok an uyuyor`), and 2 signals have only three measured
  transits (`az geçiş`).
- **Tested on known planets.** For the 42 known planets found by the scans, the July 2027 forecast was compared with NASA's values
  ([ephemeris_check.csv](results/ephemeris_check.csv)). The difference divided by the error is 0.96 (root mean square, 1 is right). 32 are within 1 sigma
  and 40 within 2. The worst is TOI-1266 b with 3.0 sigma. The median difference is 0.060 hours, against 0.152 hours with the values written by the scan.
  Some of NASA's values come from the same TESS data, so this test is not fully independent.
- **Tested on artificial planets too.** Known planets are strong, the listed signals are weak. So 220 artificial transit series were added to the raw curves of the
  same 55 stars and the unchanged search was run ([ephemeris_injected.csv](results/ephemeris_injected.csv)). The search found 166 above its score
  limit, and the measurement started from the values it gave. For 4 the period was wrong (two or three times too long), and all four got a note. Where the period was right, the difference divided by the error is
  1.10 for the 52 planets with a signal-to-noise below 10 and no note, and 1.41 for the 19 with a note. It is 0.90 for the 87 planets at 10 or above without a note and 0.44
  for the 4 with a note. The worst is 3.2 sigma. So a note does not show that the period is wrong, but for a weak signal it means a larger error.
- **Observing site.** With `--lat` and `--lon`, only transits whose middle falls at night (Sun 12 degrees below the horizon) with the star above 30 degrees
  are kept. `whole` says whether the start and the end can be seen too.
- **Depth.** 43 of the 55 signals are shallower than 0.5%. Whether a small telescope can measure that was not calculated.

## Quick start

```
cd tess                         work inside this folder of the repository
python -m venv .venv
source .venv/bin/activate       (Windows: .venv\Scripts\activate)
pip install -r requirements.txt
python -m skysearcher.scan 150428135    first try: downloads the curve of TOI-700 and searches it
```

This command downloads the 37 sectors of a single star (1 MB on disk) and prints the five signals it finds. Four are known planets:
TOI-700 c, b, d and e, with periods of 16.05, 9.98, 37.42 and 27.81 days. The network does not find the fifth planet-like (`accepted` is `False`).

The tests, the C++ core and all the stars:

```
python -m pytest                needs no download
python -m skysearcher.build     compiles the C++ core (on Windows first: pip install ziglang)
python -m skysearcher.prepare   downloads the light curves: 90,511 files, 2.4 GB on disk
```

`prepare` reads from the public Amazon copy of the NASA archive and takes about 20 minutes in the cloud. Add `--exam`
to download only the exam stars. If `data/raw` is left over from the previous version, delete it and download again, otherwise the
full-frame data will be missing.

If the download is interrupted, the same command continues where it stopped. A file that does not arrive is requested five times, with growing
pauses. If it still fails, the star is not stored incomplete: the command ends with exit code 1 and the next run downloads that star again. A sector
that is not in the archive is reported and skipped.

If the code in `cpp/` has changed since the core was built, the program says so. Build the core again then.

```
python -m skysearcher.scan 150428135          the given stars, downloaded first if needed
python -m skysearcher.scan --all --limit 0    every star in the list
python -m skysearcher.vet                     vets the signals, writes results/vetted.csv
python -m skysearcher.recheck --tic 259902632 tests a signal on data the search did not use
python -m skysearcher.prepare --data data/new      downloads the stars of the second scan: 74,464 files
python -m skysearcher.scan --all --limit 0 --data data/new --out results/new_candidates.csv
python -m skysearcher.vet --data data/new --input results/new_candidates.csv --out results/new_checked.csv
python -m skysearcher.recheck --tic 32032816 --data data/new --input results/new_vetted.csv
python -m skysearcher.heldout --prepare       download the curves needed to test the weak signals
python -m skysearcher.heldout                 test them on sectors the search never used (10 minutes on 2 cores)
python -m skysearcher.hosts --prepare         download the curves of the 180 stars with a known planet
python -m skysearcher.hosts                   deep search there (20 minutes), written to results/hosts.csv
python -m skysearcher.habitability            assesses the signals for habitability, writes results/habitability.csv
python -m skysearcher.habitability --prepare  first measures masses and stellar flares again (1 minute)
python -m skysearcher.ephemeris               coming transits (30 days) of the signals that passed vetting, with timing errors
python -m skysearcher.ephemeris --from 2027-07-01 --days 60 --lat 37 --lon 30.5     only those visible from this site after this date
python -m skysearcher.ephemeris --refit       measures the periods and errors again, writes results/ephemerides.csv
python -m skysearcher.ephemeris --check       tests that measurement on known and artificial planets
python -m skysearcher.shared                  recomputes the shared-dip moments (the list is included)
python -m skysearcher.real --prepare          downloads the curves of NASA's real signals (6,874 files)
python -m skysearcher.real                    tests the network on those signals, writes results/real.csv
python -m skysearcher.real --centroid --out results/real_centroid.csv     also checks where the light drops
python -m skysearcher.figures                 draws the figures
```

`scan` prints its result. It replaces `results/candidates.csv` only with `--all`, and only if the curves of all listed stars are there,
because `vet`, `hosts` and `figures` read that file. Add `--out` to write to another file. Stars without a curve are not searched, and this is reported.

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

A signal must meet three conditions to count as a planet: a score above 8.5, evidence (score minus the network's noise answer) above 9.1, and a
binary answer of at most 0.7. The limits were chosen together: 1.0% of 30,000 shuffled, planet-free light curves of 1,000 `limit` stars pass all three.

### This version against the previous one

In the previous version the network gave one answer: not a planet. The interim version split it into two, one for binary stars and one for noise. In this
version the numbers also go into the network split into boxes, and the place where the light drops is compared with the neighbouring stars. The code, the
network and the limits were frozen, the plan was written down, and the three versions were tested once on 1,200 `final6` stars that had never been
scanned. The search is the same in all three, so three rules were applied to the same candidates from 16,800 questions.

| | Previous version | Interim version | This version | Change from the previous one, points (95% interval) |
|---|---|---|---|---|
| Hard planets found (signal-to-noise ratio of 5 to 12), 4,800 | 41.8% | 43.5% | **44.3%** | +2.5 (+1.8 to +3.2) |
| - in the habitable zone, 2,400 | 28.0% | 29.5% | 30.9% | +2.8 (+2.0 to +3.7) |
| - just inside it (1.5 to 6 times Earth's light), 2,400 | 55.6% | 57.5% | 57.8% | +2.2 (+1.2 to +3.1) |
| Random planets found, habitable zone, 1,200 | 4.4% | 4.7% | 4.7% | +0.3 (-0.1 to +0.7) |
| Random planets found, just inside it, 1,200 | 14.8% | 15.8% | 15.7% | +0.9 (+0.2 to +1.7) |
| Binaries taken for planets, all | 749/4,800 | 692/4,800 | **680/4,800** | -1.4 (-2.1 to -0.8) |
| - neighbouring binaries | 222/1,200 | 210/1,200 | 195/1,200 | -2.3 (-3.7 to -0.8) |
| - eclipses with the shape of a real binary | 411/1,200 | 378/1,200 | 382/1,200 | -2.4 (-3.9 to -0.9) |
| - grazing binaries | 104/1,200 | 87/1,200 | 85/1,200 | -1.6 (-2.7 to -0.5) |
| - short-period binaries | 12/1,200 | 17/1,200 | 18/1,200 | +0.5 (-0.1 to +1.1) |
| False alarms on 4,800 planet-free curves | 53 | 62 | 68 | +0.3 (0.0 to +0.6) |

- **The gain of the last change is small.** This version finds 0.85 points more hard planets than the interim one (interval 0.4 to 1.3). For all
  binaries together no difference was seen between the two: -0.25 points, interval -0.7 to +0.2.
- **False alarms rose a little**, from 1.1% in the previous version to 1.4%. We checked after the exam: with an equal number of false alarms the gain in
  hard planets would have been 1.7 points instead of 2.5.
- **The rates are lower than in earlier exams.** These stars lie below the scan limit and are slightly noisier than the `final5` stars. The comparison is
  fair because all versions saw the same stars, but the scanned stars do better.

After the network, the place where the light drops is checked too. Artificial binaries have no pixels, so this measurement was simulated: the binaries were
put at the positions of real Gaia neighbours, with the measurement error seen on real candidates.

| Passing the network and the check of the place | Previous version | Interim version | This version |
|---|---|---|---|
| Binaries put on a real neighbour, 1,354 | 7.5% | 7.6% | **3.0%** |
| Binaries in a companion too close to be seen separately, 2,400 | 25.2% | 23.3% | 22.7% |
| Hard planets, 4,800 | 40.1% | 41.7% | **42.4%** |

The fall for neighbouring binaries is 3.9 to 5.5 points (against the interim version, 95% confidence). Checking the place costs about 2 points of the hard
planets in all three versions. A binary at the same place as the star cannot be told apart by this measurement either.

![Binaries taken for planets](results/sekiller/cift_yildizlar.png)

*Share of artificial binaries taken for planets by the previous version (grey) and this one (blue), network only, lower is better. From left to right:
neighbouring binaries, real eclipse shapes, grazing binaries, short-period binaries.*

![Recall by signal strength](results/sekiller/bulma_orani.png)

*Share of injected planets found by the previous version (grey) and by this one (blue), by signal-to-noise ratio. Left: habitable zone. Right:
just inside it. The number under each pair is how many were injected.*

### On real false positives

The binaries above are artificial. `real.py` also measures the network on real signals from NASA's table: confirmed planets, and candidates that
turned out to be false. None of them was used in training, but we looked at them several times while choosing the method, so this table is not an
independent exam. (The one exception is TOI-2119.01: an eclipse shape for training was taken from its star. The search does not find it, so it is
not in the table.) Of the signals the search finds, these are rejected:

| | Previous version, network | This version, network | This version, network and place of the light | 95% interval of the last column |
|---|---|---|---|---|
| Cool stars, false positives | 16/21 | 16/21 | **19/21** | 70-99% |
| Cool stars, planets (wrongly) | 7/207 | 5/208 | 5/208 | 1-6% |
| Hotter stars (4,500-7,500 K), false positives | 78/125 | 89/125 | **121/125** | 92-99% |
| Hotter stars, planets (wrongly) | 18/283 | 9/283 | 10/283 | 2-6% |

- **The place of the light is a real measurement here.** Nothing in this table is simulated, the place that dims was measured from NASA's pixels. Earlier
  versions used a fixed distance limit. With the interim network that limit rejected 119 false positives and 18 planets on the hotter stars, the new rule
  rejects 121 false positives and 10 planets.
- **The limit is looser on stars with a known planet.** A new signal on such a star is about 20 times more likely to be real
  ([arXiv:2103.12538](https://arxiv.org/abs/2103.12538)), so `vet.py` raises the binary limit there by ln 20, or 3. Only one of the 146 real false
  positives is on such a star, and the network still rejects it. Without the rule 20 more planets would be rejected.
- **There are few false positives around cool stars.** The search itself does not find 80 of the 102 in NASA's table, mostly because their dips are too
  deep for a small planet. That leaves 21, so the interval is wide.
- **Hotter stars are not what the search is for**, and the network was not trained on them. It still recognises seven in ten of their false positives by itself.

### Sixth exam

Splitting the answer was tested once on 800 `final5` stars, with 9,600 questions.

| | Previous version (one answer) | Interim version (three answers) |
|---|---|---|
| Binaries taken for planets, all | 473/3,200 | **423/3,200** |
| False alarms on 1,600 planet-free curves | 19 | 20 |
| Habitable zone, 1,600 hard planets found | 33.9% | **36.1%** |
| Just inside it, 1,600 hard planets found | 60.0% | **61.0%** |

The gain was 1.0 to 2.2 points for hard planets, and binaries fell by 0.9 to 2.2 points. The `final6` exam confirmed both.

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

The first version ran once on 548 `test` stars. The numbers below are at the exam's own 1% false alarm threshold, 10.85. At the version's fixed
threshold of 11.0 it finds 20% of the injected planets, and the counts of real planets, false signals and binaries do not change.

| | `test` |
|---|---|
| Injected planets found, all | 21% (16-24%) |
| Real planets found | 11 of 14 |
| Known false signals accepted | 4 of 135 |
| Synthetic binaries accepted | grazing 15 of 400, short-period 2 of 400 |
| Peak memory | 259 MB |

The missed planets are LP 890-9 c, TOI-1806.01 and TOI-2285.01.
The period of TOI-2285.01 in the exam (27.27 days) is outdated: the published planet has 13.64 days. The scan found it at that period.

The `test`, `final`, `final2`, `final3`, `final4`, `final5` and `final6` stars have now been seen, so any change to the algorithm needs new stars for an independent exam.

```
python -m skysearcher.evaluate skysearcher.network:search --split dev --binaries 1 --near 1
```

- **The network is measured with its own fixed limits.** `evaluate.py` does not apply a second threshold to it and reports the planet-free curves that
  pass as `false_alarms`. Before, it applied the 1% threshold to the network too: on the `final6` answers in the repository that gives 29.2% instead of 30.9%
  of the hard planets in the habitable zone. The network tables above were made with the fixed limits and did not change. The search without the network, BLS and TLS
  keep the 1% threshold.
- **This command cannot repeat the old exams.** The `limit` and `final2` to `final6` stars can be selected, but all have been seen. The code that asked
  the questions with hard planets, neighbouring binaries and real eclipse shapes, from the third exam on, is not in the repository. The answers are in `results/`.
- **The tables are checked.** `tests/test_results.py` recomputes the exam tables from these answers and compares them with the README in both languages. The previous
  version's result on real signals and the 30,000 curves behind the limits cannot be checked, because they are not in the repository.
- **The stars of the network's exams (`final4`, `final5`, `final6`) were not used in training, with one small exception.** The `final6` star TIC 124199788 is also the source of one of the 696 eclipse shapes used in training.
  The search found no candidate in any of that star's 14 questions, so the counts of planets found, binaries and false alarms are the same without it.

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
- **How the numbers go in.** In two forms: as they are, and split into 16 boxes ([arXiv:2203.05556](https://arxiv.org/abs/2203.05556)). This lets the
  network treat different ranges of a number separately.
- **What it learned from.** Planets and binaries were added to the raw light curves of real stars (`binaries.py`), and each curve was cleaned and
  searched. The network was shown what the search found: 30,548 planets, 17,700 binaries and 9,607 noise signals from shuffled curves. A network
  trained only on its own synthetic binaries was [shown](https://arxiv.org/abs/2610.42009) to do no better than a coin toss on real false positives.
  For that reason part of the eclipse shapes come from 696 real binaries in the [TESS eclipsing binary catalogue](https://arxiv.org/abs/2110.13382) (`shapes.py`).
- **How big it is.** The average of four small networks with about 29,400 weights each, in a 0.4 MB file. Training needs PyTorch (`train.py`), using it does
  not: numpy evaluates a candidate in a few milliseconds.
- **What the answer means.** It gives two numbers. `binary` is ln(binary / planet) and `noise` is ln(noise / planet). Zero means undecided and negative
  values look like a planet. The odds refer to the training set and are not a real probability on the sky.
- **Why two numbers.** A strong signal cannot be noise but can still be a binary. So `noise` is combined with the search score (evidence = score -
  `noise`), while `binary` keeps its own limit. Adding both to the score as one number was tried, and binaries taken for planets rose from 14% to 34%.
- **Where the neighbours come in.** The network sees only the light curve. `vet.py` measures where the light drops during transit and compares that place
  with the neighbours in Gaia (`neighbours.py`). If the place fits a neighbour bright enough to cause the dip, this is added to the binary answer, and
  the sum is held against the same limit of 0.7. Having a neighbour nearby does not reject anything by itself. If the star itself could not be found in
  Gaia, this check is not possible and `elsewhere` stays empty.
- **A similar dip elsewhere in the orbit** points to a binary. `vet.py` leaves out the transits of the star's other known planets before it looks for one,
  except a signal with the same period: the candidate could be its second eclipse.

## Limitations

- **Weak signals that are not in any catalogue are not discoveries.** With 5,650 stars, even a one-in-a-thousand fluke is
  expected about 6 times.
- A transit gives only a radius and a period.
- Star radii and temperatures come from the TESS Input Catalog, and their errors carry over to the planet radius.
- A real planet crossing very close to the edge of its star can be mistaken for a binary and dropped.
- A flat-bottomed neighbouring binary with no visible second eclipse cannot be told from a planet by the light curve alone, and the network cannot do it
  either. That takes the pixels, Gaia data or new observations.
- The gain of the last change (splitting the numbers into boxes) is small: less than one point for hard planets.
- In the exam the place where the light drops was simulated, not measured. With real pixels it was tested only on the 146 false positives in NASA's table.
- At least three transits are needed. A planet with only two measured transits is not listed, however strong its signal is.
- On sparsely observed stars, multiples of the period can be impossible to tell apart.
- Most scanned stars have 2-minute data in at least one sector. Of the millions of stars in the full-frame images, only 1,597 without such data were searched.
- The first scan takes full-frame light curves from sectors 27 to 81, the second from 27 to 79: its file list lacks 80 and 81. Older ones were taken every 30 minutes. Sectors 82 to 86
  are not in the Amazon copy but are in the archive itself. They were not searched, only used in the [test](#test-on-sectors-the-search-never-used).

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
Habitability: sources are in its own table, mass-radius relation for planets of small stars from [Parviainen et al. 2024](https://www.aanda.org/10.1051/0004-6361/202449911).

The code is released under the [MIT license](../LICENSE).

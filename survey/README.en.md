# The full survey of Kepler's cool stars

**English** | [Türkçe](README.md)

SkySearcher scanned all 5,496 dwarfs cooler than 4,200 K that Kepler observed. It looked for planets smaller than
4 Earth radii that receive 0.15 to 2.5 times the light Earth gets from the Sun.

**Result: no certain new planet.** The search recovered 35 of the 39 known small planets and candidates. Four
uncatalogued signals stand out, but about 2 signals with such scores are expected from noise alone. They are not
confirmed planets. They are weak signals worth checking with other data.

## In numbers

| | |
|---|---|
| Stars on the list | 5,496 |
| Light curves downloaded | 5,495 (the archive has no data for 2439250) |
| Searchable | 5,339 (the other 156 were not observed long enough for three transits) |
| Signals scoring above 9.2 | 133 (in 125 stars) |
| Known planets / candidates / false positives | 29 / 8 / 3 |
| Rejected by vetting | 24 |
| Weak signals that cannot be told apart from noise | 65 |
| Standout new signals | 4 |

## The four standout signals

| KIC | Period (days) | Radius | Light | Transits | Signal-to-noise | Score | Chance of arising in that star |
|---|---|---|---|---|---|---|---|
| 4172805 | 46.69 | 1.17 | 1.07 | 22 | 6.8 | 11.1 | 0.00025 |
| 6803555 | 92.76 | 1.27 | 0.29 | 15 | 6.9 | 11.4 | 0.0001 |
| 3966801 | 118.20 | 1.00 | 0.30 | 9 | 6.8 | 11.2 | 0.005 |
| 1720670 | 210.01 | 1.75 | 0.19 | 6 | 7.0 | 11.1 | 0.0004 |

Radius and light are relative to Earth. The last column is how often scrambled copies of that star's light curve reach
the same score (40,000 tries for the first two, up to 5,000 for the others). Because 5,339 stars were searched, this chance would have to drop to about 0.00001 to claim a new
planet. None of the four gets there.

Kepler's own pipeline reported no signal for any of them. A likely reason is that all four fall below its
signal-to-noise limit of 7.1.

- **KIC 4172805** (KOI-4427). The star has a known planet candidate at 147.7 days. A second planet is more plausible
  around a star that already has one. Over the 174 searched stars with known planets or candidates, about 0.04 signals are
  expected by chance at this probability. That group was only looked at after seeing the results, so this is not proof,
  but it makes this the most interesting of the four.
- **KIC 3966801** (Kepler-577). The star has a confirmed planet at 25.7 days. The signal is unchanged when that planet's
  transits are cut out with a wide margin. However, 1 in 200 scrambled copies of this star reaches the same score.
- **KIC 6803555.** The highest score, but the dip lasts only 42% of the expected transit time.
- **KIC 1720670.** Slightly outside the cold edge of the habitable zone. The dimming source appears 1 arcsecond away from
  the target. That is within the vetting limit, but it is not clean either.

All four dips last 42-55% as long as a transit across the middle of the star. For a randomly oriented orbit, a dip that
short has a one in six chance. Seeing it in all four suggests that some of them are noise.

![KIC 4172805](figures/KIC4172805.en.png)
![KIC 6803555](figures/KIC6803555.en.png)
![KIC 3966801](figures/KIC3966801.en.png)
![KIC 1720670](figures/KIC1720670.en.png)

## How many signals does noise produce?

![False alarms](figures/false_alarms.en.png)

The same search ran on two kinds of light curves that cannot contain a planet signal:

- **Scrambled:** pieces of the curve swap places. Anything that repeats regularly over weeks is destroyed, the noise stays.
- **Inverted:** dips become peaks, so a real transit no longer looks like a dip. The star's own periodic variation stays.

| Score threshold | Uncatalogued | Left after vetting | Inverted | Scrambled |
|---|---|---|---|---|
| 9.2 | 92 | 69 | 77 | 79 |
| 10 | 17 | 11 | 18 | 15.8 |
| 11 | 7 | 4 | 1 | 2.4 |
| 11.5 | 1 | 0 | 0 | 0.6 |

Between 9.2 and 10, the number of signals matches what noise produces, so nearly all of the 65 weak signals are probably
noise. The 9.2 threshold was chosen for 1% false alarms on the `dev` stars. Over all stars the rate came out at about
1.5%. A signal "stands out" when at most 2 signals with its score are expected from noise.

## Why were signals rejected?

| Reason (text in `candidates.csv`) | Signals |
|---|---|
| The signal rests on a single dip (`sinyal tek bir çukura dayanıyor`) | 13 |
| The dimming star is not the target (`kararan yıldız hedef değil`) | 8 |
| It fades when the cleaning setting changes (`temizlik ayarı değişince zayıflıyor`) | 2 |
| Fewer than three transits (`üçten az transit`) | 1 |

The highest-scoring new signal fell here: **KIC 7269798**, 21.44 days, score 12.8. The pixel images show that the missing
light is not on the target but about 2 arcseconds next to it. The signal is real (signal-to-noise 16 in the pixels, at most
3 for the same measurement at other points of the orbit), but its source is probably a binary star in the background.
3545291 looks similar, with the source 3.6 arcseconds away.

### Can the pixel check be trusted?

It was tested on known signals of cool stars. It caught 11 of the 14 false positives known to come from a nearby star, and
rejected none of 59 randomly chosen real planets and candidates. In the three it missed, the source was within
1.4 arcseconds of the target. One Kepler pixel is 4 arcseconds wide.

## What does the search miss?

![Sensitivity](figures/sensitivity.en.png)

One artificial planet (0.7-1.7 Earth radii, in the habitable zone) was added to every searchable star. 41% were found,
and 35% of the Earth-size ones (0.8-1.25). Signal strength sets the limit: 94% were found above a signal-to-noise of 10,
70% between 7 and 10, and 26% between 5 and 7.

This does not mean that these stars have no Earth-like planets. Most planets never cross their star as seen from here, and
more than half of those that do are lost in this noise.

![Planets](figures/planets.en.png)

Among known planets and candidates inside the search range and smaller than 4 Earth radii, 35 of 39 were found. The missed
ones are Kepler-159 c, K05387.01, K05879.01 and K08012.01. Leaving out stars used to tune the algorithm, it is 24 of 28.

## Limitations

- Star radii come from the Kepler DR25 catalogue. If a radius is wrong, so are the planet's radius and the light it receives.
- The signals were vetted with the same Kepler data that revealed them. Confirming one needs independent observations.
- A binary within 2 arcseconds of the target can escape the pixel check.
- 577 of the stars had already been used to tune or examine the algorithm.
- Two vetting rules were changed after the first results of the survey had been seen. A long transit fading in a short
  cleaning window no longer counts against it, because the known planet Kepler-440 b was being rejected. The pixel check
  now needs a distance of at least 2 arcseconds on top of 3 sigma. Without the second rule KIC 1720670 would be rejected.

## Files

| File | Contents |
|---|---|
| `candidates.csv` | The 133 signals: measurements, catalogue match, decision and reason for rejection |
| `stars.csv` | 5,496 stars: amount of data, noise, highest score |
| `summary.json` | The numbers on this page |

Times in `candidates.csv` are BKJD (BJD - 2454833), durations are in days, depths in parts per million. The `decision`
column is in Turkish: `bilinen gezegen` known planet, `bilinen aday` known candidate, `bilinen sahte` known false positive,
`elendi` rejected, `zayıf sinyal` weak signal, `öne çıkan sinyal` standout signal.

## Reproducing it

```
python -m skysearcher.build
python -m skysearcher.survey     downloads about 28 GB, keeps 2 GB on disk; about 45 minutes on 4 cores
python -m skysearcher.vet        catalogue comparison and checks, about 50 minutes
python -m skysearcher.publish    tables
python -m skysearcher.figures    plots
```

All commands can be run again after an interruption. `survey` continues where it stopped.

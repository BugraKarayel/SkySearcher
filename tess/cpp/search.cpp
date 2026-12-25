// Hafif arama. Adımların anlatımı skysearcher/light.py dosyasının başında.
#include <algorithm>
#include <cmath>
#include <map>

#include "simd.hpp"
#include "skysearch.hpp"

namespace sky {
namespace {

constexpr double SUN_RADIUS_IN_EARTHS = 109.076;
constexpr double AU_IN_SUN_RADII = 215.032;

constexpr int PEAKS = 100;              // her turda inceltilecek periyot sayısı
constexpr size_t FINALISTS = 15;        // son ince adıma kalan tepe sayısı
constexpr double LONGEST = 1.2;         // denenen en uzun çukur / yıldızın ortasından geçen transitin süresi
constexpr int ROUNDS = 8;               // en çok bu kadar sinyal çıkarılır
constexpr double STRONG = 9.0;          // zeminden bu kadar sigma yükselen sinyalin ardından arama yinelenir
constexpr double STANDOUT = 8.5;        // puanı bunu geçemeyen zayıf sinyal için periyot tablosu yeniden kurulmaz
constexpr double USUAL_FLOOR = 5.0;     // periyot tablosunun olağan zemini (sinyal/gürültü)
constexpr double PROMINENCE = 0.2;      // zeminden yüksekliğin (sigma) puandaki payı
constexpr double ODD_LENGTH = 2.0;      // puandan bu kadar çarpı |ln(süre / beklenen süre)| düşülür
constexpr double SLOW_NOISE = 0.5;      // puandan bu kadar çarpı ln(süre / 80 dakika) düşülür
constexpr double USUAL_LENGTH = 0.8;    // rastgele yönlenmiş yörüngede ortalama süre / ortadan geçen transitin süresi
constexpr double GRAZING = 0.5;         // bundan kısa ve V biçimli çukur, sıyıran çift yıldız sayılır
constexpr double LARGEST_RADIUS = 4.0;  // Dünya yarıçapı
constexpr double SMALLEST_SNR = 5.0;    // altındaki sinyal gürültüden ayırt edilemez
constexpr double SHORTEST_BINARY = 0.2; // gün. Periyot katı yoklaması bu periyoda kadar iner.
constexpr int FINE = 4;                 // biçim yoklamasında bir kadans bu kadar parçaya bölünür
constexpr int BANDS = 4;                // periyot aralığı bu kadar banda bölünür
constexpr double WIDTH = 0.75;          // aranan kutunun transit süresine oranı
constexpr size_t GROUP = 32;            // birlikte işlenen komşu periyot sayısı
constexpr int WIDE = 2 * LANES, BLOCK = 4 * WIDE;  // birlikte toplanan evre sayısı
constexpr int SPARE = 2 * BLOCK;             // dizilerin sonunda blok okuması için boş yer

double positive_mod(double value, double period) {
    const double rest = std::fmod(value, period);
    return rest < 0 ? rest + period : rest;
}

double transit_duration(double period, const Star& star) {
    const double years = period / 365.25;
    const double distance = std::cbrt(star.mass * years * years) * AU_IN_SUN_RADII;
    return period / PI * star.radius / distance;
}

int box_width(double period, const Star& star) {
    return std::max(2, int(std::nearbyint(WIDTH * transit_duration(period, star) / EXPOSURE_DAYS)));
}

// Eşit aralıklı kadanslara oturtulmuş eğri: ağırlıklı çukur derinliği ve ağırlık.
struct Grid {
    std::vector<double> dip, weight;
    int size() const { return int(dip.size()); }
};

// Kümülatif toplam: herhangi bir aralığın toplamı iki okumayla bulunur.
struct Sums {
    std::vector<double> dip, weight;
    std::vector<int> next;  // bu andaki veya sonraki ilk ölçümün yeri
    int n;

    explicit Sums(const Grid& grid)
        : dip(grid.size() + 1), weight(grid.size() + 1), next(grid.size() + 1, grid.size()), n(grid.size()) {
        for (int i = 0; i < n; ++i) {
            dip[i + 1] = dip[i] + grid.dip[i];
            weight[i + 1] = weight[i] + grid.weight[i];
        }
        for (int i = n - 1; i >= 0; --i) next[i] = grid.weight[i] > 0 ? i : next[i + 1];
    }
    // `from` ile başlayan `reach` kadans boşsa, veriye ulaşmak için kaç periyot atlanmalı? Doluysa sıfır.
    // TESS bir yıldıza bir ay bakıp yıllarca dönmeyebilir, eğrinin çoğu boştur.
    int empty_events(int from, int reach, double period) const {
        const int gap = next[std::clamp(from, 0, n)] - (from + reach);
        return gap < 0 ? 0 : std::max(1, int(gap / period));
    }
    double box_dip(int i, int width) const { return dip[i + width] - dip[i]; }
    double box_weight(int i, int width) const { return weight[i + width] - weight[i]; }
};

// 16 bitlik tam sayılara çevrilmiş dizi: gerçek değer = value * unit. Tek komutta sekiz yerine on
// altı sayı toplanır, bellekten geçen veri de yarıya iner. Yuvarlama hatası gürültünün yüzde birinden küçüktür.
struct Small {
    std::vector<short> value;
    float unit;

    // `apart`: üst üste toplanacak iki değer birbirinden en az bu kadar uzaktadır. Her `apart` uzunluğundaki
    // parçadan en çok bir değer geleceği için toplam, parçaların en büyüklerinin toplamını aşamaz. Birim buna
    // göre seçilir, böylece 16 bit hiçbir zaman taşmaz.
    Small(const std::vector<float>& exact, int apart) : value(exact.size()) {
        double limit = 1e-6;
        for (size_t start = 0; start < exact.size(); start += apart) {
            float peak = 0;
            for (size_t i = start; i < std::min(exact.size(), start + apart); ++i) peak = std::max(peak, std::fabs(exact[i]));
            limit += peak;
        }
        const double events = double(exact.size()) / apart + 2;  // her olay yarım birim yuvarlanabilir
        unit = float(limit / (32767 - events));
        const float scale = 1 / unit;
        for (size_t i = 0; i < exact.size(); ++i) value[i] = short(std::nearbyint(exact[i] * scale));
    }
};

// Katlanacak kutular: her başlangıç anı için çukur ve ağırlık.
struct Boxes {
    Small dip, weight;
    std::vector<int> next;   // bu yerdeki veya sonraki ilk dolu kutu
    std::vector<char> live;  // buradan başlayan BLOCK kutunun içinde dolu olan var mı?
    bool dense;              // eğrinin çoğu dolu: boş yerleri ayıklamak kazandırmaz

    Boxes(const std::vector<float>& d, const std::vector<float>& w, int apart)
        : dip(d, apart), weight(w, apart), next(w.size() + 1, int(w.size())), live(w.size()) {
        size_t filled = 0;
        for (size_t i = w.size(); i-- > 0;) {
            const bool here = weight.value[i] > 0;
            next[i] = here ? int(i) : next[i + 1];
            live[i] = next[i] < int(i) + BLOCK;
            filled += here;
        }
        dense = filled > w.size() / 2;
    }
};

struct Best {
    float gain = 0;  // (sinyal/gürültü)²
    int phase = 0;
};

// Bir periyotta, `from` ile başlayan BLOCK evreyi dener. `rows`: her transitin dizideki yeri.
// Ara toplamlar yazmaçlarda kalır, belleğe hiç yazılmaz.
void scan_block(const Boxes& boxes, const int* rows, int count, int from, int phases, Best& best) {
    Shorts a0{}, a1{}, a2{}, a3{}, b0{}, b1{}, b2{}, b3{};
    for (int r = 0; r < count; ++r) {
        const short *a = &boxes.dip.value[rows[r] + from], *b = &boxes.weight.value[rows[r] + from];
        a0 += load(a);
        a1 += load(a + WIDE);
        a2 += load(a + 2 * WIDE);
        a3 += load(a + 3 * WIDE);
        b0 += load(b);
        b1 += load(b + WIDE);
        b2 += load(b + 2 * WIDE);
        b3 += load(b + 3 * WIDE);
    }
    // Ucuz ön eleme: dörtlü grupların en derin çukuru, en küçük ağırlıkla bile `best`i geçebilir mi?
    const float unit = boxes.dip.unit * boxes.dip.unit / boxes.weight.unit;
    const Shorts deepest = larger(larger(larger(a0, a1), larger(a2, a3)), Shorts{});
    const Shorts lightest = smaller(smaller(b0, b1), smaller(b2, b3));
    Ints better{};
    for (int half = 0; half < 2; ++half) {
        const Floats dip = to_floats(deepest, half);
        better |= dip * dip * unit > best.gain * to_floats(lightest, half);
    }
    if (!any(better)) return;

    const Shorts top[] = {a0, a1, a2, a3}, bottom[] = {b0, b1, b2, b3};
    float gain[BLOCK];
    for (int v = 0; v < BLOCK / LANES; ++v) {
        const Floats dip = larger(to_floats(top[v / 2], v % 2) * boxes.dip.unit, Floats{});
        store(gain + v * LANES, dip * dip / (to_floats(bottom[v / 2], v % 2) * boxes.weight.unit + 1e-3f));
    }
    for (int k = 0; k < std::min(BLOCK, phases - from); ++k)
        if (gain[k] > best.gain) best = {gain[k], from + k};
}

// Yalnızca bu blokta verisi olan satırları toplar. `busy`: en az `count` uzunluğunda çalışma alanı.
void scan_filled(const Boxes& boxes, const int* rows, int count, int* busy, int from, int phases, Best& best) {
    if (boxes.dense) return scan_block(boxes, rows, count, from, phases, best);
    int used = 0;
    for (int r = 0; r < count; ++r) {
        busy[used] = rows[r];
        used += boxes.live[rows[r] + from];
    }
    if (used) scan_block(boxes, busy, used, from, phases, best);
}

// Her periyotta, bütün başlangıç anları içindeki en yüksek (sinyal/gürültü)².
//
// Komşu periyotlar birlikte işlenir ve dış döngü evredir. Böylece grup, belleğin aynı küçük bölümünü
// art arda okur ve veri işlemcinin en hızlı önbelleğinde (L1) kalır. Verisi olmayan yörüngeler ve
// bloklar baştan atlanır: yılları kapsayan ama birkaç ay ölçülmüş bir eğride işin çoğu budur.
void fold(const Boxes& boxes, int n, const std::vector<double>& periods, float* power) {
    std::vector<int> rows, busy;
    for (size_t group = 0; group < periods.size(); group += GROUP) {
        const size_t count = std::min(GROUP, periods.size() - group);
        const double* period = &periods[group];
        int begin[GROUP + 1] = {0};  // her periyodun ilk satırı
        Best best[GROUP];
        rows.clear();
        for (size_t p = 0; p < count; ++p) {
            const int length = int(period[p]) + 1;
            for (int e = 0, start; (start = int(e * period[p] + 0.5)) < n; ++e) {
                const int gap = boxes.next[start] - (start + length);
                if (gap >= 0) e += int(gap / period[p]);  // boş yörüngelerin hepsi birden geçilir
                else rows.push_back(start);
            }
            begin[p + 1] = int(rows.size());
        }
        busy.resize(rows.size() + 1);
        for (int from = 0; from <= int(period[count - 1]); from += BLOCK)
            for (size_t p = 0; p < count; ++p)
                scan_filled(boxes, &rows[begin[p]], begin[p + 1] - begin[p], busy.data(), from, int(period[p]) + 1, best[p]);
        for (size_t p = 0; p < count; ++p) power[group + p] = std::sqrt(best[p].gain);
    }
}

struct Periodogram {
    std::vector<double> period;  // gün
    std::vector<float> power;    // sinyal/gürültü
};

// Kaba tarama. Her bantta transit süresi sabit alınır.
Periodogram periodogram(const Sums& sums, const Star& star) {
    const double span = sums.n * EXPOSURE_DAYS;
    const double low = star.period_min, high = std::min(star.period_max, span / 2);
    Periodogram out;
    for (int band = 0; band < BANDS; ++band) {
        const double from = low * std::pow(high / low, double(band) / BANDS);
        const double to = low * std::pow(high / low, double(band + 1) / BANDS);
        const double middle = std::sqrt(from * to), duration = transit_duration(middle, star);
        const double shift = duration / span / middle;
        const int count = int(std::ceil((1 / from - 1 / to) / shift));
        const int box = std::max(2, int(std::nearbyint(WIDTH * duration / EXPOSURE_DAYS)));
        const int step = std::max(1, int(std::nearbyint(box / 2.0)));

        std::vector<double> in_steps(count);
        const size_t before = out.period.size();
        for (int i = 0; i < count; ++i) {
            out.period.push_back(1 / (1 / to + (count - 1 - i) * shift));
            in_steps[i] = out.period.back() / EXPOSURE_DAYS / step;
        }
        const int n = (sums.n - box) / step + 1, padding = 2 * int(in_steps.back()) + SPARE + 2;
        std::vector<float> dip(n + padding), weight(n + padding);
        for (int i = 0; i < n; ++i) {
            dip[i] = float(sums.box_dip(i * step, box));
            weight[i] = float(sums.box_weight(i * step, box));
        }
        out.power.resize(before + count);
        const int apart = int(in_steps.front()) - 1;
        fold(Boxes(dip, weight, apart), n, in_steps, &out.power[before]);
    }
    return out;
}

// Periyot tablosunun zemini (kayan ortanca) ve dağılımı.
struct Background {
    std::vector<double> level;
    double spread;
};

Background background(const std::vector<float>& power) {
    constexpr int HALF = 45;
    const int n = int(power.size());
    std::vector<float> sorted;  // penceredeki değerler, hep sıralı
    Background out{std::vector<double>(n), 0};
    for (int i = 0; i < std::min(HALF, n); ++i) sorted.insert(std::upper_bound(sorted.begin(), sorted.end(), power[i]), power[i]);
    double mean = 0, square = 0;
    for (int i = 0; i < n; ++i) {
        if (i + HALF < n) sorted.insert(std::upper_bound(sorted.begin(), sorted.end(), power[i + HALF]), power[i + HALF]);
        if (i - HALF - 1 >= 0) sorted.erase(std::lower_bound(sorted.begin(), sorted.end(), power[i - HALF - 1]));
        const size_t count = sorted.size();
        out.level[i] = (double(sorted[count / 2]) + sorted[(count - 1) / 2]) / 2;
        const double rest = power[i] - out.level[i];
        mean += rest;
        square += rest * rest;
    }
    mean /= n;
    out.spread = std::sqrt(std::max(1e-12, square / n - mean * mean));
    for (double& level : out.level) level += mean;
    return out;
}

// Birbirinden ayrı en yüksek PEAKS tepe.
std::vector<int> find_peaks(const std::vector<float>& power, const Background& ground) {
    constexpr int APART = 12;
    const int n = int(power.size());
    std::vector<std::pair<double, int>> heap(n);
    for (int i = 0; i < n; ++i) heap[i] = {power[i] - ground.level[i], i};
    std::make_heap(heap.begin(), heap.end());
    std::vector<char> taken(n + 2 * APART + 1);
    std::vector<int> chosen;
    for (auto end = heap.end(); end != heap.begin() && int(chosen.size()) < PEAKS; --end) {
        std::pop_heap(heap.begin(), end);
        const int i = (end - 1)->second;
        if (taken[i + APART]) continue;
        chosen.push_back(i);
        std::fill_n(taken.begin() + i, 2 * APART + 1, 1);
    }
    return chosen;
}

// Bir sinyal. Birimler kadans.
struct Signal {
    double snr = 0, period = 0, start = 0;
    int width = 0;
};

// Kutu toplamları, `step` kadans aralıkla yan yana dizilmiş: başlangıcı aynı kalanı veren kutular
// aynı satırdadır. Böylece adım adım ilerleyen bir arama belleği sırayla okur.
struct Strided {
    int step, length;
    Boxes boxes;

    static std::vector<float> arrange(const std::vector<double>& sums, int width, int step, int length) {
        std::vector<float> box(sums.size() - width), out(size_t(length) * step);
        for (size_t i = 0; i < box.size(); ++i) box[i] = float(sums[i + width] - sums[i]);
        for (int r = 0; r < step; ++r) {
            float* row = &out[size_t(r) * length];
            for (size_t i = r; i < box.size(); i += step) *row++ = box[i];
        }
        return out;
    }
    // Yarım gözlemden uzun periyot aranmaz, satır sonundaki boşluk buna yeter.
    Strided(const Sums& sums, int width, double shortest)
        : step(std::max(1, width / 3)), length(3 * (sums.n / step) / 2 + SPARE + 2),
          boxes(arrange(sums.dip, width, step, length), arrange(sums.weight, width, step, length), int(shortest / step) - 1) {}
};

double best_start(const Strided& strided, int starts, double period) {
    std::vector<int> rows;
    for (double first = 0; first < starts; first += period) {
        const int base = int(first + 0.5);
        rows.push_back(base % strided.step * strided.length + base / strided.step);
    }
    const int phases = int(period / strided.step) + 1;
    std::vector<int> busy(rows.size() + 1);
    Best best;
    for (int from = 0; from < phases; from += BLOCK) scan_filled(strided.boxes, rows.data(), int(rows.size()), busy.data(), from, phases, best);
    return double(best.phase) * strided.step;
}

double fold_snr(const Sums& sums, double period, double start, int width) {
    double dip = 0, weight = 0;
    while (start < 0) start += period;
    for (;; start += period) {
        const int i = int(start + 0.5);
        if (i + width > sums.n) break;
        if (const int skip = sums.empty_events(i, width, period)) {
            start += (skip - 1) * period;
            continue;
        }
        dip += sums.box_dip(i, width);
        weight += sums.box_weight(i, width);
    }
    return weight > 0 ? dip / std::sqrt(weight) : 0;
}

// start, start + 1, ... start + COUNT - 1 başlangıçlarının sinyal/gürültüsü. Yan yana başlangıçlar
// belleğin yan yana sayılarını okur, bu yüzden hepsi birlikte tek tek denemekten çok daha ucuzdur.
template <int COUNT>
void snr_fan(const Sums& sums, double period, double start, int width, double* snr) {
    constexpr int VECTORS = COUNT / 4;
    Doubles dip[VECTORS] = {}, weight[VECTORS] = {};
    for (;; start += period) {
        const int base = int(std::floor(start + 0.5));
        if (base + width > sums.n) break;
        if (const int skip = sums.empty_events(base, COUNT + width, period)) {
            start += (skip - 1) * period;
            continue;
        }
        const double *a = sums.dip.data() + base, *b = sums.weight.data() + base;
        if (start >= 0 && base + COUNT - 1 + width <= sums.n) {
            for (int v = 0; v < VECTORS; ++v) {
                dip[v] += load(a + 4 * v + width) - load(a + 4 * v);
                weight[v] += load(b + 4 * v + width) - load(b + 4 * v);
            }
            continue;
        }
        for (int k = 0; k < COUNT; ++k) {  // eğrinin iki ucunda yalnızca içeride kalanlar sayılır
            if (start + k < 0 || base + k + width > sums.n) continue;
            dip[k / 4][k % 4] += a[k + width] - a[k];
            weight[k / 4][k % 4] += b[k + width] - b[k];
        }
    }
    for (int k = 0; k < COUNT; ++k) snr[k] = dip[k / 4][k % 4] / std::sqrt(std::max(weight[k / 4][k % 4], 1e-9));
}

// Bir sinyalin çevresinde daha iyi periyot, an ve süre arar. shift: deneme adımı (kadans), 1 veya 0,4.
// widest: denenecek en uzun süre. Yıldızın ortasından geçen bir transitten belirgin uzun çukur gezegen değildir.
Signal sharpen(const Sums& sums, const Signal& middle, double shift, int widest) {
    constexpr int TRIALS = 11;  // her periyotta denenen başlangıç anı: ortadakinin 5 öncesi ve 5 sonrası
    const double events = sums.n / middle.period;
    Signal best = middle;
    for (int w = std::max(2, middle.width / 2); w <= std::min(widest, middle.width * 2); w += std::max(1, middle.width / 4)) {
        for (int i = -4; i <= 4; ++i) {
            const double p = middle.period + i * shift / events;
            // periyot uzarken başlangıç geri alınır, yoksa ortadaki transitler kayar
            const double first = middle.start - (w - middle.width) / 2.0 - i * shift / 2 - 5 * shift;
            double snr[TRIALS + 1];
            if (shift == 1.0) {
                snr_fan<TRIALS + 1>(sums, p, first, w, snr);
            } else {
                // Beş adım tam iki kadans eder: beş yelpaze bütün denemeleri kapsar.
                for (int j = 0; j < 5; ++j) {
                    double fan[8];
                    snr_fan<8>(sums, p, first + j * shift, w, fan);
                    for (int k = j; k < TRIALS; k += 5) snr[k] = fan[(k - j) / 5 * 2];
                }
            }
            for (int j = 0; j < TRIALS; ++j)
                if (snr[j] > best.snr) best = {snr[j], p, first + j * shift, w};
        }
    }
    return best;
}

// Her transitin ağırlıklı derinliği ve ağırlığı, bir de toplamları.
struct Events {
    std::vector<double> dip, weight;
    double all_dip = 0, all_weight = 0;

    Events(const Sums& sums, double period, double start, int width) {
        const int count = int((sums.n - width - start) / period) + 1;
        for (int e = 0; e < count; ++e) {
            const int i = int(start + e * period + 0.5);
            const bool inside = i >= 0 && i + width <= sums.n;
            dip.push_back(inside ? sums.box_dip(i, width) : 0);
            weight.push_back(inside ? sums.box_weight(i, width) : 0);
            all_dip += dip.back();
            all_weight += weight.back();
        }
    }
    double depth() const { return all_dip / all_weight; }
};

float median_of(std::vector<float> values) { return median(values.data(), int(values.size())); }

// Transitlerin derinliği birbirine benziyor mu? 1 ve altı uyumlu, büyüdükçe uyumsuz.
double consistency(const Events& events) {
    std::vector<float> measured;
    for (double w : events.weight)
        if (w > 0) measured.push_back(float(w));
    const double enough = measured.empty() ? 0 : 0.3 * median_of(measured);
    double dip = 0, weight = 0;
    int seen = 0;
    for (size_t e = 0; e < events.dip.size(); ++e)
        if (events.weight[e] > enough) dip += events.dip[e], weight += events.weight[e], ++seen;
    if (seen < 3) return 1e30;
    const double mean = dip / weight, sampling = (0.15 * mean) * (0.15 * mean);
    double chi = 0;
    for (size_t e = 0; e < events.dip.size(); ++e) {
        if (events.weight[e] <= enough) continue;
        const double off = events.dip[e] / events.weight[e] - mean;
        chi += off * off / (1 / events.weight[e] + sampling);
    }
    return chi / (seen - 1);
}

// Sinyal daha kısa bir periyodun katıysa o kısa periyodu, değilse kendisini döndürür.
double inner_planet(const Sums& sums, const Signal& signal, const Events& events) {
    double best = signal.period, best_snr = events.all_dip / std::sqrt(events.all_weight);
    for (int k = 2; k < 25 && signal.period / k * EXPOSURE_DAYS >= 1; ++k) {
        const double period = signal.period / k;
        const Events all(sums, period, positive_mod(signal.start, period), signal.width);
        const double dip = all.all_dip - events.all_dip, weight = all.all_weight - events.all_weight;
        if (weight <= 0) continue;
        const double snr = all.all_dip / std::sqrt(all.all_weight);
        if (dip / std::sqrt(weight) > 4 && dip / weight > 0.5 * events.depth() && snr > best_snr) {
            best = period;
            best_snr = snr;
        }
    }
    return best;
}

// Yörüngenin geri kalanı sakin mi? Kendi parlaklığı titreşen yıldız her evrede çukur yapar,
// çift yıldız ise ikinci bir tutulma gösterir.
bool other_phases_quiet(const Sums& sums, double period, double start, int width, double snr) {
    const int n = sums.n - width, step = std::max(1, width / 2), phases = int(period / step);
    std::vector<double> dip(phases), weight(phases);
    for (int e = 0; e <= int(n / period); ++e) {
        const int first = int(std::nearbyint(e * period));
        for (int j = 0; j < phases && first + j * step <= n; ++j) {
            dip[j] += sums.box_dip(first + j * step, width);
            weight[j] += sums.box_weight(first + j * step, width);
        }
    }
    const double enough = 0.3 * median_of(std::vector<float>(weight.begin(), weight.end()));
    std::vector<float> others;
    for (int j = 0; j < phases; ++j) {
        const double away = std::fabs(positive_mod(step * j - start + period / 2, period) - period / 2);
        if (away > 1.5 * width && weight[j] > enough) others.push_back(float(dip[j] / std::sqrt(weight[j])));
    }
    if (others.size() < 10) return true;
    const float deepest = *std::max_element(others.begin(), others.end());
    return robust_sigma(others.data(), int(others.size())) < 1.5 && deepest < std::max(6.0, 0.7 * snr);
}

// Sinyal, çok kısa periyotlu bir çift yıldızın periyodunun katı mı? Periyot 2, 3, 4... parçaya bölünür
// ve sinyalin kendi transitleri dışındaki anlar toplanır. Gerçek bir gezegende oralar boştur.
bool multiple_of_binary(const Sums& sums, const Signal& signal) {
    const auto fold_sums = [&](double period, double& dip, double& weight) {
        const double start = positive_mod(signal.start, period);
        dip = weight = 0;
        for (int e = 0, i; (i = int(start + e * period + 0.5)) + signal.width <= sums.n; ++e) {
            dip += sums.box_dip(i, signal.width);
            weight += sums.box_weight(i, signal.width);
        }
    };
    double own_dip, own_weight, dip, weight;
    fold_sums(signal.period, own_dip, own_weight);
    const int most = int(signal.period * EXPOSURE_DAYS / SHORTEST_BINARY);
    for (int k = 2; k <= most; ++k) {
        fold_sums(signal.period / k, dip, weight);
        dip -= own_dip;
        weight -= own_weight;
        if (weight > 0 && dip / std::sqrt(weight) > 6 && dip / weight > 0.1 * own_dip / own_weight) return true;
    }
    return false;
}

// Transit biçimi, dibi 1 olan bir yamuk. slope: 0 kutu, 1 üçgen. 10 dakikalık adıma ortalanır.
std::vector<double> outline(int half, double duration, double slope) {
    std::vector<double> shape(2 * half);
    for (int i = 0; i < 2 * half; ++i) {
        for (int s = 0; s < 8; ++s) {
            const double x = std::fabs((i - half + 0.5) / FINE + (s - 3.5) / 8);
            shape[i] += slope == 0 ? x < duration / 2
                                   : std::clamp((duration * (1 + slope) / 2 - x) / (duration * slope), 0.0, 1.0);
        }
        shape[i] /= 8;
    }
    return shape;
}

// Üçgen, veriyi düz dipli bir çukurdan ne kadar iyi açıklıyor? Ki-kare farkı, artı ise üçgen önde.
double v_shape(const Sums& sums, const Signal& signal) {
    const double width = signal.width, middle = signal.start + (width - 1) / 2, period = signal.period;
    const int half = int(std::ceil(FINE * std::max(1.75 * width, width / 2 + 4)));
    const int reach = int(std::ceil(FINE * (0.3 * width + 0.5)));
    std::vector<double> dip(2 * half), weight(2 * half);
    double all_dip = 0, all_weight = 0;
    for (int i = 0; i < sums.n; ++i) {
        if ((i = sums.next[i]) == sums.n) break;
        const double phase = positive_mod(i - middle + period / 2, period) - period / 2;
        const int place = int(std::floor(phase * FINE)) + half;
        if (place < 0 || place >= 2 * half) continue;
        dip[place] += sums.box_dip(i, 1);
        weight[place] += sums.box_weight(i, 1);
        all_dip += sums.box_dip(i, 1);
        all_weight += sums.box_weight(i, 1);
    }
    double flat = 0, triangle = 0;
    for (double slope : {0.0, 0.15, 0.3, 1.0}) {
        double& best = slope == 1 ? triangle : flat;
        for (double stretch : {0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.12, 1.25, 1.4, 1.6, 1.8}) {
            const std::vector<double> wide = outline(half + reach, stretch * width, slope);
            for (int shift = 0; shift <= 2 * reach; ++shift) {
                double s1 = 0, s2 = 0, sy = 0;
                for (int i = 0; i < 2 * half; ++i) {
                    const double shape = wide[shift + i];
                    s1 += weight[i] * shape;
                    s2 += weight[i] * shape * shape;
                    sy += dip[i] * shape;
                }
                const double spread = s2 - s1 * s1 / all_weight;  // zemin de serbest: ortalama çıkarılır
                const double gain = sy - s1 * all_dip / all_weight;
                if (gain > 0 && spread > 1e-6 * all_weight) best = std::max(best, gain * gain / spread);
            }
        }
    }
    return triangle - flat;
}

// Çukur, yıldızın kenarını sıyıran bir çift yıldız gibi mi? Böyle bir tutulma V biçimlidir ve ortadan geçen
// bir gezegenin transitinden çok kısadır.
bool grazing_binary(const Sums& sums, const Signal& signal, const Star& star) {
    const double full = transit_duration(signal.period * EXPOSURE_DAYS, star);
    return signal.width * EXPOSURE_DAYS / full < GRAZING + 0.015 * std::clamp(v_shape(sums, signal), -10.0, 20.0);
}

// İki periyot bütün gözlem boyunca birbirinden kaymıyor mu?
bool same_orbit(const Signal& a, const Signal& b, int n, double ratio = 1) {
    return std::fabs(a.period * ratio / b.period - 1) * n < 2 * std::max(a.width, b.width);
}

// Bir transitin verisini siler.
void erase(Grid& grid, double start, int width) {
    const int margin = width / 4 + 1, at = int(start + 0.5);
    for (int i = std::max(0, at - margin); i < std::min(grid.size(), at + width + margin); ++i)
        grid.dip[i] = grid.weight[i] = 0;
}

// Eşi olmayan derin çukurları siler: gerçek bir gezegen en az üç benzer transit bırakır.
void remove_glitches(Grid& grid, int width) {
    const Sums sums(grid);
    std::vector<std::pair<double, int>> deep;
    for (int i = 0; i < grid.size() - width; ++i) {
        const double snr = sums.box_dip(i, width) / std::sqrt(std::max(sums.box_weight(i, width), 1e-3));
        if (snr >= STRONG / 2) deep.push_back({snr, i});
    }
    std::sort(deep.rbegin(), deep.rend());
    std::vector<std::pair<double, int>> events;
    for (const auto& dip : deep) {
        if (events.size() == 300) break;
        if (std::all_of(events.begin(), events.end(), [&](const auto& e) { return std::abs(e.second - dip.second) > 2 * width; }))
            events.push_back(dip);
    }
    for (const auto& [level, at] : events) {
        const double half = level / 2;
        if (level > STRONG && std::count_if(events.begin(), events.end(), [&](const auto& e) { return e.first > half; }) < 3)
            erase(grid, at, width);
    }
}

struct Option {
    double height = 0;  // zeminden kaç sigma yüksek
    Signal signal;
    double depth = 0;
    double corrected = 0;  // transitler birbirine benzemiyorsa azaltılmış sinyal/gürültü
    int place = 0;         // periyot tablosundaki yeri
};

// Adayın puanı. Terimlerin anlamı skysearcher/light.py içindeki `score_of` işlevinde.
double score_of(double snr, double floor, double height, int width, double length) {
    const double slow = SLOW_NOISE * std::log(width * EXPOSURE_DAYS * 24 * 60 / 80);
    return snr - (floor - USUAL_FLOOR) + PROMINENCE * height - ODD_LENGTH * std::fabs(std::log(length)) - slow;
}

double height_of(const Option& option, const Background& ground) {
    return (option.corrected - ground.level[option.place]) / ground.spread;
}

// En iyi tepeleri inceltir, zeminden en çok yükselenden başlayarak sıralar. Son ince adım yalnızca ilk
// FINALISTS tepeye uygulanır: gerisi zaten öne geçemez.
std::vector<Option> examine(const Sums& sums, const Periodogram& table, const Background& ground, const Star& star) {
    std::map<int, Strided> boxes;
    std::vector<Option> options;
    const auto measure = [&](Option& option) {
        const Events events(sums, option.signal.period, option.signal.start, option.signal.width);
        option.depth = events.depth();
        option.corrected = option.signal.snr / std::sqrt(std::max(1.0, consistency(events)));
        option.height = height_of(option, ground);
    };
    const auto widest = [&](double period) {
        return std::max(2, int(LONGEST * transit_duration(period, star) / EXPOSURE_DAYS + 0.5));
    };
    const auto higher = [](const Option& a, const Option& b) { return a.height > b.height; };
    for (int i : find_peaks(table.power, ground)) {
        const double period = table.period[i] / EXPOSURE_DAYS;
        const int width = box_width(table.period[i], star);
        const Strided& strided = boxes.try_emplace(width, sums, width, star.period_min / EXPOSURE_DAYS).first->second;
        const double start = best_start(strided, sums.n - width + 1, period);
        Option option;
        option.place = i;
        option.signal = sharpen(sums, {fold_snr(sums, period, start, width), period, start, width}, 1.0, widest(table.period[i]));
        measure(option);
        options.push_back(option);
    }
    std::stable_sort(options.begin(), options.end(), higher);
    if (options.size() > FINALISTS) options.resize(FINALISTS);
    for (Option& option : options) {
        option.signal = sharpen(sums, option.signal, 0.4, widest(table.period[option.place]));
        option.signal.start = positive_mod(option.signal.start, option.signal.period);
        measure(option);
        option.signal.snr = option.corrected;
    }
    std::stable_sort(options.begin(), options.end(), higher);
    return options;
}

}  // namespace

std::vector<Candidate> search(const LightCurve& curve, const Star& star) {
    std::vector<Candidate> found;
    if (curve.time.empty()) return found;
    const double origin = curve.time[0];
    const int size = int(std::nearbyint((curve.time.back() - origin) / EXPOSURE_DAYS)) + 1;
    if (size * EXPOSURE_DAYS / 2 <= star.period_min) return found;  // en az iki yörünge görülmeli
    Grid grid{std::vector<double>(size), std::vector<double>(size)};
    for (size_t i = 0; i < curve.time.size(); ++i) {
        const int at = int(std::nearbyint((curve.time[i] - origin) / EXPOSURE_DAYS));
        const double weight = 1 / (double(curve.error[i]) * curve.error[i]);
        grid.dip[at] -= weight * curve.flux[i];
        grid.weight[at] += weight;
    }
    std::vector<float> measured;
    for (double w : grid.weight)
        if (w > 0) measured.push_back(float(w));
    const double scale = median_of(measured), root = std::sqrt(scale);
    for (double& d : grid.dip) d /= root;  // gürültü 1 olsun
    for (double& w : grid.weight) w /= scale;
    remove_glitches(grid, box_width(std::sqrt(star.period_min * star.period_max), star));

    std::vector<Signal> orbits, rejected;  // bulunanlar ve elenenler
    Sums sums(grid);
    Periodogram table = periodogram(sums, star);
    Background ground = background(table.power);
    for (int round = 0; round < ROUNDS; ++round) {
        std::vector<Option> options = examine(sums, table, ground, star);
        const auto passed = std::find_if(options.begin(), options.end(), [&](Option& option) {
            Signal& signal = option.signal;
            if (signal.snr < SMALLEST_SNR) return false;
            signal.period = inner_planet(sums, signal, Events(sums, signal.period, signal.start, signal.width));
            signal.start = positive_mod(signal.start, signal.period);
            return other_phases_quiet(sums, signal.period, signal.start, signal.width, signal.snr);
        });
        if (passed == options.end()) break;
        Option& best = *passed;
        const Signal& signal = best.signal;

        const double period = signal.period * EXPOSURE_DAYS;
        const double radius = std::sqrt(std::max(best.depth, 0.0) / root) * star.radius * SUN_RADIUS_IN_EARTHS;
        const double length = signal.width * EXPOSURE_DAYS / transit_duration(period, star) / USUAL_LENGTH;
        const double floor = ground.level[best.place];
        bool planet = period >= star.period_min && radius < LARGEST_RADIUS;
        // Silinen bir sinyalin periyodunda yeniden çukur çıkması ikinci tutulmaya veya silinmeyen kenarlara
        // işaret eder. O zaman ilk sinyal de geri alınır.
        for (size_t i = orbits.size(); i-- > 0;) {
            if (!same_orbit(signal, orbits[i], sums.n)) continue;
            orbits.erase(orbits.begin() + i);
            found.erase(found.begin() + i);
            planet = false;
        }
        for (const Signal& other : rejected)
            for (double ratio : {0.5, 1.0, 2.0}) planet = planet && !same_orbit(signal, other, sums.n, ratio);
        planet = planet && !grazing_binary(sums, signal, star) && !multiple_of_binary(sums, signal);

        // Belirgin bir sinyal silinir ve zemin yeniden ölçülür: birkaç sektörlük bir eğride güçlü bir sinyal
        // binlerce komşu periyotta da görünür, zemini kendisi yükseltir. Zayıf sinyalde bu pahalı adım atlanır.
        const bool standout = score_of(signal.snr, floor, best.height, signal.width, length) > STANDOUT;
        if (standout) {
            for (double start = signal.start; start < sums.n; start += signal.period) erase(grid, start, signal.width);
            sums = Sums(grid);
            table = periodogram(sums, star);
            ground = background(table.power);
            best.height = height_of(best, ground);
        }
        if (planet) {
            const double center = origin + (signal.start + (signal.width - 1) / 2.0) * EXPOSURE_DAYS;
            const double score = score_of(signal.snr, floor, best.height, signal.width, length);
            found.push_back({score, period, center, signal.width * EXPOSURE_DAYS, signal.snr, radius});
        }
        (planet ? orbits : rejected).push_back(signal);
        if (!standout || best.height < STRONG) break;
    }
    return found;
}

}  // namespace sky

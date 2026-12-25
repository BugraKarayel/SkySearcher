// Işık eğrisini temizleme: her parçada yıldızın yavaş değişimini bulur ve böler.
#include <algorithm>
#include <cmath>

#include "simd.hpp"
#include "skysearch.hpp"

namespace sky {
namespace {

constexpr double PI = 3.14159265358979323846;
constexpr double WINDOWS[] = {3.0, 2.0, 1.25, 0.8};  // denenecek eğilim pencereleri (gün)
constexpr double CLIP = 4.0;                         // bu kadar sigma yukarı çıkan nokta atılır
constexpr double MIN_LENGTH = 1.0;                   // daha kısa parçalar atılır (gün)
constexpr double TRIM_START = 0.3, TRIM_END = 0.1;   // parçanın iki ucundan atılan süre (gün)
constexpr int POINTS_3H = int(3.0 / 24 / EXPOSURE_DAYS + 0.5);  // üç saatteki ölçüm sayısı

// Dalga ayıklama: hızlı dönen lekeli yıldızların parlaklığı düzenli dalgalanır.
constexpr double CHUNK = 14.0;        // dalgalar bu uzunlukta (gün) parçalarda aranır, çünkü lekeler değişir
constexpr double SLOWEST = 0.4, FASTEST = 8.0;  // aranan dalgalar (günde devir)
constexpr float CLEAR = 5.0;          // dalganın genliği, tipik genliğin en az bu kadar katı olmalı
constexpr int WAVES = 6;              // bir parçadan en çok bu kadar dalga çıkarılır
constexpr double WAVE_COST = 0.05;    // çıkarılan her dalganın transit derinliğinden götürdüğü pay
constexpr double RESTLESS = 1.3;      // yavaş gürültüsü bu oranı geçen eğride dalga aranır
constexpr double WORTHWHILE = 0.95;   // gürültü en az %5 azalmıyorsa eski eğri kalır
constexpr int BIN = std::max(1, int(1.0 / 24 / EXPOSURE_DAYS + 0.5));  // dalga aranırken birleştirilen ölçüm

// k'ninci en küçük değeri yerine koyar. Küçük dizilerde std::nth_element'ten hızlıdır, çünkü
// ayırma döngüsünde "if" yoktur: işlemci yanlış dal tahmini yüzünden beklemez.
void select(float* v, int count, int k) {
    int low = 0, high = count - 1;
    while (low < high) {
        const int middle = low + (high - low) / 2;
        const float a = v[low], b = v[middle], c = v[high];
        const int at = (a < b) == (b < c) ? middle : (b < a) == (a < c) ? low : high;
        const float pivot = v[at];
        v[at] = v[high];
        int border = low;
        for (int i = low; i < high; ++i) {
            const float value = v[i];
            v[i] = v[border];
            v[border] = value;
            border += value < pivot;
        }
        v[high] = v[border];
        v[border] = pivot;
        if (border == k) return;
        if (border < k) low = border + 1;
        else high = border - 1;
    }
}

// Hızlı ortanca: iyi bir ilk tahmin varsa sıralama gerekmez, saymak yeter. "Eşikten küçük kaç
// değer var?" sorusu bütün dizi için birkaç işlemci komutuyla yanıtlanır, eşik buna göre kayar.
//   guess : ortanca tahmini,  gap : ortanca yakınında art arda iki değerin tahmini aralığı
// Dizi 8'in katına kadar HUGE_VALUE ile doldurulmuş olmalıdır.
constexpr float HUGE_VALUE = 1e30f;

int padded(int count) { return (count + LANES - 1) / LANES * LANES; }

float median_near(float* values, int count, float guess, float gap) {
    const int all = padded(count), middle = count / 2;
    float low = -HUGE_VALUE, high = HUGE_VALUE;  // ortanca bu ikisinin arasında
    for (int trial = 0; trial < 12; ++trial) {
        Ints smaller_ones{};
        Floats unders = Floats{} - HUGE_VALUE, overs = Floats{} + HUGE_VALUE;
        for (int i = 0; i < all; i += LANES) {
            const Floats v = load(values + i);
            const Ints is_below = v < guess;  // doğruysa -1, değilse 0
            smaller_ones -= is_below;
            unders = larger(unders, is_below ? v : Floats{} - HUGE_VALUE);
            overs = smaller(overs, is_below ? Floats{} + HUGE_VALUE : v);
        }
        const int below = total(smaller_ones);
        const float under = largest(unders), over = smallest(overs);  // eşiğin iki yanındaki en yakın değerler
        if (below == middle) return count % 2 ? over : (under + over) / 2;
        if (below == middle + 1 && count % 2) return under;
        const int missing = middle - below;
        if (missing > 0) low = std::max(low, over);
        else high = std::min(high, under);
        if (missing == 1) guess = std::nextafter(over, HUGE_VALUE);
        else if (missing == -1) guess = under;
        else guess = std::min(high, std::max(low, (missing > 0 ? over : under) + (missing - (missing > 0)) * gap));
    }
    return median(values, count);
}

struct Parabola {
    float a = 0, b = 0, c = 0;  // a + b x + c x²
    float spread = 0;           // noktaların parabolden ortanca uzaklığı
};

// Dayanıklı parabol uydurma (Tukey biweight). Parabolden uzak düşen noktaların ağırlığı sıfıra
// iner, böylece transitler eğilimi az çeker. `fit` ilk tahmin olarak önceki sonucu taşır.
// x ve y dizilerinin sonunda 8'in katına tamamlayan, ağırlığı sıfır çıkacak noktalar bulunur.
void fit_parabola(const float* x, const float* y, int count, float* scratch, Parabola& fit) {
    const int all = padded(count);
    for (int i = 0; i < all; ++i) scratch[i] = y[i] - (fit.b + fit.c * x[i]) * x[i];
    const float gap = fit.spread / count;
    fit.a = gap > 0 ? median_near(scratch, count, fit.a, 3.7f * gap) : median(scratch, count);
    for (int i = 0; i < all; ++i) scratch[i] = std::fabs(scratch[i] - fit.a);
    fit.spread = gap > 0 ? median_near(scratch, count, fit.spread, 2.3f * gap) : median(scratch, count);
    if (fit.spread <= 0) return;
    const float narrow = 1 / (5 * fit.spread);

    for (int round = 0; round < 10; ++round) {
        const float last = fit.a;
        Floats s0{}, s1{}, s2{}, s3{}, s4{}, t0{}, t1{}, t2{};
        for (int i = 0; i < all; i += LANES) {
            const Floats xi = load(x + i), yi = load(y + i), xx = xi * xi;
            const Floats u = (yi - fit.a - fit.b * xi - fit.c * xx) * narrow;
            const Floats root = larger(1 - u * u, Floats{});
            const Floats w = root * root, wx = w * xi, wxx = w * xx, wy = w * yi;
            s0 += w;
            s1 += wx;
            s2 += wxx;
            s3 += wxx * xi;
            s4 += wxx * xx;
            t0 += wy;
            t1 += wy * xi;
            t2 += wy * xx;
        }
        // 3x3 doğrusal denklem takımı (Cramer kuralı)
        const double S0 = total(s0), S1 = total(s1), S2 = total(s2), S3 = total(s3), S4 = total(s4);
        const double T0 = total(t0), T1 = total(t1), T2 = total(t2);
        const double m0 = S2 * S4 - S3 * S3, m1 = S1 * S4 - S2 * S3, m2 = S1 * S3 - S2 * S2;
        const double det = S0 * m0 - S1 * m1 + S2 * m2;
        if (det <= 1e-9 * S0 * S0 * S0) return;
        const double n1 = T1 * S4 - S3 * T2, n2 = T1 * S3 - S2 * T2, n3 = S1 * T2 - T1 * S2, over = 1 / det;
        fit.a = float((T0 * m0 - S1 * n1 + S2 * n2) * over);
        fit.b = float((S0 * n1 - T0 * m1 + S2 * n3) * over);
        fit.c = float((-S0 * n2 - S1 * n3 + T0 * m2) * over);
        if (std::fabs(fit.a - last) < 1e-7f) return;
    }
}

// Bir parçayı eğilimine böler: flat = parlaklık / eğilim - 1. Eğilim yavaş değiştiği için her
// `step` noktada bir hesaplanır, araları doğruyla doldurulur.
void flatten(const double* time, const float* flux, int count, double half, int step, float* flat) {
    std::vector<float> x(padded(count)), y(padded(count)), scratch(padded(count));
    Parabola fit;
    int low = 0, high = 0, last = 0;
    float last_trend = 0;
    for (int node = 0;; node = std::min(node + step, count - 1)) {
        while (time[node] - time[low] > half) ++low;
        while (high < count && time[high] - time[node] <= half) ++high;
        const double center = time[node], narrow = 1 / half;
        const int inside = high - low;
        for (int i = 0; i < inside; ++i) x[i] = float((time[low + i] - center) * narrow);
        for (int i = 0; i < inside; ++i) y[i] = flux[low + i];
        for (int i = inside; i < padded(inside); ++i) x[i] = 0, y[i] = HUGE_VALUE;
        fit_parabola(x.data(), y.data(), inside, scratch.data(), fit);

        const float slope = node > last ? (fit.a - last_trend) / float(time[node] - time[last]) : 0;
        for (int i = last; i <= node; ++i) {
            const float trend = last_trend + slope * float(time[i] - time[last]);
            flat[i] = (flux[i] - trend) / (1 + trend);
        }
        flat[node] = (flux[node] - fit.a) / (1 + fit.a);
        last = node;
        last_trend = fit.a;
        if (node == count - 1) break;
    }
}

// Üç saatlik ortalamaların dağılımı: bir transit süresince kalan gürültü.
float noise_3h(const std::vector<float>& flux) {
    std::vector<float> means(flux.size() / POINTS_3H);
    for (size_t i = 0; i < means.size(); ++i) {
        float sum = 0;
        for (int j = 0; j < POINTS_3H; ++j) sum += flux[i * POINTS_3H + j];
        means[i] = sum / POINTS_3H;
    }
    return robust_sigma(means.data(), int(means.size()));
}

LightCurve flatten_all(const LightCurve& raw, double window) {
    const int count = int(raw.time.size());
    const int step = std::max(1, int(window / EXPOSURE_DAYS / 12));
    std::vector<float> flat(count), scratch(count);
    LightCurve out;
    for (auto* column : {&out.flux, &out.error}) column->reserve(count);
    out.time.reserve(count);
    out.segment.reserve(count);

    for (int start = 0, end; start < count; start = end) {
        end = start + 1;
        while (end < count && raw.segment[end] == raw.segment[start]) ++end;
        const double first = raw.time[start], last = raw.time[end - 1];
        if (last - first < MIN_LENGTH) continue;
        flatten(&raw.time[start], &raw.flux[start], end - start, window / 2, step, &flat[start]);
        std::copy(flat.begin() + start, flat.begin() + end, scratch.begin());
        const float sigma = robust_sigma(scratch.data(), end - start);
        for (int i = start; i < end; ++i) {
            // Aşağı inen noktalar transit olabilir, hiçbir zaman atılmaz.
            if (flat[i] < CLIP * sigma && raw.time[i] >= first + TRIM_START && raw.time[i] <= last - TRIM_END) {
                out.time.push_back(raw.time[i]);
                out.flux.push_back(flat[i]);
                out.error.push_back(sigma);
                out.segment.push_back(raw.segment[i]);
            }
        }
    }
    return out;
}

// Doğrusal denklem takımı (Gauss yok etmesi). Sonuç `right` içinde kalır.
void solve(std::vector<double>& matrix, std::vector<double>& right) {
    const int n = int(right.size());
    for (int k = 0; k < n; ++k) {
        int top = k;
        for (int i = k + 1; i < n; ++i)
            if (std::fabs(matrix[i * n + k]) > std::fabs(matrix[top * n + k])) top = i;
        if (std::fabs(matrix[top * n + k]) < 1e-12) continue;
        for (int j = 0; j < n; ++j) std::swap(matrix[k * n + j], matrix[top * n + j]);
        std::swap(right[k], right[top]);
        for (int i = 0; i < n; ++i) {
            if (i == k) continue;
            const double ratio = matrix[i * n + k] / matrix[k * n + k];
            for (int j = k; j < n; ++j) matrix[i * n + j] -= ratio * matrix[k * n + j];
            right[i] -= ratio * right[k];
        }
    }
    for (int k = 0; k < n; ++k) right[k] = std::fabs(matrix[k * n + k]) < 1e-12 ? 0 : right[k] / matrix[k * n + k];
}

// Dalga aranan parça: `BIN` ölçümün ortalamaları, eşit aralıklı kutularda. Zamanlar parçanın ortasından sayılır.
struct Binned {
    std::vector<float> value, count;
    std::vector<double> when;  // kutudaki ölçümlerin gerçek ortası
    double step, middle;       // aralık ve parçanın ortası (kutu)

    double at(int i) const { return (i - middle) * step; }  // kutunun ortası
    int size() const { return int(value.size()); }
};

// Her frekanstaki dalganın genliği. Kosinüs ve sinüs her adımda küçük bir dönmeyle bulunur, sekiz frekans birlikte.
void amplitudes(const Binned& bins, const std::vector<float>& weighted, double first, double step, std::vector<float>& out) {
    const int n = bins.size();
    for (size_t f = 0; f < out.size(); f += LANES) {
        Floats c, s, turn_c, turn_s, sum_c{}, sum_s{};
        for (int k = 0; k < LANES; ++k) {
            const double w = 2 * PI * (first + (f + k) * step);
            c[k] = float(std::cos(w * bins.at(0)));
            s[k] = float(std::sin(w * bins.at(0)));
            turn_c[k] = float(std::cos(w * bins.step));
            turn_s[k] = float(std::sin(w * bins.step));
        }
        for (int i = 0; i < n; ++i) {
            sum_c += weighted[i] * c;
            sum_s += weighted[i] * s;
            const Floats next = c * turn_c - s * turn_s;
            s = s * turn_c + c * turn_s;
            c = next;
        }
        for (int k = 0; k < LANES && f + k < out.size(); ++k) out[f + k] = std::hypot(sum_c[k], sum_s[k]);
    }
}

// Parçadaki belirgin dalgaları tek tek bulur, hepsini birlikte uydurur. `wave`: noktalardaki toplam dalga.
int find_waves(const double* time, const float* flux, int count, double* wave) {
    const double start = time[0], length = time[count - 1] - start, width = BIN * EXPOSURE_DAYS;
    // Yarım ölçüm kaydırılır: ölçümler kutu sınırına denk gelirse yuvarlama onları rastgele dağıtır.
    const auto place = [&](double t) { return int((t - start + EXPOSURE_DAYS / 2) / width); };
    Binned bins;
    const int n = place(time[count - 1]) + 1;
    bins.value.resize(n), bins.count.resize(n), bins.when.resize(n);
    bins.step = width, bins.middle = (length + EXPOSURE_DAYS) / width / 2 - 0.5;
    std::vector<float> scratch(flux, flux + count);
    const float level = median(scratch.data(), count);
    for (int i = 0; i < count; ++i) {
        const int at = place(time[i]);
        bins.value[at] += flux[i] - level;
        bins.when[at] += time[i] - start - length / 2;
        bins.count[at] += 1;
    }
    for (int i = 0; i < n; ++i)
        if (bins.count[i] > 0) bins.value[i] /= bins.count[i], bins.when[i] /= bins.count[i];

    const double first = std::max(SLOWEST, 1 / length), step = 1 / (4 * length);
    std::vector<float> weight = bins.count, model(n), weighted(n), size(std::max(3, int((FASTEST - first) / step)));
    std::vector<double> found, right;
    const auto column = [&](int j, double t) {  // önce kübik zemin, sonra her dalganın kosinüsü ve sinüsü
        if (j < 4) return std::pow(2 * t / length, 3 - j);
        const double angle = 2 * PI * found[(j - 4) / 2] * t;
        return j % 2 ? std::sin(angle) : std::cos(angle);
    };
    std::vector<std::vector<double>> basis;  // sütunlar, bir kez hesaplanır
    const auto fit = [&] {
        const int size = 4 + 2 * int(found.size());
        for (int j = int(basis.size()); j < size; ++j) {
            basis.emplace_back(n);
            for (int i = 0; i < n; ++i) basis[j][i] = column(j, bins.when[i]);
        }
        std::vector<double> matrix(size * size), heavy(n);
        right.assign(size, 0);
        for (int j = 0; j < size; ++j) {
            for (int i = 0; i < n; ++i) heavy[i] = weight[i] * basis[j][i];
            for (int i = 0; i < n; ++i) right[j] += heavy[i] * bins.value[i];
            for (int k = 0; k <= j; ++k) {
                double sum = 0;
                for (int i = 0; i < n; ++i) sum += heavy[i] * basis[k][i];
                matrix[j * size + k] = matrix[k * size + j] = sum;
            }
        }
        solve(matrix, right);
        std::fill(model.begin(), model.end(), 0.f);
        for (int j = 0; j < size; ++j)
            for (int i = 0; i < n; ++i) model[i] += float(right[j] * basis[j][i]);
    };
    fit();
    while (int(found.size()) < WAVES) {
        scratch.clear();
        for (int i = 0; i < n; ++i)
            if (bins.count[i] > 0) scratch.push_back(bins.value[i] - model[i]);
        const float limit = 4 * robust_sigma(scratch.data(), int(scratch.size()));  // parlama ve transitler dışarıda
        float total = 0;
        for (int i = 0; i < n; ++i) {
            const float rest = bins.value[i] - model[i];
            weight[i] = std::fabs(rest) < limit ? bins.count[i] : 0;
            weighted[i] = weight[i] * rest;
            total += weight[i];
        }
        if (total == 0) break;
        amplitudes(bins, weighted, first, step, size);
        const int at = int(std::max_element(size.begin(), size.end()) - size.begin());
        const float peak = size[at];
        const float before = size[std::max(at - 1, 0)], after = size[std::min(at + 1, int(size.size()) - 1)];
        if (peak < CLEAR * median(size.data(), int(size.size()))) break;
        const double bend = before - 2.0 * peak + after;  // tepenin yeri, üç noktadan geçen parabolden
        found.push_back(first + step * (at + (bend < 0 ? std::clamp((before - after) / (2 * bend), -0.5, 0.5) : 0)));
        fit();
    }
    // Ortalama almak hızlı dalgayı biraz bastırır. Bulunan genlik bunun tersiyle çarpılır.
    for (size_t w = 0; w < found.size(); ++w) {
        const double half = PI * found[w] * EXPOSURE_DAYS, seen = std::sin(BIN * half) / (BIN * std::sin(half));
        right[4 + 2 * w] /= seen;
        right[5 + 2 * w] /= seen;
    }
    for (int i = 0; i < count; ++i) {
        const double t = time[i] - start - length / 2;
        wave[i] = 0;
        for (int j = 4; j < int(right.size()); ++j) wave[i] += right[j] * column(j, t);
    }
    return int(found.size());
}

// Yıldızın dönmesinden gelen düzenli dalgaları eğriden çıkarır. Uzun parçalar yarı yarıya örtüşen bölümlere
// ayrılır, bölümden bölüme yumuşak geçilir. `waves`: bölüm başına ortalama dalga sayısı.
LightCurve remove_waves(const LightCurve& raw, double& waves) {
    LightCurve out = raw;
    const int count = int(raw.time.size());
    int pieces = 0;
    waves = 0;
    std::vector<double> wave(count), sum(count), share(count);
    for (int start = 0, end; start < count; start = end) {
        end = start + 1;
        while (end < count && raw.segment[end] == raw.segment[start]) ++end;
        const double first = raw.time[start], length = raw.time[end - 1] - first;
        if (length < 2) continue;
        const int parts = std::max(1, int(std::ceil(length / (CHUNK / 2) - 1.2)));
        const double hop = parts > 1 ? length / (parts + 1) : length;
        for (int p = 0; p < parts; ++p) {
            const double from = first + p * hop, to = parts > 1 ? from + 2 * hop : raw.time[end - 1];
            const int a = int(std::lower_bound(raw.time.begin() + start, raw.time.begin() + end, from) - raw.time.begin());
            const int b = int(std::upper_bound(raw.time.begin() + start, raw.time.begin() + end, to) - raw.time.begin());
            if (b - a < 50) continue;
            waves += find_waves(&raw.time[a], &raw.flux[a], b - a, &wave[a]);
            ++pieces;
            for (int i = a; i < b; ++i) {
                const double away = raw.time[i] - (from + hop);  // bölümün ortasına uzaklık
                const bool alone = parts == 1 || (p == 0 && away < 0) || (p == parts - 1 && away > 0);
                const double w = alone ? 1 : std::max(1e-3, 1 - std::fabs(away) / hop);
                sum[i] += w * wave[i];
                share[i] += w;
            }
        }
    }
    for (int i = 0; i < count; ++i)
        if (share[i] > 0) out.flux[i] -= float(sum[i] / share[i]);
    waves /= std::max(1, pieces);
    return out;
}

// Yıldıza en uygun pencereyle düzleştirilmiş eğri.
struct Flat {
    LightCurve curve;
    double noise = 1e30;  // üç saatlik gürültü / transit derinliğinden kalan pay
    double red = 1;       // yavaş gürültünün beklenene oranı
};

// Uzun pencereden kısaya doğru dener. Sakin bir yıldızda pencereyi kısaltmak işe yaramadığı anda durur: en iyi
// pencere yine bulunur, ama işin çoğunu tutan kısa pencereler nadiren hesaplanır. Oynak yıldızda hepsi denenir.
Flat flatten_best(const LightCurve& raw) {
    Flat best;
    for (double window : WINDOWS) {
        LightCurve flat = flatten_all(raw, window);
        if (flat.time.empty()) continue;
        const double noise = noise_3h(flat.flux);
        const double kept = 1 - 0.47 / window;  // transit derinliğinden kalan pay
        if (noise / kept >= best.noise) {
            if (best.red < RESTLESS) break;
            continue;
        }
        std::vector<float> scratch = flat.error;
        best.red = std::max(1.0, noise * std::sqrt(double(POINTS_3H)) / median(scratch.data(), int(scratch.size())));
        best.noise = noise / kept;
        best.curve = std::move(flat);
    }
    return best;
}

}  // namespace

float median(float* values, int count) {
    if (count <= 0) return 0;
    const int middle = count / 2;
    if (count < 1000) select(values, count, middle);
    else std::nth_element(values, values + middle, values + count);
    if (count % 2) return values[middle];
    return (values[middle] + *std::max_element(values, values + middle)) / 2;
}

float robust_sigma(float* values, int count) {
    const float center = median(values, count);
    for (int i = 0; i < count; ++i) values[i] = std::fabs(values[i] - center);
    return 1.4826f * median(values, count);
}

LightCurve clean(const LightCurve& raw) {
    Flat best = flatten_best(raw);
    if (best.red > RESTLESS) {
        double waves;
        Flat calm = flatten_best(remove_waves(raw, waves));
        if (calm.noise / (1 - WAVE_COST * waves) < WORTHWHILE * best.noise) best = std::move(calm);
    }
    // Yavaş gürültü ortalama alınca azalmaz: hata, üç saatlik gürültüye göre büyütülür.
    for (float& error : best.curve.error) error *= float(best.red);
    return best.curve;
}

}  // namespace sky

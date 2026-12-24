// Işık eğrisini temizleme: her parçada yıldızın yavaş değişimini bulur ve böler.
#include <algorithm>
#include <cmath>

#include "simd.hpp"
#include "skysearch.hpp"

namespace sky {
namespace {

constexpr double WINDOWS[] = {0.8, 1.25, 2.0, 3.0};  // denenecek eğilim pencereleri (gün)
constexpr double CLIP = 4.0;                         // bu kadar sigma yukarı çıkan nokta atılır
constexpr double MIN_LENGTH = 1.0;                   // daha kısa parçalar atılır (gün)
constexpr double TRIM_START = 0.3, TRIM_END = 0.1;   // parçanın iki ucundan atılan süre (gün)
constexpr int POINTS_3H = 6;                         // üç saatteki ölçüm sayısı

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
    LightCurve best;
    double best_noise = 1e30, red = 1;
    for (double window : WINDOWS) {
        LightCurve flat = flatten_all(raw, window);
        if (flat.time.empty()) continue;
        const double noise = noise_3h(flat.flux);
        const double kept = 1 - 0.47 / window;  // transit derinliğinden kalan pay
        if (noise / kept < best_noise) {
            best_noise = noise / kept;
            std::vector<float> scratch = flat.error;
            red = std::max(1.0, noise * std::sqrt(double(POINTS_3H)) / median(scratch.data(), int(scratch.size())));
            best = std::move(flat);
        }
    }
    // Yavaş gürültü ortalama alınca azalmaz: hata, üç saatlik gürültüye göre büyütülür.
    for (float& error : best.error) error *= float(red);
    return best;
}

}  // namespace sky

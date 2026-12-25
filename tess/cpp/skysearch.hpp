// SkySearcher'ın C++ çekirdeği: ışık eğrisini temizler ve gezegen adaylarını arar.
//
// Yöntem skysearcher/lightcurve.py ve skysearcher/light.py ile aynıdır, sonuçlar da aynı çıkar.
// Zaman birimi gündür. Parlaklık "1'den fark" olarak tutulur (0,999 yerine -0,001): böylece
// 32 bitlik sayılar yeter ve işlemci tek komutta 8 sayı işleyebilir.
#pragma once
#include <vector>

namespace sky {

constexpr double EXPOSURE_DAYS = 10.0 / 60 / 24;  // 2 dakikalık beş TESS ölçümü birleştirilir
constexpr double PI = 3.14159265358979323846;

struct Star {
    double period_min, period_max;  // aranacak periyotlar (gün)
    double radius, mass;            // Güneş = 1
};

struct LightCurve {
    std::vector<double> time;
    std::vector<float> flux;    // parlaklık - 1
    std::vector<float> error;   // noktanın gürültüsü
    std::vector<int> segment;   // boşluksuz parçanın numarası
};

struct Candidate {
    double score, period, t0, duration, snr, radius;
};

// Yıldızın yavaş parlaklık değişimini ve parlamalarını temizler.
LightCurve clean(const LightCurve& raw);

// Temizlenmiş eğride küçük gezegen adaylarını arar.
std::vector<Candidate> search(const LightCurve& curve, const Star& star);

// Ortanca. Dizinin sırasını bozar.
float median(float* values, int count);

// Standart sapmanın uç değerlerden etkilenmeyen tahmini. Dizinin sırasını bozar.
float robust_sigma(float* values, int count);

}  // namespace sky

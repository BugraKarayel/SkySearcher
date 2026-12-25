// Sekiz büyük veya on altı küçük sayıyı tek komutta işleyen işlemci yazmaçları (SIMD).
// GCC ve Clang'in vektör türü kullanılır, bu yüzden aynı kod her işlemcide derlenir.
#pragma once
#include <cstring>

namespace sky {

constexpr int LANES = 8;
typedef float Floats __attribute__((vector_size(32)));
typedef int Ints __attribute__((vector_size(32)));

typedef short Shorts __attribute__((vector_size(32)));
typedef double Doubles __attribute__((vector_size(32)));  // dört uzun sayı

inline Shorts load(const short* p) {
    Shorts v;
    std::memcpy(&v, p, sizeof v);
    return v;
}
inline Doubles load(const double* p) {
    Doubles v;
    std::memcpy(&v, p, sizeof v);
    return v;
}
inline Floats load(const float* p) {
    Floats v;
    std::memcpy(&v, p, sizeof v);
    return v;
}
inline void store(float* p, Floats v) { std::memcpy(p, &v, sizeof v); }

// On altı küçük tam sayının ilk (half = 0) veya son (half = 1) sekizi, kesirli sayı olarak.
inline Floats to_floats(const Shorts& v, int half) {
    typedef short Half __attribute__((vector_size(16)));
    Half part;
    std::memcpy(&part, reinterpret_cast<const char*>(&v) + half * sizeof part, sizeof part);
    return __builtin_convertvector(part, Floats);
}
template <class Vector> bool any(Vector v) {
    long long parts[4];
    std::memcpy(parts, &v, sizeof parts);
    return parts[0] | parts[1] | parts[2] | parts[3];
}

template <class Vector> Vector larger(Vector a, Vector b) { return a > b ? a : b; }
template <class Vector> Vector smaller(Vector a, Vector b) { return a < b ? a : b; }

// Yazmaçtaki sekiz sayının toplamı, en büyüğü ve en küçüğü.
inline float total(Floats v) { return ((v[0] + v[4]) + (v[1] + v[5])) + ((v[2] + v[6]) + (v[3] + v[7])); }
inline int total(Ints v) { return ((v[0] + v[4]) + (v[1] + v[5])) + ((v[2] + v[6]) + (v[3] + v[7])); }
inline float largest(Floats v) {
    float best = v[0];
    for (int i = 1; i < LANES; ++i) best = v[i] > best ? v[i] : best;
    return best;
}
inline float smallest(Floats v) { return -largest(-v); }

}  // namespace sky

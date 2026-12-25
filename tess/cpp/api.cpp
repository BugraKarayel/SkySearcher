// Python'un (ctypes) çağırdığı işlevler. Diziler Python tarafında ayrılır, burada yalnızca okunur
// veya doldurulur.
#include <algorithm>

#include "skysearch.hpp"

#ifdef _WIN32
#define EXPORT extern "C" __declspec(dllexport)
#else
#define EXPORT extern "C" __attribute__((visibility("default")))
#endif

namespace {

sky::LightCurve read(int n, const double* time, const double* flux, const double* error, const int* segment) {
    sky::LightCurve curve;
    curve.time.assign(time, time + n);
    curve.flux.resize(n);
    for (int i = 0; i < n; ++i) curve.flux[i] = float(flux[i] - 1);
    if (error) curve.error.assign(error, error + n);
    if (segment) curve.segment.assign(segment, segment + n);
    return curve;
}

int write(const std::vector<sky::Candidate>& found, sky::Candidate* out, int capacity) {
    const int count = std::min(int(found.size()), capacity);
    std::copy_n(found.begin(), count, out);
    return count;
}

}  // namespace

EXPORT int sky_clean(int n, const double* time, const double* flux, const int* segment, double* out_time,
                     double* out_flux, double* out_error, int* out_segment) {
    const sky::LightCurve curve = sky::clean(read(n, time, flux, nullptr, segment));
    std::copy(curve.time.begin(), curve.time.end(), out_time);
    std::transform(curve.flux.begin(), curve.flux.end(), out_flux, [](float f) { return 1 + double(f); });
    std::copy(curve.error.begin(), curve.error.end(), out_error);
    std::copy(curve.segment.begin(), curve.segment.end(), out_segment);
    return int(curve.time.size());
}

EXPORT int sky_search(int n, const double* time, const double* flux, const double* error, const sky::Star* star,
                      sky::Candidate* out, int capacity) {
    return write(sky::search(read(n, time, flux, error, nullptr), *star), out, capacity);
}

// Ham eğriden adaylara: temizleme ve arama birlikte.
EXPORT int sky_scan(int n, const double* time, const double* flux, const int* segment, const sky::Star* star,
                    sky::Candidate* out, int capacity) {
    return write(sky::search(sky::clean(read(n, time, flux, nullptr, segment)), *star), out, capacity);
}

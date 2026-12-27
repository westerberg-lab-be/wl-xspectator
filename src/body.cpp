// Heartbeats and breaths, live (docs/contracts/beats-and-breaths.md). wl_xspectator/bodyref.py is the reference: the same
// steps in the same order, with its `_Rises` as `Finder`. Numbers are double, and no multiply and add is fused.

#include "xspectator/body.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <limits>
#include <numbers>
#include <stdexcept>
#include <string>

#include "xspectator/sample_clock.hpp"

namespace xspectator {

namespace {

constexpr double kInf = std::numeric_limits<double>::infinity();
constexpr double kNan = std::numeric_limits<double>::quiet_NaN();
constexpr double kPi = std::numbers::pi;
constexpr double kStepNs = 1e9 / kBodyStepHz;

constexpr std::size_t kBackStep = 50, kBackMost = 2000;  // how far back the filter may look, ms
constexpr double kUndoneWithin = 0.05;
constexpr double kCornerBelow = 0.25;  // the high-pass's corner, of the band's lower edge
constexpr double kCalm = 0.01;         // how much the filter's own size counts beside its fit

constexpr double kDeadV = -4.90;     // at or below it the box says "not measured"
constexpr int kAfterBreakLeast = 2;  // one event alone has no interval to be judged by
constexpr std::size_t kLast = 8;     // rises, intervals and quiet stretches that count; events before the first is sent
constexpr int kOutside = 3;          // this many of the last eight intervals outside the allowed rates are `unsteady`
constexpr std::size_t kPeriods = 5;  // the period is the median of this many intervals
constexpr std::size_t kMisses = 10;  // the prediction's error is over this many
constexpr std::size_t kAhead = 24;   // the most beats on that a moment is predicted
constexpr double kCorner = 0.25;     // a breath in sets in where the slope was last at most this share of its steepest

constexpr double kSlowestLeast = 1, kFastestMost = 1000;  // a minute; these two and `kMsMost` keep the buffers in bounds
constexpr double kMsMost = 2000;

using Complex = std::complex<double>;

// ---- Undoing the circuit --------------------------------------------------------------------------------------------

Complex response(const SensorFacts& facts, double f) {
  Complex h = facts.gain;
  for (const double z : facts.zeros_hz) h *= z == 0 ? Complex(0, f) : Complex(1, f / z);
  for (const double p : facts.poles_hz) h /= Complex(1, f / p);
  for (const auto& [a, b] : facts.pole_pairs_hz) {
    const double size = a * a + b * b;
    h /= Complex(1 - f * f / size, -2 * a * f / size);
  }
  return h;
}

/// What circuit and filter are to give together.
Complex target(const SensorFacts& facts, double f) {
  const double low = kCornerBelow * facts.band_low_hz, high = facts.band_high_hz;
  const double t = f >= 2 * high ? 0 : f > high ? (1 + std::cos(kPi * (f - high) / high)) / 2 : 1;
  return low > 0 ? t * Complex(0, f) / Complex(low, f) : Complex(t);
}

/// Solves `a` x = `b` by Cholesky, in place: `a` is n x n, symmetric; its lower half is used. A matrix that is not positive
/// gives answers that are no numbers.
void solve(std::vector<double>& a, std::vector<double>& b) {
  const std::size_t n = b.size();
  for (std::size_t i = 0; i < n; ++i) {
    for (std::size_t j = 0; j <= i; ++j) {
      double sum = a[i * n + j];
      for (std::size_t k = 0; k < j; ++k) sum -= a[i * n + k] * a[j * n + k];
      a[i * n + j] = i == j ? std::sqrt(sum) : sum / a[j * n + j];
    }
    for (std::size_t k = 0; k < i; ++k) b[i] -= a[i * n + k] * b[k];
    b[i] /= a[i * n + i];
  }
  for (std::size_t i = n; i-- > 0;) {
    for (std::size_t k = i + 1; k < n; ++k) b[i] -= a[k * n + i] * b[k];
    b[i] /= a[i * n + i];
  }
}

/// The filter that looks `ahead` samples ahead and `back` back.
std::vector<double> fit(const SensorFacts& facts, std::size_t ahead, std::size_t back) {
  const std::size_t length = ahead + back + 1, turn = 2 * (length + 1);
  const double step = static_cast<double>(kBodyStepHz) / static_cast<double>(length + 1);  // Hz between the waves
  const auto waves = static_cast<std::size_t>(std::ceil(2 * facts.band_high_hz / step));
  const auto grid = static_cast<std::size_t>(std::ceil(8 * facts.band_high_hz / step));
  // Every angle is a whole number of turn-ths of a turn.
  std::vector<double> cosine(turn), sine(turn);
  for (std::size_t i = 0; i < turn; ++i) {
    cosine[i] = std::cos(2 * kPi * static_cast<double>(i) / static_cast<double>(turn));
    sine[i] = std::sin(2 * kPi * static_cast<double>(i) / static_cast<double>(turn));
  }
  const auto angle = [&](std::size_t j, std::size_t k) {  // j times the filter's place k, which is the sample k - ahead
    return (j * (k + turn - ahead)) % turn;
  };
  std::vector<double> window(length);
  for (std::size_t k = 0; k < length; ++k) {
    const double m = static_cast<double>(k) - static_cast<double>(ahead);
    const double c = std::cos(kPi * m / (2 * static_cast<double>((k < ahead ? ahead : back) + 1)));
    window[k] = c * c;
  }
  // The window's own response at each half step. A windowed cosine's or sine's is two of these: so the contract's sums over m
  // need not be made for each wave apart.
  std::vector<Complex> of_window(grid + 2 * waves + 1);
  for (std::size_t j = 0; j < of_window.size(); ++j) {
    double re = 0, im = 0;
    for (std::size_t k = 0; k < length; ++k) {
      const std::size_t at = angle(j, k);
      re += window[k] * cosine[at];
      im -= window[k] * sine[at];
    }
    of_window[j] = {re, im};
  }
  const auto below = [&](std::size_t i, std::size_t twice) {
    return i >= twice ? of_window[i - twice] : std::conj(of_window[twice - i]);
  };
  const std::size_t unknowns = 2 * waves + 1;  // the cosines from 0, then the sines from 1
  std::vector<Complex> circuit(grid + 1), each(unknowns);
  double largest = 0;
  for (std::size_t i = 0; i <= grid; ++i) {
    circuit[i] = response(facts, static_cast<double>(i) * step / 2);
    largest = std::max(largest, std::norm(circuit[i]));
  }
  std::vector<double> square(unknowns * unknowns, 0.0), right(unknowns, 0.0);
  for (std::size_t i = 0; i <= grid; ++i) {
    each[0] = of_window[i];
    for (std::size_t k = 1; k <= waves; ++k) {
      const Complex a = below(i, 2 * k), b = of_window[i + 2 * k];
      each[k] = (a + b) / 2.0;
      each[waves + k] = (a - b) / Complex(0, 2);
    }
    const double weight = std::norm(circuit[i]) + kCalm * kCalm * largest;
    const Complex wanted = std::conj(circuit[i]) * target(facts, static_cast<double>(i) * step / 2);
    for (std::size_t p = 0; p < unknowns; ++p) {
      for (std::size_t q = 0; q <= p; ++q)
        square[p * unknowns + q] += weight * (each[p].real() * each[q].real() + each[p].imag() * each[q].imag());
      right[p] += each[p].real() * wanted.real() + each[p].imag() * wanted.imag();
    }
  }
  double trace = 0;
  for (std::size_t p = 0; p < unknowns; ++p) trace += square[p * unknowns + p];
  for (std::size_t p = 0; p < unknowns; ++p) square[p * unknowns + p] += 1e-12 * trace;
  solve(square, right);
  std::vector<double> taps(length);
  for (std::size_t k = 0; k < length; ++k) {
    double sum = right[0];
    for (std::size_t w = 1; w <= waves; ++w) {
      const std::size_t at = angle(2 * w, k);
      sum += right[w] * cosine[at] + right[waves + w] * sine[at];
    }
    taps[k] = window[k] * sum;
  }
  return taps;
}

/// Whether filter and circuit together give the target within 5 % at the 401 even places of the band.
bool good(const SensorFacts& facts, const std::vector<double>& taps, std::size_t ahead) {
  for (int i = 0; i <= 400; ++i) {
    const double f = facts.band_low_hz + (facts.band_high_hz - facts.band_low_hz) * i / 400;
    Complex got = 0;
    for (std::size_t k = 0; k < taps.size(); ++k) {
      const double angle = 2 * kPi * f * (static_cast<double>(k) - static_cast<double>(ahead)) / kBodyStepHz;
      got += taps[k] * Complex(std::cos(angle), -std::sin(angle));
    }
    if (!(std::abs(got * response(facts, f) - target(facts, f)) <= kUndoneWithin)) return false;  // no number either
  }
  return true;
}

// ---- What the finders are made of -----------------------------------------------------------------------------------

/// The last `N` of what was put in, the oldest first.
template <typename T, std::size_t N>
class Last {
 public:
  void push(const T& v) noexcept {
    if (size_ < N) {
      at_[(head_ + size_++) % N] = v;
    } else {
      at_[head_ % N] = v;
      head_ = (head_ + 1) % N;
    }
  }
  std::size_t size() const noexcept { return size_; }
  const T& operator[](std::size_t i) const noexcept { return at_[(head_ + i) % N]; }
  const T& back() const noexcept { return (*this)[size_ - 1]; }

 private:
  std::array<T, N> at_{};
  std::size_t head_ = 0, size_ = 0;
};

/// The middle one, or the mean of the middle two; no number for none. Sorted by hand: at most eight.
template <std::size_t N>
double median(const Last<double, N>& of) noexcept {
  std::array<double, N> sorted{};
  std::size_t n = 0;
  for (; n < of.size() && n < N; ++n) {
    const double v = of[n];
    std::size_t j = n;
    for (; j > 0 && sorted[j - 1] > v; --j) sorted[j] = sorted[j - 1];
    sorted[j] = v;
  }
  if (n == 0) return kNan;
  return n % 2 ? sorted[n / 2] : (sorted[n / 2 - 1] + sorted[n / 2]) / 2;
}

/// A value for each of the newest samples, by the sample's number since the stretch began.
template <typename T>
class Ring {
 public:
  explicit Ring(std::size_t size) : at_(size) {}
  void put(std::int64_t n, T v) noexcept {
    at_[place(n)] = v;
    newest_ = n;
  }
  T operator()(std::int64_t n) const noexcept { return at_[place(n)]; }
  std::int64_t newest() const noexcept { return newest_; }
  std::int64_t oldest() const noexcept { return std::max<std::int64_t>(0, newest_ - static_cast<std::int64_t>(at_.size()) + 1); }

 private:
  std::size_t place(std::int64_t n) const noexcept { return static_cast<std::size_t>(n) % at_.size(); }
  std::vector<T> at_;
  std::int64_t newest_ = -1;
};

/// The settings in samples of a millisecond.
struct Steps {
  double rise_least, jump;
  std::int64_t longest, shortest, quiet;
};

/// One kind's finder: the feet of the rises of `sign` times the signal, since the last gap. bodyref's `_Rises`.
class Finder {
 public:
  enum class Done { nothing, rise, early, jump };
  struct Moment {
    double after_foot, missed;  // samples
  };

  Finder(BodyKind kind, const Steps& steps, double delay_ms, double delay_error_ms)
      : kind(kind), delay_ns(daq::ns_of_ms(delay_ms)), delay_error_ms(delay_error_ms), s_(steps),
        sign_(kind == BodyKind::breath_in ? -1.0 : 1.0), stretch_(static_cast<std::size_t>(steps.quiet)),
        before_(static_cast<std::size_t>(steps.quiet)) {}

  /// Afresh from the sample `first`, but judged by what was usual before. The feet of before stay, for `missed`.
  void again(std::int64_t first) noexcept {
    outside_ = {};
    ++run_;
    count = 0;
    counted_at = first_ = lowest_ = steep_ = first;
    has_before_ = false;
    low_ = kInf;
    slope_ = there_ = 0;
    found_ = false;
    kept_ = true;
  }

  /// Afresh from the sample `first`. The signal's range over the longest interval stands in for the usual rise.
  void start(std::int64_t first, double range) noexcept {
    again(first);
    rises_ = lows_ = tops_ = noises_ = {};
    intervals_ = {};
    feet_ = {};
    usual_slope_ = kInf;
    least_ = std::max(s_.rise_least, range / 2);
    floor_ = -kInf;
    ceiling_ = kInf;
  }

  Done step(const Ring<double>& y, std::int64_t n) noexcept {
    const double v = sign_ * y(n);
    if (v < floor_ || v > ceiling_) return Done::jump;
    if (found_) {  // until the signal has fallen from its top, nothing else is looked for
      top_ = std::max(top_, v);
      if (top_ - v <= least_) return Done::nothing;
      if (kept_) usual();
      found_ = false;
      new_low(v, n);
      return Done::nothing;
    }
    if (v < low_) {
      new_low(v, n);
      return Done::nothing;
    }
    if (n - 2 < first_) return Done::nothing;
    const double slope = (v - sign_ * y(n - 2)) / 2;
    if (slope > slope_) {
      slope_ = slope;
      steep_ = n - 1;
      there_ = sign_ * y(n - 1);
    }
    if (v - low_ <= least_ || slope >= slope_ / 2 || slope_ <= 0) return Done::nothing;
    found_ = true;
    top_ = v;
    double level = low_;
    if (kind == BodyKind::breath_in) {  // in the pause before it the air at the probe already cools a little
      std::int64_t corner = steep_ - 1;
      while (corner > lowest_ && sign_ * (y(corner + 1) - y(corner - 1)) / 2 > kCorner * slope_) --corner;
      level = sign_ * y(corner);
    }
    const double at = static_cast<double>(steep_) - (there_ - level) / slope_;
    kept_ = count == 0 || at - feet_.back().at >= static_cast<double>(s_.shortest);
    if (!kept_) {
      outside_.push(true);
      return Done::early;
    }
    if (count > 0) {
      const double interval = at - feet_.back().at;
      outside_.push(interval > static_cast<double>(s_.longest));
      intervals_.push(interval);
    }
    ++count;
    counted_at = n;
    feet_.push({at, median(intervals_), run_});
    usual_slope_ = slope_;
    noise(y, static_cast<std::int64_t>(std::floor(at)) + 1);
    return Done::rise;
  }

  bool unsteady() const noexcept {
    int n = 0;
    for (std::size_t i = 0; i < outside_.size(); ++i) n += outside_[i] ? 1 : 0;
    return n >= kOutside;
  }
  bool any_outside() const noexcept {
    for (std::size_t i = 0; i < outside_.size(); ++i)
      if (outside_[i]) return true;
    return false;
  }
  double foot() const noexcept { return feet_.back().at; }
  double period() const noexcept { return feet_.back().period; }
  /// How far noise moves the foot: at the level and at the steepest place alike.
  double noise_ms() const noexcept { return std::sqrt(2 * median(noises_)) / usual_slope_ * 1000 / kBodyStepHz; }

  /// The first moment `phase` of a beat later than `after` samples after the last foot.
  std::optional<Moment> at(double phase, double after) const noexcept {
    const double p = period();
    if (std::isnan(p)) return std::nullopt;
    const double on = std::max(0.0, std::floor(after / p - phase) + 1);
    if (!(on <= static_cast<double>(kAhead))) return std::nullopt;
    const std::optional<double> miss = missed(static_cast<std::size_t>(on), phase);
    if (!miss) return std::nullopt;
    return Moment{(on + phase) * p, *miss};
  }

  const BodyKind kind;
  const std::int64_t delay_ns;
  const double delay_error_ms;
  std::uint64_t count = 0;       // the rises that counted since the last gap
  std::int64_t counted_at = 0;   // where the last of them was found

 private:
  struct Foot {
    double at = 0, period = kNan;  // the median interval as of it; no number for the first
    std::uint64_t run = 0;         // feet of one run follow each other without a break
  };

  void new_low(double v, std::int64_t n) noexcept {
    low_ = v;
    lowest_ = n;
    slope_ = 0;
  }

  void usual() noexcept {
    rises_.push(top_ - low_);
    lows_.push(low_);
    tops_.push(top_);
    const double rise = median(rises_);
    least_ = std::max(s_.rise_least, rise / 2);
    floor_ = median(lows_) - s_.jump * rise;
    ceiling_ = median(tops_) + s_.jump * rise;
  }

  /// The quiet stretch that ends before the sample `end`, held against the one before.
  void noise(const Ring<double>& y, std::int64_t end) noexcept {
    const std::int64_t from = end - s_.quiet;
    if (from < first_ || from < y.oldest()) return;  // the second never holds: the ring reaches back far enough
    double mean = 0;
    for (std::size_t i = 0; i < stretch_.size(); ++i) mean += stretch_[i] = y(from + static_cast<std::int64_t>(i));
    mean /= static_cast<double>(stretch_.size());
    for (double& v : stretch_) v -= mean;
    if (has_before_) {
      double sum = 0;
      for (std::size_t i = 0; i < stretch_.size(); ++i) sum += (stretch_[i] - before_[i]) * (stretch_[i] - before_[i]);
      noises_.push(sum / static_cast<double>(stretch_.size()) / 2);
    }
    stretch_.swap(before_);
    has_before_ = true;
  }

  /// What the last ten predictions of the moment `phase` after the foot `on` beats on missed, RMS, in samples.
  std::optional<double> missed(std::size_t on, double phase) const noexcept {
    const std::size_t later = on + (phase > 0 ? 1 : 0);
    double total = 0;
    std::size_t judged = 0;
    for (std::size_t i = feet_.size(); i-- > 0;) {
      if (i + later >= feet_.size()) continue;
      const Foot& f = feet_[i];
      if (std::isnan(f.period) || feet_[i + later].run != f.run) continue;  // a break lies between
      double miss = (1 - phase) * (f.at + static_cast<double>(on) * f.period - feet_[i + on].at);
      if (phase > 0) miss += phase * (f.at + static_cast<double>(on + 1) * f.period - feet_[i + on + 1].at);
      total += miss * miss;
      if (++judged == kMisses) return std::sqrt(total / static_cast<double>(kMisses));
    }
    return std::nullopt;
  }

  Steps s_;
  double sign_;
  Last<double, kLast> rises_, lows_, tops_, noises_;
  Last<bool, kLast> outside_;
  Last<double, kPeriods> intervals_;
  Last<Foot, kMisses + kAhead + 2> feet_;
  std::int64_t first_ = 0, lowest_ = 0, steep_ = 0;
  std::vector<double> stretch_, before_;  // the quiet stretch now, and the last one
  bool has_before_ = false;
  std::uint64_t run_ = 0;
  double usual_slope_ = kInf, least_ = 0, floor_ = -kInf, ceiling_ = kInf;
  double low_ = kInf, slope_ = 0, there_ = 0, top_ = 0;
  bool found_ = false;  // a rise was found, and the signal has not fallen from its top yet
  bool kept_ = true;    // it counted
};

void check(bool ok, const char* key, const char* why) {
  if (!ok) throw std::invalid_argument(std::string(key) + ": " + why);
}

Steps steps_of(const BodySettings& s) {
  const auto above_0 = [](const char* key, double v) { check(std::isfinite(v) && v > 0, key, "is not above 0"); };
  above_0("slowest", s.slowest);
  above_0("fastest", s.fastest);
  above_0("rise_least", s.rise_least);
  above_0("jump", s.jump);
  above_0("quiet_ms", s.quiet_ms);
  above_0("barcode_quiet_ms", s.barcode_quiet_ms);
  above_0("wait_ms", s.wait_ms);
  check(std::isfinite(s.keep_s) && s.keep_s >= 0, "keep_s", "is not 0 or more");
  check(s.after_break >= kAfterBreakLeast && s.after_break <= static_cast<int>(kLast), "after_break", "is not from 2 to 8");
  check(s.slowest < s.fastest, "fastest", "is not above slowest");
  check(s.slowest >= kSlowestLeast, "slowest", "is below 1 a minute");
  check(s.fastest <= kFastestMost, "fastest", "is above 1000 a minute");
  check(s.barcode_quiet_ms <= kMsMost, "barcode_quiet_ms", "is above 2000");
  check(s.wait_ms <= kMsMost, "wait_ms", "is above 2000");
  Steps out{};
  out.rise_least = s.rise_least;
  out.jump = s.jump;
  out.longest = static_cast<std::int64_t>(std::ceil(60.0 * kBodyStepHz / s.slowest));
  out.shortest = static_cast<std::int64_t>(std::floor(60.0 * kBodyStepHz / s.fastest));
  check(s.quiet_ms <= static_cast<double>(out.shortest), "quiet_ms", "is longer than the shortest interval");
  out.quiet = std::max<std::int64_t>(2, static_cast<std::int64_t>(std::ceil(s.quiet_ms * kBodyStepHz / 1000)));
  return out;
}

std::uint32_t group_of(double rate_hz) {
  const double group = std::round(rate_hz / kBodyStepHz);
  check(group >= 1 && group <= 1e6 && group * kBodyStepHz == rate_hz, "rate_hz", "is not a whole multiple of 1000");
  return static_cast<std::uint32_t>(group);
}

std::size_t place_of(const daq::DaqFacts& card, daq::Channel channel) {
  const auto c = static_cast<std::size_t>(channel);
  if (!card.column[c] || *card.column[c] >= card.width())
    throw std::invalid_argument("channels: the card does not have " + std::string(daq::kChannelNames[c]));
  return *card.column[c];
}

std::vector<Finder> finders_of(BodySensor sensor, const Steps& s, const SensorFacts& f) {
  std::vector<Finder> out;
  if (sensor == BodySensor::pulse) {
    out.emplace_back(BodyKind::beat, s, f.delay_ms, f.delay_error_ms);
  } else {
    out.reserve(2);
    out.emplace_back(BodyKind::breath_in, s, f.delay_ms, f.delay_error_ms);
    out.emplace_back(BodyKind::breath_out, s, f.delay_out_ms.value_or(f.delay_ms),
                     f.delay_out_error_ms.value_or(f.delay_error_ms));
  }
  return out;
}

std::size_t size_of(std::int64_t n) { return static_cast<std::size_t>(n); }

}  // namespace

void check_settings(const BodySettings& settings) { steps_of(settings); }

BodyFilter undo(const SensorFacts& facts, double wait_ms) {
  check(std::isfinite(wait_ms) && wait_ms > 0 && wait_ms <= kMsMost, "wait_ms", "is not above 0 and at most 2000");
  if (std::count(facts.zeros_hz.begin(), facts.zeros_hz.end(), 0.0) > (facts.band_low_hz > 0 ? 1 : 0))
    throw SensorError(facts.name + ": band_low_hz: the circuit passes nothing at 0 Hz, which cannot be undone in this band",
                      "band_low_hz");
  if (2 * facts.band_high_hz > kBodyStepHz / 2)
    throw SensorError(facts.name + ": band_high_hz: is above 250 Hz, too high for 1000 samples a second", "band_high_hz");
  const auto ahead = static_cast<std::size_t>(std::ceil(wait_ms * kBodyStepHz / 1000));
  for (std::size_t back = kBackStep; back <= kBackMost; back += kBackStep) {
    std::vector<double> taps = fit(facts, ahead, back);
    if (good(facts, taps, ahead)) return {std::move(taps), ahead};
  }
  throw SensorError(facts.name + ": band_high_hz: the circuit cannot be undone within 5% over its band, looking " +
                        std::to_string(ahead) + " ms ahead",
                    "band_high_hz");
}

struct Body::State {
  State(BodySensor sensor, const daq::DaqFacts& card, const SensorFacts& facts, const BodySettings& settings)
      : steps(steps_of(settings)),
        width(card.width()),
        column(place_of(card, sensor == BodySensor::pulse ? daq::Channel::pulse : daq::Channel::breath)),
        code_column(place_of(card, daq::Channel::barcode_raw)),
        group(group_of(card.rate_hz)),
        rate_hz(card.rate_hz),
        keep_steps(settings.keep_s * kBodyStepHz),
        after_break(static_cast<std::uint64_t>(settings.after_break)),
        by_arrival(!card.delay_ms),
        volts_low(facts.volts_low),
        volts_high(facts.volts_high),
        filter(undo(facts, settings.wait_ms)),
        clock(card),
        code(card.rate_hz, settings.barcode_quiet_ms),
        finders(finders_of(sensor, steps, facts)),
        usual(finders_of(sensor, steps, facts)),
        x(2 * filter.taps.size()),
        y(size_of(steps.longest + steps.quiet) + 8),
        // Two events of a kind lie at least the shortest interval apart, and a block may complete its own length of them
        // and the stretch watched before it.
        events(finders.size() * (size_of((std::int64_t{kBodyBlockMostMs} + steps.longest) / steps.shortest) + 3)),
        // One for each millisecond, one for a gap, one for the card's clock, and one more in a millisecond that ends what an
        // event began.
        changes(kBodyBlockMostMs + 4 + events.size()) {}

  // ---- The card's samples ----

  void block(const daq::Block& b) noexcept {
    event_count = change_count = 0;
    if (b.samples.size() != std::size_t{b.frames} * width || b.frames > kBodyBlockMostMs * group) return gone();
    if (b.frames == 0) return;
    const std::uint64_t first = b.first_sample;
    if (first != next_frame) {
      gone();
      new_group();  // nothing of one that was cut short goes into the next
      in_group = static_cast<std::uint32_t>(first % group);
      group_lost = in_group > 0;  // its first samples never came
    }
    next_frame = first + b.frames;
    const std::int64_t end_ns = clock.place(b);
    const auto time_of_its = [&](std::uint32_t i) {
      return end_ns - static_cast<std::int64_t>(std::floor(static_cast<double>(b.frames - 1 - i) * 1e9 / rate_hz));
    };
    if (clock.begins_anew()) {  // the only place where the times may go back
      any = false;
      if (in_group > 0) group_ns = time_of_its(0);
    }
    if (!clock.settled(first)) seeking = measured = false;  // over such a break nothing usual is kept
    if (why == BodyWhy::none && !clock.settled(first))  // the times of late were wrong: not measured until they are believed
      say(BodyWhy::starting, time_of_its(0));
    for (std::uint32_t i = 0; i < b.frames; ++i) {
      std::int64_t placed = time_of_its(i);
      if (any) placed = std::max(placed, last_ns + 1);  // never back
      any = true;
      last_ns = placed;
      frame_number = first + i;
      const float* frame = b.samples.data() + std::size_t{i} * width;
      sample(frame[column], frame[code_column], placed);
    }
  }

  /// What should have come next did not.
  void gone() noexcept {
    running = false;
    broke(next_frame / group);
    group_lost = in_group > 0;
    say(BodyWhy::card, in_group > 0 ? group_ns : last_ns + static_cast<std::int64_t>(1e9 / rate_hz));
  }

  void sample(float volts, float code_volts, std::int64_t placed) noexcept {
    if (in_group == 0) group_ns = placed;
    while (told_count > 0 && placed >= told.front().since_ns) first_holds();
    wet = wet || probe == Probe::wet;
    unheard = unheard || probe == Probe::unknown;
    code.block({&code_volts, 1});
    const double v = volts;
    dead = dead || !(v > kDeadV);  // no number is not above it either
    clipped = clipped || v <= volts_low || v >= volts_high;
    sum += v;
    if (++in_group < group) return;
    whole(placed);
    new_group();
  }

  void new_group() noexcept {
    in_group = 0;
    group_lost = dead = clipped = wet = unheard = false;
    sum = 0;
  }

  // ---- Juice on the breath probe ----

  void tell(Probe state, std::int64_t since_ns) noexcept {
    while (told_count > 0 && told[told_count - 1].since_ns >= since_ns) --told_count;
    if ((told_count > 0 ? told[told_count - 1].probe : probe) == state) return;
    if (told_count == told.size()) {  // more than any program tells between two blocks: rather wet too early than too late
      const Probe before = probe;
      first_holds();
      if (probe == Probe::dry) probe = before;
    }
    told[told_count++] = {state, since_ns};
  }

  /// The first of what was told holds from now on.
  void first_holds() noexcept {
    probe = told.front().probe;
    for (std::size_t i = 1; i < told_count; ++i) told[i - 1] = told[i];
    --told_count;
  }

  /// One group of samples is whole.
  void whole(std::int64_t placed) noexcept {
    const BodyWhy bad = group_lost     ? BodyWhy::card
                        : wet           ? BodyWhy::reward
                        : unheard       ? BodyWhy::rewards_unknown
                        : dead          ? BodyWhy::sentinel
                        : !code.alive() ? BodyWhy::no_barcode
                        : clipped       ? BodyWhy::clipped
                                        : BodyWhy::none;
    BodyWhy now = why;
    const std::size_t had = event_count;
    if (bad != BodyWhy::none) {
      running = false;
      broke(frame_number / group);
      now = bad;
    } else {
      if (!running) {
        running = true;
        length = 0;
        stretch_frame = static_cast<double>(frame_number) - static_cast<double>(group - 1) / 2;
        learning = true;
        now = BodyWhy::starting;
      }
      now = good_sample(sum / group, placed).value_or(now);
    }
    if (event_count > had) say(BodyWhy::none, group_ns);  // also when the same millisecond ends it again
    say(now, group_ns);
  }

  void say(BodyWhy now, std::int64_t since_ns) noexcept {
    if (now == why) return;
    why = now;
    if (change_count < changes.size()) changes[change_count++] = {now, since_ns};
  }

  // ---- The undone signal ----

  /// The next good averaged sample of this stretch. What is said from it on, if anything new.
  std::optional<BodyWhy> good_sample(double v, std::int64_t found_ns) noexcept {
    const std::size_t taps = filter.taps.size();
    const std::int64_t at = length++;
    const std::size_t place = size_of(at) % taps;  // each is kept twice, so that the last L always lie in one piece
    x[place] = x[place + taps] = v;
    if (size_of(length) < taps) return std::nullopt;
    const double* newest = x.data() + place + taps;
    double undone = 0;
    for (std::size_t k = 0; k < taps; ++k) undone += filter.taps[k] * *(newest - k);
    const std::int64_t n = at - static_cast<std::int64_t>(filter.ahead);
    y.put(n, undone);

    if (size_of(length) == taps) {
      watch_from(n);
      again(n);
    }
    std::optional<BodyWhy> starting;
    if (seeking) {
      starting = in_line_again(n, found_ns);
      if (in_line) {
        learning = false;
        return starting;
      }
    }
    const std::optional<BodyWhy> said = afresh(n, found_ns, undone);
    return said ? said : starting;
  }

  /// The sample n, whose value is `undone`, judged by what has come since the last break alone.
  std::optional<BodyWhy> afresh(std::int64_t n, std::int64_t found_ns, double undone) noexcept {
    if (!learning) return judge(n, found_ns);
    low = std::min(low, undone);
    high = std::max(high, undone);
    if (n - first + 1 < steps.longest) return std::nullopt;
    if (high - low < steps.rise_least) {
      watch_from(n + 1);
      return BodyWhy::flat;
    }
    for (Finder& f : finders) f.start(first, high - low);
    before.reset();
    learning = false;
    std::optional<BodyWhy> said;
    for (std::int64_t i = first; i <= n && !learning; ++i)  // the watched stretch itself, all at once
      if (const auto one = judge(i, found_ns, n)) said = one;
    return said;
  }

  /// Measuring ends at this averaged sample of the card's count, if it had begun: what was usual is kept.
  bool broke(std::uint64_t step) noexcept {
    const bool ended = measured;
    if (ended && after_break < kLast) {
      finders.swap(usual);
      seeking = true;
      ended_step = step;
    }
    measured = in_line = false;
    return ended;
  }

  void again(std::int64_t n) noexcept {
    usual_before.reset();
    for (Finder& f : usual) f.again(n);
  }

  /// The sample n, judged by what was usual before the break; `in_line` says whether by it enough rises are, so that it is
  /// measured again. One that is not, by its height or by the interval, ends this.
  std::optional<BodyWhy> in_line_again(std::int64_t n, std::int64_t found_ns) noexcept {
    bool begun = false, all = true, jump = false, out = false;
    for (const Finder& f : usual) begun = begun || f.count > 0;
    if (!begun && static_cast<double>(frame_number / group - ended_step) > keep_steps) {
      seeking = false;
      return std::nullopt;
    }
    std::array<bool, 2> rise{};
    for (std::size_t k = 0; k < usual.size(); ++k) {
      Finder& f = usual[k];
      const Finder::Done done = f.step(y, n);
      rise[k] = done == Finder::Done::rise;
      jump = jump || done == Finder::Done::jump;
      out = out || done == Finder::Done::early || f.any_outside() || (f.count > 0 && n - f.counted_at > steps.longest);
      all = all && f.count >= after_break - 1;
    }
    if (jump && !begun) {  // the break is not over yet
      again(n + 1);
      return std::nullopt;
    }
    if (jump || out) {
      seeking = false;
      return std::nullopt;
    }
    std::optional<BodyWhy> said;
    for (std::size_t k = 0; k < rise.size(); ++k) {
      if (!rise[k]) continue;
      std::vector<Finder>& of = in_line ? finders : usual;
      const BodyKind kind = of[k].kind;
      if (all && of[k].count >= after_break) {
        if (!in_line) {
          finders.swap(usual);
          before = usual_before;
          in_line = true;
        }
        said = counted(finders[k], found_ns);
      } else {
        said = BodyWhy::starting;
      }
      usual_before = kind;
    }
    return said;
  }

  void watch_from(std::int64_t n) noexcept {
    learning = true;
    first = n;
    low = kInf;
    high = -kInf;
  }

  std::optional<BodyWhy> judge(std::int64_t n, std::int64_t found_ns) noexcept { return judge(n, found_ns, n); }

  /// The sample n of the signal, whose newest is `newest`. What is said from now on, if anything new.
  std::optional<BodyWhy> judge(std::int64_t n, std::int64_t found_ns, std::int64_t newest) noexcept {
    std::optional<BodyWhy> said;
    for (Finder& f : finders) {
      const Finder::Done done = f.step(y, n);
      if (done == Finder::Done::jump || (done != Finder::Done::nothing && f.unsteady())) {
        afresh_from(newest + 1);
        return BodyWhy::unsteady;
      }
      if (done == Finder::Done::rise) {
        said = counted(f, found_ns);
      } else if (n - f.counted_at > steps.longest) {
        afresh_from(newest + 1);
        return BodyWhy::flat;
      }
    }
    return said;
  }

  void afresh_from(std::int64_t n) noexcept {
    if (broke(frame_number / group)) again(n);
    watch_from(n);
  }

  BodyWhy counted(Finder& f, std::int64_t found_ns) noexcept {
    const bool missed = before == f.kind && finders.size() > 1;
    before = f.kind;
    for (const Finder& one : finders)
      if (!in_line && one.count < kLast) return BodyWhy::starting;
    if (!clock.settled(frame_number)) return BodyWhy::starting;
    measured = true;
    seeking = false;
    if (event_count < events.size()) {  // always: see the constructor
      BodyEvent& e = events[event_count++];
      e.kind = f.kind;
      e.number = sent[static_cast<std::size_t>(f.kind) - 1]++;
      e.time_ns = foot_ns(f);
      e.found_ns = found_ns;
      e.error_ms = static_cast<float>(std::hypot(f.noise_ms(), f.delay_error_ms));
      const std::optional<Predicted> next = at(f, 0, found_ns);
      e.next_ns = next ? std::optional(next->time_ns) : std::nullopt;
      e.next_error_ms = next ? next->error_ms : std::numeric_limits<float>::quiet_NaN();
      e.period_ms = static_cast<float>(f.period() * 1000 / kBodyStepHz);
      e.by_arrival = by_arrival;
      e.one_missed = missed;
    }
    return BodyWhy::none;
  }

  /// The time of a place between two averaged samples, by what is known of the card's clock now and not when they came.
  std::int64_t time_of(double n) const noexcept {
    return clock.time_of(stretch_frame + n * group);
  }

  /// The time of its last foot, the sensor's delay taken off. Never kept: the clock may be mended after the foot was found.
  std::int64_t foot_ns(const Finder& f) const noexcept { return time_of(f.foot()) - f.delay_ns; }

  std::optional<Predicted> at(const Finder& f, double phase, std::int64_t after_ns) const noexcept {
    const std::int64_t foot = foot_ns(f);
    const double after = after_ns <= foot ? (after_ns < foot ? -1.0 : 0.0)
                                          : static_cast<double>(static_cast<std::uint64_t>(after_ns) -
                                                                static_cast<std::uint64_t>(foot)) / kStepNs;
    const auto moment = f.at(phase, after);
    if (!moment) return std::nullopt;
    return Predicted{std::max<std::int64_t>(foot + std::llround(moment->after_foot * kStepNs), after_ns + 1),  // rounding
                     static_cast<float>(std::hypot(moment->missed * 1000 / kBodyStepHz, f.delay_error_ms))};
  }

  /// Whether by `after_ns` nothing has come for longer than the longest interval.
  bool stopped(std::int64_t after_ns) const noexcept {
    return after_ns > last_ns && static_cast<std::uint64_t>(after_ns) - static_cast<std::uint64_t>(last_ns) >
                                     static_cast<std::uint64_t>(steps.longest) * 1'000'000;
  }

  const Steps steps;
  const std::size_t width, column, code_column;
  const std::uint32_t group;  // the card's samples in one averaged one
  const double rate_hz;
  const double keep_steps;
  const std::uint64_t after_break;
  const bool by_arrival;
  const double volts_low, volts_high;
  const BodyFilter filter;
  SampleClock clock;
  BarcodeAlive code;
  std::vector<Finder> finders;  // `breath_in` before `breath_out`
  std::array<std::uint64_t, 3> sent{};  // events of each kind
  // After a short break, those of before it seek the first rises in line with what was usual, beside `finders`:
  std::vector<Finder> usual;
  bool seeking = false;            // they do
  bool measured = false;           // an event was sent since the last break
  bool in_line = false;            // `finders` are those of before the break
  std::uint64_t ended_step = 0;    // when measuring ended, in averaged samples of the card's count
  std::optional<BodyKind> usual_before;  // the kind of their last rise

  std::uint64_t next_frame = 0;
  bool any = false;  // a sample has come
  std::int64_t last_ns = 0;  // the last one's placed time
  std::uint64_t frame_number = 0;  // its number
  // The group that is being filled:
  std::uint32_t in_group = 0;
  std::int64_t group_ns = 0;
  bool group_lost = false, dead = false, clipped = false, wet = false, unheard = false;
  double sum = 0;

  // The breath probe as of the last sample, and what it is to be from later ones on, in their order:
  Probe probe = Probe::dry;
  struct Told {
    Probe probe;
    std::int64_t since_ns;
  };
  std::array<Told, 8> told{};
  std::size_t told_count = 0;

  // The stretch without a gap:
  bool running = false;
  std::int64_t length = 0;       // its averaged samples so far
  double stretch_frame = 0;      // the middle of the first one, as a frame's number
  std::vector<double> x;         // the last L of them, twice
  Ring<double> y;                // the undone signal
  bool learning = true;          // the signal is only watched yet, from `first` on
  std::int64_t first = 0;
  double low = kInf, high = -kInf;
  std::optional<BodyKind> before;  // the kind of the last rise counted

  BodyWhy why = BodyWhy::card;
  std::vector<BodyEvent> events;
  std::vector<BodyChange> changes;
  std::size_t event_count = 0, change_count = 0;
};

Body::Body(BodySensor sensor, const daq::DaqFacts& card, const SensorFacts& facts, const BodySettings& settings)
    : state_(std::make_unique<State>(sensor, card, facts, settings)) {}
Body::~Body() = default;
Body::Body(Body&&) noexcept = default;
Body& Body::operator=(Body&&) noexcept = default;

std::span<const BodyEvent> Body::block(const daq::Block& block) noexcept {
  state_->block(block);
  return {state_->events.data(), state_->event_count};
}

std::span<const BodyChange> Body::changes() const noexcept { return {state_->changes.data(), state_->change_count}; }

BodyWhy Body::why() const noexcept { return state_->why; }

std::optional<Predicted> Body::at(double phase, std::int64_t after_ns) const noexcept {
  if (!(phase >= 0 && phase < 1) || state_->why != BodyWhy::none || state_->stopped(after_ns)) return std::nullopt;
  return state_->at(state_->finders.front(), phase, after_ns);
}

bool Body::reward(Probe probe, std::int64_t since_ns) noexcept {
  if (state_->finders.front().kind == BodyKind::beat || probe > Probe::unknown) return false;
  state_->tell(probe, since_ns);
  return true;
}

void Body::lost() noexcept {
  state_->event_count = state_->change_count = 0;
  state_->gone();
  state_->clock.restart();
}

}  // namespace xspectator

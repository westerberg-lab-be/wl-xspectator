#pragma once

// The heartbeats, or the breaths, in the acquisition card's blocks, live (docs/contracts/beats-and-breaths.md). One `Body`
// for the pulse clip and one for the breath probe. wl_xspectator/bodyref.py is the reference and the judge: the same
// events, the same reasons for "not measured", the same predictions.
//
// `block` takes the card's blocks as they come and says what they completed. However the samples are cut into blocks, the
// answers are the same. All memory is taken when a `Body` is made; after that nothing allocates, waits or locks. One
// thread at a time.

#include <cstddef>
#include <cstdint>
#include <memory>
#include <optional>
#include <span>
#include <vector>

#include "xspectator/daq.hpp"
#include "xspectator/sensor.hpp"

namespace xspectator {

enum class BodyKind : std::uint8_t { beat = 1, breath_in = 2, breath_out = 3 };
enum class BodySensor : std::uint8_t { pulse, breath };
/// Why nothing is measured; `none` while it is. The numbers are bodyref's `Why`. 8 is left out: it is the page message's own
/// "no data". `reward` (juice was given, and the probe is not dry) and `rewards_unknown` (the reward link is set up, and not
/// heard) are the breath probe's alone.
enum class BodyWhy : std::uint8_t { none, card, sentinel, no_barcode, flat, clipped, unsteady, starting, reward = 9, rewards_unknown = 10 };
/// Whether the number is a reason that this sensor can have, or `none`: what a message may say of it.
constexpr bool body_why_ok(std::uint8_t why, BodySensor sensor) noexcept {
  return why <= static_cast<std::uint8_t>(BodyWhy::starting) ||
         (sensor == BodySensor::breath &&
          (why == static_cast<std::uint8_t>(BodyWhy::reward) || why == static_cast<std::uint8_t>(BodyWhy::rewards_unknown)));
}

/// Whether juice may be on the breath probe (rewards.hpp works it out). A rig without the reward link never says anything: dry.
enum class Probe : std::uint8_t { dry, wet, unknown };

/// The console's numbers for one sensor (the contract, "Finding beats and breaths"). None has a default that works.
struct BodySettings {
  double slowest = 0, fastest = 0;  ///< a minute
  double rise_least = 0;            ///< a smaller rise is none, in the sensor's unit
  double jump = 0;                  ///< usual rises beyond the usual lows and highs
  double quiet_ms = 0;              ///< the stretch before a foot whose noise is measured
  double barcode_quiet_ms = 0;
  double wait_ms = 0;               ///< how far ahead the filter looks: everything is told this much later
  double keep_s = 0;                ///< what was usual is kept over a break this long; 0: over none
  int after_break = 0;              ///< then the first event sent is this one in line with it, 2 to 8; 8: nothing is kept
  bool operator==(const BodySettings&) const = default;
};

/// Every time is on the program's clock, placed by the card's count (sample_clock.hpp), the card's stated delay taken off.
struct BodyEvent {
  BodyKind kind{};
  std::uint64_t number = 0;             ///< of its kind, from 0
  std::int64_t time_ns = 0;             ///< its foot, the sensor's delay taken off
  std::int64_t found_ns = 0;            ///< the card's last sample it took to find it
  float error_ms = 0;                   ///< one standard deviation, as the contract states it
  std::optional<std::int64_t> next_ns;  ///< the first of its kind to come after `found_ns`; none until ten were judged
  float next_error_ms = 0;              ///< NaN when `next_ns` is none
  float period_ms = 0;                  ///< the median of the last five intervals
  bool by_arrival = false;              ///< the card's delay is not stated, and so is still in the times
  bool one_missed = false;              ///< the second breath in, or out, in a row
  bool operator==(const BodyEvent&) const = default;
};

/// From `time_ns`, the time of the card's first sample of which it was said, `why` holds.
struct BodyChange {
  BodyWhy why{};
  std::int64_t time_ns = 0;
  bool operator==(const BodyChange&) const = default;
};

/// Throws std::invalid_argument naming the setting that cannot be, as `Body` does.
void check_settings(const BodySettings& settings);

struct Predicted {
  std::int64_t time_ns = 0;
  float error_ms = 0;
};

/// The filter that undoes a sensor's circuit: `taps[k]` is for the sample k - `ahead` milliseconds back.
struct BodyFilter {
  std::vector<double> taps;
  std::size_t ahead = 0;
};
/// Makes it, looking `wait_ms` ahead. Throws SensorError when the circuit cannot be undone over its band.
BodyFilter undo(const SensorFacts& facts, double wait_ms);

/// The samples are averaged down to this many a second.
inline constexpr int kBodyStepHz = 1000;
/// A longer block is not taken, and counts as lost: the memory for what one block completes is made beforehand.
inline constexpr std::size_t kBodyBlockMostMs = 10'000;

class Body {
 public:
  /// Throws std::invalid_argument naming the setting that cannot be, `rate_hz` for a card whose rate is no whole
  /// multiple of 1000 a second, or `channels` for a card without this sensor's channel; SensorError for a circuit
  /// that cannot be undone.
  Body(BodySensor sensor, const daq::DaqFacts& card, const SensorFacts& facts, const BodySettings& settings);
  ~Body();
  Body(Body&&) noexcept;
  Body& operator=(Body&&) noexcept;

  /// The events this block completed, in the order found; good until the next call of `block` or `lost`. It feeds a
  /// `BarcodeAlive` of its own, sample by sample. A block that does not start where the last one ended leaves a gap: what
  /// lies between never came. So does one that is not whole frames, or longer than `kBodyBlockMostMs`.
  std::span<const BodyEvent> block(const daq::Block& block) noexcept;
  /// Each change of `why` in the last `block` or `lost`, in order: also those that were over again by its end. It
  /// starts as `card`, since nothing has come. An event always has its change to `none` before it: when the same
  /// millisecond ends the measuring again, two changes have the same time.
  std::span<const BodyChange> changes() const noexcept;
  /// As of the last whole millisecond of samples; `none` while measured.
  BodyWhy why() const noexcept;
  /// The first moment after `after_ns` that is `phase` (0 to below 1) of the way from one beat to the next, or from one
  /// start of a breath in to the next. None while not measured, before ten predictions were judged, and more than 24 on.
  /// None either when `after_ns` is later than the last sample by more than the longest interval: samples that stopped
  /// coming predict nothing.
  std::optional<Predicted> at(double phase, std::int64_t after_ns) const noexcept;
  /// So many changes of the probe are kept that no sample has reached yet. With more, the first of them holds from the next sample on if
  /// it is no `dry`; a `dry` is left out. So the probe may be not dry for longer than it was, never for shorter.
  static constexpr std::size_t kToldMost = 8;
  /// From `since_ns` on the breath probe is `probe`, until told otherwise: samples placed at or after it are a gap while it is
  /// wet (`reward`) or unknown (`rewards_unknown`). A sample already taken stays as it was. Told every change, in order, before the
  /// `block` that reaches it (rewards.hpp says how), on the thread that calls `block`; what holds already may be told again. What is
  /// told later replaces what was to hold from its `since_ns` on. Dry until first told. False, and nothing is changed, for the pulse
  /// clip's `Body` or a `probe` that is none.
  [[nodiscard]] bool reward(Probe probe, std::int64_t since_ns) noexcept;
  /// The card is gone: `card` until good samples come again.
  void lost() noexcept;

 private:
  struct State;
  std::unique_ptr<State> state_;
};

}  // namespace xspectator

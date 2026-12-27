#pragma once

// The newest heart rate, or breathing rate, for the page message's `body` (docs/contracts/page-message.md, "The rates").
// One `Rates` for each sensor's `Body`. wl_xspectator/ratesref.py is the reference and the judge.
//
// **The calling order.** After each `Body::block`: `change` for each of `Body::changes()`, in order, and then `event` for each
// event the block gave, in order. After `Body::lost`: `change` for each of `changes()`. The other way round, the event that
// makes it measured again would come before the change that says so, and give no rate.
//
// **The intervals are its own,** between the events it was given since measuring last began. An event's `period_ms` is not used:
// after a short break the finder's holds intervals of before it, and the rate of before would stand as measured.
//
// `now` when a step is closed is that step's rate; whoever closes the step puts it into `PageStep::body`, as it fills
// `states`. Nothing here allocates, waits or locks. One thread at a time.

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>

#include "xspectator/body.hpp"
#include "xspectator/page_message.hpp"

namespace xspectator {

class Rates {
 public:
  /// A rate is the median of the last intervals, at most this many.
  static constexpr std::size_t kIntervals = 5;
  /// There is none until so many came. One missed beat doubles an interval, and a median of three forgives one; a missed breath
  /// is told by the finder (`one_missed`), unless neither half of it was seen. The choice, measured: docs/measurements/simulation/2026-12-27-rates.md.
  static constexpr std::size_t kEnoughBeats = 3, kEnoughBreaths = 1;

  /// Whatever holds from now on, the rate and the intervals of before are gone.
  void change(const BodyChange& change) noexcept;
  /// Of the breaths only those in give a rate. None is given by an event while something ends the measuring, nor by one
  /// found before the last change of its block.
  void event(const BodyEvent& event) noexcept;
  /// Measured, with the rate as of the newest event; or not, and why: `card` at first, `starting` from a change to `none` until
  /// there are enough intervals.
  page::PageRate now() const noexcept;

 private:
  struct Rate {
    double rate, error;
  };
  BodyWhy why_ = BodyWhy::card;
  std::int64_t since_ns_ = 0;  // when `why_` was said
  bool begun_ = false;         // an event was found since then
  std::optional<std::int64_t> last_ns_;  // the newest beat, or breath in, since then
  bool missed_ = false;                  // a breath in was missed after it
  std::array<double, kIntervals> intervals_ms_{};  // a ring; the number i since then is at i % kIntervals
  std::size_t came_ = 0;
  std::optional<Rate> rate_;
};

}  // namespace xspectator

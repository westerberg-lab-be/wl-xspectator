#pragma once

// The newest heart rate, or breathing rate, for the page message's `body` (docs/contracts/page-message.md, "The rates").
// One `Rates` for each sensor's `Body`. wl_xspectator/ratesref.py is the reference and the judge.
//
// **The calling order.** After each `Body::block`: `change` for each of `Body::changes()`, in order, and then `event` for each
// event the block gave, in order. After `Body::lost`: `change` for each of `changes()`. The other way round, the event that
// makes it measured again would come before the change that says so, and give no rate.
//
// `now` when a step is closed is that step's rate; whoever closes the step puts it into `PageStep::body`, as it fills
// `states`. Nothing here allocates, waits or locks. One thread at a time.

#include <cstdint>
#include <optional>

#include "xspectator/body.hpp"
#include "xspectator/page_message.hpp"

namespace xspectator {

class Rates {
 public:
  /// Whatever holds from now on, the rate of before is gone.
  void change(const BodyChange& change) noexcept;
  /// Of the breaths only those in give a rate. None is given by an event while something ends the measuring, nor by one
  /// found before the last change of its block.
  void event(const BodyEvent& event) noexcept;
  /// Measured, with the newest event's rate; or not, and why: `card` at first, `starting` from a change to `none` until its
  /// first event.
  page::PageRate now() const noexcept;

 private:
  struct Rate {
    double rate, error;
  };
  BodyWhy why_ = BodyWhy::card;
  std::int64_t since_ns_ = 0;  // when `why_` was said
  bool begun_ = false;         // an event was found since then
  std::optional<Rate> rate_;
};

}  // namespace xspectator

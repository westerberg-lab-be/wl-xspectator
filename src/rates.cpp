#include "xspectator/rates.hpp"

#include <numbers>

namespace xspectator {

static_assert(static_cast<std::uint8_t>(BodyWhy::starting) + 1 == page::kWhyNoData, "the page's own why follows the body's");

void Rates::change(const BodyChange& change) noexcept {
  why_ = change.why;
  since_ns_ = change.time_ns;
  begun_ = false;
  rate_.reset();
}

void Rates::event(const BodyEvent& event) noexcept {
  // An event of the same block as the change, found before it, is of before the break. Once one was found after it, all are:
  // their times are not asked again, since the card's clock may be set back.
  if (why_ != BodyWhy::none || !(begun_ || event.found_ns >= since_ns_)) return;
  begun_ = true;
  if (event.kind == BodyKind::breath_out) return;  // each kind has its own period
  const double period_ms = event.period_ms, rate = 60000.0 / period_ms;
  rate_ = {rate, rate * std::numbers::sqrt2 * event.error_ms / period_ms};
}

page::PageRate Rates::now() const noexcept {
  if (rate_) return {static_cast<std::uint8_t>(message::State::off), 0, rate_->rate, rate_->error};
  return {static_cast<std::uint8_t>(message::State::not_measured),
          static_cast<std::uint8_t>(why_ == BodyWhy::none ? BodyWhy::starting : why_), std::nullopt, std::nullopt};
}

}  // namespace xspectator

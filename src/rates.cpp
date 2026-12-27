#include "xspectator/rates.hpp"

#include <algorithm>
#include <numbers>

namespace xspectator {

static_assert(!body_why_ok(page::kWhyNoData, BodySensor::pulse) && !body_why_ok(page::kWhyNoData, BodySensor::breath),
              "the page's own why is none of the body's");

void Rates::change(const BodyChange& change) noexcept {
  why_ = change.why;
  since_ns_ = change.time_ns;
  begun_ = missed_ = false;
  last_ns_.reset();
  came_ = 0;
  rate_.reset();
}

void Rates::event(const BodyEvent& event) noexcept {
  // An event of the same block as the change, found before it, is of before the break. Once one was found after it, all are:
  // their times are not asked again, since the card's clock may be set back.
  if (why_ != BodyWhy::none || !(begun_ || event.found_ns >= since_ns_)) return;
  begun_ = true;
  if (event.kind == BodyKind::breath_out) {  // it gives no interval, but knows of a breath in missed before it
    missed_ = missed_ || event.one_missed;
    return;
  }
  // What a breath in says was missed is a breath out: from breath in to breath in is whole. A clock set back makes no interval.
  if (last_ns_ && !missed_ && event.time_ns > *last_ns_)
    intervals_ms_[came_++ % kIntervals] = static_cast<double>(event.time_ns - *last_ns_) / 1e6;
  last_ns_ = event.time_ns;
  missed_ = false;
  if (came_ < (event.kind == BodyKind::beat ? kEnoughBeats : kEnoughBreaths)) return;
  std::array<double, kIntervals> sorted{};
  const std::size_t held = std::min(came_, kIntervals);
  for (std::size_t i = 0; i < held; ++i) {  // each to its place: g++ 13 takes std::sort of so few for a read past the end
    std::size_t at = i;
    for (; at > 0 && sorted[at - 1] > intervals_ms_[i]; --at) sorted[at] = sorted[at - 1];
    sorted[at] = intervals_ms_[i];
  }
  const double period_ms = (sorted[(held - 1) / 2] + sorted[held / 2]) / 2, rate = 60000.0 / period_ms;
  rate_ = {rate, rate * std::numbers::sqrt2 * event.error_ms / period_ms};
}

page::PageRate Rates::now() const noexcept {
  if (rate_) return {static_cast<std::uint8_t>(message::State::off), 0, rate_->rate, rate_->error};
  return {static_cast<std::uint8_t>(message::State::not_measured),
          static_cast<std::uint8_t>(why_ == BodyWhy::none ? BodyWhy::starting : why_), std::nullopt, std::nullopt};
}

}  // namespace xspectator

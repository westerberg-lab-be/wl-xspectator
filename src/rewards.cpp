#include "xspectator/rewards.hpp"

#include <algorithm>
#include <stdexcept>
#include <string>

namespace xspectator {

namespace {

constexpr double kMsMost = 1e9;

std::int64_t ns_of(const char* key, double ms) {
  if (!(ms > 0 && ms <= kMsMost)) throw std::invalid_argument(std::string(key) + ": is not above 0 and at most 1e9");
  return daq::ns_of_ms(ms);
}

/// When the last juice of a reward that has ended came, by what its end says.
std::int64_t last_juice(const rewardmsg::Message& m, std::int64_t arrived_ns, const bodymsg::LabTime& lab) noexcept {
  if (m.unsure > 0 || m.last_dose_lab_ns == 0 || lab.lab_ns == 0) return arrived_ns;  // an unsure dose may be later than the last sure one
  std::int64_t at = 0;
  if (__builtin_add_overflow(lab.program_ns, m.last_dose_lab_ns - lab.lab_ns, &at)) return arrived_ns;
  return std::min(at, arrived_ns);
}

}  // namespace

Rewards::Rewards(const RewardSettings& settings)
    : dry_(ns_of("dry_ms", settings.dry_ms)), silent_(ns_of("silent_ms", settings.silent_ms)),
      most_(ns_of("reward_most_ms", settings.reward_most_ms)) {}

void Rewards::message(const rewardmsg::Message& message, std::int64_t arrived_ns, const bodymsg::LabTime& lab) noexcept {
  const Probe before = at(arrived_ns).probe;
  if (!heard_ || arrived_ns - heard_ns_ >= silent_) again_ns_ = arrived_ns;
  take(message, arrived_ns, lab);
  heard_ = true;
  heard_ns_ = arrived_ns;
  if (before != Probe::wet && at(arrived_ns).probe == Probe::wet) wet_since_ = arrived_ns;
}

void Rewards::take(const rewardmsg::Message& m, std::int64_t arrived_ns, const bodymsg::LabTime& lab) noexcept {
  const auto ends = [&](const Open& o) { return m.state == rewardmsg::State::ended && o.run == m.run && o.reward == m.reward; };
  if (!heard_ || m.run != run_ || m.sequence > sequence_) {
    run_ = m.run;
    sequence_ = m.sequence;
    for (Open& o : open_) o.newest = false;
  } else if (std::none_of(open_.begin(), open_.begin() + static_cast<std::ptrdiff_t>(open_count_), ends)) {
    return;  // a copy, or an older one that says nothing new
  }
  if (m.state == rewardmsg::State::begins) {
    if (open_count_ == open_.size()) {
      dry_at_ = std::max(dry_at_, open_.front().begun_ns + most_ + dry_);
      drop(0);
    }
    open_[open_count_++] = {m.run, m.reward, arrived_ns, true};
  } else if (m.state == rewardmsg::State::ended) {
    for (std::size_t i = open_count_; i-- > 0;)
      if (ends(open_[i])) drop(i);
    dry_at_ = std::max(dry_at_, arrived_ns);
    if (m.given > 0 || m.unsure > 0) dry_at_ = std::max(dry_at_, last_juice(m, arrived_ns, lab) + dry_);
  }
}

void Rewards::drop(std::size_t i) noexcept {
  for (++i; i < open_count_; ++i) open_[i - 1] = open_[i];
  --open_count_;
}

Rewards::Now Rewards::at(std::int64_t now_ns) const noexcept {
  if (!heard_) return {Probe::unknown, kEver};
  if (now_ns - heard_ns_ >= silent_) return {Probe::unknown, heard_ns_ + silent_};
  bool wet = now_ns < dry_at_, over_long = false;
  std::int64_t long_since = dry_at_, dry_since = dry_at_;
  for (std::size_t i = 0; i < open_count_; ++i) {
    const Open& o = open_[i];
    const std::int64_t for_ns = now_ns - o.begun_ns;
    wet = wet || for_ns < most_;
    dry_since = std::max(dry_since, o.begun_ns + most_ + dry_);
    // Begun and never ended: once something newer came, its juice is dry when that of the longest reward would be.
    if (!o.newest && for_ns >= most_ + dry_) continue;
    over_long = true;
    long_since = std::max(long_since, o.begun_ns + most_);
  }
  const Probe probe = wet ? Probe::wet : over_long ? Probe::unknown : Probe::dry;
  const std::int64_t since = wet ? wet_since_ : over_long ? long_since : dry_since;
  return {probe, std::min(std::max(since, again_ns_), now_ns)};
}

}  // namespace xspectator

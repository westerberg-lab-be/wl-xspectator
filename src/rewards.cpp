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

/// When the last juice of a reward that has ended came, at the latest, by what its end says. `begun_ns`: when its begin arrived.
std::int64_t last_juice(const rewardmsg::Message& m, std::int64_t arrived_ns, const bodymsg::LabTime& lab, std::int64_t begun_ns) noexcept {
  if (m.unsure > 0 || m.last_dose_lab_ns == 0 || lab.lab_ns == 0) return arrived_ns;  // an unsure dose may be later than the last sure one
  if (m.lab_error_ns == rewardmsg::kUnknownError || lab.error_ns == bodymsg::kUnknownError) return arrived_ns;
  std::int64_t at = 0;
  if (__builtin_add_overflow(lab.program_ns, m.last_dose_lab_ns - lab.lab_ns, &at)) return arrived_ns;
  at = std::min(at, arrived_ns) + std::int64_t{m.lab_error_ns} + std::int64_t{lab.error_ns};
  return std::min(std::max(at, begun_ns), arrived_ns);
}

}  // namespace

Rewards::Rewards(const RewardSettings& settings)
    : dry_(ns_of("dry_ms", settings.dry_ms)), silent_(ns_of("silent_ms", settings.silent_ms)),
      most_(ns_of("reward_most_ms", settings.reward_most_ms)) {}

void Rewards::hear(const rewardmsg::Message& m, std::int64_t arrived_ns, const bodymsg::LabTime& lab, Probe before) noexcept {
  if (of_before(m.run)) return;  // not even alive: what the newer sender does is not known by it
  take(m, arrived_ns, lab);
  heard_ = true;
  silent_now_ = false;
  heard_ns_ = arrived_ns;
  if (held(arrived_ns).probe != before) changed_ns_ = arrived_ns;
}

void Rewards::take(const rewardmsg::Message& m, std::int64_t arrived_ns, const bodymsg::LabTime& lab) noexcept {
  std::size_t its = 0;  // the place of its reward among those that are open
  while (its < open_count_ && (open_[its].run != m.run || open_[its].reward != m.reward)) ++its;
  const bool open = its < open_count_;
  if (!heard_ || m.run != run_ || m.sequence > sequence_) {
    if (heard_ && m.run != run_) {
      runs_before_[runs_next_] = run_;
      runs_next_ = (runs_next_ + 1) % kRunsMost;
      runs_count_ = std::min(runs_count_ + 1, kRunsMost);
    }
    run_ = m.run;
    sequence_ = m.sequence;
    for (Open& o : open_) o.newest = false;
  } else if (m.state != rewardmsg::State::ended || !open) {
    return;  // a copy, or an older one that says nothing new
  }
  if (m.state == rewardmsg::State::begins) {
    if (open) {
      open_[its].newest = true;
      return;
    }
    if (open_count_ == open_.size()) {
      dry_at_ = std::max(dry_at_, open_.front().begun_ns + most_ + dry_);
      drop(0);
    }
    open_[open_count_++] = {m.run, m.reward, arrived_ns, true};
  } else if (m.state == rewardmsg::State::ended) {
    const std::int64_t begun_ns = open ? open_[its].begun_ns : kEver;
    if (open) drop(its);
    dry_at_ = std::max(dry_at_, arrived_ns);
    if (m.given > 0 || m.unsure > 0) dry_at_ = std::max(dry_at_, last_juice(m, arrived_ns, lab, begun_ns) + dry_);
  }
}

bool Rewards::of_before(std::uint32_t run) const noexcept {
  for (std::size_t i = 0; i < runs_count_; ++i)
    if (runs_before_[i] == run) return true;
  return false;
}

void Rewards::drop(std::size_t i) noexcept {
  for (++i; i < open_count_; ++i) open_[i - 1] = open_[i];
  --open_count_;
}

/// The times start again: as it was at the last message, so it is taken to be at `now_ns`. How long that is ago nobody knows, so what
/// was wet or open then lasts from now on as long as it would have from then on, at the most.
void Rewards::set_back(std::int64_t now_ns) noexcept {
  for (std::size_t i = 0; i < open_count_; ++i) open_[i].begun_ns = now_ns - (heard_ns_ - open_[i].begun_ns);
  dry_at_ = dry_at_ > heard_ns_ ? now_ns + (dry_at_ - heard_ns_) : kEver;
  heard_ns_ = changed_ns_ = now_ns;
}

Rewards::Now Rewards::at(std::int64_t now_ns) noexcept {
  if (!heard_) return {Probe::unknown, kEver};
  if (now_ns < heard_ns_) set_back(now_ns);
  if (!silent_now_ && now_ns - heard_ns_ >= silent_) {
    silent_now_ = true;
    changed_ns_ = heard_ns_ + silent_;
  }
  if (silent_now_) return {Probe::unknown, std::min(changed_ns_, now_ns)};
  return held(now_ns);
}

/// What holds while the link is heard.
Rewards::Now Rewards::held(std::int64_t now_ns) const noexcept {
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
  const std::int64_t since = wet ? changed_ns_ : std::max(over_long ? long_since : dry_since, changed_ns_);
  return {probe, std::min(since, now_ns)};
}

}  // namespace xspectator

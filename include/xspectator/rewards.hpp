#pragma once

// Whether juice may be on the breath probe, by wl-xcon's messages of rewards (docs/contracts/beats-and-breaths.md, "Juice on the
// breath probe"; docs/contracts/reward-message.md). wl_xspectator/rewardsref.py is the reference and the judge.
//
// **The calling order, all of it on the thread that calls `Body::block`:** before each block, `message` for each message that has
// arrived, in the order of arrival; then `at(block.arrived_ns)`, whose answer goes to `Body::reward`; then `Body::block`. A thread that
// receives the messages hands them over with the time each arrived, through a queue that never waits.
//
// A rig without the reward link makes no `Rewards`, and its `Body` is told nothing. Nothing here allocates, waits or locks.

#include <array>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>

#include "xspectator/body.hpp"
#include "xspectator/body_message.hpp"
#include "xspectator/reward_message.hpp"

namespace xspectator {

/// The rig's configuration's. None has a default that works.
struct RewardSettings {
  double dry_ms = 0;          ///< the probe is dry this long after the last juice
  double silent_ms = 0;       ///< the link is not heard any more this long after its last message
  double reward_most_ms = 0;  ///< no reward takes longer than this from its begin to its end
};

class Rewards {
 public:
  /// Rewards begun and not ended that are kept apart. One more, and the oldest counts as wet for as long as it could be.
  static constexpr std::size_t kOpenMost = 8;

  /// Throws std::invalid_argument naming the setting that is not above 0 and at most 10^9.
  explicit Rewards(const RewardSettings& settings);

  /// The next message that `rewardmsg::decode` took, and when it arrived on the program's clock. `lab` is one recent moment on both
  /// clocks; as made, lab time is not known.
  void message(const rewardmsg::Message& message, std::int64_t arrived_ns, const bodymsg::LabTime& lab) noexcept;

  /// What `Body::reward` takes.
  struct Now {
    Probe probe = Probe::unknown;
    std::int64_t since_ns = 0;
  };
  /// What holds at `now_ns`, no earlier than the last message's arrival, and since when: never later than `now_ns`.
  Now at(std::int64_t now_ns) const noexcept;

 private:
  static constexpr std::int64_t kEver = std::numeric_limits<std::int64_t>::min();
  struct Open {
    std::uint32_t run = 0;
    std::uint64_t reward = 0;
    std::int64_t begun_ns = 0;
    bool newest = false;  // no newer message has come: the sender still says that it goes on
  };
  void take(const rewardmsg::Message& m, std::int64_t arrived_ns, const bodymsg::LabTime& lab) noexcept;
  void drop(std::size_t i) noexcept;

  std::int64_t dry_, silent_, most_;
  bool heard_ = false;
  std::int64_t heard_ns_ = 0;     // the last message's arrival, a copy's too
  std::int64_t again_ns_ = kEver; // since when the link is heard without a silence
  std::uint32_t run_ = 0, sequence_ = 0;  // the newest message's
  std::array<Open, kOpenMost> open_{};    // in the order begun
  std::size_t open_count_ = 0;
  std::int64_t dry_at_ = kEver;     // the juice of the rewards that have ended is dry
  std::int64_t wet_since_ = kEver;
};

}  // namespace xspectator

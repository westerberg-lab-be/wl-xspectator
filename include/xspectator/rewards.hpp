#pragma once

// Whether juice may be on the breath probe, by wl-xcon's messages of rewards (docs/contracts/beats-and-breaths.md, "Juice on the
// breath probe"; docs/contracts/reward-message.md). wl_xspectator/rewardsref.py is the reference and the judge.
//
// **The calling order, all of it on the thread that calls `Body::block`.** Before each block:
//   1. `message` for each message that arrived no later than the block, in the order of arrival. It says what held until the message and
//      what holds from it on, and both go to `Body::reward`: a wet stretch may begin and end between two blocks.
//   2. `at(block.arrived_ns)`, whose answer goes to `Body::reward` too.
//   3. `Body::block`.
// A message that arrived later than the block waits for the next one: a time that goes back means that the clock was set. A thread that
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

  /// What `Body::reward` takes.
  struct Now {
    Probe probe = Probe::unknown;
    std::int64_t since_ns = 0;
  };
  /// The next message that `rewardmsg::decode` took, and when it arrived on the program's clock. `lab` is one recent moment on both
  /// clocks; as made, lab time is not known. `give` gets a `Now` twice, in order: what held until the message, and what holds from it on.
  template <class Give>
  void message(const rewardmsg::Message& message, std::int64_t arrived_ns, const bodymsg::LabTime& lab, Give&& give) {
    const Now before = at(arrived_ns);
    give(before);
    hear(message, arrived_ns, lab, before.probe);
    give(at(arrived_ns));
  }
  /// What holds at `now_ns`, and since when: never later than `now_ns`. A time before the last message's arrival says that the program's
  /// clock was set back: what held then is taken to hold from `now_ns` on.
  [[nodiscard]] Now at(std::int64_t now_ns) noexcept;

 private:
  static constexpr std::int64_t kEver = std::numeric_limits<std::int64_t>::min();
  struct Open {
    std::uint32_t run = 0;
    std::uint64_t reward = 0;
    std::int64_t begun_ns = 0;
    bool newest = false;  // no newer message has come: the sender still says that it goes on
  };
  void hear(const rewardmsg::Message& m, std::int64_t arrived_ns, const bodymsg::LabTime& lab, Probe before) noexcept;
  Now held(std::int64_t now_ns) const noexcept;
  void set_back(std::int64_t now_ns) noexcept;
  void take(const rewardmsg::Message& m, std::int64_t arrived_ns, const bodymsg::LabTime& lab) noexcept;
  void drop(std::size_t i) noexcept;

  std::int64_t dry_, silent_, most_;
  bool heard_ = false;
  bool silent_now_ = false;     // it was found silent, and nothing came since
  std::int64_t heard_ns_ = 0;   // the last message's arrival, a copy's too
  std::uint32_t run_ = 0, sequence_ = 0;  // the newest message's
  std::optional<std::uint32_t> run_before_;  // that of the sender before this one, not listened to any more
  std::array<Open, kOpenMost> open_{};    // in the order begun
  std::size_t open_count_ = 0;
  std::int64_t dry_at_ = kEver;      // the juice of the rewards that have ended is dry
  std::int64_t changed_ns_ = kEver;  // when a message, a silence or the clock last changed what holds: no answer reaches back over it
};

}  // namespace xspectator

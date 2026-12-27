// Whether juice may be on the breath probe (include/xspectator/rewards.hpp). That it is Python's is tests/test_rewards.py's; here is
// what only C++ has: what is refused, memory, and the calling order with a `Body`.

#include <gtest/gtest.h>

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <string>

#include "allocations.hpp"
#include "xspectator/rewards.hpp"

using namespace xspectator;
using rewardmsg::Message;
using rewardmsg::State;

namespace {

constexpr std::int64_t kMs = 1'000'000;

Message message(State state, std::uint32_t sequence, std::uint64_t reward = 1) {
  Message m;
  m.state = state;
  m.run = 1;
  m.sequence = sequence;
  m.reward = state == State::none_yet ? 0 : reward;
  if (state == State::ended) m.asked = m.given = 1;
  return m;
}

std::string refused(const RewardSettings& s) {
  try {
    Rewards rewards(s);
  } catch (const std::invalid_argument& e) {
    const std::string what = e.what();
    return what.substr(0, what.find(':'));
  }
  return "";
}

}  // namespace

TEST(Rewards, RefusesASettingThatCannotBeByName) {
  EXPECT_EQ(refused({5000, 3000, 50'000}), "");
  EXPECT_EQ(refused({}), "dry_ms");  // none has a default that works
  for (const double wrong : {0.0, -1.0, 1.1e9, std::numeric_limits<double>::infinity(), std::numeric_limits<double>::quiet_NaN()}) {
    EXPECT_EQ(refused({wrong, 3000, 50'000}), "dry_ms");
    EXPECT_EQ(refused({5000, wrong, 50'000}), "silent_ms");
    EXPECT_EQ(refused({5000, 3000, wrong}), "reward_most_ms");
  }
}

TEST(Rewards, AnUnsureDoseCountsFromTheEndsArrivalAlsoAfterASureOne) {
  const bodymsg::LabTime lab{0, 1'000'000 * kMs, 0, true};
  for (const std::uint16_t unsure : {0, 1}) {
    Rewards rewards({5000, 3000, 50'000});
    rewards.message(message(State::begins, 1), 1000 * kMs, lab);
    Message end = message(State::ended, 2);
    end.unsure = unsure;
    end.asked = static_cast<std::uint16_t>(1 + unsure);
    end.last_dose_lab_ns = lab.lab_ns + 1100 * kMs;
    rewards.message(end, 3000 * kMs, lab);
    const std::int64_t dry_ns = (unsure ? 8000 : 6100) * kMs;
    for (std::int64_t at = 3500; at < 9000; at += 500) rewards.message(end, std::min(at * kMs, dry_ns - 1), lab);  // it is heard
    EXPECT_EQ(rewards.at(dry_ns - 1).probe, Probe::wet);
    EXPECT_EQ(rewards.at(dry_ns).probe, Probe::dry);
    EXPECT_EQ(rewards.at(dry_ns).since_ns, dry_ns);
  }
}

TEST(Rewards, TimesAtTheEndsOfTheirRangeDoNoHarm) {
  constexpr std::int64_t kMost = std::numeric_limits<std::int64_t>::max();
  Rewards rewards({5000, 3000, 50'000});
  Message end = message(State::ended, 1);
  end.last_dose_lab_ns = kMost;
  rewards.message(end, 1000 * kMs, {kMost / 2, 1, 0, false});
  EXPECT_EQ(rewards.at(5999 * kMs).probe, Probe::unknown);  // the link is silent
  rewards.message(end, 5999 * kMs, {});
  EXPECT_EQ(rewards.at(5999 * kMs).probe, Probe::wet);  // counted from its arrival
  EXPECT_EQ(rewards.at(6000 * kMs).probe, Probe::dry);
}

TEST(Rewards, NothingIsAllocatedOnTheWayToTheFinder) {
  daq::DaqFacts card;
  card.name = "test";
  card.rate_hz = 2000;
  card.volts_min = -10;
  card.volts_max = 10;
  card.column[static_cast<std::size_t>(daq::Channel::barcode_raw)] = 0;
  card.column[static_cast<std::size_t>(daq::Channel::breath)] = 1;
  card.delay_ms = 0;
  SensorFacts facts;
  facts.name = "plain";
  facts.gain = 1;
  facts.delay_error_ms = 5;
  facts.band_high_hz = 15;
  facts.volts_low = 0.1;
  facts.volts_high = 5;
  Body body(BodySensor::breath, card, facts, {15, 90, 0.75, 0.5, 200, 950, 200, 30, 2});
  Rewards rewards({5000, 3000, 50'000});
  std::array<float, 40> samples{};
  std::array<int, 11> said{};
  bool taken = true;
  {
    CountAllocations counted;
    for (std::uint64_t k = 0; k < 3000; ++k) {  // 30 s in blocks of 10 ms
      for (std::size_t i = 0; i < 20; ++i) {
        samples[2 * i] = (k / 2) % 2 ? 5.0f : 0.0f;
        samples[2 * i + 1] = 2.0f;
      }
      const daq::Block block{k, 20 * k, static_cast<std::int64_t>(20 * k + 19) * 500'000, 20, samples};
      const auto sequence = static_cast<std::uint32_t>(k / 100);
      if (k % 100 == 50 && (k < 1500 || k > 2000))  // each second one, but for a silence
        rewards.message(message(sequence % 12 == 1 ? State::begins : State::ended, sequence, sequence / 12), block.arrived_ns, {});
      const Rewards::Now now = rewards.at(block.arrived_ns);
      taken = body.reward(now.probe, now.since_ns) && taken;
      body.block(block);
      ++said[static_cast<std::size_t>(body.why())];
    }
    EXPECT_EQ(counted.count(), 0U);
  }
  EXPECT_TRUE(taken);
  EXPECT_GT(said[static_cast<std::size_t>(BodyWhy::reward)], 500);
  EXPECT_GT(said[static_cast<std::size_t>(BodyWhy::rewards_unknown)], 200);
}

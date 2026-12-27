// The message of a reward (include/xspectator/reward_message.hpp, docs/contracts/reward-message.md). That both languages
// refuse the same is tests/test_reward_message.py's.

#include <gtest/gtest.h>

#include <array>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <optional>
#include <span>
#include <string>
#include <vector>

#include "allocations.hpp"
#include "xspectator/reward_message.hpp"

using namespace xspectator::rewardmsg;

namespace {

std::vector<std::byte> golden() {
  std::ifstream in(std::filesystem::path(XSPECTATOR_TESTS) / "golden" / "reward-v1" / "messages.bin", std::ios::binary);
  EXPECT_TRUE(in);
  const std::string chars((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  std::vector<std::byte> out(chars.size());
  for (std::size_t i = 0; i < chars.size(); ++i) out[i] = static_cast<std::byte>(chars[i]);
  return out;
}

/// A task's reward of three doses that has ended.
Message ended() {
  Message m;
  m.state = State::ended;
  m.run = 7;
  m.sequence = 2;
  m.reward = 1;
  m.asked = 3;
  m.given = 2;
  m.unsure = 1;
  return m;
}

}  // namespace

TEST(RewardMessage, PythonAndCppReadEachOthersBytes) {
  const std::vector<std::byte> all = golden();
  ASSERT_EQ(all.size(), 9 * kBytes);
  for (std::size_t at = 0; at < all.size(); at += kBytes) {
    const auto m = decode(std::span(all).subspan(at, kBytes));
    ASSERT_TRUE(m) << at / kBytes;
    std::array<std::byte, kBytes> again{};
    ASSERT_TRUE(encode(*m, again));
    EXPECT_EQ(std::memcmp(again.data(), all.data() + at, kBytes), 0) << at / kBytes;
  }
  const Message m = decode(std::span(all).subspan(4 * kBytes, kBytes)).value();  // field by field, the button's
  EXPECT_EQ(m.state, State::ended);
  EXPECT_EQ(m.source, Source::button);
  EXPECT_EQ(m.run, 0xC0FFEE02u);
  EXPECT_EQ(m.sequence, 4U);
  EXPECT_EQ(m.reward, 2U);
  EXPECT_EQ(m.lab_ns, 1'798'300'809'000'000'123);
  EXPECT_EQ(m.lab_error_ns, 80'000'000U);
  EXPECT_EQ(m.asked, 0U);
  EXPECT_EQ(m.given, 2U);
  EXPECT_EQ(m.not_given, 0U);
  EXPECT_EQ(m.unsure, 1U);
  EXPECT_EQ(m.last_dose_lab_ns, 1'798'300'808'500'000'123);
  EXPECT_EQ(decode(std::span(all).subspan(6 * kBytes, kBytes)).value().not_given, 258U);
}

TEST(RewardMessage, AsMadeItSaysNoRewardYet) {
  std::array<std::byte, kBytes> out{};
  ASSERT_TRUE(encode(Message{}, out));
  EXPECT_EQ(decode(out).value().state, State::none_yet);
}

TEST(RewardMessage, AChangedByteOrAnotherLengthIsRefused) {
  std::array<std::byte, kBytes> good{};
  ASSERT_TRUE(encode(ended(), good));
  ASSERT_TRUE(decode(good));
  for (std::size_t i = 0; i < kBytes; ++i) {
    auto bad = good;
    bad[i] ^= std::byte{0x10};
    EXPECT_FALSE(decode(bad)) << i;
  }
  std::vector<std::byte> longer(good.begin(), good.end());
  longer.push_back(std::byte{0});
  EXPECT_FALSE(decode(longer));
  EXPECT_FALSE(decode(std::span(good).first(kBytes - 1)));
  EXPECT_FALSE(decode({}));
}

TEST(RewardMessage, WhatAReaderWouldRefuseIsNotEncoded) {
  const auto refused = [](auto&& change) {
    Message m = ended();
    change(m);
    std::array<std::byte, kBytes> out{};
    return !encode(m, out);
  };
  EXPECT_FALSE(refused([](Message&) {}));
  EXPECT_TRUE(refused([](Message& m) { m.given = 3; }));
  EXPECT_FALSE(refused([](Message& m) { m.given = 3, m.source = Source::button; }));
  EXPECT_TRUE(refused([](Message& m) { m.state = State::begins; }));
  EXPECT_TRUE(refused([](Message& m) { m.state = State::none_yet; }));
  EXPECT_TRUE(refused([](Message& m) { m.state = static_cast<State>(3); }));
  EXPECT_TRUE(refused([](Message& m) { m.source = static_cast<Source>(2); }));
  EXPECT_TRUE(refused([](Message& m) { m.lab_error_ns = 5; }));
  EXPECT_TRUE(refused([](Message& m) { m.lab_ns = -1; }));
  EXPECT_FALSE(refused([](Message& m) { m.last_dose_lab_ns = 5; }));  // also with one unsure
  EXPECT_TRUE(refused([](Message& m) { m.last_dose_lab_ns = -1; }));
  EXPECT_TRUE(refused([](Message& m) { m.last_dose_lab_ns = 5, m.lab_ns = 4; }));
  EXPECT_FALSE(refused([](Message& m) { m.given = 0, m.not_given = 2; }));
  EXPECT_TRUE(refused([](Message& m) { m.given = 0, m.not_given = 2, m.last_dose_lab_ns = 5; }));
}

TEST(RewardMessage, NothingIsAllocated) {
  std::array<std::byte, kBytes> out{};
  bool good = false;
  {
    CountAllocations counted;
    good = encode(ended(), out) && decode(out).has_value();
    EXPECT_EQ(counted.count(), 0U);
  }
  EXPECT_TRUE(good);
}

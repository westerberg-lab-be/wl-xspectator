#include "xspectator/reward_message.hpp"

#include <algorithm>
#include <array>
#include <cstring>

#include "little_endian.hpp"
#include "xspectator/crc32.hpp"

// As in body_message.cpp, every rule is checked in one place, on the bytes: `encode` writes, then reads back what it wrote.

namespace xspectator::rewardmsg {

namespace {

constexpr std::array<std::byte, 4> kMagic{std::byte{'X'}, std::byte{'S'}, std::byte{'R'}, std::byte{'W'}};
constexpr std::size_t kVersionAt = 4, kState = 6, kSource = 7, kRun = 8, kSequence = 12, kReward = 16, kLab = 24, kLabError = 32,
                      kAsked = 36, kGiven = 38, kNotGiven = 40, kUnsure = 42, kZero = 44, kLastDose = 48, kZeroToo = 56, kCrc = 60;
static_assert(kCrc + 4 == kBytes);

bool rules_kept(const Message& m) noexcept {
  if (m.lab_ns < 0 || (m.lab_ns == 0 && m.lab_error_ns != kUnknownError)) return false;
  if (m.last_dose_lab_ns < 0 || (m.last_dose_lab_ns > 0 && (m.state != State::ended || m.given == 0))) return false;
  if (m.lab_ns > 0 && m.last_dose_lab_ns > m.lab_ns) return false;
  const unsigned told = 0U + m.given + m.not_given + m.unsure;
  switch (m.state) {
    case State::none_yet:
      return m.source == Source::request && m.sequence == 0 && m.reward == 0 && m.lab_ns == 0 && m.asked == 0 && told == 0;
    case State::begins:
      return told == 0;
    case State::ended:
      return m.source == Source::button || told == m.asked;
  }
  return false;
}

}  // namespace

std::optional<Message> decode(std::span<const std::byte> bytes) noexcept {
  if (bytes.size() != kBytes) return std::nullopt;
  const std::byte* p = bytes.data();
  if (std::memcmp(p, kMagic.data(), kMagic.size()) != 0 || get<std::uint16_t>(p + kVersionAt) != kVersion) return std::nullopt;
  if (get<std::uint32_t>(p + kCrc) != crc32(bytes.first(kCrc))) return std::nullopt;
  const auto not_0 = [](std::byte b) { return b != std::byte{0}; };
  if (std::any_of(p + kZero, p + kLastDose, not_0) || std::any_of(p + kZeroToo, p + kCrc, not_0)) return std::nullopt;
  const auto state = get<std::uint8_t>(p + kState), source = get<std::uint8_t>(p + kSource);
  if (state > static_cast<std::uint8_t>(State::ended) || source > static_cast<std::uint8_t>(Source::button)) return std::nullopt;
  Message m;
  m.state = static_cast<State>(state);
  m.source = static_cast<Source>(source);
  m.run = get<std::uint32_t>(p + kRun);
  m.sequence = get<std::uint32_t>(p + kSequence);
  m.reward = get<std::uint64_t>(p + kReward);
  m.lab_ns = get<std::int64_t>(p + kLab);
  m.lab_error_ns = get<std::uint32_t>(p + kLabError);
  m.asked = get<std::uint16_t>(p + kAsked);
  m.given = get<std::uint16_t>(p + kGiven);
  m.not_given = get<std::uint16_t>(p + kNotGiven);
  m.unsure = get<std::uint16_t>(p + kUnsure);
  m.last_dose_lab_ns = get<std::int64_t>(p + kLastDose);
  if (!rules_kept(m)) return std::nullopt;
  return m;
}

bool encode(const Message& m, std::span<std::byte, kBytes> out) noexcept {
  std::byte* p = out.data();
  std::fill(out.begin(), out.end(), std::byte{0});
  std::memcpy(p, kMagic.data(), kMagic.size());
  put(p + kVersionAt, kVersion);
  put(p + kState, static_cast<std::uint8_t>(m.state));
  put(p + kSource, static_cast<std::uint8_t>(m.source));
  put(p + kRun, m.run);
  put(p + kSequence, m.sequence);
  put(p + kReward, m.reward);
  put(p + kLab, m.lab_ns);
  put(p + kLabError, m.lab_error_ns);
  put(p + kAsked, m.asked);
  put(p + kGiven, m.given);
  put(p + kNotGiven, m.not_given);
  put(p + kUnsure, m.unsure);
  put(p + kLastDose, m.last_dose_lab_ns);
  put(p + kCrc, crc32(std::span<const std::byte>(out).first(kCrc)));
  return decode(out).has_value();
}

}  // namespace xspectator::rewardmsg

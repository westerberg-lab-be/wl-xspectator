#pragma once

// The message by which wl-xcon says that a reward begins or has ended (docs/contracts/reward-message.md), so that a drop of
// juice on the breath probe is not taken for a breath. wl_xspectator/rewardmsg.py is the reference reading; the golden files
// in tests/golden/reward-v1/ hold the two to the same bytes. This program reads it; `encode` is for tests and simulation.
//
// Neither function allocates or waits.

#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>

namespace xspectator::rewardmsg {

inline constexpr std::uint16_t kVersion = 1;
inline constexpr std::size_t kBytes = 64;
inline constexpr std::uint32_t kUnknownError = 0xFFFFFFFFu;  // lab time's error, ± ns: unknown

enum class State : std::uint8_t { none_yet = 0, begins = 1, ended = 2 };  // none_yet: none since the sender's start
enum class Source : std::uint8_t { request = 0, button = 1 };  // a task's or an operator's request; the button on the pump

/// One message's fields, as the contract's table names them. As made here: no reward yet.
struct Message {
  State state = State::none_yet;
  Source source = Source::request;
  std::uint32_t run = 0, sequence = 0;
  std::uint64_t reward = 0;  // wl-xcon's number of it
  std::int64_t lab_ns = 0;   // of the request, or of when the result was known; 0 unknown
  std::uint32_t lab_error_ns = kUnknownError;
  std::uint16_t asked = 0, given = 0, not_given = 0, unsure = 0;  // doses
  std::int64_t last_dose_lab_ns = 0;  // lab time of the last dose known to be given; 0 none was, or not known
};

/// Writes the message. False, and `out` is then unspecified, if it breaks a rule that a reader would refuse it for.
[[nodiscard]] bool encode(const Message& message, std::span<std::byte, kBytes> out) noexcept;
/// The message in `bytes`, if they are exactly one that keeps every rule.
std::optional<Message> decode(std::span<const std::byte> bytes) noexcept;

}  // namespace xspectator::rewardmsg

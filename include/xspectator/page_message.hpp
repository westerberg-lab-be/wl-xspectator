#pragma once

// The page message (docs/contracts/page-message.md): C++ writes it; wl_xspectator/pagemsg.py is the reference reading.
// The golden files in tests/golden/page-v2/ hold the two to the same bytes. Off the path from image to signal: it
// allocates.

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "xspectator/message.hpp"

namespace xspectator::page {

inline constexpr int kVersion = 2;
inline constexpr int kStepMs = 50;
inline constexpr std::array<const char*, 3> kStates{"drowsy", "restless", "looking_away"};  // a step's states' order
inline constexpr std::size_t kMaxSources = 16;                      // a state's `from`, and its `out`
inline constexpr std::int64_t kMaxInteger = (std::int64_t{1} << 53) - 1;  // a browser's number keeps every digit
inline constexpr double kNumberLimit = 1e11;  // a number whose rounded size reaches this is refused
inline constexpr double kLeastError = 1e-4;   // an angle's or a rate's error that rounds to 0 is written as this: 0 would say "exact"

// The page's own whys, beside the signals contract's (message::Why).
inline constexpr std::uint8_t kWhyNoData = 8;
inline constexpr std::uint8_t kWhyLearning = 9;  // learning its usual
inline constexpr auto kWhyMost = static_cast<std::uint8_t>(message::Why::too_rough);  // the largest of all

enum class LineKind : std::uint8_t { confidence = 0, level = 1, none = 2 };
enum class Against : std::uint8_t { sessions = 0, today = 1 };
enum class Side : std::uint8_t { left = 0, right = 1 };  // the animal's own

struct SignalEntry {
  std::string name;
  LineKind line = LineKind::none;
};

struct PageCamera {
  std::string role;
  std::vector<std::string> keypoints;
  std::vector<std::optional<double>> floors;  // one a keypoint; none for null
};

struct PageTable {
  std::uint32_t run = 0;
  std::vector<SignalEntry> signals;
  std::array<PageCamera, message::kSlots> cameras;
  std::optional<std::string> head_still{};  // the first signal of kind `head_still`, in the file's order; none: there is none
};

struct PageSignal {
  std::uint8_t state = 0, why = 0;  // message::State; message::Why, kWhyNoData or kWhyLearning
  std::optional<double> value, threshold;
};

struct PageSource {
  std::string source;
  std::optional<Against> against;
  std::optional<double> factor;
};

struct PageOut {
  std::string source;
  std::uint8_t why = 0;  // never 0 in a message
};

struct PageState {
  std::uint8_t state = 0, why = 0;
  std::int64_t since_lab_us = 0;
  std::vector<PageSource> sources{};  // the key "from"
  std::vector<PageOut> out{};         // the sources that are not measured
  bool usual_past = false, usual_today = false;  // the key "usual": which it is judged against
  std::optional<std::int64_t> today_from_us{};   // lab time from which its "today" counts; none: not in use, or unknown
};

/// The head of a step, not measured as made here. Measured (state 0): every array, the errors above 0 and the noise
/// at most the total. Not measured (state 2): a why, and no array. Either may have a side.
struct PageHead {
  std::uint8_t state = 2, why = 5;                 // message::State, never on; message::Why, kWhyNoData
  std::optional<std::array<double, 3>> deg{};        // turn, nod, tilt
  std::optional<std::array<double, 3>> deg_error{};  // the total error, one standard deviation
  std::optional<std::array<double, 3>> deg_noise{};  // the part of it that is new in each set
  bool provisional = false;                          // the head shape is
  std::optional<Side> side{};                        // of a head turned away
};

/// The heart's or the breath's rate, not measured as made here. Measured (state 0): both numbers, above 0. Not measured
/// (state 2): a why, and neither. **Its why is a BodyWhy's number or kWhyNoData,** which are not message::Why's.
struct PageRate {
  std::uint8_t state = 2, why = kWhyNoData;
  std::optional<double> rate{};        // a minute
  std::optional<double> rate_error{};  // one standard deviation
};

/// None for a sensor that is not set up on this rig: a step says so with both none, not by leaving its body out.
struct PageBody {
  std::optional<PageRate> heart{}, breath{};
};

struct PageStep {
  std::uint32_t run = 0;
  std::uint32_t table_id = 0;
  std::int64_t step = 0;
  std::int64_t lab_us = 0;
  std::vector<PageSignal> signals;  // the table's order
  std::vector<PageState> states;    // kStates' order: three, or `pack` refuses
  std::optional<PageHead> head{};   // none only when the signals message's table names no head shape and no calibration
  std::optional<PageBody> body{};   // `Rates::now` of each sensor (rates.hpp); given, or `pack` refuses
};

/// CRC-32 of the table's JSON with `table_id` absent, 1 where that is 0; 0 if the table breaks a rule.
std::uint32_t table_id(const PageTable& table);

/// The message's bytes; empty if anything breaks a rule of the contract (a NaN included: "none" is std::nullopt).
std::string pack(const PageTable& table);
std::string pack(const PageStep& step);

}  // namespace xspectator::page

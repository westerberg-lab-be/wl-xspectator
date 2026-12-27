// The page message in C++ (docs/contracts/page-message.md): what C++ writes from its own copy of the fixtures of
// tools/make_golden_page.py is, byte for byte, what Python wrote into tests/golden/page-v2/.

#include "xspectator/page_message.hpp"

#include <gtest/gtest.h>

#include <cstdint>
#include <filesystem>
#include <fstream>
#include <limits>
#include <map>
#include <string>
#include <vector>

namespace fs = std::filesystem;
using namespace xspectator::page;
using xspectator::message::State;
using xspectator::message::Why;

namespace {

constexpr std::uint32_t kRun = 0x5EED0001;
constexpr std::int64_t kLabUs = 1'766'102'400'000'000;
constexpr std::int64_t kStepNumber = kLabUs / (kStepMs * 1000);

constexpr auto kOff = static_cast<std::uint8_t>(State::off);
constexpr auto kOn = static_cast<std::uint8_t>(State::on);
constexpr auto kNot = static_cast<std::uint8_t>(State::not_measured);
constexpr auto kNone = static_cast<std::uint8_t>(Why::none);
constexpr auto kNotCalibrated = static_cast<std::uint8_t>(Why::not_calibrated);

PageTable example_table() {
  PageTable t;
  t.run = kRun;
  for (const char* name : {"hand_up_l", "hand_up_r", "hand_at_lever", "mouth_open", "licking", "face_to_screen",
                           "present", "moving"})
    t.signals.push_back({name, LineKind::confidence});
  t.signals.push_back({"voice", LineKind::level});
  t.signals.push_back({"either", LineKind::none});
  t.signals.push_back({"facing", LineKind::confidence});
  t.signals.push_back({"head_still", LineKind::confidence});
  t.head_still = "head_still";
  t.cameras[0] = {"face_l", {"eye_l", "eye_r", "nose"}, {0.6, 0.6, std::nullopt}};
  t.cameras[1] = {"face_r", {"eye_l", "mouth_top"}, {0.9, 0.123456789}};
  t.cameras[2] = {"body_l", {"hand_l"}, {std::nullopt}};
  t.cameras[3] = {"body_r", {}, {}};
  t.cameras[4] = {"face_f", {}, {}};
  return t;
}

PageTable escapes_table() {
  PageTable t;
  t.run = 0xFFFFFFFFu;
  t.signals.push_back({"signäl", LineKind::level});
  t.head_still = "signäl";
  t.cameras[0] = {"face \"l\"", {"back\\slash", "a/b", "café", "→ arrow", "smile \U0001F600"},
                  std::vector<std::optional<double>>(5)};
  t.cameras[1] = {"côté", {"手"}, {0.5}};
  t.cameras[2] = {"body_l", {}, {}};
  t.cameras[3] = {"body_r", {}, {}};
  t.cameras[4] = {"face_f", {}, {}};
  return t;
}

PageTable table_numbers() {
  PageTable t;
  t.run = kRun;
  for (int i = 0; i < 64; ++i)
    t.signals.push_back({"signal_" + std::string(i < 10 ? "0" : "") + std::to_string(i), LineKind::none});
  const char* roles[] = {"face_l", "face_r", "body_l", "body_r", "face_f"};
  for (std::size_t k = 0; k < t.cameras.size(); ++k) t.cameras[k].role = roles[k];
  return t;
}

PageState off() { return {kOff, kNone, 0, {}}; }
PageState looking_away() { return {kNot, kNotCalibrated, 0, {}}; }

PageStep step_of(const PageTable& t, std::vector<PageSignal> signals, std::vector<PageState> states,
                 std::int64_t lab_us = kLabUs, std::optional<PageHead> head = std::nullopt, PageBody body = {}) {
  return {t.run, table_id(t), kStepNumber, lab_us, std::move(signals), std::move(states), head, body};
}

std::vector<PageSignal> rows() {
  std::vector<PageSignal> out;
  for (int i = 0; i < 12; ++i) out.push_back({i % 3 == 0 ? kOn : kOff, kNone, (i + 1) / 11.0, 0.6});
  out[8] = {kOn, kNone, -23.456789, -30.0};
  return out;
}

PageStep example_step() {
  auto r = rows();
  r[0] = {kOn, kNone, 0.9, 0.6};
  return step_of(example_table(), r, {off(), off(), looking_away()});
}

PageStep every_why() {
  std::vector<PageSignal> r;
  for (std::uint8_t why = 0; why <= kWhyMost; ++why)
    r.push_back({why == 0 ? kOn : kNot, why, std::nullopt, 0.6});
  return step_of(example_table(), r,
                 {{kNot, kWhyNoData, kLabUs - 3'000'000, {}},
                  {kNot, kWhyLearning, 0, {}, {{"body_l", kWhyLearning}, {"shaking", 4}}},
                  looking_away()},
                 kLabUs, PageHead{kNot, kWhyMost, std::nullopt, std::nullopt, std::nullopt, true, std::nullopt});
}

PageStep two_states() {
  const PageState drowsy{kOn, kNone, kLabUs - 61'000'000,
                         {{"face_l", std::nullopt, std::nullopt}, {"face_r", std::nullopt, std::nullopt}}};
  const PageState restless{kOn, kNone, kLabUs - 2'000'000,
                           {{"body_l", Against::sessions, 2.4}, {"shaking", Against::today, 10.0 / 3.0}},
                           {}, true, true, kLabUs - 3'600'000'000};
  return step_of(example_table(), rows(), {drowsy, restless, looking_away()});
}

PageStep lab_unknown() {
  const PageState restless{kOn, kNone, 0, {{"body_l", Against::today, 5.0}}};
  return step_of(example_table(), rows(), {off(), restless, looking_away()}, 0);
}

PageStep out_and_usual() {
  const PageState drowsy{kOff, kNone, 0, {}, {{"face_r", 7}}};
  const PageState restless{kOn, kNone, kLabUs - 2'000'000, {{"shaking", Against::today, 1.9}},
                           {{"body_l", 1}, {"body_r", kWhyLearning}}, false, true};
  return step_of(example_table(), rows(), {drowsy, restless, looking_away()});
}

PageStep head() {
  return step_of(example_table(), rows(), {off(), off(), looking_away()}, kLabUs,
                 PageHead{kOff, kNone, {{12.345678, -4.0, 0.00004}}, {{0.8, 1.25, 2.0}}, {{0.7, 0.25, 1.99999}}, false, std::nullopt});
}

PageStep head_left() {
  return step_of(example_table(), rows(), {off(), off(), looking_away()}, kLabUs,
                 PageHead{kOff, kNone, {{71.5, 3.25, -8.75}}, {{0.00002, 3.5, 4.0625}}, {{0.00001, 0.5, 4.0625}}, true, Side::left});
}

PageStep head_turned() {
  return step_of(example_table(), rows(), {off(), off(), looking_away()}, kLabUs,
                 PageHead{kNot, 7, std::nullopt, std::nullopt, std::nullopt, false, Side::right});
}

PageStep with_body(std::optional<PageRate> heart, std::optional<PageRate> breath) {
  return step_of(example_table(), rows(), {off(), off(), looking_away()}, kLabUs, std::nullopt, {heart, breath});
}

PageStep body() { return with_body(PageRate{kOff, kNone, 123.711340206, 2.01571}, PageRate{kOff, kNone, 31.0, 0.00002}); }
PageStep body_one() { return with_body(PageRate{kOff, kNone, 210.0, 12.5}, PageRate{kNot, 6, std::nullopt, std::nullopt}); }
PageStep body_reward() { return with_body(PageRate{kOff, kNone, 124.0, 2.5}, PageRate{kNot, 9, std::nullopt, std::nullopt}); }
PageStep body_rewards_unknown() { return with_body(std::nullopt, PageRate{kNot, 10, std::nullopt, std::nullopt}); }
PageStep body_alone() { return with_body(std::nullopt, PageRate{kNot, kWhyNoData, std::nullopt, std::nullopt}); }

PageStep nulls() {
  const std::vector<PageSignal> r(12, PageSignal{kOff, kNone, std::nullopt, std::nullopt});
  const PageState drowsy{kOn, kNone, 0, {{"the \"left\" é", std::nullopt, std::nullopt}}};
  return step_of(example_table(), r, {drowsy, off(), looking_away()});
}

// As numbers() in tools/make_golden_page.py, bit for bit: splitmix64, then the cases of rounding.
std::vector<double> numbers() {
  const double scales[] = {0.001, 1.0, 100.0, 100000.0, 10000000000.0};
  std::vector<double> out;
  std::uint64_t seed = 0;
  for (int i = 0; i < 128; ++i) {
    seed += 0x9E3779B97F4A7C15u;
    std::uint64_t z = seed;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9u;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBu;
    z ^= z >> 31;
    const double value = static_cast<double>(z >> 11) / 9007199254740992.0 * scales[i % 5];
    out.push_back(i % 2 ? -value : value);
  }
  const double special[] = {0.00005, -0.00005, -0.00006, -0.00001, -0.0, 0.0001, 5.0, 99999.99995,
                            10000000000.5, -99999999999.0, 0.10000000149011612};
  std::size_t i = 0;
  for (const double v : special) out[i++] = v;
  return out;
}

PageStep numbers_step() {
  const auto v = numbers();
  std::vector<PageSignal> r;
  for (std::size_t i = 0; i < 64; ++i) r.push_back({kOff, kNone, v[2 * i], v[2 * i + 1]});
  return step_of(table_numbers(), r, {off(), off(), looking_away()});
}

std::string golden(const std::string& name) {
  std::ifstream in(fs::path(XSPECTATOR_TESTS) / "golden" / "page-v2" / (name + ".json"), std::ios::binary);
  return {std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
}

}  // namespace

TEST(PageMessage, WritesTheGoldenFiles) {
  const std::map<std::string, std::string> made{
      {"table_example", pack(example_table())},  {"table_escapes", pack(escapes_table())},
      {"table_numbers", pack(table_numbers())},  {"step_example", pack(example_step())},
      {"step_every_why", pack(every_why())},     {"step_two_states", pack(two_states())},
      {"step_lab_unknown", pack(lab_unknown())}, {"step_nulls", pack(nulls())},
      {"step_numbers", pack(numbers_step())},    {"step_out_and_usual", pack(out_and_usual())},
      {"step_head", pack(head())},               {"step_head_left", pack(head_left())},
      {"step_head_turned", pack(head_turned())}, {"step_body", pack(body())},
      {"step_body_one", pack(body_one())},       {"step_body_alone", pack(body_alone())},
      {"step_body_reward", pack(body_reward())}, {"step_body_rewards_unknown", pack(body_rewards_unknown())}};
  std::size_t files = 0;
  for (const auto& entry : fs::directory_iterator(fs::path(XSPECTATOR_TESTS) / "golden" / "page-v2")) {
    ASSERT_TRUE(made.contains(entry.path().stem().string())) << entry.path();
    ++files;
  }
  ASSERT_EQ(files, made.size());
  for (const auto& [name, bytes] : made) EXPECT_EQ(bytes, golden(name)) << name;
}

TEST(PageMessage, RefusesWhatAReaderWould) {
  constexpr double kNan = std::numeric_limits<double>::quiet_NaN();
  const double inf = std::numeric_limits<double>::infinity();
  const auto refused_step = [](auto&& change) {
    PageStep s = example_step();
    change(s);
    return pack(s).empty();
  };
  EXPECT_FALSE(refused_step([](PageStep&) {}));
  for (const double bad : {kNan, inf, -inf, 1e11, -1e300}) {
    EXPECT_TRUE(refused_step([bad](PageStep& s) { s.signals[0].value = bad; })) << bad;
    EXPECT_TRUE(refused_step([bad](PageStep& s) { s.signals[0].threshold = bad; })) << bad;
    EXPECT_TRUE(refused_step([bad](PageStep& s) { s.states[0] = {kOn, kNone, 0, {{"x", Against::today, bad}}}; }));
    PageTable t = example_table();
    t.cameras[0].floors[0] = bad;
    EXPECT_TRUE(pack(t).empty()) << bad;
    EXPECT_EQ(table_id(t), 0u);
  }
  // State 2 if and only if why is not 0; both in range.
  for (const auto& [state, why] : {std::pair{0, 1}, {1, 8}, {2, 0}, {3, 0}, {2, 12}}) {
    const auto s8 = static_cast<std::uint8_t>(state), w8 = static_cast<std::uint8_t>(why);
    EXPECT_TRUE(refused_step([&](PageStep& s) { s.signals[0] = {s8, w8, {}, {}}; })) << state << why;
    EXPECT_TRUE(refused_step([&](PageStep& s) { s.states[1] = {s8, w8, 0, {}}; })) << state << why;
  }
  const PageSource x{"x", std::nullopt, std::nullopt};
  EXPECT_TRUE(refused_step([](PageStep& s) { s.states.pop_back(); }));
  EXPECT_TRUE(refused_step([](PageStep& s) { s.states.clear(); }));
  EXPECT_TRUE(refused_step([](PageStep& s) { s.body.reset(); }));  // forgotten, as the states above
  EXPECT_FALSE(refused_step([](PageStep& s) { s.body.emplace(); }));  // neither sensor on this rig
  EXPECT_FALSE(PageStep{}.body);
  EXPECT_TRUE(refused_step([](PageStep& s) { s.signals.resize(65); }));
  EXPECT_TRUE(refused_step([](PageStep& s) { s.table_id = 0; }));
  EXPECT_TRUE(refused_step([](PageStep& s) { s.step = -1; }));
  EXPECT_TRUE(refused_step([](PageStep& s) { s.lab_us = kMaxInteger + 1; }));
  EXPECT_FALSE(refused_step([](PageStep& s) { s.lab_us = kMaxInteger; }));
  EXPECT_TRUE(refused_step([](PageStep& s) { s.states[0].since_lab_us = 5; }));  // off
  EXPECT_TRUE(refused_step([](PageStep& s) { s.states[0].since_lab_us = -1; }));
  EXPECT_TRUE(refused_step([&](PageStep& s) { s.states[0].sources = {x}; }));  // not on
  EXPECT_TRUE(refused_step([&](PageStep& s) { s.states[0] = {kOn, kNone, 0, std::vector<PageSource>(17, x)}; }));
  EXPECT_TRUE(refused_step([](PageStep& s) { s.states[0] = {kOn, kNone, 0, {{"", {}, {}}}}; }));
  EXPECT_TRUE(refused_step(
      [](PageStep& s) { s.states[0] = {kOn, kNone, 0, {{"x", static_cast<Against>(2), {}}}}; }));

  const auto refused_out = [&](std::uint8_t state, std::vector<PageSource> from, std::vector<PageOut> out) {
    return refused_step([&](PageStep& s) {
      s.states[0] = {state, state == kNot ? kNotCalibrated : kNone, 0, std::move(from), std::move(out)};
    });
  };
  EXPECT_FALSE(refused_out(kOn, {x}, {{"y", 9}, {"z", 1}}));
  EXPECT_FALSE(refused_out(kNot, {}, {{"y", 1}}));
  EXPECT_TRUE(refused_out(kOff, {}, {{"y", 0}}));
  EXPECT_TRUE(refused_out(kOff, {}, {{"y", 12}}));
  EXPECT_FALSE(refused_out(kOff, {}, {{"y", 10}, {"z", 11}}));
  EXPECT_TRUE(refused_out(kOff, {}, {{"", 1}}));
  EXPECT_TRUE(refused_out(kOff, {}, {{"y", 1}, {"y", 2}}));
  EXPECT_TRUE(refused_out(kOn, {x}, {{"x", 1}}));  // what is out made nothing hold
  std::vector<PageOut> many;
  for (int i = 0; i < 17; ++i) many.push_back({"y" + std::to_string(i), 1});
  EXPECT_TRUE(refused_out(kOff, {}, many));
  EXPECT_TRUE(refused_step([](PageStep& s) { s.states[2].usual_past = true; }));  // not measured
  EXPECT_FALSE(refused_step([](PageStep& s) { s.states[0].usual_today = true; }));
  EXPECT_TRUE(refused_step([](PageStep& s) { s.states[0].today_from_us = 5; }));  // no "today" in use
  for (const std::int64_t from : {std::int64_t{0}, std::int64_t{-1}, std::int64_t{1}, kMaxInteger, kMaxInteger + 1})
    EXPECT_EQ(refused_step([from](PageStep& s) {
                s.states[0].usual_today = true;
                s.states[0].today_from_us = from;
              }),
              from < 1 || from > kMaxInteger);

  const auto refused_head = [&](const PageStep& from, auto&& change) {
    PageStep s = from;
    change(*s.head);
    return pack(s).empty();
  };
  PageStep lost = example_step();
  lost.head = PageHead{kNot, 10, std::nullopt, std::nullopt, std::nullopt, false, std::nullopt};
  const PageStep seen = head();
  const auto same = [](PageHead&) {};
  EXPECT_FALSE(refused_head(seen, same));
  EXPECT_FALSE(refused_head(lost, same));
  EXPECT_TRUE(refused_head(seen, [](PageHead& h) { h.state = kOn; }));
  EXPECT_TRUE(refused_head(seen, [](PageHead& h) { h.state = kNot; }));
  EXPECT_TRUE(refused_head(seen, [](PageHead& h) { h.why = 5; }));
  EXPECT_TRUE(refused_head(seen, [](PageHead& h) { h.deg.reset(); }));
  EXPECT_TRUE(refused_head(seen, [](PageHead& h) { h.deg_error.reset(); }));
  EXPECT_TRUE(refused_head(seen, [](PageHead& h) { h.deg_noise.reset(); }));
  EXPECT_FALSE(refused_head(seen, [](PageHead& h) { h.deg_noise = h.deg_error; }));
  EXPECT_TRUE(refused_head(seen, [](PageHead& h) { (*h.deg_noise)[1] = (*h.deg_error)[1] + 0.001; }));  // more than the total
  EXPECT_TRUE(refused_head(seen, [](PageHead& h) { h.side = static_cast<Side>(2); }));
  for (const double bad : {kNan, inf, 1e11}) {
    EXPECT_TRUE(refused_head(seen, [bad](PageHead& h) { (*h.deg)[1] = bad; })) << bad;
    EXPECT_TRUE(refused_head(seen, [bad](PageHead& h) { (*h.deg_error)[1] = bad; })) << bad;
    EXPECT_TRUE(refused_head(seen, [bad](PageHead& h) { (*h.deg_noise)[1] = bad; })) << bad;
  }
  for (const double bad : {0.0, -0.0, -1.0}) {
    EXPECT_TRUE(refused_head(seen, [bad](PageHead& h) { (*h.deg_error)[2] = bad; })) << bad;
    EXPECT_TRUE(refused_head(seen, [bad](PageHead& h) { (*h.deg_noise)[2] = bad; })) << bad;
  }
  EXPECT_TRUE(refused_head(lost, [](PageHead& h) { h.why = 0; }));
  EXPECT_TRUE(refused_head(lost, [](PageHead& h) { h.why = 12; }));
  EXPECT_TRUE(refused_head(lost, [](PageHead& h) { h.deg = {{0.0, 0.0, 0.0}}; }));
  EXPECT_TRUE(refused_head(lost, [](PageHead& h) { h.deg_error = {{1.0, 1.0, 1.0}}; }));
  EXPECT_TRUE(refused_head(lost, [](PageHead& h) { h.deg_noise = {{1.0, 1.0, 1.0}}; }));
  EXPECT_FALSE(refused_head(lost, [](PageHead& h) { h.side = Side::right; }));  // a face lost after a turn
  EXPECT_TRUE(refused_head(lost, [](PageHead& h) { h.side = static_cast<Side>(2); }));

  for (const bool heart : {true, false}) {
    const auto refused_rate = [heart](PageRate r, auto&& change) {
      PageStep s = example_step();
      change(r);
      (heart ? s.body->heart : s.body->breath) = r;
      return pack(s).empty();
    };
    const PageRate rate{kOff, kNone, 124.0, 2.6}, none{kNot, 6, std::nullopt, std::nullopt};
    EXPECT_FALSE(refused_rate(rate, [](PageRate&) {}));
    EXPECT_FALSE(refused_rate(none, [](PageRate&) {}));
    EXPECT_FALSE(refused_rate(PageRate{}, [](PageRate&) {}));
    EXPECT_TRUE(refused_rate(rate, [](PageRate& r) { r.state = kOn; }));
    EXPECT_TRUE(refused_rate(rate, [](PageRate& r) { r.state = kNot; }));
    EXPECT_TRUE(refused_rate(rate, [](PageRate& r) { r.why = 6; }));
    EXPECT_TRUE(refused_rate(rate, [](PageRate& r) { r.rate.reset(); }));
    EXPECT_TRUE(refused_rate(rate, [](PageRate& r) { r.rate_error.reset(); }));
    for (const double bad : {0.0, -0.0, -1.0, kNan, inf, 1e11}) {
      EXPECT_TRUE(refused_rate(rate, [bad](PageRate& r) { r.rate = bad; })) << bad;
      EXPECT_TRUE(refused_rate(rate, [bad](PageRate& r) { r.rate_error = bad; })) << bad;
    }
    EXPECT_TRUE(refused_rate(rate, [](PageRate& r) { r.rate = 0.00004; }));  // it would be written 0.0
    EXPECT_FALSE(refused_rate(rate, [](PageRate& r) { r.rate_error = 0.00004; }));
    EXPECT_TRUE(refused_rate(none, [](PageRate& r) { r.why = 0; }));
    EXPECT_FALSE(refused_rate(none, [](PageRate& r) { r.why = kWhyNoData; }));
    for (const std::uint8_t why : {std::uint8_t{9}, std::uint8_t{10}})  // of a reward: the breath's alone
      EXPECT_EQ(refused_rate(none, [why](PageRate& r) { r.why = why; }), heart);
    EXPECT_TRUE(refused_rate(none, [](PageRate& r) { r.why = 11; }));
    EXPECT_TRUE(refused_rate(none, [](PageRate& r) { r.rate = 0.0; }));
    EXPECT_TRUE(refused_rate(none, [](PageRate& r) { r.rate_error = 1.0; }));
  }

  const auto refused_table = [](auto&& change) {
    PageTable t = example_table();
    change(t);
    return pack(t).empty() && table_id(t) == 0;
  };
  EXPECT_FALSE(refused_table([](PageTable&) {}));
  for (const char* name : {"", "seventeen__bytes_", "a\tb", "a\x7f", "\xff", "\xc0\xaf", "\xed\xa0\x80"})
    EXPECT_TRUE(refused_table([name](PageTable& t) { t.signals[0].name = name; })) << name;
  EXPECT_TRUE(refused_table([](PageTable& t) { t.signals[1].name = t.signals[0].name; }));
  EXPECT_TRUE(refused_table([](PageTable& t) { t.signals.resize(65, {"s", LineKind::none}); }));
  EXPECT_TRUE(refused_table([](PageTable& t) { t.signals[0].line = static_cast<LineKind>(3); }));
  EXPECT_FALSE(refused_table([](PageTable& t) { t.head_still.reset(); }));
  EXPECT_TRUE(refused_table([](PageTable& t) { t.head_still = "another"; }));
  EXPECT_TRUE(refused_table([](PageTable& t) { t.head_still = ""; }));
  EXPECT_TRUE(refused_table([](PageTable& t) { t.cameras[1].role = "face_l"; }));
  EXPECT_TRUE(refused_table([](PageTable& t) { t.cameras[0].floors.pop_back(); }));
  EXPECT_TRUE(refused_table([](PageTable& t) { t.cameras[0].keypoints[1] = "eye_l"; }));
  EXPECT_TRUE(refused_table([](PageTable& t) {
    t.cameras[3].keypoints.clear();
    for (int i = 0; i < 49; ++i) t.cameras[3].keypoints.push_back("k" + std::to_string(i));
    t.cameras[3].floors.resize(49);
  }));
}

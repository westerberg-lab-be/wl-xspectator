// Heartbeats and breaths, live (include/xspectator/body.hpp, docs/contracts/beats-and-breaths.md). That they are Python's
// is tests/test_body.py's; here is what only C++ has: blocks, a card that goes, memory, and what is refused.

#include <gtest/gtest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <functional>
#include <limits>
#include <numbers>
#include <span>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "allocations.hpp"
#include "xspectator/body.hpp"
#include "xspectator/rewards.hpp"

using namespace xspectator;

namespace {

constexpr double kRate = 2000;
constexpr std::int64_t kFrameNs = 500'000;
constexpr double kPeriodS = 0.5;  // of the simulated beats, and three times that for the breaths
constexpr std::size_t kWidth = 7, kCode = 4, kPulse = 1, kBreath = 3;

/// GROUND, PULSE, MIC2, BREATH, BARCODE_RAW, MIC, ACC.
daq::DaqFacts card() {
  daq::DaqFacts f;
  f.name = "test";
  f.rate_hz = kRate;
  f.volts_min = -10;
  f.volts_max = 10;
  f.column = {5, 2, 6, 4, 1, 3};
  f.ground = 0;
  f.delay_ms = 0;
  return f;
}

/// A sensor with no circuit: what it feels is its voltage.
SensorFacts plain() {
  SensorFacts f;
  f.name = "plain";
  f.gain = 1;
  f.delay_ms = 2;
  f.delay_error_ms = 5;
  f.band_low_hz = 0;
  f.band_high_hz = 15;
  f.volts_low = 0.1;
  f.volts_high = 5;
  return f;
}

BodySettings heart() { return {90, 300, 0.2, 1.0, 60, 950, 100, 30, 4}; }
BodySettings breaths() { return {15, 90, 0.75, 0.5, 200, 950, 200, 30, 2}; }

/// Beats of a height of 1 every 0.5 s, breaths of 3 every 1.5 s, and a running code.
std::vector<float> session(double seconds) {
  const auto frames = static_cast<std::size_t>(seconds * kRate);
  std::vector<float> out(frames * kWidth, 0.0f);
  for (std::size_t i = 0; i < frames; ++i) {
    const double t = static_cast<double>(i) / kRate;
    const double beat = std::fmod(t, kPeriodS) - 0.15, turn = 2 * std::numbers::pi * t / (3 * kPeriodS);
    out[i * kWidth + kPulse] = static_cast<float>(2 + std::exp(-beat * beat / (2 * 0.04 * 0.04)));
    out[i * kWidth + kBreath] = static_cast<float>(2 + 1.5 * std::tanh(2 * std::sin(turn)));
    out[i * kWidth + kCode] = std::fmod(t, 1.0) < 0.2 && std::fmod(t, 0.02) < 0.01 ? 5.0f : 0.0f;
  }
  return out;
}

/// The frames from `first` to before `end` of `samples`, as the card gives them.
daq::Block cut(const std::vector<float>& samples, std::uint64_t first, std::uint64_t end) {
  return {0, first, static_cast<std::int64_t>(end - 1) * kFrameNs, static_cast<std::uint32_t>(end - first),
          std::span(samples).subspan(first * kWidth, (end - first) * kWidth)};
}

struct Said {
  std::vector<BodyEvent> events;
  std::vector<BodyChange> changes;
};

void feed(Body& body, const std::vector<float>& samples, std::uint64_t first, std::uint64_t end, std::uint64_t frames, Said& said) {
  for (std::uint64_t at = first; at < end; at += frames) {
    for (const BodyEvent& e : body.block(cut(samples, at, std::min(end, at + frames)))) said.events.push_back(e);
    for (const BodyChange& c : body.changes()) said.changes.push_back(c);
  }
}

std::string refused(const std::function<void()>& make) {
  try {
    make();
  } catch (const SensorError& e) {
    return e.key();
  } catch (const std::invalid_argument& e) {
    const std::string what = e.what();
    return what.substr(0, what.find(':'));
  }
  return "";
}

}  // namespace

TEST(Body, RefusesWhatCannotBeByName) {
  const auto with = [](daq::DaqFacts c, SensorFacts f, BodySettings s, BodySensor sensor = BodySensor::pulse) {
    return refused([&] { Body body(sensor, c, f, s); });
  };
  EXPECT_EQ(with(card(), plain(), heart()), "");
  EXPECT_EQ(with(card(), plain(), breaths(), BodySensor::breath), "");

  daq::DaqFacts c = card();
  c.column = {0, 1, 2, 3};
  c.ground.reset();
  EXPECT_EQ(with(c, plain(), heart()), "channels");
  EXPECT_EQ(with(c, plain(), breaths(), BodySensor::breath), "channels");
  c = card();
  c.rate_hz = 2500;
  EXPECT_EQ(with(c, plain(), heart()), "rate_hz");

  const std::vector<std::pair<std::string, std::function<void(BodySettings&)>>> wrong = {
      {"slowest", [](BodySettings& s) { s.slowest = 0; }},
      {"slowest", [](BodySettings& s) { s.slowest = 0.5; }},
      {"fastest", [](BodySettings& s) { s.fastest = 80; }},
      {"fastest", [](BodySettings& s) { s.fastest = 1001; }},
      {"rise_least", [](BodySettings& s) { s.rise_least = std::numeric_limits<double>::quiet_NaN(); }},
      {"jump", [](BodySettings& s) { s.jump = -1; }},
      {"quiet_ms", [](BodySettings& s) { s.quiet_ms = 0; }},
      {"quiet_ms", [](BodySettings& s) { s.quiet_ms = 201; }},
      {"barcode_quiet_ms", [](BodySettings& s) { s.barcode_quiet_ms = 2001; }},
      {"wait_ms", [](BodySettings& s) { s.wait_ms = std::numeric_limits<double>::infinity(); }},
      {"wait_ms", [](BodySettings& s) { s.wait_ms = 2001; }},
      {"keep_s", [](BodySettings& s) { s.keep_s = -1; }},
      {"keep_s", [](BodySettings& s) { s.keep_s = std::numeric_limits<double>::infinity(); }},
      {"after_break", [](BodySettings& s) { s.after_break = 1; }},
      {"after_break", [](BodySettings& s) { s.after_break = 9; }}};
  for (const auto& [key, change] : wrong) {
    BodySettings s = heart();
    change(s);
    EXPECT_EQ(with(card(), plain(), s), key);
  }

  SensorFacts f = plain();
  f.zeros_hz = {0};
  EXPECT_EQ(with(card(), f, heart()), "band_low_hz");
  f = plain();
  f.band_high_hz = 251;
  EXPECT_EQ(with(card(), f, heart()), "band_high_hz");
}

TEST(Body, TellsEachBeatWithItsTimeAndTheNext) {
  Body body(BodySensor::pulse, card(), plain(), heart());
  EXPECT_EQ(body.why(), BodyWhy::card);  // nothing has come
  EXPECT_FALSE(body.at(0, 0));
  const auto samples = session(20);
  Said said;
  feed(body, samples, 0, 40'000, 40, said);
  EXPECT_EQ(body.why(), BodyWhy::none);
  ASSERT_GT(said.events.size(), 25U);
  for (std::size_t i = 0; i < said.events.size(); ++i) {
    const BodyEvent& e = said.events[i];
    EXPECT_EQ(e.kind, BodyKind::beat);
    EXPECT_EQ(e.number, i);
    if (i > 0) {
      EXPECT_NEAR(static_cast<double>(e.time_ns - said.events[i - 1].time_ns), 5e8, 1e4);
    }
    EXPECT_NEAR(e.period_ms, 500, 0.01);
    EXPECT_NEAR(e.error_ms, 5, 0.1);
    EXPECT_GT(e.found_ns, e.time_ns + 100'000'000);  // the filter's wait
    EXPECT_FALSE(e.by_arrival);
    if (!e.next_ns) {
      EXPECT_TRUE(std::isnan(e.next_error_ms));
    } else {
      EXPECT_NEAR(static_cast<double>(*e.next_ns - e.time_ns), 5e8, 1e4);
    }
  }
  const BodyEvent& last = said.events.back();
  ASSERT_TRUE(last.next_ns);
  ASSERT_EQ(said.changes.size(), 3U);  // the code runs from its first crossing on
  EXPECT_EQ(said.changes[0].why, BodyWhy::no_barcode);
  EXPECT_EQ(said.changes[1].why, BodyWhy::starting);
  EXPECT_EQ(said.changes[2].why, BodyWhy::none);

  const auto half = body.at(0.5, last.time_ns);
  ASSERT_TRUE(half);
  EXPECT_NEAR(static_cast<double>(half->time_ns - last.time_ns), 2.5e8, 1e4);
  const auto same = body.at(0, *last.next_ns);  // after it, not at it
  ASSERT_TRUE(same);
  EXPECT_NEAR(static_cast<double>(same->time_ns - last.time_ns), 1e9, 1e4);
  const auto early = body.at(0.5, std::numeric_limits<std::int64_t>::min());  // never before the last foot
  ASSERT_TRUE(early);
  EXPECT_EQ(early->time_ns, half->time_ns);
  EXPECT_FALSE(body.at(0, std::numeric_limits<std::int64_t>::max()));
  for (const double phase : {-0.1, 1.0, std::numeric_limits<double>::quiet_NaN()}) EXPECT_FALSE(body.at(phase, last.time_ns));
}

TEST(Body, TellsBreathsInTurnEachWithItsOwnDelay) {
  SensorFacts f = plain();
  Body same(BodySensor::breath, card(), f, breaths());
  f.delay_out_ms = 22;
  f.delay_out_error_ms = 40;
  Body own(BodySensor::breath, card(), f, breaths());
  const auto samples = session(40);
  Said a, b;
  feed(same, samples, 0, 80'000, 40, a);
  feed(own, samples, 0, 80'000, 40, b);
  ASSERT_GT(a.events.size(), 20U);
  ASSERT_EQ(a.events.size(), b.events.size());
  for (std::size_t i = 0; i < a.events.size(); ++i) {
    const bool out = a.events[i].kind == BodyKind::breath_out;
    EXPECT_EQ(b.events[i].kind, a.events[i].kind);
    EXPECT_EQ(a.events[i].time_ns - b.events[i].time_ns, out ? 20'000'000 : 0);
    EXPECT_NEAR(b.events[i].error_ms, out ? 40 : 5, 0.5);
    EXPECT_FALSE(a.events[i].one_missed);
    if (i > 0) {
      EXPECT_NE(a.events[i].kind, a.events[i - 1].kind);
    }
  }
}

TEST(Body, SaysTheSameHoweverTheSamplesAreCut) {
  auto samples = session(60);
  for (std::size_t i = 50'000; i < 50'041; ++i) samples[i * kWidth + kPulse] = samples[i * kWidth + kBreath] = -5.0f;
  for (const BodySensor sensor : {BodySensor::pulse, BodySensor::breath}) {
    std::vector<Said> all;
    for (const std::uint64_t frames : {1, 7, 500, 5000, 20'000}) {
      Body body(sensor, card(), plain(), sensor == BodySensor::pulse ? heart() : breaths());
      all.emplace_back();
      feed(body, samples, 0, 30'001, frames, all.back());
      feed(body, samples, 30'333, 120'000, frames, all.back());  // the frames between never came
    }
    EXPECT_GT(all[0].events.size(), 10U);
    EXPECT_GT(all[0].changes.size(), 6U);
    for (const Said& one : all) {
      ASSERT_EQ(one.events.size(), all[0].events.size());
      for (std::size_t i = 0; i < one.events.size(); ++i) {
        BodyEvent a = one.events[i], b = all[0].events[i];
        if (!a.next_ns && !b.next_ns) a.next_error_ms = b.next_error_ms = 0;  // NaN is not equal to itself
        EXPECT_EQ(a, b);
      }
      EXPECT_EQ(one.changes, all[0].changes);
    }
  }
}

TEST(Body, ACardThatGoesIsSaidAndNothingIsCarriedOver) {
  Body body(BodySensor::pulse, card(), plain(), heart());
  const auto samples = session(40);
  Said said;
  feed(body, samples, 0, 30'001, 40, said);
  ASSERT_EQ(body.why(), BodyWhy::none);
  const std::uint64_t sent = said.events.size();
  body.lost();
  EXPECT_EQ(body.why(), BodyWhy::card);
  ASSERT_EQ(body.changes().size(), 1U);
  EXPECT_EQ(body.changes()[0], (BodyChange{BodyWhy::card, 30'000 * kFrameNs}));  // the millisecond that is not whole
  EXPECT_FALSE(body.at(0, 15'000'000'000));
  body.lost();
  EXPECT_TRUE(body.changes().empty());  // it was said

  // It comes back and counts from 0 again, as after `arm`.
  Said after;
  for (std::uint64_t at = 0; at < 40'000; at += 40) {
    daq::Block b = cut(samples, at, at + 40);
    b.arrived_ns += 20'000'000'000;
    for (const BodyEvent& e : body.block(b)) after.events.push_back(e);
    if (at == 0) {
      EXPECT_EQ(body.why(), BodyWhy::starting);
    }
  }
  ASSERT_GT(after.events.size(), 20U);
  EXPECT_EQ(after.events[0].number, sent);  // the count goes on
  EXPECT_GT(after.events[0].time_ns, 20'000'000'000 + 7 * 500'000'000LL);  // eight anew
}

TEST(Body, ACardThatWasLostIsPlacedAnewAlsoWhenItsCountGoesOn) {
  Body body(BodySensor::pulse, card(), plain(), heart());
  const auto samples = session(20);
  Said said;
  feed(body, samples, 0, 30'000, 20, said);
  body.lost();
  daq::Block b = cut(samples, 30'000, 30'020);
  b.arrived_ns += 20'000'000;
  body.block(b);
  ASSERT_EQ(body.changes().size(), 1U);
  EXPECT_EQ(body.changes()[0], (BodyChange{BodyWhy::starting, 30'000 * kFrameNs + 20'000'000}));
}

TEST(Body, OverABreakThatNobodyTimedNothingUsualIsKept) {
  const auto samples = session(40);
  // How long after 20 s the first beat is told, when `gone` frames never came, the card was lost, or its clock ran away just before.
  const auto first_s = [&](std::uint64_t gone, bool lost, std::int64_t later_ns) {
    Body body(BodySensor::pulse, card(), plain(), heart());
    Said said;
    feed(body, samples, 0, 34'000, 20, said);
    for (std::uint64_t at = 34'000; at < 40'000; at += 20) {
      daq::Block b = cut(samples, at, at + 20);
      b.arrived_ns += later_ns;
      body.block(b);
    }
    if (lost) body.lost();
    for (std::uint64_t at = 40'000 + gone; at < 80'000; at += 20) {
      daq::Block b = cut(samples, at, at + 20);
      b.arrived_ns += later_ns;
      for (const BodyEvent& e : body.block(b))
        if (e.time_ns > 20'000'000'000) return static_cast<double>(e.time_ns - 20'000'000'000) / 1e9;
    }
    return 99.0;
  };
  EXPECT_LT(first_s(200, false, 0), 2.6);
  EXPECT_GT(first_s(0, true, 0), 3.5);
  EXPECT_LT(first_s(200, false, 20'000'000), 2.6);  // it was believed again for two seconds before the break
}

TEST(Body, ABlockItCannotTakeIsLost) {
  const auto samples = session(20);
  for (const bool cut_short : {true, false}) {
    Body body(BodySensor::pulse, card(), plain(), heart());
    Said said;
    feed(body, samples, 0, 19'000, 40, said);
    ASSERT_EQ(body.why(), BodyWhy::none);
    daq::Block bad = cut(samples, 19'000, 19'040);
    std::vector<float> long_one;
    if (cut_short) {
      bad.samples = bad.samples.first(bad.samples.size() - 1);
    } else {
      bad.frames = 2 * kBodyBlockMostMs + 1;
      long_one.assign(bad.frames * kWidth, 2.0f);
      bad.samples = long_one;
    }
    EXPECT_TRUE(body.block(bad).empty());
    EXPECT_EQ(body.why(), BodyWhy::card);
    body.block(cut(samples, 19'040, 19'080));
    EXPECT_EQ(body.why(), BodyWhy::starting);
  }
}

TEST(Body, ACountThatNoLongerFitsTheProgramsClockIsNotMeasuredForASecond) {
  // From 20 s on every block comes 20 ms later: samples lost that the card did not count.
  Body body(BodySensor::pulse, card(), plain(), heart());
  const auto samples = session(40);
  Said said;
  feed(body, samples, 0, 40'000, 20, said);
  ASSERT_EQ(body.why(), BodyWhy::none);
  const std::size_t before = said.changes.size();
  std::vector<BodyEvent> after;
  for (std::uint64_t at = 40'000; at < 80'000; at += 20) {
    daq::Block b = cut(samples, at, at + 20);
    b.arrived_ns += 20'000'000;
    for (const BodyEvent& e : body.block(b)) after.push_back(e);
    for (const BodyChange& c : body.changes()) said.changes.push_back(c);
    if (body.why() != BodyWhy::none) {
      EXPECT_FALSE(body.at(0, b.arrived_ns));
    }
  }
  ASSERT_EQ(said.changes.size(), before + 2);
  EXPECT_EQ(said.changes[before].why, BodyWhy::starting);
  EXPECT_NEAR(static_cast<double>(said.changes[before].time_ns), 21.0e9, 0.05e9);
  EXPECT_EQ(said.changes[before + 1].why, BodyWhy::none);
  EXPECT_NEAR(static_cast<double>(said.changes[before + 1].time_ns), 22.2e9, 0.3e9);
  const std::int64_t beat = said.events.back().time_ns;
  for (const BodyEvent& e : after) {
    if (e.found_ns < said.changes[before + 1].time_ns) continue;
    EXPECT_NEAR(static_cast<double>((e.time_ns - beat) % 500'000'000), 20e6, 1e4);  // right again, 20 ms later
  }
  EXPECT_GT(after.size(), 30U);
}

TEST(Body, AfterTheClockWasMendedTheNextBreathIsForetoldByTheNewTimes) {
  // Every block 300 ms later for good, from each quarter of a breath: whichever kind is told first after it.
  // Breaths of 3 s, so that in the second in which the clock is not believed there may be no breath in.
  auto samples = session(100);
  for (std::size_t i = 0; i < samples.size() / kWidth; ++i)
    samples[i * kWidth + kBreath] =
        static_cast<float>(2 + 1.5 * std::tanh(2 * std::sin(2 * std::numbers::pi * static_cast<double>(i) / kRate / 3)));
  for (std::uint64_t from = 120'000; from < 126'000; from += 500) {
    Body body(BodySensor::breath, card(), plain(), breaths());
    Said said;
    feed(body, samples, 0, from, 20, said);
    std::int64_t in_ns = 0;
    for (const BodyEvent& e : said.events)
      if (e.kind == BodyKind::breath_in) in_ns = e.time_ns;
    std::size_t asked = 0;
    for (std::uint64_t at = from; at < 200'000; at += 20) {
      daq::Block b = cut(samples, at, at + 20);
      b.arrived_ns += 300'000'000;
      body.block(b);
      if (at < from + 2'000) continue;  // not noticed yet
      if (const auto next = body.at(0, b.arrived_ns)) {
        ++asked;
        const double off = std::remainder(static_cast<double>(next->time_ns - 300'000'000 - in_ns), 3e9);
        ASSERT_NEAR(off, 0, 2e6) << "asked at " << b.arrived_ns << ", from " << from;
      }
    }
    EXPECT_GT(asked, 1000U);
  }
}

TEST(Body, AProgramsClockThatIsSetBackIsFollowed) {
  constexpr std::int64_t kBack = 60'000'000'000;
  const auto samples = session(80);
  for (const std::uint64_t frames : {20U, 33U, 8000U}) {  // also a clock set within a millisecond of samples
    for (const bool lost : {false, true}) {
      Body body(BodySensor::pulse, card(), plain(), heart());
      Said said;
      const std::uint64_t set = 40'000 / frames * frames;
      feed(body, samples, 0, set, frames, said);
      ASSERT_EQ(body.why(), BodyWhy::none);
      if (lost) body.lost();
      const std::int64_t beat = said.events.back().time_ns, set_ns = static_cast<std::int64_t>(set) * kFrameNs - kBack;
      std::int64_t last = set_ns;
      std::size_t told = 0, changes = 0;
      for (std::uint64_t at = set; at + frames <= 120'000; at += frames) {
        daq::Block b = cut(samples, at, at + frames);
        b.arrived_ns -= kBack;
        for (const BodyEvent& e : body.block(b)) {
          ++told;
          EXPECT_NEAR(std::remainder(static_cast<double>(e.time_ns + kBack - beat), 5e8), 0, 1e4);
          EXPECT_GT(e.found_ns, e.time_ns);
          EXPECT_LT(e.found_ns, e.time_ns + 400'000'000);
          EXPECT_GE(e.found_ns, last);  // within the stretch they do not go back
          last = e.found_ns;
          ASSERT_TRUE(e.next_ns || (lost && told < 12));
          if (e.next_ns) {
            EXPECT_LT(*e.next_ns, e.found_ns + 510'000'000);
          }
        }
        std::int64_t since = set_ns;
        for (const BodyChange& c : body.changes()) {
          ++changes;
          EXPECT_GE(c.time_ns, since);
          EXPECT_LE(c.time_ns, b.arrived_ns);
          since = c.time_ns;
        }
      }
      EXPECT_GT(told, 60U);
      EXPECT_EQ(changes, 2U);  // starting, and none
      const std::int64_t end = 120'000 / frames * frames * kFrameNs - kBack;
      EXPECT_TRUE(body.at(0, end));
      EXPECT_FALSE(body.at(0, end + 700'000'000));  // a card that stops is seen
    }
  }
}

TEST(Body, AClockSetBackWithinAMillisecondGivesThatMillisecondTheNewTime) {
  constexpr std::int64_t kBack = 60'000'000'000;
  constexpr std::uint64_t kSet = 40'029;  // 33 x 1213, odd: the millisecond's first sample came before the step, its second after
  auto samples = session(30);
  samples[kSet * kWidth + kPulse] = -5.0f;  // and that second one says "not measured"
  Body body(BodySensor::pulse, card(), plain(), heart());
  Said said;
  feed(body, samples, 0, kSet, 33, said);
  ASSERT_EQ(body.why(), BodyWhy::none);
  daq::Block b = cut(samples, kSet, kSet + 33);
  b.arrived_ns -= kBack;
  body.block(b);
  bool sentinel = false;
  for (const BodyChange& c : body.changes()) {
    sentinel = sentinel || c.why == BodyWhy::sentinel;
    EXPECT_NEAR(static_cast<double>(c.time_ns), static_cast<double>(static_cast<std::int64_t>(kSet) * kFrameNs - kBack), 2e6);
  }
  EXPECT_TRUE(sentinel);
}

TEST(Body, NothingOfAMillisecondCutShortGoesIntoTheNext) {
  auto samples = session(30);
  samples[40'000 * kWidth + kPulse] = samples[40'000 * kWidth + kBreath] = -5.0f;  // its first half: not measured, and juice
  for (const bool pulse : {true, false}) {
    Body body(pulse ? BodySensor::pulse : BodySensor::breath, card(), plain(), pulse ? heart() : breaths());
    Said said;
    feed(body, samples, 0, 40'000, 40, said);
    if (!pulse) {
      ASSERT_TRUE(body.reward(Probe::wet, 40'000 * kFrameNs));
    }
    body.block(cut(samples, 40'000, 40'001));  // and the second half never came, nor what follows
    if (!pulse) {
      ASSERT_TRUE(body.reward(Probe::dry, 40'002 * kFrameNs));
    }
    body.block(cut(samples, 40'040, 40'042));
    ASSERT_EQ(body.changes().size(), 2U);
    EXPECT_EQ(body.changes()[0], (BodyChange{BodyWhy::card, 40'000 * kFrameNs}));
    EXPECT_EQ(body.changes()[1], (BodyChange{BodyWhy::starting, 40'040 * kFrameNs}));
  }
}

// ---- Juice on the breath probe ----

TEST(Body, ThePulseTakesNoRewards) {
  Body pulse(BodySensor::pulse, card(), plain(), heart()), breath(BodySensor::breath, card(), plain(), breaths());
  EXPECT_FALSE(pulse.reward(Probe::wet, 0));
  EXPECT_FALSE(breath.reward(static_cast<Probe>(3), 0));
  Said a, b;
  const auto samples = session(20);
  feed(pulse, samples, 0, 40'000, 40, a);
  feed(breath, samples, 0, 40'000, 40, b);
  EXPECT_EQ(pulse.why(), BodyWhy::none);
  EXPECT_EQ(breath.why(), BodyWhy::none);
  EXPECT_TRUE(breath.reward(Probe::wet, 0));
}

TEST(Body, JuiceIsAGapFromAnyPlaceInABlockToAnyOther) {
  const auto samples = session(24);
  constexpr std::uint64_t kFrom = 40'000;
  for (const std::uint64_t frames : {1U, 7U, 40U}) {
    for (std::uint64_t place = 0; place < 40; place += frames == 1 ? 7 : 1) {
      for (const auto& [probe, why] : {std::pair{Probe::wet, BodyWhy::reward}, std::pair{Probe::unknown, BodyWhy::rewards_unknown}}) {
        Body body(BodySensor::breath, card(), plain(), breaths());
        Said said;
        const std::uint64_t whole = kFrom / frames * frames;
        feed(body, samples, 0, whole, 500 * frames, said);
        ASSERT_EQ(body.why(), BodyWhy::none);
        said.changes.clear();
        const std::uint64_t wet = kFrom + place, dry = kFrom + 1'000 + place;  // the first samples of each
        ASSERT_TRUE(body.reward(probe, static_cast<std::int64_t>(wet) * kFrameNs));
        ASSERT_TRUE(body.reward(Probe::dry, static_cast<std::int64_t>(dry) * kFrameNs - 1));  // not a sample's own time
        feed(body, samples, whole, whole + 42 * 40, frames, said);
        ASSERT_EQ(said.changes.size(), 2U) << frames << ", " << place;
        // The millisecond is two samples: the first with a wet one, the first with none
        EXPECT_EQ(said.changes[0], (BodyChange{why, static_cast<std::int64_t>(wet / 2 * 2) * kFrameNs}));
        EXPECT_EQ(said.changes[1], (BodyChange{BodyWhy::starting, static_cast<std::int64_t>((dry + 1) / 2 * 2) * kFrameNs}));
      }
    }
  }
}

TEST(Body, JuiceToldLateBeginsWithTheNextSampleAndNothingIsForetold) {
  Body body(BodySensor::breath, card(), plain(), breaths());
  const auto samples = session(60);
  Said said;
  feed(body, samples, 0, 80'000, 40, said);
  ASSERT_TRUE(body.at(0, 80'000 * kFrameNs));
  const std::size_t before = said.changes.size();
  ASSERT_TRUE(body.reward(Probe::wet, 79'000 * kFrameNs));
  EXPECT_EQ(body.why(), BodyWhy::none);  // it is a sample that says so
  feed(body, samples, 80'000, 80'040, 40, said);
  EXPECT_FALSE(body.at(0, 80'000 * kFrameNs));
  ASSERT_EQ(said.changes.size(), before + 1);
  EXPECT_EQ(said.changes.back(), (BodyChange{BodyWhy::reward, 80'000 * kFrameNs}));
  // Told again it is nothing new; what is told later replaces what was to come.
  ASSERT_TRUE(body.reward(Probe::wet, 79'000 * kFrameNs));
  ASSERT_TRUE(body.reward(Probe::dry, 82'000 * kFrameNs));
  ASSERT_TRUE(body.reward(Probe::unknown, 81'000 * kFrameNs));
  ASSERT_TRUE(body.reward(Probe::dry, 84'000 * kFrameNs));
  feed(body, samples, 80'040, 90'000, 40, said);
  ASSERT_GE(said.changes.size(), before + 3);
  EXPECT_EQ(said.changes[before + 1], (BodyChange{BodyWhy::rewards_unknown, 81'000 * kFrameNs}));
  EXPECT_EQ(said.changes[before + 2], (BodyChange{BodyWhy::starting, 84'000 * kFrameNs}));
}

TEST(Body, MoreIsToldThanIsKeptAndNoJuiceIsLeftOut) {
  Body body(BodySensor::breath, card(), plain(), breaths());
  const auto samples = session(24);
  Said said;
  feed(body, samples, 0, 40'000, 40, said);
  said.changes.clear();
  for (std::int64_t i = 0; i < 20; ++i) {  // wet and dry by turns, 10 ms each, all told before one block
    ASSERT_TRUE(body.reward(i % 2 ? Probe::dry : Probe::wet, (40'000 + 20 * i) * kFrameNs));
  }
  feed(body, samples, 40'000, 42'000, 2'000, said);
  ASSERT_GE(said.changes.size(), 2U);
  EXPECT_EQ(said.changes.front(), (BodyChange{BodyWhy::reward, 40'000 * kFrameNs}));
  EXPECT_EQ(said.changes.back(), (BodyChange{BodyWhy::starting, 40'380 * kFrameNs}));
  for (std::int64_t i = 0; i < 20; i += 2) {  // each wet one lies whole in one that was said
    const std::int64_t from = (40'000 + 20 * i) * kFrameNs, to = from + 20 * kFrameNs;
    bool whole = false;
    for (std::size_t k = 0; k + 1 < said.changes.size(); ++k)
      whole = whole || (said.changes[k].why == BodyWhy::reward && said.changes[k].time_ns <= from && said.changes[k + 1].time_ns >= to);
    EXPECT_TRUE(whole) << i;
  }
}

TEST(Body, AsManyChangesAsAreKeptAllHoldInTheirOrder) {
  Body body(BodySensor::breath, card(), plain(), breaths());
  const auto samples = session(24);
  Said said;
  feed(body, samples, 0, 40'000, 40, said);
  said.changes.clear();
  constexpr auto kMost = static_cast<std::int64_t>(Body::kToldMost);
  for (std::int64_t i = 0; i < kMost; ++i) {
    ASSERT_TRUE(body.reward(i % 2 ? Probe::dry : Probe::wet, (40'100 + 20 * i) * kFrameNs));
  }
  feed(body, samples, 40'000, 42'000, 2'000, said);
  ASSERT_EQ(said.changes.size(), Body::kToldMost);
  for (std::int64_t i = 0; i < kMost; ++i)
    EXPECT_EQ(said.changes[static_cast<std::size_t>(i)], (BodyChange{i % 2 ? BodyWhy::starting : BodyWhy::reward, (40'100 + 20 * i) * kFrameNs}));
}

namespace {

/// The breaths of 60 s and a reward at 30.1 s whose juice, a dose at 30.15 s, is dry at 32.15 s, told by a `Rewards`. The samples from
/// 30 s on come as one block of `long_ms`, or, held up, in the usual blocks of 20 ms that all arrive `long_ms` later.
Said a_reward(std::int64_t long_ms, bool held_up) {
  constexpr std::int64_t kMs = 1'000'000, kLongFrom = 30'000 * kMs, kBegin = 30'100 * kMs;
  const bodymsg::LabTime lab{0, 1'000'000 * kMs, 0, true};
  rewardmsg::Message first, begin, end;
  first.run = begin.run = end.run = 1;
  begin.state = rewardmsg::State::begins;
  end.state = rewardmsg::State::ended;
  begin.sequence = begin.reward = end.reward = 1;
  end.sequence = 2;
  begin.asked = end.asked = end.given = 1;
  end.lab_ns = end.last_dose_lab_ns = lab.lab_ns + kBegin + 50 * kMs;
  end.lab_error_ns = 0;
  std::vector<std::pair<std::int64_t, rewardmsg::Message>> in;
  for (std::int64_t s = 0; s <= 30; ++s) in.emplace_back(1000 * s * kMs, first);
  in.emplace_back(kBegin, begin);
  for (std::int64_t s = 0; s < 29; ++s) in.emplace_back(kBegin + (150 + 1000 * s) * kMs, end);

  const auto samples = session(60);
  Body body(BodySensor::breath, card(), plain(), breaths());
  Rewards rewards({2000, 6000, 50'000});
  const auto tell = [&](const Rewards::Now& now) { EXPECT_TRUE(body.reward(now.probe, now.since_ns)); };
  Said said;
  std::size_t next = 0;
  for (std::uint64_t at = 0; at < 120'000;) {
    const bool longer = !held_up && at == 60'000;
    const std::uint64_t to = at + (longer ? static_cast<std::uint64_t>(2 * long_ms) : 40);
    daq::Block block = cut(samples, at, to);
    if (held_up && at >= 60'000) block.arrived_ns = std::max(block.arrived_ns, kLongFrom + long_ms * kMs);
    for (; next < in.size() && in[next].first <= block.arrived_ns; ++next) rewards.message(in[next].second, in[next].first, lab, tell);
    tell(rewards.at(block.arrived_ns));
    for (const BodyEvent& e : body.block(block)) said.events.push_back(e);
    for (const BodyChange& c : body.changes())
      if (c.time_ns >= kLongFrom) said.changes.push_back(c);
    at = to;
  }
  return said;
}

std::size_t told_while_wet(const Said& said) {
  return static_cast<std::size_t>(std::count_if(said.events.begin(), said.events.end(), [](const BodyEvent& e) {
    return e.found_ns >= 30'100'000'000 && e.found_ns < 32'150'000'000;
  }));
}

}  // namespace

TEST(Body, AWetStretchIsTheSameHoweverLongTheBlockItLiesIn) {
  for (const std::int64_t long_ms : {20, 2500, 10'000}) {
    const Said said = a_reward(long_ms, false);
    ASSERT_GE(said.changes.size(), 2U) << long_ms;
    EXPECT_EQ(said.changes[0], (BodyChange{BodyWhy::reward, 30'100'000'000})) << long_ms;
    EXPECT_EQ(said.changes[1], (BodyChange{BodyWhy::starting, 32'150'000'000})) << long_ms;
    EXPECT_EQ(told_while_wet(said), 0U) << long_ms;
    EXPECT_GT(said.events.size(), 40U) << long_ms;
  }
}

TEST(Body, AWetStretchInBlocksThatWereHeldUpIsTold) {
  for (const std::int64_t late_ms : {1000, 2500, 4000}) {
    const Said said = a_reward(late_ms, true);
    ASSERT_GE(said.changes.size(), 2U) << late_ms;
    EXPECT_EQ(said.changes[0].why, BodyWhy::reward) << late_ms;
    EXPECT_NEAR(static_cast<double>(said.changes[0].time_ns), 30.1e9, 1e5) << late_ms;  // the drift allowed for the card's clock is in it
    EXPECT_GE(said.changes[1].time_ns, 32'150'000'000) << late_ms;  // later where the card's clock was believed anew in it
    EXPECT_EQ(told_while_wet(said), 0U) << late_ms;
    EXPECT_GT(said.events.size(), 40U) << late_ms;
  }
}

TEST(Body, WithoutTheCardsDelayTheTimesAreArrivals) {
  daq::DaqFacts c = card();
  c.delay_ms.reset();
  Body body(BodySensor::pulse, c, plain(), heart());
  Said said;
  feed(body, session(20), 0, 40'000, 40, said);
  ASSERT_FALSE(said.events.empty());
  for (const BodyEvent& e : said.events) EXPECT_TRUE(e.by_arrival);
}

TEST(Body, AllocatesNothingAfterItsStart) {
  auto samples = session(60);
  for (std::size_t i = 60'000; i < 70'000; ++i) samples[i * kWidth + kPulse] = samples[i * kWidth + kBreath] = 2.0f;  // flat
  for (std::size_t i = 100'000; i < 100'400; ++i) samples[i * kWidth + kPulse] = samples[i * kWidth + kBreath] = 4.9f;
  Body pulse(BodySensor::pulse, card(), plain(), heart()), breath(BodySensor::breath, card(), plain(), breaths());
  std::size_t events = 0, answers = 0;
  std::vector<bool> said(8, false);
  {
    CountAllocations counted;
    for (std::uint64_t at = 0; at < 120'000; at += 500) {
      if (at == 40'000) continue;  // a block that never came
      if (at == 41'000) {
        pulse.lost();
        breath.lost();
      }
      for (Body* body : {&pulse, &breath}) {
        events += body->block(cut(samples, at, at + 500)).size();
        for (const BodyChange& c : body->changes()) said[static_cast<std::size_t>(c.why)] = true;
        answers += body->at(0.5, static_cast<std::int64_t>(at) * kFrameNs) ? 1 : 0;
      }
    }
    EXPECT_EQ(counted.count(), 0U);
  }
  EXPECT_GT(events, 40U);
  EXPECT_GT(answers, 10U);
  for (const BodyWhy why : {BodyWhy::none, BodyWhy::card, BodyWhy::flat, BodyWhy::unsteady, BodyWhy::starting}) {
    EXPECT_TRUE(said[static_cast<std::size_t>(why)]) << static_cast<int>(why);
  }
}

// The rates of the page message's body (include/xspectator/rates.hpp). That they are Python's is tests/test_rates.py's; here
// is each rule by hand, and that nothing allocates.

#include <gtest/gtest.h>

#include <cmath>
#include <cstdint>
#include <utility>

#include "allocations.hpp"
#include "xspectator/rates.hpp"

using namespace xspectator;

namespace {

constexpr std::int64_t kMs = 1'000'000;

/// An event whose foot is at `ms`, found 150 ms later with the last sample of its millisecond.
BodyEvent foot_at(std::int64_t ms, BodyKind kind = BodyKind::beat, bool one_missed = false) {
  BodyEvent e;
  e.kind = kind;
  e.time_ns = ms * kMs + kMs / 2;
  e.found_ns = e.time_ns + 150 * kMs;
  e.period_ms = 77;  // the finder's own, which may hold intervals of before a break: not used
  e.error_ms = 5;
  e.one_missed = one_missed;
  return e;
}

BodyChange said_at(std::int64_t ms, BodyWhy why) { return {why, ms * kMs}; }

void expect_rate(const Rates& rates, double rate) {
  const page::PageRate now = rates.now();
  EXPECT_EQ(now.state, 0);
  EXPECT_EQ(now.why, 0);
  ASSERT_TRUE(now.rate && now.rate_error);
  EXPECT_DOUBLE_EQ(*now.rate, rate);
}

void expect_none(const Rates& rates, BodyWhy why) {
  const page::PageRate now = rates.now();
  EXPECT_EQ(now.state, 2);
  EXPECT_EQ(now.why, static_cast<std::uint8_t>(why));
  EXPECT_FALSE(now.rate || now.rate_error);
}

/// Measured from 100 ms on, a beat each 500: the last is at 1500.
Rates measured() {
  Rates rates;
  rates.change(said_at(100, BodyWhy::none));
  for (const std::int64_t ms : {0, 500, 1000, 1500}) rates.event(foot_at(ms));
  return rates;
}

}  // namespace

TEST(Rates, StartsAsTheCardThatHasNotCome) { expect_none(Rates{}, BodyWhy::card); }

TEST(Rates, TheRateIsTheMedianOfTheLastFiveIntervals) {
  Rates rates;
  rates.change(said_at(100, BodyWhy::none));
  std::int64_t at = 0;
  rates.event(foot_at(at));
  const auto after = [&](std::int64_t ms) { rates.event(foot_at(at += ms)); };
  for (const std::int64_t ms : {400, 1000}) {  // two intervals: one of them may be a missed beat's
    after(ms);
    expect_none(rates, BodyWhy::starting);
  }
  after(500);
  expect_rate(rates, 120);  // of 400, 500, 1000: the missed beat is forgiven
  EXPECT_NEAR(*rates.now().rate_error, 120 * std::sqrt(2.0) * 5 / 500, 1e-12);
  after(600);
  expect_rate(rates, 60000.0 / 550);  // four: the mean of the middle two
  after(300);
  expect_rate(rates, 120);
  after(300);  // the 400 is gone: 300, 300, 500, 600, 1000
  expect_rate(rates, 120);
  after(300);  // and the 1000
  expect_rate(rates, 200);
}

TEST(Rates, ABreathNeedsOneIntervalAndABreathOutGivesNone) {
  Rates rates;
  rates.change(said_at(100, BodyWhy::none));
  rates.event(foot_at(0, BodyKind::breath_in));
  rates.event(foot_at(700, BodyKind::breath_out));
  expect_none(rates, BodyWhy::starting);
  rates.event(foot_at(2000, BodyKind::breath_in));
  expect_rate(rates, 30);
  rates.event(foot_at(2500, BodyKind::breath_out));
  expect_rate(rates, 30);
}

TEST(Rates, AnIntervalWithABreathInMissedInItDoesNotCount) {
  Rates rates;
  rates.change(said_at(100, BodyWhy::none));
  rates.event(foot_at(0, BodyKind::breath_in));
  rates.event(foot_at(700, BodyKind::breath_out));
  rates.event(foot_at(2700, BodyKind::breath_out, true));  // the breath in at 2000 was missed
  rates.event(foot_at(4000, BodyKind::breath_in));
  expect_none(rates, BodyWhy::starting);
  // One missed on a breath in is a breath out: from breath in to breath in is whole.
  rates.event(foot_at(6000, BodyKind::breath_in, true));
  expect_rate(rates, 30);
}

// The review's case: 30 breaths a minute before a break and 50 after it.
TEST(Rates, NoIntervalOfBeforeABreakCounts) {
  Rates rates;
  rates.change(said_at(100, BodyWhy::none));
  for (const std::int64_t ms : {0, 2000, 4000, 6000}) rates.event(foot_at(ms, BodyKind::breath_in));
  expect_rate(rates, 30);
  rates.change(said_at(8000, BodyWhy::sentinel));
  rates.change(said_at(9000, BodyWhy::none));
  rates.event(foot_at(9000, BodyKind::breath_in));
  expect_none(rates, BodyWhy::starting);  // nor the one across it
  rates.event(foot_at(10200, BodyKind::breath_in));
  expect_rate(rates, 50);
  // A breath in missed before the break says nothing of what comes after it.
  rates.event(foot_at(11000, BodyKind::breath_out, true));
  rates.change(said_at(12000, BodyWhy::unsteady));
  rates.change(said_at(13000, BodyWhy::none));
  rates.event(foot_at(13000, BodyKind::breath_in));
  rates.event(foot_at(15000, BodyKind::breath_in));
  expect_rate(rates, 30);
}

TEST(Rates, EveryReasonTakesItAwayAtOnce) {
  for (const BodyWhy why : {BodyWhy::card, BodyWhy::sentinel, BodyWhy::no_barcode, BodyWhy::flat, BodyWhy::clipped,
                            BodyWhy::unsteady, BodyWhy::starting, BodyWhy::reward, BodyWhy::rewards_unknown}) {
    Rates rates = measured();
    expect_rate(rates, 120);
    rates.change(said_at(1700, why));
    expect_none(rates, why);
    rates.event(foot_at(2000));  // not while that holds
    expect_none(rates, why);
    rates.change(said_at(2300, BodyWhy::none));
    for (const std::int64_t ms : {2400, 2800, 3200}) {
      rates.event(foot_at(ms));
      expect_none(rates, BodyWhy::starting);
    }
    rates.event(foot_at(3600));
    expect_rate(rates, 150);
  }
}

TEST(Rates, AnEventWhoseMillisecondEndedTheMeasuringGivesNone) {
  Rates rates;
  rates.change(said_at(100, BodyWhy::none));
  rates.change(said_at(100, BodyWhy::unsteady));
  for (const std::int64_t ms : {0, 500, 1000, 1500}) rates.event(foot_at(ms));
  expect_none(rates, BodyWhy::unsteady);
}

TEST(Rates, OfOneBlockTheEventsOfBeforeTheBreakGiveNone) {
  Rates rates = measured();
  for (const auto& [ms, why] : {std::pair{2700, BodyWhy::unsteady}, {2900, BodyWhy::starting}, {4150, BodyWhy::none}})
    rates.change(said_at(ms, why));
  for (const std::int64_t ms : {2000, 2500, 4000, 4400, 4800}) rates.event(foot_at(ms));
  expect_none(rates, BodyWhy::starting);  // two intervals since: those of before do not make it enough
  rates.event(foot_at(5200));
  expect_rate(rates, 150);
}

TEST(Rates, AClockSetBackMakesNoInterval) {
  Rates breath;
  breath.change(said_at(5000, BodyWhy::none));
  breath.event(foot_at(5000, BodyKind::breath_in));
  breath.event(foot_at(3000, BodyKind::breath_in));  // found later, by a clock that was set back
  breath.event(foot_at(3000, BodyKind::breath_in));  // and none of no length
  expect_none(breath, BodyWhy::starting);
  breath.event(foot_at(5000, BodyKind::breath_in));
  expect_rate(breath, 30);
}

TEST(Rates, TheEventsBeforeTheChangesIsTheWrongOrder) {
  Rates rates;
  for (const std::int64_t ms : {0, 500, 1000, 1500}) rates.event(foot_at(ms));
  rates.change(said_at(100, BodyWhy::none));
  expect_none(rates, BodyWhy::starting);
}

TEST(Rates, NothingAllocates) {
  Rates rates;
  double sum = 0;
  std::size_t asked = 1;
  {
    const CountAllocations counting;
    for (int i = 0; i < 1000; ++i) {
      if (i % 10 == 0) rates.change(said_at(i * 500, BodyWhy::flat));
      if (i % 10 == 3) rates.change(said_at(i * 500, BodyWhy::none));
      rates.event(foot_at(i * 500));
      sum += rates.now().rate.value_or(0);
    }
    asked = allocations();
  }
  EXPECT_EQ(asked, 0U);
  EXPECT_DOUBLE_EQ(sum, 400 * 120.0);
}

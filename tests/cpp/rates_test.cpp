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

BodyEvent found_at(std::int64_t ms, float period_ms, BodyKind kind = BodyKind::beat, float error_ms = 5) {
  BodyEvent e;
  e.kind = kind;
  e.found_ns = ms * kMs + kMs / 2;  // the last sample of its millisecond
  e.time_ns = e.found_ns - 150 * kMs;
  e.period_ms = period_ms;
  e.error_ms = error_ms;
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

Rates measured() {
  Rates rates;
  rates.change(said_at(100, BodyWhy::none));
  rates.event(found_at(100, 500));
  return rates;
}

}  // namespace

TEST(Rates, StartsAsTheCardThatHasNotCome) { expect_none(Rates{}, BodyWhy::card); }

TEST(Rates, TheRateAndItsErrorAreTheNewestEvents) {
  Rates rates = measured();
  expect_rate(rates, 120);
  EXPECT_NEAR(*rates.now().rate_error, 120 * std::sqrt(2.0) * 5 / 500, 1e-12);
  rates.event(found_at(600, 400));
  expect_rate(rates, 150);
}

TEST(Rates, ABreathOutGivesNone) {
  Rates rates;
  rates.change(said_at(100, BodyWhy::none));
  rates.event(found_at(100, 1000, BodyKind::breath_out));
  expect_none(rates, BodyWhy::starting);
  rates.event(found_at(900, 2000, BodyKind::breath_in));
  expect_rate(rates, 30);
  rates.event(found_at(1700, 1000, BodyKind::breath_out));
  expect_rate(rates, 30);
}

TEST(Rates, EveryReasonTakesItAwayAtOnce) {
  for (const BodyWhy why : {BodyWhy::card, BodyWhy::sentinel, BodyWhy::no_barcode, BodyWhy::flat, BodyWhy::clipped,
                            BodyWhy::unsteady, BodyWhy::starting}) {
    Rates rates = measured();
    rates.change(said_at(700, why));
    expect_none(rates, why);
    rates.event(found_at(800, 500));  // not while that holds
    expect_none(rates, why);
    rates.change(said_at(900, BodyWhy::none));
    expect_none(rates, BodyWhy::starting);  // until an event of its own
    rates.event(found_at(900, 400));
    expect_rate(rates, 150);
  }
}

TEST(Rates, AnEventWhoseMillisecondEndedTheMeasuringGivesNone) {
  Rates rates;
  rates.change(said_at(100, BodyWhy::none));
  rates.change(said_at(100, BodyWhy::unsteady));
  rates.event(found_at(100, 500));
  expect_none(rates, BodyWhy::unsteady);
}

TEST(Rates, OfOneBlockTheEventsOfBeforeTheBreakGiveNone) {
  Rates rates = measured();
  for (const auto& [ms, why] : {std::pair{700, BodyWhy::unsteady}, {900, BodyWhy::starting}, {2000, BodyWhy::none}})
    rates.change(said_at(ms, why));
  rates.event(found_at(600, 500));
  expect_none(rates, BodyWhy::starting);
  rates.event(found_at(2000, 400));
  expect_rate(rates, 150);
}

TEST(Rates, AClockSetBackHoldsNoRateUp) {
  Rates rates = measured();
  rates.event(found_at(50, 400));  // found later, by a clock that was set back
  expect_rate(rates, 150);
  Rates breath;
  breath.change(said_at(100, BodyWhy::none));
  breath.event(found_at(100, 2000, BodyKind::breath_out));
  breath.event(found_at(50, 2000, BodyKind::breath_in));
  expect_rate(breath, 30);
}

TEST(Rates, TheEventsBeforeTheChangesIsTheWrongOrder) {
  Rates rates;
  rates.event(found_at(100, 500));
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
      if (i % 10 == 0) rates.change(said_at(i, BodyWhy::flat));
      if (i % 10 == 3) rates.change(said_at(i, BodyWhy::none));
      rates.event(found_at(i, 500));
      sum += rates.now().rate.value_or(0);
    }
    asked = allocations();
  }
  EXPECT_EQ(asked, 0U);
  EXPECT_DOUBLE_EQ(sum, 700 * 120.0);
}

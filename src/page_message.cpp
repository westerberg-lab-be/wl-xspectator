#include "xspectator/page_message.hpp"

#include <algorithm>
#include <charconv>
#include <cmath>
#include <string_view>

#include <nlohmann/json.hpp>

#include "xspectator/body.hpp"
#include "xspectator/crc32.hpp"

// The JSON is written here by hand, key by key: the numbers' form is the contract's, not a library's. Built with
// -ffp-contract=off (CMakeLists.txt): a fused multiply and add would round some numbers otherwise than Python does.

namespace xspectator::page {

namespace {

constexpr auto kOff = static_cast<std::uint8_t>(message::State::off);
constexpr auto kOn = static_cast<std::uint8_t>(message::State::on);
constexpr auto kNotMeasured = static_cast<std::uint8_t>(message::State::not_measured);

/// Appends to `out`; `ok` turns false at the first thing that breaks a rule, and stays so.
struct Writer {
  std::string out;
  bool ok = true;

  void require(bool rule) { ok = ok && rule; }
  void raw(std::string_view s) { out += s; }

  void integer(std::int64_t v, std::int64_t low = 0, std::int64_t high = kMaxInteger) {
    require(v >= low && v <= high);
    out += std::to_string(v);
  }

  // floor(v * 1e4 + 0.5) / 1e4, in its shortest form without an exponent, with a decimal point; or null.
  void number(const std::optional<double>& value) {
    if (!value) return raw("null");
    const double v = *value;
    if (!(std::isfinite(v) && std::fabs(v) <= kNumberLimit)) return require(false);
    const double rounded = std::floor(v * 1e4 + 0.5) / 1e4;
    if (!(std::fabs(rounded) < kNumberLimit)) return require(false);
    char buffer[64];
    const auto end = std::to_chars(buffer, buffer + sizeof buffer, rounded, std::chars_format::fixed).ptr;
    const std::string_view text(buffer, static_cast<std::size_t>(end - buffer));
    out += text;
    if (text.find('.') == std::string_view::npos) out += ".0";
  }

  // A number above 0 that is written so: an error is `least` or more, and another that rounds to 0 is refused.
  void above_zero(const std::optional<double>& value, double least = 0) {
    require(value && *value > 0 && (least > 0 || *value * 1e4 + 0.5 >= 1));
    if (ok) number(std::max(*value, least));  // rounding is monotonic: it is written as `least` or more
  }

  // A name of 1 to 16 bytes of UTF-8 without control characters, as an ASCII JSON string.
  void name(const std::string& s) {
    require(!s.empty() && s.size() <= message::kMaxNameBytes);
    for (const char c : s) require(static_cast<unsigned char>(c) >= 0x20 && c != 0x7F);
    if (!ok) return;
    try {
      out += nlohmann::json(s).dump(-1, ' ', true);
    } catch (const nlohmann::json::exception&) {  // not UTF-8
      require(false);
    }
  }

  template <class Items, class Each>
  void list(const Items& items, Each&& each) {
    raw("[");
    bool first = true;
    for (const auto& item : items) {
      if (!first) raw(",");
      first = false;
      each(item);
    }
    raw("]");
  }

  void state_and_why(std::uint8_t state, std::uint8_t why, std::uint8_t most = kWhyMost) {
    require(state <= kNotMeasured && why <= most && (state == kNotMeasured) == (why != 0));
  }
};

bool unique(std::vector<std::string_view> names) {
  std::sort(names.begin(), names.end());
  return std::adjacent_find(names.begin(), names.end()) == names.end();
}

/// The names of a state's `from` and `out`: what is out is named once, and made nothing hold.
bool out_named_once(const PageState& state) {
  std::vector<std::string_view> names;
  for (const auto& o : state.out) names.push_back(o.source);
  return unique(names) && std::none_of(state.sources.begin(), state.sources.end(), [&](const PageSource& s) {
           return std::find(names.begin(), names.end(), s.source) != names.end();
         });
}

void head(Writer& w, std::string_view kind, std::uint32_t run) {
  w.raw("{\"v\":2,\"kind\":\"");
  w.raw(kind);
  w.raw("\",\"run\":");
  w.integer(run);
}

void angles(Writer& w, const std::array<double, 3>& values, bool error) {
  w.list(values, [&](double v) {
    w.require(!error || v > 0);
    w.number(error ? std::max(v, kLeastError) : v);  // rounding is monotonic: an error is written as this or more
  });
}

void head_of(Writer& w, const PageHead& h) {
  const bool measured = h.state == kOff;
  w.state_and_why(h.state, h.why);
  w.require(h.state != kOn && h.deg.has_value() == measured && h.deg_error.has_value() == measured &&
            h.deg_noise.has_value() == measured);
  for (std::size_t i = 0; measured && w.ok && i < 3; ++i) w.require((*h.deg_noise)[i] <= (*h.deg_error)[i]);
  w.require(!h.side || *h.side <= Side::right);
  if (!w.ok) return;
  w.raw("{\"state\":");
  w.integer(h.state);
  w.raw(",\"why\":");
  w.integer(h.why);
  w.raw(",\"deg\":");
  if (h.deg) angles(w, *h.deg, false); else w.raw("null");
  w.raw(",\"deg_error\":");
  if (h.deg_error) angles(w, *h.deg_error, true); else w.raw("null");
  w.raw(",\"deg_noise\":");
  if (h.deg_noise) angles(w, *h.deg_noise, true); else w.raw("null");
  w.raw(h.provisional ? ",\"provisional\":true" : ",\"provisional\":false");
  w.raw(!h.side ? ",\"side\":null}" : *h.side == Side::left ? ",\"side\":\"left\"}" : ",\"side\":\"right\"}");
}

void rate_of(Writer& w, const std::optional<PageRate>& r, BodySensor sensor) {
  if (!r) return w.raw("null");
  w.state_and_why(r->state, r->why, 255);  // its whys are a list of their own
  w.require(r->state != kOn && (r->why == kWhyNoData || body_why_ok(r->why, sensor)));
  w.raw("{\"state\":");
  w.integer(r->state);
  w.raw(",\"why\":");
  w.integer(r->why);
  if (r->state == kOff) {
    w.raw(",\"rate\":");
    w.above_zero(r->rate);
    w.raw(",\"rate_error\":");
    w.above_zero(r->rate_error, kLeastError);
    w.raw("}");
  } else {
    w.require(!r->rate && !r->rate_error);
    w.raw(",\"rate\":null,\"rate_error\":null}");
  }
}

/// The table's JSON; with `id` 0, without the `table_id` key, as its CRC is taken.
std::optional<std::string> table_json(const PageTable& t, std::uint32_t id) {
  Writer w;
  head(w, "table", t.run);
  if (id != 0) {
    w.raw(",\"table_id\":");
    w.integer(id);
  }
  w.raw(",\"step_ms\":");
  w.integer(kStepMs);
  w.require(t.signals.size() <= message::kMaxSignals);
  std::vector<std::string_view> names;
  for (const auto& s : t.signals) names.push_back(s.name);
  w.require(unique(names));
  w.raw(",\"signals\":");
  w.list(t.signals, [&](const SignalEntry& s) {
    w.raw("{\"name\":");
    w.name(s.name);
    w.require(s.line <= LineKind::none);
    w.raw(s.line == LineKind::confidence ? ",\"line\":\"confidence\"}"
          : s.line == LineKind::level    ? ",\"line\":\"level\"}"
                                         : ",\"line\":\"none\"}");
  });
  w.raw(",\"head_still\":");
  if (t.head_still) {
    w.require(std::find(names.begin(), names.end(), *t.head_still) != names.end());
    w.name(*t.head_still);
  } else {
    w.raw("null");
  }
  w.raw(",\"states\":");
  w.list(kStates, [&](const char* s) { w.name(s); });
  std::vector<std::string_view> roles;
  for (const auto& c : t.cameras) roles.push_back(c.role);
  w.require(unique(roles));
  w.raw(",\"cameras\":");
  w.list(t.cameras, [&](const PageCamera& c) {
    w.require(c.keypoints.size() <= message::kMaxKeypoints && c.floors.size() == c.keypoints.size());
    w.require(unique({c.keypoints.begin(), c.keypoints.end()}));
    w.raw("{\"role\":");
    w.name(c.role);
    w.raw(",\"keypoints\":");
    w.list(c.keypoints, [&](const std::string& k) { w.name(k); });
    w.raw(",\"floors\":");
    w.list(c.floors, [&](const std::optional<double>& f) { w.number(f); });
    w.raw("}");
  });
  w.raw("}");
  if (!w.ok) return std::nullopt;
  return std::move(w.out);
}

}  // namespace

std::uint32_t table_id(const PageTable& table) {
  const auto json = table_json(table, 0);
  if (!json) return 0;
  const auto crc = crc32(std::string_view(*json));
  return crc == 0 ? 1 : crc;
}

std::string pack(const PageTable& table) {
  const auto id = table_id(table);
  if (id == 0) return {};
  return table_json(table, id).value_or(std::string{});
}

std::string pack(const PageStep& s) {
  Writer w;
  head(w, "step", s.run);
  w.raw(",\"table_id\":");
  w.integer(s.table_id, 1);
  w.raw(",\"step\":");
  w.integer(s.step);
  w.raw(",\"lab_us\":");
  w.integer(s.lab_us);
  w.require(s.signals.size() <= message::kMaxSignals && s.states.size() == kStates.size());
  w.raw(",\"signals\":");
  w.list(s.signals, [&](const PageSignal& row) {
    w.state_and_why(row.state, row.why);
    w.raw("[");
    w.integer(row.state);
    w.raw(",");
    w.integer(row.why);
    w.raw(",");
    w.number(row.value);
    w.raw(",");
    w.number(row.threshold);
    w.raw("]");
  });
  w.raw(",\"states\":");
  w.list(s.states, [&](const PageState& state) {
    w.state_and_why(state.state, state.why);
    w.require(state.state != kOff || state.since_lab_us == 0);
    w.require(state.sources.size() <= kMaxSources && (state.sources.empty() || state.state == kOn));
    w.raw("{\"state\":");
    w.integer(state.state);
    w.raw(",\"why\":");
    w.integer(state.why);
    w.raw(",\"since_lab_us\":");
    w.integer(state.since_lab_us);
    w.raw(",\"from\":");
    w.list(state.sources, [&](const PageSource& source) {
      w.raw("{\"source\":");
      w.name(source.source);
      w.require(!source.against || *source.against <= Against::today);
      w.raw(!source.against                      ? ",\"against\":null"
            : *source.against == Against::sessions ? ",\"against\":\"sessions\""
                                                   : ",\"against\":\"today\"");
      w.raw(",\"factor\":");
      w.number(source.factor);
      w.raw("}");
    });
    w.require(state.out.size() <= kMaxSources && out_named_once(state));
    w.raw(",\"out\":");
    w.list(state.out, [&](const PageOut& source) {
      w.raw("{\"source\":");
      w.name(source.source);
      w.raw(",\"why\":");
      w.integer(source.why, 1, kWhyMost);
      w.raw("}");
    });
    w.require(state.state != kNotMeasured || !(state.usual_past || state.usual_today));
    w.raw(state.usual_past ? state.usual_today ? ",\"usual\":[\"past\",\"today\"]" : ",\"usual\":[\"past\"]"
          : state.usual_today ? ",\"usual\":[\"today\"]"
                              : ",\"usual\":[]");
    w.require(!state.today_from_us || state.usual_today);
    w.raw(",\"today_from_us\":");
    if (state.today_from_us)
      w.integer(*state.today_from_us, 1);
    else
      w.raw("null");
    w.raw("}");
  });
  w.raw(",\"head\":");
  if (s.head)
    head_of(w, *s.head);
  else
    w.raw("null");
  w.require(s.body.has_value());
  const PageBody body = s.body.value_or(PageBody{});
  w.raw(",\"body\":{\"heart\":");
  rate_of(w, body.heart, BodySensor::pulse);
  w.raw(",\"breath\":");
  rate_of(w, body.breath, BodySensor::breath);
  w.raw("}}");
  return w.ok ? std::move(w.out) : std::string{};
}

}  // namespace xspectator::page

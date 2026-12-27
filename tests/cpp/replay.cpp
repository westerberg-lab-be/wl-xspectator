// xspectator_replay: the C++ half of the Python tests of signals and sound (docs/contracts/signals.md, "The replay files").
// tests/signals_replay.py writes the sets, runs this, and reads what it wrote; the Python judge must say the same.
//
//   xspectator_replay --signals FILE --table FILE --rate HZ --every N,N,N,N,N --sets FILE --out FILE
//                     [--daq FILE --lag-ms MS] [--steps FILE [--lab FILE]] [--heads FILE | --head FILE]
//                     [--calibration FILE --rig FILE] [--shape FILE]
//                     [--states FILE [--usual FILE --animal ID [--day YYYY-MM-DD]]]
//
// --table is a table message (wl_xspectator.message.pack_table). With --daq, the card's data file is played by FileDaq
// into Sound, each set taking the blocks that arrived by its exposure's end plus the window and --lag-ms, and the
// features in the sets file are not read. A setting the signal file gets wrong exits 2 and names it on stderr, first
// on its own line. --every is how often each slot is due. With --steps, the page's messages are written, one a line: the table, then each step `Steps` gives,
// its three states not measured (no data). --lab holds each set's middle in lab time (i64 ns, 0 unknown), and
// --heads its head, the 104 bytes of a pulse record (not measured without it). With --head,
// HeadFit finds each set's head from its keypoints, the signal file's [head], the calibration (--rig is its rig's
// cameras, a JSON list of {"role", "serial", "width_px", "height_px"}) and the head shape, and writes it there as those
// 104 bytes. The signals and the states get that head, the calibration and the shape. What is wrong at open exits 2 with
// its key, as above. With --states
// (docs/contracts/states.md), each step carries the states after its last set, judged against --usual's file, which
// is --animal's; one that cannot be used is named on stderr and judging goes on without it. With --day, the usual is
// saved at the end with this session added, unless its file could not be used. A test tool, never in a session.
//
//   xspectator_replay --sensor FILE                          what `load_sensor` reads, as one line of JSON
//   xspectator_replay --barcode FILE --rate HZ --quiet-ms MS --out FILE
//                     `BarcodeAlive` over a file of f32 volts: a u8 for each, alive as of it or not
//   xspectator_replay --body FILE --out FILE
//                     `Body` over a card's data file, as the request, a JSON object, asks (tests/test_body.py writes it):
//                     {"sensor": "pulse" or "breath", "daq": path, "facts": the sensor's file, "settings": {...}, "gaps":
//                     [[from, before], ...] frames that never came, "at": [[phase, after_ns], ...] asked at the end}.
//                     Writes a JSON object: "events", "changes", "halves" (`at(0.5, found_ns)` after each block that ended
//                     with an event of the first kind), "asked" ([the block's last frame, `at(0, ...)`, `at(0.5, ...)` as of it] after
//                     each block that gave an event or a change), "rates" ([its last frame, `Rates::now`'s state, why, rate and
//                     error as of it] after the same blocks), "at", "taps", and "block_ns", how long `block` took for each.
//                     With "save": {"path", "sensor_file", "run", "opened_ns", "lab": [program_ns, lab_ns, error_ns, rig_clock]},
//                     it also writes that `body.bin` as a session would: the state before the first block, then what each gave.
//                     With "rewards": [[probe, since_ns, told_ns], ...], `Body::reward` is told each before the first block that arrives at
//                     or after told_ns. With "link": {"settings", "messages", "lab"} as below, a `Rewards` gets each message
//                     that arrived by a block and is asked before the block, as a session's program would, and "link" is what it said each
//                     time it changed: "messages" is [[arrived_ns, the 64 bytes as numbers], ...].
//   xspectator_replay --body-messages FILE --out FILE
//                     `bodymsg::decode` over each 80 bytes: a u8, taken or refused, and then what `encode` makes of it (0s
//                     when refused)
//   xspectator_replay --reward-messages FILE --out FILE
//                     the same of `rewardmsg::decode`, over each 64 bytes
//   xspectator_replay --rewards FILE --out FILE
//                     `Rewards` over a JSON object: "settings": [dry_ms, silent_ms, reward_most_ms], "lab": [program_ns, lab_ns,
//                     error_ns], and "steps": [[ns, a message's 64 bytes as numbers, or null], ...] in order: a message that arrived
//                     then, or a question. Writes [probe, since_ns] for each time it says it: twice for a message, once for a question.
//   xspectator_replay --rates FILE --out FILE [--breath 1]
//                     `Rates` told what the file's JSON list says (tests/test_rates.py writes it): [why, time_ns], a change, or
//                     [kind, found_ns, time_ns, error_ms, one_missed], an event. After each a page step with it as the heart, or the breath, one a line

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <map>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

#include "xspectator/body.hpp"
#include "xspectator/body_message.hpp"
#include "xspectator/daq.hpp"
#include "xspectator/head_fit.hpp"
#include "xspectator/lines.hpp"
#include "xspectator/message.hpp"
#include "xspectator/sensor.hpp"
#include "xspectator/rates.hpp"
#include "xspectator/reward_message.hpp"
#include "xspectator/rewards.hpp"
#include "xspectator/signals.hpp"
#include "xspectator/sound.hpp"
#include "xspectator/states.hpp"

using namespace xspectator;

namespace {

std::vector<std::byte> bytes_of(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) throw std::runtime_error(path + ": cannot be read");
  std::vector<char> chars((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  const auto* bytes = reinterpret_cast<const std::byte*>(chars.data());
  return {bytes, bytes + chars.size()};  // an empty file too, whose data() may be null: memcpy may not be given that
}

template <typename T>
T take(const std::byte*& p) {
  T v;
  std::memcpy(&v, p, sizeof v);
  p += sizeof v;
  return v;
}

template <typename T>
void put(std::ofstream& out, T v) {
  out.write(reinterpret_cast<const char*>(&v), sizeof v);
}

int run(std::map<std::string, std::string>& args) {
  for (const char* need : {"--signals", "--table", "--rate", "--every", "--sets", "--out"})
    if (!args.count(need)) throw std::runtime_error(std::string("missing ") + need);
  const auto table = message::unpack_table(bytes_of(args["--table"]));
  if (!table) throw std::runtime_error(args["--table"] + ": not a table message");
  const double rate_hz = std::stod(args["--rate"]);
  const SignalSet set = load_signals(args["--signals"], *table);

  std::optional<Calibration> calibration;
  std::optional<Shape> shape;
  if (args.count("--calibration")) {
    std::ifstream in(args["--rig"]);
    const auto cameras = nlohmann::json::parse(in);
    RigCameras rig;
    for (std::size_t slot = 0; slot < rig.size(); ++slot) {
      const auto& c = cameras.at(slot);
      rig[slot] = {c.at("role").get<std::string>(), c.at("serial").get<std::string>(), c.at("width_px").get<int>(),
                   c.at("height_px").get<int>()};
    }
    calibration = Calibration::load(args["--calibration"], rig);
  }
  if (args.count("--shape")) shape = Shape::load(args["--shape"]);
  SignalsRig rig{{}, calibration ? &*calibration : nullptr, shape ? &*shape : nullptr};
  std::istringstream every(args["--every"]);
  for (auto& e : rig.every) {
    std::string one;
    std::getline(every, one, ',');
    e = static_cast<std::uint32_t>(std::stoul(one));
  }
  std::optional<HeadFit> head_fit;
  std::ofstream found_heads;
  if (args.count("--head")) {
    head_fit.emplace(rig.calibration, rig.shape, set.head, *table);
    found_heads.open(args["--head"], std::ios::binary);
  }
  Signals signals(set, rate_hz, rig);

  std::optional<States> judge;
  bool usual_ok = true;
  if (args.count("--states")) {
    const StateSet states_set = load_states(args["--states"], *table, set);
    Usual usual;
    try {
      if (args.count("--usual")) usual = load_usual(args["--usual"], states_set, args["--animal"]);
    } catch (const UsualError& e) {
      std::cerr << e.what() << "\n";
      usual_ok = false;
    }
    judge.emplace(states_set, std::move(usual), rate_hz, rig);
  }

  std::optional<daq::FileDaq> card;
  std::optional<Sound> sound;
  std::int64_t lag_ns = 0;
  if (args.count("--daq")) {
    card.emplace(args["--daq"]);
    card->open();
    card->arm();
    try {
      sound.emplace(card->facts(), set.sound);
    } catch (const std::invalid_argument& e) {
      std::cerr << e.what() << "\n";
      return 2;
    }
    lag_ns = daq::ns_of_ms(std::stod(args.count("--lag-ms") ? args["--lag-ms"] : "0"));
  }

  const std::size_t keypoints = set.keypoints, features = set.features, count = set.rules.size();
  const std::size_t record = 8 + 8 + 8 + message::kSlots + 12 * keypoints + 4 * features;
  const auto sets = bytes_of(args["--sets"]);
  if (sets.size() % record != 0) throw std::runtime_error("the sets file is not whole records");
  std::ofstream out(args["--out"], std::ios::binary);
  std::vector<message::Keypoint> k(keypoints);
  std::vector<float> f(features);
  std::vector<message::SignalState> states(count);
  Lines lines(set);
  Steps steps(set, std::int64_t{page::kStepMs} * 1'000'000, table->head);
  std::vector<Line> drawn(count);
  const auto page_table = page::page_table(set, *table, 1);
  const std::uint32_t page_id = page::table_id(page_table);
  std::ofstream messages;
  std::vector<std::byte> lab, heads;
  if (args.count("--steps")) {
    messages.open(args["--steps"], std::ios::binary);
    const std::string packed = page::pack(page_table);
    if (packed.empty()) throw std::runtime_error("the page's table breaks a rule");
    messages << packed << '\n';
  }
  if (args.count("--lab")) {
    lab = bytes_of(args["--lab"]);
    if (lab.size() != sets.size() / record * 8) throw std::runtime_error("the lab file is not one time a set");
  }
  static_assert(sizeof(message::Head) == 104);
  if (args.count("--heads")) {
    heads = bytes_of(args["--heads"]);
    if (heads.size() != sets.size() / record * sizeof(message::Head))
      throw std::runtime_error("the heads file is not one head a set");
  }
  std::optional<daq::Block> pending;
  bool card_over = false;
  const std::int64_t window_ns = daq::ns_of_ms(set.sound.window_ms);
  for (std::size_t at = 0; at < sets.size(); at += record) {
    const std::byte* p = sets.data() + at;
    const auto number = take<std::uint64_t>(p);
    const auto start = take<std::int64_t>(p), end = take<std::int64_t>(p);
    std::array<std::uint8_t, message::kSlots> status{};
    for (auto& s : status) s = take<std::uint8_t>(p);
    for (auto& kp : k) kp = {take<float>(p), take<float>(p), take<float>(p)};
    for (auto& v : f) v = take<float>(p);
    bool by_arrival = false;
    if (sound) {
      const std::int64_t horizon = end + window_ns + lag_ns;
      while (!card_over) {
        if (!pending) {
          const daq::Next next = card->next(std::chrono::nanoseconds(0));
          if (const auto* b = std::get_if<daq::Block>(&next)) pending = *b;
          else card_over = true;
        }
        if (!pending || pending->arrived_ns > horizon) break;
        sound->block(*pending);
        pending.reset();
      }
      std::vector<float> computed(kFeatures);
      by_arrival = sound->features(number, start, end, computed);
      for (std::size_t i = 0; i < features; ++i) {
        f[i] = std::numeric_limits<float>::quiet_NaN();
        for (std::size_t j = 0; j < kFeatures; ++j)
          if (table->sound[i] == kFeatureNames[j]) f[i] = computed[j];
      }
    }
    message::RecordView view;
    view.set = number;
    view.mid_rig_ns = start + (end - start) / 2;
    if (!lab.empty()) std::memcpy(&view.mid_lab_ns, lab.data() + at / record * 8, 8);
    if (!heads.empty()) std::memcpy(&view.head, heads.data() + at / record * sizeof view.head, sizeof view.head);
    if (head_fit) {
      head_fit->fit(number, k, std::span<const std::uint8_t, message::kSlots>(status), view.head);
      const message::Head& h = view.head;
      for (const std::uint8_t v : {h.state, h.why, h.flags, h.cameras, h.used, h.left_out, std::uint8_t{0}, std::uint8_t{0}})
        put(found_heads, v);
      for (const auto* numbers : {&h.mm, &h.mm_error, &h.mm_fit, &h.mm_noise, &h.deg, &h.deg_error, &h.deg_fit, &h.deg_noise})
        for (const float v : *numbers) put(found_heads, v);
    }
    signals.step(number, k, std::span<const std::uint8_t, message::kSlots>(status), view.head, f, states);
    view.status = status;
    for (std::size_t slot = 0, from = 0; slot < message::kSlots; ++slot) {
      const std::size_t n = table->cameras[slot].keypoints.size();
      view.keypoints[slot] = std::span(k).subspan(from, n);
      from += n;
    }
    view.signals = states;
    view.sound = f;
    if (messages.is_open()) {
      lines.step(k, std::span<const std::uint8_t, message::kSlots>(status), f, drawn);
      if (auto step = steps.add(view, drawn)) {
        step->run = page_table.run;
        step->table_id = page_id;
        if (judge)  // as the step's last set left them: this set is the next step's
          step->states.assign(judge->now().begin(), judge->now().end());
        else
          step->states.assign(page::kStates.size(), {static_cast<std::uint8_t>(message::State::not_measured),
                                                    page::kWhyNoData, 0, {}});
        step->body.emplace();  // no sensor of the body is set up in the replay
        const std::string packed = page::pack(*step);
        if (packed.empty()) throw std::runtime_error("a step breaks a rule of the page message");
        messages << packed << '\n';
      }
    }
    if (judge) judge->step(view);
    for (float v : f) put(out, v);
    put<std::uint8_t>(out, by_arrival ? 1 : 0);
    for (const auto& s : states) {
      put(out, s.state);
      put(out, s.why);
      put(out, s.changes);
    }
  }
  if (judge && usual_ok && args.count("--usual") && args.count("--day"))
    save_usual(args["--usual"], judge->close(args["--day"]), args["--animal"]);
  return 0;
}

int say_sensor(const std::string& path) {
  const SensorFacts f = load_sensor(path);
  const auto or_null = [](const std::optional<double>& v) { return v ? nlohmann::json(*v) : nlohmann::json(nullptr); };
  std::cout << nlohmann::json{{"name", f.name},
                              {"gain", f.gain},
                              {"zeros_hz", f.zeros_hz},
                              {"poles_hz", f.poles_hz},
                              {"pole_pairs_hz", f.pole_pairs_hz},
                              {"delay_ms", f.delay_ms},
                              {"delay_error_ms", f.delay_error_ms},
                              {"delay_out_ms", or_null(f.delay_out_ms)},
                              {"delay_out_error_ms", or_null(f.delay_out_error_ms)},
                              {"band_low_hz", f.band_low_hz},
                              {"band_high_hz", f.band_high_hz},
                              {"volts_low", f.volts_low},
                              {"volts_high", f.volts_high}}
                   .dump()
            << "\n";
  return 0;
}

int say_barcode(std::map<std::string, std::string>& args) {
  const std::vector<std::byte> bytes = bytes_of(args["--barcode"]);
  BarcodeAlive code(std::stod(args["--rate"]), std::stod(args["--quiet-ms"]));
  std::ofstream out(args["--out"], std::ios::binary);
  const std::byte* p = bytes.data();
  for (std::size_t i = 0; i < bytes.size() / sizeof(float); ++i) {
    const auto v = take<float>(p);
    code.block({&v, 1});
    out.put(code.alive() ? 1 : 0);
  }
  return out ? 0 : 1;
}

RewardSettings reward_settings(const nlohmann::json& of) { return {of.at(0).get<double>(), of.at(1).get<double>(), of.at(2).get<double>()}; }
bodymsg::LabTime lab_time(const nlohmann::json& of) { return {of.at(0).get<std::int64_t>(), of.at(1).get<std::int64_t>(), of.at(2).get<std::uint32_t>(), false}; }
rewardmsg::Message reward_message(const nlohmann::json& of) {
  const auto numbers = of.get<std::vector<std::uint8_t>>();
  const auto message = rewardmsg::decode(std::as_bytes(std::span(numbers)));
  if (!message) throw std::runtime_error("a message of a reward that is none");
  return *message;
}

/// A `Rewards` and the messages it is still to get.
class Link {
 public:
  explicit Link(const nlohmann::json& ask) : rewards_(reward_settings(ask.at("settings"))), lab_(lab_time(ask.at("lab"))) {
    for (const auto& one : ask.at("messages")) messages_.push_back({one.at(0).get<std::int64_t>(), reward_message(one.at(1))});
  }
  /// All that is to be told before a block that arrived at `now_ns`: what every message that arrived by then changes, and what holds.
  template <class Give>
  void before(std::int64_t now_ns, Give&& give) {
    for (; next_ < messages_.size() && messages_[next_].first <= now_ns; ++next_)
      rewards_.message(messages_[next_].second, messages_[next_].first, lab_, give);
    give(rewards_.at(now_ns));
  }

 private:
  Rewards rewards_;
  bodymsg::LabTime lab_;
  std::vector<std::pair<std::int64_t, rewardmsg::Message>> messages_;
  std::size_t next_ = 0;
};

int say_rewards(std::map<std::string, std::string>& args) {
  std::ifstream in(args["--rewards"]);
  const auto ask = nlohmann::json::parse(in);
  Rewards rewards(reward_settings(ask.at("settings")));
  const bodymsg::LabTime lab = lab_time(ask.at("lab"));
  auto said = nlohmann::json::array();
  const auto give = [&](const Rewards::Now& now) { said.push_back({static_cast<int>(now.probe), now.since_ns}); };
  for (const auto& step : ask.at("steps")) {
    const auto at_ns = step.at(0).get<std::int64_t>();
    if (step.at(1).is_null())
      give(rewards.at(at_ns));
    else
      rewards.message(reward_message(step.at(1)), at_ns, lab, give);
  }
  std::ofstream(args["--out"]) << said;
  return 0;
}

int say_body(std::map<std::string, std::string>& args) {
  using nlohmann::json;
  std::ifstream in(args["--body"]);
  const json ask = json::parse(in);
  const json &file = ask.at("facts"), &set = ask.at("settings");
  const auto optional = [&](const char* key) {
    return file.at(key).is_null() ? std::nullopt : std::optional<double>(file.at(key).get<double>());
  };
  SensorFacts f;
  f.name = file.at("name").get<std::string>();
  f.gain = file.at("gain").get<double>();
  f.zeros_hz = file.at("zeros_hz").get<std::vector<double>>();
  f.poles_hz = file.at("poles_hz").get<std::vector<double>>();
  f.pole_pairs_hz = file.at("pole_pairs_hz").get<std::vector<std::array<double, 2>>>();
  f.delay_ms = file.at("delay_ms").get<double>();
  f.delay_error_ms = file.at("delay_error_ms").get<double>();
  f.delay_out_ms = optional("delay_out_ms");
  f.delay_out_error_ms = optional("delay_out_error_ms");
  f.band_low_hz = file.at("band_low_hz").get<double>();
  f.band_high_hz = file.at("band_high_hz").get<double>();
  f.volts_low = file.at("volts_low").get<double>();
  f.volts_high = file.at("volts_high").get<double>();
  const auto setting = [&](const char* key) { return set.at(key).get<double>(); };
  const BodySettings settings{setting("slowest"),  setting("fastest"),          setting("rise_least"), setting("jump"),
                              setting("quiet_ms"), setting("barcode_quiet_ms"), setting("wait_ms"),
                              setting("keep_s"),        set.at("after_break").get<int>()};
  // How much later than evenly each of the card's blocks arrived, ns; none given: not at all.
  const auto late_ns = ask.value("late_ns", std::vector<std::int64_t>{});
  const auto gaps = ask.at("gaps").get<std::vector<std::array<std::uint64_t, 2>>>();

  daq::FileDaq card(ask.at("daq").get<std::string>());
  card.open();
  card.arm();
  const std::size_t width = card.facts().width();
  const bool pulse = ask.at("sensor").get<std::string>() == "pulse";
  Body body(pulse ? BodySensor::pulse : BodySensor::breath, card.facts(), f, settings);
  json events = json::array(), changes = json::array(), rated = json::array(), halves = json::array(), asked = json::array(), at = json::array(), took = json::array();
  const auto predicted = [](const std::optional<Predicted>& p) {
    return p ? json{p->time_ns, p->error_ms} : json(nullptr);
  };
  Rates rates;
  std::optional<bodymsg::File> kept;
  std::optional<bodymsg::Teller> teller;
  bodymsg::LabTime lab;
  const auto keep = [&](const bodymsg::Message& m) {
    if (!kept->write({&m, 1})) throw std::runtime_error(kept->error());
  };
  if (ask.contains("save")) {
    const json& save = ask.at("save");
    const BodySensor sensor = pulse ? BodySensor::pulse : BodySensor::breath;
    const std::vector<bodymsg::SensorEntry> entries{
        bodymsg::sensor_entry(sensor, save.at("sensor_file").get<std::string>(), f, settings)};
    kept.emplace(save.at("path").get<std::string>(), entries);
    teller.emplace(sensor, save.at("run").get<std::uint32_t>(), !card.facts().delay_ms);
    const json& both = save.at("lab");
    lab = {both.at(0).get<std::int64_t>(), both.at(1).get<std::int64_t>(), both.at(2).get<std::uint32_t>(),
           both.at(3).get<bool>()};
    keep(teller->state(body.why(), save.at("opened_ns").get<std::int64_t>(), lab));
  }
  const std::int64_t lag_ns = daq::ns_of_ms(card.facts().delay_ms.value_or(0));
  const auto told = ask.value("rewards", std::vector<std::array<std::int64_t, 3>>{});
  std::size_t told_next = 0;
  std::optional<Link> link;
  if (ask.contains("link")) link.emplace(ask.at("link"));
  json linked = json::array();
  const auto tell = [&](Probe probe, std::int64_t since_ns) {
    if (!body.reward(probe, since_ns)) throw std::runtime_error("rewards: refused");
  };
  const auto feed = [&](const daq::Block& b) {
    for (; told_next < told.size() && told[told_next][2] <= b.arrived_ns; ++told_next)
      tell(static_cast<Probe>(told[told_next][0]), told[told_next][1]);
    if (link) {
      link->before(b.arrived_ns, [&](const Rewards::Now& now) {
        tell(now.probe, now.since_ns);
        const json said{static_cast<int>(now.probe), now.since_ns};
        if (linked.empty() || linked.back() != said) linked.push_back(said);
      });
    }
    const auto start = std::chrono::steady_clock::now();
    const auto found = body.block(b);
    took.push_back(std::chrono::nanoseconds(std::chrono::steady_clock::now() - start).count());
    for (const BodyEvent& e : found)
      events.push_back({static_cast<int>(e.kind), e.number, e.time_ns, e.found_ns, e.error_ms,
                        e.next_ns ? json(*e.next_ns) : json(nullptr), e.next_error_ms, e.period_ms, e.by_arrival,
                        e.one_missed});
    if (!found.empty() && found.back().kind != BodyKind::breath_out)
      halves.push_back(predicted(body.at(0.5, found.back().found_ns)));
    for (const BodyChange& c : body.changes()) changes.push_back({static_cast<int>(c.why), c.time_ns});
    if (!found.empty() || !body.changes().empty()) {
      asked.push_back({b.first_sample + b.frames - 1, predicted(body.at(0, b.arrived_ns - lag_ns)),
                       predicted(body.at(0.5, b.arrived_ns - lag_ns))});
      for (const BodyChange& c : body.changes()) rates.change(c);
      for (const BodyEvent& e : found) rates.event(e);
      const page::PageRate now = rates.now();
      rated.push_back({b.first_sample + b.frames - 1, now.state, now.why, now.rate ? json(*now.rate) : json(nullptr),
                       now.rate_error ? json(*now.rate_error) : json(nullptr)});
    }
    if (teller) teller->tell(found, body.changes(), lab, keep);
  };
  for (;;) {
    const daq::Next next = card.next(std::chrono::nanoseconds(0));
    const auto* b = std::get_if<daq::Block>(&next);
    if (!b) break;
    const std::int64_t late = late_ns.empty() ? 0 : late_ns.at(b->index);
    // What lies between the gaps, each piece a block that arrived with its own last sample.
    std::uint64_t from = b->first_sample;
    const std::uint64_t end = from + b->frames;
    while (from < end) {
      std::uint64_t to = end, skip = from;
      for (const auto& [lost, back] : gaps) {
        if (from >= lost && from < back) skip = std::max(skip, back);
        if (lost > from) to = std::min(to, lost);
      }
      if (skip > from) {
        from = skip;
        continue;
      }
      const auto frames = static_cast<std::uint32_t>(to - from);
      feed({b->index, from,
            b->arrived_ns + late - daq::sample_ns(end - 1, card.facts().rate_hz) + daq::sample_ns(to - 1, card.facts().rate_hz),
            frames, b->samples.subspan((from - b->first_sample) * width, frames * width)});
      from = to;
    }
  }
  for (const auto& one : ask.at("at")) at.push_back(predicted(body.at(one.at(0).get<double>(), one.at(1).get<std::int64_t>())));
  std::ofstream(args["--out"]) << json{{"events", events}, {"changes", changes}, {"rates", rated}, {"halves", halves}, {"asked", asked}, {"at", at},
                                       {"taps", undo(f, settings.wait_ms).taps}, {"block_ns", took}, {"link", linked}};
  if (kept && !kept->close()) throw std::runtime_error(kept->error());
  return 0;
}

/// `bytes` as messages of `kBytes` each, read and written again.
template <std::size_t kBytes>
int say_messages(const std::vector<std::byte>& bytes, std::map<std::string, std::string>& args, auto&& decode, auto&& encode) {
  std::ofstream out(args["--out"], std::ios::binary);
  for (std::size_t at = 0; at + kBytes <= bytes.size(); at += kBytes) {
    const auto message = decode(std::span(bytes).subspan(at, kBytes));
    std::array<std::byte, kBytes> again{};
    if (message && !encode(*message, again)) throw std::runtime_error("a message read cannot be written");
    out.put(message ? 1 : 0);
    out.write(reinterpret_cast<const char*>(again.data()), again.size());
  }
  return out ? 0 : 1;
}

int say_rates(std::map<std::string, std::string>& args) {
  std::ifstream in(args["--rates"]);
  std::ofstream out(args["--out"], std::ios::binary);
  const bool breath = args.count("--breath") > 0;
  Rates rates;
  page::PageStep step;
  step.table_id = 1;
  step.states.resize(page::kStates.size());
  for (const auto& one : nlohmann::json::parse(in)) {
    if (one.size() == 2) {
      rates.change({static_cast<BodyWhy>(one.at(0).get<int>()), one.at(1).get<std::int64_t>()});
    } else {
      BodyEvent e;
      e.kind = static_cast<BodyKind>(one.at(0).get<int>());
      e.found_ns = one.at(1).get<std::int64_t>();
      e.time_ns = one.at(2).get<std::int64_t>();
      e.period_ms = 77;  // the finder's own: not used
      e.error_ms = one.at(3).get<float>();
      e.one_missed = one.at(4).get<bool>();
      rates.event(e);
    }
    step.body = breath ? page::PageBody{std::nullopt, rates.now()} : page::PageBody{rates.now(), std::nullopt};
    out << page::pack(step) << "\n";
  }
  return out ? 0 : 1;
}

int refused(const auto& e) {
  std::cerr << e.key() << "\n" << e.what() << "\n";
  return 2;
}

}  // namespace

int main(int argc, char** argv) {
  std::map<std::string, std::string> args;
  for (int i = 1; i + 1 < argc; i += 2) args[argv[i]] = argv[i + 1];
  try {
    if (args.count("--sensor")) return say_sensor(args["--sensor"]);
    if (args.count("--barcode")) return say_barcode(args);
    if (args.count("--body")) return say_body(args);
    if (args.count("--rates")) return say_rates(args);
    if (args.count("--rewards")) return say_rewards(args);
    if (args.count("--body-messages"))
      return say_messages<bodymsg::kBytes>(bytes_of(args["--body-messages"]), args, bodymsg::decode, bodymsg::encode);
    if (args.count("--reward-messages"))
      return say_messages<rewardmsg::kBytes>(bytes_of(args["--reward-messages"]), args, rewardmsg::decode, rewardmsg::encode);
    return run(args);
  } catch (const SignalsError& e) {
    return refused(e);
  } catch (const StatesError& e) {
    return refused(e);
  } catch (const CalibrationError& e) {
    return refused(e);
  } catch (const HeadShapeError& e) {
    return refused(e);
  } catch (const HeadFitError& e) {
    return refused(e);
  } catch (const SensorError& e) {
    return refused(e);
  } catch (const std::exception& e) {
    std::cerr << "xspectator_replay: " << e.what() << "\n";
    return 1;
  }
}

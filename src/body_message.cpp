#include "xspectator/body_message.hpp"

#include <fcntl.h>
#include <unistd.h>

#include <array>
#include <bit>
#include <cerrno>
#include <charconv>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iterator>
#include <utility>

#include <nlohmann/json.hpp>

#include "little_endian.hpp"
#include "xspectator/crc32.hpp"
#include "xspectator/daq.hpp"
#include "xspectator/sha256.hpp"

// As in message.cpp, every rule is checked in one place, on the bytes: `encode` writes, then reads back what it wrote.

namespace xspectator::bodymsg {

namespace {

constexpr std::array<std::byte, 4> kMagic{std::byte{'X'}, std::byte{'S'}, std::byte{'B'}, std::byte{'M'}},
    kFileMagic{std::byte{'X'}, std::byte{'S'}, std::byte{'B'}, std::byte{'F'}};
constexpr std::size_t kVersionAt = 4, kKind = 6, kSensor = 7, kRun = 8, kSequence = 12, kNumber = 16, kTime = 24, kFound = 32,
                      kNext = 40, kLab = 48, kLabError = 56, kError = 60, kNextError = 64, kPeriod = 68, kWhy = 72, kFlags = 73,
                      kZero = 74, kCrc = 76;
static_assert(kCrc + 4 == kBytes);

void put_float(std::byte* p, float value) noexcept {
  put(p, std::isnan(value) ? 0x7FC00000u : std::bit_cast<std::uint32_t>(value));  // one NaN, so that one message has one form
}
float get_float(const std::byte* p) noexcept { return std::bit_cast<float>(get<std::uint32_t>(p)); }

bool is_error(float v) noexcept { return std::isfinite(v) && v >= 0; }

std::size_t place(BodySensor sensor) noexcept { return sensor == BodySensor::pulse ? 0 : 1; }

bool name_ok(const std::string& name) noexcept {
  if (name.empty() || name.size() > kMaxFileNameBytes) return false;
  for (const char c : name) {
    const auto b = static_cast<unsigned char>(c);
    if (b < 0x20 || b == 0x7F || c == '/' || c == '\\') return false;
  }
  return true;
}

/// The shortest form of 6 digits or more, as C writes `%g`, that reads back as the same number.
std::string number(double value) {
  std::array<char, 40> text{};
  for (int digits = 6;; ++digits) {
    const auto end = std::to_chars(text.data(), text.data() + text.size(), value, std::chars_format::general, digits).ptr;
    if (digits == 17) return {text.data(), end};
    const auto back = nlohmann::json::parse(text.data(), end, nullptr, false);  // the largest doubles may round up to too much
    if (back.is_number() && back.get<double>() == value) return {text.data(), end};
  }
}

std::string json_of(const BodySettings& s) {
  std::string out;
  for (const auto& [name, value] : {std::pair{"slowest", s.slowest}, {"fastest", s.fastest}, {"rise_least", s.rise_least},
                                    {"jump", s.jump}, {"quiet_ms", s.quiet_ms}, {"barcode_quiet_ms", s.barcode_quiet_ms},
                                    {"wait_ms", s.wait_ms}, {"keep_s", s.keep_s},
                                    {"after_break", static_cast<double>(s.after_break)}})
    out += (out.empty() ? "{\"" : ",\"") + std::string(name) + "\":" + number(value);
  return out + "}";
}

bool settings_ok(const BodySettings& s) {
  try {
    check_settings(s);
  } catch (const std::invalid_argument&) {
    return false;
  }
  return true;
}

bool sha_ok(const std::string& sha) noexcept {
  if (sha.size() != 64) return false;
  for (const char c : sha)
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return false;
  return true;
}

/// All of it, or false with `errno` set.
bool put_all(int file, std::span<const std::byte> bytes) noexcept {
  while (!bytes.empty()) {
    const ::ssize_t n = ::write(file, bytes.data(), bytes.size());
    if (n < 0 && errno == EINTR) continue;
    if (n == 0) errno = ENOSPC;
    if (n <= 0) return false;
    bytes = bytes.subspan(static_cast<std::size_t>(n));
  }
  return true;
}

}  // namespace

std::optional<Message> decode(std::span<const std::byte> bytes) noexcept {
  if (bytes.size() != kBytes) return std::nullopt;
  const std::byte* p = bytes.data();
  if (std::memcmp(p, kMagic.data(), kMagic.size()) != 0 || get<std::uint16_t>(p + kVersionAt) != kVersion) return std::nullopt;
  if (get<std::uint32_t>(p + kCrc) != crc32(bytes.first(kCrc)) || get<std::uint16_t>(p + kZero) != 0) return std::nullopt;
  const auto kind = get<std::uint8_t>(p + kKind), sensor = get<std::uint8_t>(p + kSensor), why = get<std::uint8_t>(p + kWhy),
             flags = get<std::uint8_t>(p + kFlags);
  if (kind < 1 || kind > 4 || sensor > 1 || !body_why_ok(why, static_cast<BodySensor>(sensor))) return std::nullopt;
  if ((flags & ~(kRigClock | kByArrival | kOneMissed)) != 0) return std::nullopt;
  Message m;
  m.kind = static_cast<Kind>(kind);
  m.sensor = static_cast<BodySensor>(sensor);
  m.run = get<std::uint32_t>(p + kRun);
  m.sequence = get<std::uint32_t>(p + kSequence);
  m.number = get<std::uint64_t>(p + kNumber);
  m.time_ns = get<std::int64_t>(p + kTime);
  m.found_ns = get<std::int64_t>(p + kFound);
  m.next_ns = get<std::int64_t>(p + kNext);
  m.lab_ns = get<std::int64_t>(p + kLab);
  m.lab_error_ns = get<std::uint32_t>(p + kLabError);
  m.error_ms = get_float(p + kError);
  m.next_error_ms = get_float(p + kNextError);
  m.period_ms = get_float(p + kPeriod);
  m.why = static_cast<BodyWhy>(why);
  m.flags = flags;
  if (m.lab_ns < 0 || (m.lab_ns == 0 && m.lab_error_ns != kUnknownError)) return std::nullopt;
  const bool no_next = m.next_ns == 0 && std::isnan(m.next_error_ms);
  if (m.kind == Kind::change) {
    if (m.found_ns != 0 || !no_next || !std::isnan(m.error_ms) || !std::isnan(m.period_ms) || (flags & kOneMissed) != 0)
      return std::nullopt;
    return m;
  }
  if ((m.kind == Kind::beat) != (m.sensor == BodySensor::pulse) || m.why != BodyWhy::none) return std::nullopt;
  if (m.kind == Kind::beat && (flags & kOneMissed) != 0) return std::nullopt;
  if (m.found_ns < m.time_ns || !is_error(m.error_ms) || !(std::isfinite(m.period_ms) && m.period_ms > 0)) return std::nullopt;
  if (!no_next && (m.next_ns == 0 || m.next_ns <= m.found_ns || !is_error(m.next_error_ms))) return std::nullopt;
  return m;
}

bool encode(const Message& m, std::span<std::byte, kBytes> out) noexcept {
  std::byte* p = out.data();
  std::memcpy(p, kMagic.data(), kMagic.size());
  put(p + kVersionAt, kVersion);
  put(p + kKind, static_cast<std::uint8_t>(m.kind));
  put(p + kSensor, static_cast<std::uint8_t>(m.sensor));
  put(p + kRun, m.run);
  put(p + kSequence, m.sequence);
  put(p + kNumber, m.number);
  put(p + kTime, m.time_ns);
  put(p + kFound, m.found_ns);
  put(p + kNext, m.next_ns);
  put(p + kLab, m.lab_ns);
  put(p + kLabError, m.lab_error_ns);
  put_float(p + kError, m.error_ms);
  put_float(p + kNextError, m.next_error_ms);
  put_float(p + kPeriod, m.period_ms);
  put(p + kWhy, static_cast<std::uint8_t>(m.why));
  put(p + kFlags, m.flags);
  put(p + kZero, std::uint16_t{0});
  put(p + kCrc, crc32(std::span<const std::byte>(out).first(kCrc)));
  return decode(out).has_value();
}

// ---- Telling ----

Message Teller::start(std::int64_t time_ns, const LabTime& lab) noexcept {
  Message m;
  m.sensor = sensor_;
  m.run = run_;
  m.sequence = sequence_++;
  m.time_ns = time_ns;
  m.flags = static_cast<std::uint8_t>((lab.rig_clock ? kRigClock : 0) | (by_arrival_ ? kByArrival : 0));
  std::int64_t since = 0, at = 0;
  if (lab.lab_ns > 0 && !__builtin_sub_overflow(time_ns, lab.program_ns, &since) &&
      !__builtin_add_overflow(lab.lab_ns, since, &at) && at > 0) {
    m.lab_ns = at;
    m.lab_error_ns = lab.error_ns;
  }
  return m;
}

Message Teller::change(const BodyChange& c, const LabTime& lab) noexcept {
  Message m = start(c.time_ns, lab);
  m.number = changes_++;
  m.why = c.why;
  return m;
}

Message Teller::event(const BodyEvent& e, const LabTime& lab) noexcept {
  Message m = start(e.time_ns, lab);
  m.kind = static_cast<Kind>(e.kind);
  m.number = e.number;
  m.found_ns = e.found_ns;
  m.error_ms = e.error_ms;
  if (e.next_ns) {
    m.next_ns = *e.next_ns;
    m.next_error_ms = e.next_error_ms;
  }
  m.period_ms = e.period_ms;
  m.why = BodyWhy::none;
  if (e.one_missed) m.flags |= kOneMissed;
  return m;
}

// ---- The file ----

SensorEntry sensor_entry(BodySensor sensor, const std::string& path, const SensorFacts& used, const BodySettings& settings) {
  std::ifstream in(path, std::ios::binary);
  const std::string bytes((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  if (!in) throw FileError(path + ": cannot be read");
  try {
    if (load_sensor(path) != used) throw FileError(path + ": is not what the finder was made with");
  } catch (const SensorError& e) {
    throw FileError(e.what());
  }
  return {sensor, path.substr(path.find_last_of('/') + 1), sha256_hex(bytes), settings};
}

std::vector<std::byte> file_header(std::span<const SensorEntry> sensors) {
  if (sensors.empty() || sensors.size() > 2 || (sensors.size() == 2 && place(sensors[0].sensor) >= place(sensors[1].sensor)))
    return {};
  std::string json = "{\"sensors\":[";
  for (const SensorEntry& s : sensors) {
    if (!name_ok(s.file) || !sha_ok(s.sha256) || !settings_ok(s.settings)) return {};
    const bool pulse = s.sensor == BodySensor::pulse;
    const auto channel = static_cast<std::size_t>(pulse ? daq::Channel::pulse : daq::Channel::breath);
    nlohmann::ordered_json one;
    one["sensor"] = pulse ? "pulse" : "breath";
    one["channel"] = std::string(daq::kChannelNames[channel]);
    one["number"] = channel;
    one["file"] = s.file;
    one["sha256"] = s.sha256;
    if (&s != sensors.data()) json += ",";
    try {
      json += one.dump(-1, ' ', true);
    } catch (const nlohmann::json::exception&) {  // a name that is not UTF-8
      return {};
    }
    json.back() = ',';  // the settings go in before its last brace
    json += "\"settings\":" + json_of(s.settings) + "}";
  }
  json += "]}";
  std::vector<std::byte> out(kFileHeaderBytes + json.size());
  std::memcpy(out.data(), kFileMagic.data(), kFileMagic.size());
  put(out.data() + 4, kVersion);
  put(out.data() + 6, std::uint16_t{0});
  put(out.data() + 8, static_cast<std::uint32_t>(json.size()));
  put(out.data() + 12, crc32(json));
  std::memcpy(out.data() + kFileHeaderBytes, json.data(), json.size());
  return out;
}

File::File(const std::string& path, std::span<const SensorEntry> sensors) : path_(path) {
  const std::vector<std::byte> header = file_header(sensors);
  if (header.empty()) throw FileError(path + ": the sensors named for its header break a rule");
  for (const SensorEntry& s : sensors) seen_[place(s.sensor)].listed = true;
  file_ = ::open(path.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0644);  // never over a file that is there
  if (file_ < 0) throw FileError(path + ": cannot be made: " + std::strerror(errno));
  if (!put_all(file_, header)) {
    const std::string why = std::strerror(errno);
    ::close(file_);
    throw FileError(path + ": cannot be written: " + why);
  }
}

File::~File() {
  if (file_ >= 0) ::close(file_);
}

bool File::fail(const std::string& why) {
  if (error_.empty()) error_ = path_ + ": " + why;
  return false;
}

/// The rule that `m` breaks as the file's next message; none if it is one.
const char* File::refused(const Message& m) const noexcept {
  const Seen& seen = seen_[place(m.sensor)];
  if (!seen.listed) return "a message of a sensor that its header does not name";
  if (!seen.any) return m.kind == Kind::change ? nullptr : "a sensor's first message is not its state";
  if (m.run != seen.run) return "a message of another run";
  return m.sequence > seen.sequence ? nullptr : "a message out of its order";
}

bool File::write(std::span<const Message> messages) {
  if (!error_.empty()) return false;
  if (file_ < 0) return fail("is closed");
  std::vector<std::byte> bytes;
  bytes.reserve(messages.size() * kBytes);
  const char* wrong = nullptr;
  for (const Message& m : messages) {
    std::array<std::byte, kBytes> one{};
    wrong = encode(m, one) ? refused(m) : "a message breaks a rule of the contract";
    if (wrong) break;
    seen_[place(m.sensor)] = {true, true, m.run, m.sequence};
    bytes.insert(bytes.end(), one.begin(), one.end());
  }
  if (!put_all(file_, bytes)) return fail(std::string("cannot be written: ") + std::strerror(errno));
  return wrong ? fail(wrong) : true;  // what came before it is written
}

bool File::close() {
  if (file_ < 0) return error_.empty();
  const bool kept = ::fsync(file_) == 0;
  const int why = errno;
  const bool closed = ::close(file_) == 0;
  file_ = -1;
  if (!kept || !closed) return fail(std::string("cannot be written: ") + std::strerror(kept ? errno : why));
  return error_.empty();
}

}  // namespace xspectator::bodymsg

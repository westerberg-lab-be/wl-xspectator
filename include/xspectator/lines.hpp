#pragma once

// Lines and steps (docs/contracts/page-message.md, "Lines" and "Steps"): each signal's confidence or level for the
// page, and the sets of one step gathered into one page message. wl_xspectator/linesref.py is the reference reading
// and the judge.
//
// `Lines::step` runs once a set beside `Signals::step`, allocates nothing and takes no lock. `Steps` runs off the path
// from image to signal: it may allocate.

#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>
#include <vector>

#include "xspectator/message.hpp"
#include "xspectator/page_message.hpp"
#include "xspectator/signals.hpp"

namespace xspectator {

/// One signal's line in one set.
struct Line {
  float value;         ///< the confidence or the level; NaN for none
  float threshold;     ///< what it is held against; NaN for none
  bool level = false;  ///< a sound's level, so a step keeps its highest; else a confidence, and it keeps its lowest
  bool kept = false;     ///< of an earlier set: its camera was not due in this one
  bool not_due = false;  ///< nothing the signal reads was due, so its state is an earlier set's too
};

class Lines {
 public:
  explicit Lines(const SignalSet& signals);

  /// One set's lines, in table order. The inputs are `Signals::step`'s; spans of the wrong size give no value, and an
  /// `out` of the wrong size is left as it was. A camera not due keeps the lines of the last set it was due in, so a new
  /// run needs a new `Lines`.
  void step(std::span<const message::Keypoint> keypoints, std::span<const std::uint8_t, message::kSlots> status,
            std::span<const float> features, std::span<Line> out) noexcept;

 private:
  Line line(std::size_t r, std::span<const message::Keypoint> keypoints, std::span<const std::uint8_t, message::kSlots> status,
            std::span<const float> features, std::span<const Line> out) noexcept;

  std::vector<Rule> rules_;
  std::vector<std::size_t> order_;
  std::vector<page::LineKind> kinds_;
  std::vector<std::size_t> faces_;
  std::size_t keypoints_ = 0;
  std::size_t features_ = 0;
  std::vector<float> scratch_;  // the likelihoods `present` sorts
  std::vector<Line> last_;      // of the last set each signal's camera was due in
};

class Steps {
 public:
  /// `head` is the signals message's table's: with neither a shape nor a calibration, no step says anything of a head.
  /// Throws std::invalid_argument if `step_ns` is not above 0.
  Steps(const SignalSet& signals, std::int64_t step_ns, const message::HeadEntry& head);

  /// Takes a set's states (`record.signals`), its head and times, and its lines. Gives the step before it once a set
  /// of a later step arrives; its `run`, `table_id`, `states` and `body` are left for the caller to fill. Throws
  /// std::invalid_argument if the states or the lines are not one a signal.
  std::optional<page::PageStep> add(const message::RecordView& record, std::span<const Line> lines);

 private:
  struct Row {
    bool on = false;
    std::uint8_t why = 0;
    Line line{};
    bool judged = false, drawn = false;  // a set of this step gave the state, the line; else an earlier one did
  };
  page::PageStep step() const;
  void add_head(const message::RecordView& record) noexcept;

  std::vector<Row> rows_;
  std::vector<std::optional<page::Side>> turned_;  // by signal: the side a `turned` one tells of
  std::int64_t step_ns_;
  std::optional<std::int64_t> number_;
  std::int64_t lab_us_ = 0;
  bool heads_;                         // whether a step says anything of a head
  std::optional<message::Head> head_;  // of the step's last set measured, else of its last set
  std::uint64_t head_set_ = 0;         // that set
  std::optional<page::Side> side_;     // in that set: the side it is turned away to
  std::uint8_t head_why_ = 0;          // the lowest why so far
};

namespace page {

/// The page's table for a signal file read against `table`: each signal's kind of line, and each keypoint's floor, the
/// highest of the signals that read it.
PageTable page_table(const SignalSet& signals, const message::Table& table, std::uint32_t run);

}  // namespace page

}  // namespace xspectator

"use strict";
// The behavior page: the mock-up wl-xcon's own page is matched to. It reads the page program (docs/contracts/
// page-server.md and page-message.md) and, for what is wl-xcon's to know, two made-up answers of the mock-up's server.
//
// The rule everything here keeps: what was not measured is never drawn as "off" or "calm", and a past picture is never
// shown without "Not live". Text from outside goes in by textContent only.
//
// Time. The page counts in "axis" time: the rig's clock, a step's number times 50 ms, in microseconds. `basis` turns it
// into lab time (from the newest step that knows lab time), which rewards, clock times and past pictures are in. The
// present is the newest live step's place, carried on by the browser's steady clock, so rows go on moving when steps
// stop. Before any live step it is the newest step's place as of when it was read. The browser's time of day is not used.

const SERVER = "";  // the page program's address; here the page and it are one
const CONSOLE = "/mock/console.json", REWARDS = "/mock/rewards.json";  // the mock-up's, no contract

const STEP = 50e3, MINUTE = 60e6;
const LATE = 250e3;          // the newest step may be this old before its absence is drawn
const DB_SPAN = 60;          // a level's row spans this many dB, its threshold in the middle
const MOVE_S = 1, FAR_S = 30;  // Earlier and Later, and the larger step beside each
const ANSWER_MS = 4000;      // looking back gives up after this
const ROW = 19, GROUP = 5, MOST_ROWS = 16;
const HIGH = 30, BETWEEN = 3;  // a value's row, and the space between two of them
const OPEN = 120;            // a zoomed row's height
const SETTLE_MS = 5000;      // a zoomed row's range grows at once, and shrinks no more often than this
const KEPT = "behavior.hidden";  // where the browser keeps the hidden rows' names
const COLOR = {calm: "#133427", drowsy: "#452d81", restless: "#e6a646", not_drinking: "#67b2ea", looking_away: "#6f809a"};
const NAME = {calm: "Calm", drowsy: "Drowsy", restless: "Restless", not_drinking: "Not drinking", looking_away: "Looking away",
  not_measured: "Not measured"};
const ORDER = ["drowsy", "restless", "not_drinking", "looking_away"];
const JUDGED = ["drowsy", "restless", "looking_away"];  // a step's three states, in its order
const PAPER = "#faf8f3", AMBER = "#e6a646", AMBER_SOFT = "#382a12", SLATE = "#6f809a", GROUND = "#0b111d", TEAL = "#12a5a1",
  SKY = "#67b2ea", QUIET = "#55606f";
const OFF = 0, ON = 1, UNKNOWN = 2, NO_DATA = 8, LEARNING = 9, TOO_ROUGH = 11;
const NO_ANSWER = 90, NO_LAB_TIME = 91;  // the page's own whys, of what wl-xcon knows: numbers no message will use
const WHY = {1: "no picture from the camera", 2: "the lamp is not right", 3: "the model is missing", 4: "no sound input",
  5: "not calibrated", 6: "not set up", 7: "points unsure", 8: "no data", 9: "learning its usual",
  10: "hidden by the stereoscope", 11: "too rough", [NO_ANSWER]: "no answer from wl-xcon", [NO_LAB_TIME]: "lab time unknown"};
// Why a rate of the body is not measured. These numbers are the body message's own: a 6 is another thing here than above.
const BODY_WHY = {1: "sensor box not heard", 2: "input not in use", 3: "sync signal missing", 4: "nothing found: is it on the animal?",
  5: "signal too large", 6: "unsteady", 7: "starting", [NO_DATA]: WHY[NO_DATA], 9: "juice was given", 10: "reward times not heard"};
/** The body's sensors, by their keys in a step's `body`. `own` is the range a row starts at, `grow` the steps it widens in. */
const SENSORS = [{key: "heart", short: "Heart", name: "Heart rate", own: {low: 90, high: 150}, grow: 30, least: 10},
  {key: "breath", short: "Breath", name: "Breathing", own: {low: 10, high: 50}, grow: 10, least: 5}];
const LINKS = [["hand", "wrist"], ["wrist", "elbow"], ["elbow", "shoulder"], ["shoulder", "hip"], ["hip", "foot"]]
  .flatMap(([a, b]) => ["_l", "_r"].map((s) => [a + s, b + s])).concat([["shoulder_l", "shoulder_r"], ["hip_l", "hip_r"]]);

const $ = (id) => document.getElementById(id);
const make = (tag, className, text) => {
  const made = document.createElement(tag);
  if (className) made.className = className;
  if (text !== undefined) made.textContent = text;
  return made;
};
const say = (node, text) => { if (node.textContent !== text) node.textContent = text; };
const last = (list) => list[list.length - 1];

// ---- What is known ----------------------------------------------------------------------------------------------------

let page = null;         // /table's answer, once there is a table
let steps = new Map();   // number -> step, a little more than the last minute
let newest = null, newestAt = 0;  // the newest step, and when it came (performance.now): of a table before, its times alone hold
let free = null;         // whether the head is free, as the newest step said it, kept until one says otherwise; null: none has yet
let worn = [];           // those of SENSORS that are set up on this rig, as the newest step said it, kept like `free`
let runs = [];           // the whole session as this page saw it: {from, to, on: [states], why: [3 whys]}, axis time
let basis = null;        // lab time less axis time
let ahead = null;        // axis time less this browser's steady clock, from the live steps
let told = null, toldAt = -1e9;        // wl-xcon's made-up answer, and when it came
let rewards = null, rewardsAt = -1e9;
let hidden = keptHidden();  // the keys of the rows not drawn, those of other tables too
let zoomed = null;       // the row whose axis is zoomed: {key, range: {low, high, unit} or null, at (performance.now)}
let back = null;         // looking back: {at (axis), until (this browser's clock, ms)}

const gapUs = () => page.gap_s * 1e6;
const fresh = (at) => performance.now() - at < 3500;
const toLab = (at) => basis === null ? null : at + basis;
/** The newest step to read signals, states and the head from: null until one of this table has come. */
const current = () => newest !== null && newest.table_id === page.table.table_id ? newest : null;
/** The same, or null once it is too old to say what is now. */
const heard = (now) => present() === null || now - (newest.step + 1) * STEP > LATE ? null : current();
const labKnown = () => newest !== null && newest.lab_us !== 0;

/** The present, axis time; null while nothing says where it is. */
function present() {
  if (ahead !== null) return performance.now() * 1000 + ahead;
  // Until a live step comes nothing says that the minute it was given is now: the silence is taken as reached already.
  if (newest !== null && basis !== null) return (newest.step + 1) * STEP + gapUs() + (performance.now() - newestAt) * 1000;
  return null;  // only old steps, of an unknown time
}

function forget(everything) {
  steps = new Map();
  if (everything) {
    newest = null; runs = []; basis = null; ahead = null;
    if (back) goLive();
    for (const camera of cameras) camera.clear();
  }
}

function takeTable(answer) {
  if (!answer.table) return;
  const same = page && page.table.table_id === answer.table.table_id;
  const run = page && page.table.run === answer.table.run;
  page = answer;
  if (same) return;
  forget(!run);
  layRows();
  layShares();
  layCameras();
  if (back) {  // looked for again: a picture that is still on its way has the points of the table before
    const {at, until} = back;
    for (const camera of cameras) camera.showPast();
    lookBack(at);
    back.until = until;
  }
  fetchSteps();
  ask();
}

function keep(step) {
  steps.set(step.step, step);
  if (current() === null || step.step >= newest.step) {
    if (newest === null || step.step > newest.step) newestAt = performance.now();  // reading it again does not make it new
    newest = step;
    free = step.head !== null;
    worn = SENSORS.filter(({key}) => step.body[key] !== null);
    if (step.lab_us) basis = step.lab_us - step.step * STEP;
  }
}

/** One step after the others: into the record of the session, with what is missing before it. */
function record(step) {
  const from = step.step * STEP, before = last(runs);
  if (before && from < before.to) return;
  if (before && from > before.to) push({from: before.to, to: from, on: [], why: [NO_DATA, NO_DATA, NO_DATA]});
  push({from, to: from + STEP, on: JUDGED.filter((_, i) => step.states[i].state === ON),
    why: step.states.map((s) => s.state === UNKNOWN ? s.why : 0)});
}

function push(run) {
  const before = last(runs);
  if (before && before.to === run.from && String(before.on) === String(run.on) && String(before.why) === String(run.why)) before.to = run.to;
  else runs.push(run);
}

function takeLive(step) {
  if (!page || step.table_id !== page.table.table_id) return;
  keep(step);
  record(step);
  // The least delayed step tells the present best; 100 ppm of give, for two clocks that do not run alike.
  const seen = (step.step + 1) * STEP - performance.now() * 1000;
  ahead = ahead === null ? seen : Math.max(seen, ahead - STEP * 1e-4);
  const oldest = newest.step - (MINUTE + 5e6) / STEP;
  for (const number of steps.keys()) { if (number >= oldest) break; steps.delete(number); }
}

/** The last minute as the page program holds it; steps that came meanwhile stay. */
async function fetchSteps() {
  let held;
  try { held = await (await fetch(SERVER + "/steps")).json(); } catch { return; }
  held = held.filter((s) => page && s.table_id === page.table.table_id);
  if (!held.length) return;
  for (const step of held) if (!steps.has(step.step)) keep(step);
  steps = new Map([...steps].sort((a, b) => a[0] - b[0]));
  const from = held[0].step * STEP;
  runs = runs.filter((r) => r.from < from);
  if (runs.length) last(runs).to = Math.min(last(runs).to, from);
  for (const step of steps.values()) if (step.step >= held[0].step) record(step);
}

function listen() {
  const live = new EventSource(SERVER + "/live");
  live.onopen = fetchSteps;
  live.addEventListener("table", (e) => takeTable(JSON.parse(e.data)));
  live.addEventListener("step", (e) => takeLive(JSON.parse(e.data)));
  live.addEventListener("picture", (e) => { const n = JSON.parse(e.data); if (cameras[n.slot]) cameras[n.slot].hear(n); });
  live.onerror = () => { if (live.readyState === EventSource.CLOSED) { live.close(); setTimeout(listen, 1000); } };
}

/** What wl-xcon knows. Its own page has this already; the mock-up asks once a second. */
async function ask() {
  const get = async (path) => { const got = await fetch(path); if (!got.ok) throw new Error(path); return got.json(); };
  try { told = await get(CONSOLE); toldAt = performance.now(); } catch { /* it goes stale, and the page says so */ }
  try { rewards = (await get(REWARDS)).rewards; rewardsAt = performance.now(); } catch { /* the same */ }
}

// ---- The state, combined ----------------------------------------------------------------------------------------------

/** Until when, in axis time, wl-xcon's answer says anything: for ever while it is fresh, else until it came. */
const toldUntil = (now) => !told || basis === null ? -Infinity : fresh(toldAt) ? Infinity : now - (performance.now() - toldAt) * 1000;

/** Its spans, up to there. One without an end still goes on. */
const spans = (list, until) => basis === null || !list ? [] : list.map((s) => ({from: s.from_us - basis,
  to: Math.min(s.to_us === null ? Infinity : s.to_us - basis, until)})).filter((s) => s.from < s.to);
const eyesOf = (now) => {
  const eyes = told && told.eyes || {}, until = toldUntil(now);
  return {judging: spans(eyes.judging, until), drowsy: spans(eyes.drowsy, until)};
};
const within = (list, at) => list.some((s) => s.from <= at && at < s.to);
/** Why "not drinking" is not known at `at`, or 0. */
const dryWhy = (at, now) => basis === null ? NO_LAB_TIME : at < toldUntil(now) && told.not_drinking ? 0 : NO_ANSWER;
/** Looking away is not set up yet, and says so in words; any other reason leaves the state unknown. */
const awayWhy = (why) => why === 5 || why === 6 ? 0 : why;

/** The session until `now` as stretches {from, to, key, why}: `key` the states that hold joined by "+", "calm" or
 *  "not_measured"; `why` those of the four states, 0 where known. Nothing is calm while one of them is not known.
 *  wl-xcon's work, done here for the mock-up. */
function combined(now) {
  const raw = [];
  if (told && told.before && basis !== null) {
    let at = told.session_start_us - basis;
    const until = Math.min(told.before_to_us - basis, runs.length ? runs[0].from : now);
    for (const s of told.before) {
      const from = Math.max(s.from_us - basis, at), to = Math.min(s.to_us - basis, until);
      if (from >= until) break;
      if (from > at) raw.push({from: at, to: from, on: [], why: [NO_DATA, NO_DATA, NO_DATA]});  // left out of its record
      if (to > from) raw.push({from, to, on: s.states, why: [0, 0, 0], told: true});
      at = Math.max(at, to);
    }
    if (at < until) raw.push({from: at, to: until, on: [], why: [NO_DATA, NO_DATA, NO_DATA]});
    if (runs.length && until < runs[0].from) raw.push({from: until, to: runs[0].from, on: [], why: [NO_DATA, NO_DATA, NO_DATA]});
  }
  raw.push(...runs);
  const end = raw.length ? last(raw).to : now - MINUTE;
  if (now - end > LATE) raw.push({from: end, to: now, on: [], why: [NO_DATA, NO_DATA, NO_DATA]});

  const until = toldUntil(now), dry = spans(told && told.not_drinking && told.not_drinking.spans, until), eyes = eyesOf(now);
  const pieces = [];
  const add = (from, to, key, why) => {
    const before = last(pieces);
    if (before && before.key === key && String(before.why) === String(why)) before.to = to; else pieces.push({from, to, key, why});
  };
  for (const run of raw) {
    if (run.told) { add(run.from, run.to, name(run.on) || "calm", [0, 0, 0, 0]); continue; }
    const down = run.why.every((w) => w === NO_DATA);  // our program was: "not drinking" rests on its licks
    const cuts = [run.from, run.to];
    for (const at of [until, ...[...dry, ...eyes.drowsy, ...eyes.judging].flatMap((s) => [s.from, s.to])]) if (at > run.from && at < run.to) cuts.push(at);
    cuts.sort((a, b) => a - b);
    for (let i = 0; i + 1 < cuts.length; ++i) {
      const at = cuts[i], on = [...run.on];
      if (!down && within(dry, at)) on.push("not_drinking");
      if (within(eyes.drowsy, at) && !on.includes("drowsy")) on.push("drowsy");
      const unknown = [within(eyes.judging, at) ? 0 : run.why[0], run.why[1], awayWhy(run.why[2]), down ? NO_DATA : dryWhy(at, now)];
      add(at, cuts[i + 1], name(on) || (unknown.some(Boolean) ? "not_measured" : "calm"), unknown);
    }
  }
  return settled(pieces, (p) => p.key === "not_measured", (p, before) => ({...p, key: before.key, short: true}));
}

const name = (on) => ORDER.filter((s) => on.includes(s)).join("+");

/** A run of gaps shorter than the setting is given to `calmly`; a longer one stays as it is, from its start. */
function settled(pieces, isGap, calmly) {
  const out = [];
  for (let i = 0; i < pieces.length;) {
    let j = i;
    while (j < pieces.length && isGap(pieces[j])) ++j;
    if (j === i) { out.push(pieces[i++]); continue; }
    const short = last(pieces.slice(i, j)).to - pieces[i].from < gapUs(), before = last(out);
    for (; i < j; ++i) out.push(short && before ? calmly(pieces[i], before) : pieces[i]);
  }
  const merged = [];
  for (const p of out) {
    if (merged.length && last(merged).key === p.key) last(merged).to = p.to; else merged.push({...p});
  }
  return merged;
}

/** A row's last minute as stretches {from, to, key: "on" | "off" | "short" | "gap", why}; `says(step)` is [state, why]. */
function stretchesOf(says, from, now) {
  const pieces = [];
  const add = (a, b, key, why) => {
    const before = last(pieces);
    const piece = before && before.key === key ? before : {from: a, key, why, lasted: new Map()};
    if (piece !== before) pieces.push(piece);
    piece.to = b;
    piece.lasted.set(why, (piece.lasted.get(why) || 0) + b - a);
    if (piece.lasted.get(why) > piece.lasted.get(piece.why)) piece.why = why;  // the reason that held longest
  };
  const first = Math.floor(from / STEP) - Math.ceil(gapUs() / STEP);  // so that a gap leaving at the left keeps its length
  for (let number = first; number * STEP < now; ++number) {
    const step = steps.get(number), at = number * STEP;
    if (!step) { if (newest && number > newest.step && now - (newest.step + 1) * STEP <= LATE) break; add(at, Math.min(at + STEP, now), "gap", NO_DATA); continue; }
    const [state, why] = says(step);
    add(at, at + STEP, state === ON ? "on" : state === UNKNOWN ? "gap" : "off", why);
  }
  for (const p of pieces) if (p.key === "gap" && p.to - p.from < gapUs()) p.key = "short";
  return pieces.filter((p) => p.to > from);
}

// ---- Drawing ----------------------------------------------------------------------------------------------------------

function sized(canvas, height) {
  const width = canvas.clientWidth, dense = window.devicePixelRatio || 1;
  if (height !== undefined && canvas.style.height !== `${height}px`) canvas.style.height = `${height}px`;
  const high = height === undefined ? canvas.clientHeight : height;
  const w = Math.round(width * dense), h = Math.round(high * dense);
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  const c = canvas.getContext("2d");
  c.setTransform(dense, 0, 0, dense, 0, 0);
  c.clearRect(0, 0, width, high);
  return [c, width, high];
}

/** Dashed amber: not measured. */
function amber(c, x, y, w, h) {
  c.fillStyle = AMBER_SOFT;
  c.fillRect(x, y, w, h);
  c.strokeStyle = AMBER;
  c.lineWidth = 1;
  c.setLineDash([3, 2]);
  if (w > 2) c.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1); else { c.fillStyle = AMBER; c.fillRect(x, y, w, h); }
  c.setLineDash([]);
}

/** One stretch of a state strip: one color, or 45 degree stripes 7 px wide in the colors that hold. */
function stretch(c, key, x, y, w, h) {
  if (key === "not_measured") return amber(c, x, y, w, h);
  const held = key.split("+");
  c.save();
  c.beginPath();
  c.rect(x, y, w, h);
  c.clip();
  if (held.length === 1) { c.fillStyle = COLOR[key]; c.fillRect(x, y, w, h); }
  else {
    c.translate(x, y);
    c.rotate(Math.PI / 4);
    const far = (w + h) / Math.SQRT2;
    for (let k = 0; k * 7 < far; ++k) { c.fillStyle = COLOR[held[k % held.length]]; c.fillRect(k * 7, -w - h, 7, 2 * (w + h)); }
  }
  c.restore();
  if (held.includes("drowsy")) {
    c.strokeStyle = PAPER;
    c.lineWidth = 1;
    if (w > 3) c.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
  }
}

function strip(canvas, pieces, from, to) {
  const [c, width, height] = sized(canvas), y = 1, h = height - 2;
  const at = (t) => (t - from) / (to - from) * width;
  const place = (p) => {
    let a = Math.max(0, at(p.from)), b = Math.min(width, at(p.to));
    if (b - a < 2) { a = Math.round(Math.max(0, Math.min(a, width - 2))); b = a + 2; }  // nothing that held vanishes
    stretch(c, p.key, a, y, b - a, h);
  };
  const shown = pieces.filter((p) => p.to > from && p.from < to);
  shown.filter((p) => p.key === "calm").forEach(place);
  shown.filter((p) => p.key !== "calm").sort((p, q) => q.to - q.from - (p.to - p.from)).forEach(place);
  return [c, at, height];
}

function upright(c, x, height, color, width, dash) {
  if (width === 1) x = Math.floor(x) + 0.5;  // on one column of pixels, or it is a gray blur
  c.strokeStyle = color;
  c.lineWidth = width;
  c.setLineDash(dash);
  c.beginPath();
  c.moveTo(x, 0);
  c.lineTo(x, height);
  c.stroke();
  c.setLineDash([]);
}

/** The rows of the last minute, in order, hidden ones too: {key, name, group, chart, says(step) -> [state, why], signal's `i`
 *  or a value's `read`, ...}. `key` is what the browser keeps. While drawn a row has its `top` and `high` in its chart. */
let rows = [];
let laid = "", shared = "";  // what of the rig they, and the shares, were laid out for: a click lays out the rows alone
const fitted = () => [headFree(), ...worn.map((s) => s.key)].join();
const drawn = (chart) => rows.filter((r) => r.chart === chart && !hidden.has(r.key));
const highOf = (row) => zoomed && zoomed.key === row.key ? OPEN : row.chart === "rows" ? ROW : HIGH;

const HEAD_ANGLES = [["turn", "left", "right", "left to right"], ["nod", "up", "down", "up to down"], ["tilt", "left", "right", "left to right"]];
/** The message's tilt is positive toward its right shoulder: turned round here, so that left is up in both rows. */
const signed = (axis, deg) => axis === 2 ? -deg : deg;
const degrees = (axis, v) => { const n = Math.abs(Math.round(v)); return `${n}°${n ? ` ${HEAD_ANGLES[axis][v > 0 ? 1 : 2]}` : ""}`; };
/** An error is never said to be 0: that would be "exact". */
const angleWords = (axis, [value, error]) => `${degrees(axis, value)} ± ${Math.max(1, Math.round(error))}°`;

/** A value's row: `read(step)` gives [value, its error] or null; `own` is its range, `about` what its gaps are named by. */
const headRows = () => HEAD_ANGLES.map(([name, , , across], axis) => ({
  key: `head:${name}`, name: `Head ${name}`, about: "Head", group: "head", chart: "values", angle: true, own: {low: -45, high: 45}, least: 4, finest: 1, note: `45° ${across}`,
  says: (step) => step.head ? [step.head.state, step.head.why] : [UNKNOWN, NO_DATA],
  read: (step) => step.head && step.head.deg ? [signed(axis, step.head.deg[axis]), step.head.deg_error[axis]] : null,
  words: (pair) => angleWords(axis, pair), end: (v) => degrees(axis, v)}));

/** Twice the error, rounded up: never "± 0". */
const rateWords = ([rate, error]) => [String(Math.round(rate)), `a minute, ± ${Math.max(1, Math.ceil(2 * error))}`];
const rateRange = ({low, high}) => `${low} to ${high} a minute`;

const bodyRows = () => worn.map(({key, name, own, grow, least}) => ({
  key: `body:${key}`, name, about: name, group: "body", chart: "values", own, grow, least, finest: 1, limits: [0, Infinity],
  note: rateRange(own), whys: BODY_WHY,
  says: (step) => step.body[key] ? [step.body[key].state, step.body[key].why] : [UNKNOWN, NO_DATA],
  read: (step) => step.body[key] && step.body[key].rate !== null ? [step.body[key].rate, step.body[key].rate_error] : null,
  words: (pair) => rateWords(pair).join(" "), end: (v) => `${Math.round(v)} a minute`}));
const whyOf = (row, why) => (row.whys || WHY)[why];

const signalRows = () => page.table.signals.map(({name, line}, i) => ({
  key: `signal:${name}`, name: page.signals[i].label, group: page.signals[i].group, chart: "rows", i, level: line === "level", line,
  limits: line === "confidence" ? [0, 1] : null, least: line === "level" ? 2 : 0.1, finest: line === "level" ? 1 : 0.01, says: (step) => step.signals[i],
  read: (step) => line === "none" || step.signals[i][2] === null ? null : [step.signals[i][2], 0],
  end: (v, unit) => line === "level" ? `${Math.round(v)} dB`.replace("-", "−") : v.toFixed(unit < 0.1 ? 2 : 1)}));

/** The lowest and the highest `row` shows of the last minute, twice the error included; null for no value. */
function extent(row, from) {
  let low = Infinity, high = -Infinity;
  for (let number = Math.floor(from / STEP); newest && number <= newest.step; ++number) {
    const step = steps.get(number), pair = step && row.read(step);
    if (pair) { low = Math.min(low, pair[0] - 2 * pair[1]); high = Math.max(high, pair[0] + 2 * pair[1]); }
  }
  return low > high ? null : {low, high};
}

/** The range a row that is not zoomed is drawn in. A rate's grows in whole steps, so that nothing of the last minute is cut, and
 *  so goes back once everything has fitted the smaller one for a whole minute. No rate is below 0: a band is cut there. */
function ownRange(row, from) {
  const held = row.grow && extent(row, from);
  if (!held) return row.own;
  const steps = (beyond) => Math.max(0, Math.ceil(beyond / row.grow)) * row.grow;
  return {low: Math.max(0, row.own.low - steps(row.own.low - held.low)), high: row.own.high + steps(held.high - row.own.high)};
}

/** The range that holds all of that in round steps, for the zoom; null for no value. */
function rangeOf(row, from) {
  const held = extent(row, from);
  if (!held) return null;
  const {low, high} = held;
  const rough = Math.max(high - low, row.least) / 10, ten = 10 ** Math.floor(Math.log10(rough));
  const unit = Math.max(row.finest, [1, 2, 5, 10].map((n) => n * ten).find((u) => u >= rough * 0.999));
  let first = Math.floor(low / unit + 1e-6), end = Math.ceil(high / unit - 1e-6);
  while ((end - first) * unit < row.least * 0.999) { --first; ++end; }
  if (row.limits) { first = Math.max(first, row.limits[0]); end = Math.min(end, Math.round(row.limits[1] / unit)); }
  return {low: first * unit, high: end * unit, unit};
}

/** The zoomed row's range: wider at once when something would leave it, narrower only now and then. */
function zoomRange(row, from) {
  const next = rangeOf(row, from), was = zoomed.range, now = performance.now();
  if (!next || !was || next.low < was.low - 1e-9 || next.high > was.high + 1e-9 || now - zoomed.at > SETTLE_MS) {
    zoomed.range = next;
    zoomed.at = now;
  }
  const range = zoomed.range, label = row.label;
  say(label.querySelector(".top-end"), range ? row.end(range.high, range.unit) : "no value");
  say(label.querySelector(".low-end"), range ? row.end(range.low, range.unit) : "");
  return range;
}

/** The rows of one chart; [its context, time -> x, its height]. */
function drawChart(chart, from, now) {
  const list = drawn(chart), [c, width, height] = sized($(chart), list.length ? last(list).top + last(list).high : 0);
  const at = (t) => (t - from) / MINUTE * width;
  for (const row of list) {
    const open = zoomed && zoomed.key === row.key, range = open ? zoomRange(row, from) : ownRange(row, from);
    if (row.grow && !open) say(row.label.querySelector("small"), rateRange(range));
    c.save();
    c.beginPath();
    c.rect(0, row.top, width, row.high);
    c.clip();
    (chart === "rows" ? drawSignal : drawValue)(c, row, at, width, from, range);
    c.restore();
  }
  return [c, at, height];
}

/** A break in the ground itself, with dots: a gap too short to matter. */
function shortGap(c, a, b, top, high, middle) {
  c.clearRect(a, top, Math.max(3, b - a), high);
  c.fillStyle = SLATE;
  for (let x = a + 0.5; x < Math.max(b - 1, a + 1); x += 5) c.fillRect(x, middle, 2, 2);
}

function dashedLine(c, path, color) {
  c.lineWidth = 1;
  c.strokeStyle = color;
  c.setLineDash([2, 3]);
  c.stroke(path);
  c.setLineDash([]);
}

function drawSignal(c, row, at, width, from, range) {
  const {i, top, high, level} = row, bar = top + high - 6;
  c.fillStyle = GROUND;
  c.fillRect(0, top + 1, width, high - 2);
  for (const p of row.pieces) {
    const a = Math.max(0, at(p.from)), b = Math.min(width, at(p.to));
    if (p.key === "on") { c.fillStyle = TEAL; c.fillRect(a, bar, Math.max(2, b - a), 5); }
    else if (p.key === "gap") amber(c, a, bar, b - a, 5);
    else if (p.key === "short") shortGap(c, a, b, top + 1, high - 2, bar + 1.5);
  }
  if (row.line === "none" || range === null) return;
  const room = high - 8, y = (value, threshold) => {
    const share = range ? (value - range.low) / (range.high - range.low) : level ? 0.5 + (value - threshold) / DB_SPAN : value;
    return top + 2 + room * (1 - Math.max(0, Math.min(1, share)));
  };
  const inside = (limit) => !range || (limit >= range.low && limit <= range.high);  // a threshold outside the zoom is not at its edge
  const trace = new Path2D(), dashes = new Path2D();
  let drawing = false, dashing = null;
  for (let number = Math.floor(from / STEP); number <= (newest ? newest.step : 0); ++number) {
    const step = steps.get(number), said = step && step.signals[i], x = Math.max(0, at((number + 0.5) * STEP));
    const limit = said ? said[3] : null, height = limit === null || !inside(limit) ? null : y(limit, limit);
    if (height !== dashing && height !== null) dashes.moveTo(x, height);
    if (height !== null) dashes.lineTo(x, height);
    dashing = height;
    if (!said || said[2] === null || (level && limit === null)) { drawing = false; continue; }
    if (drawing) trace.lineTo(x, y(said[2], limit)); else trace.moveTo(x, y(said[2], limit));
    drawing = true;
  }
  dashedLine(c, dashes, QUIET);
  c.strokeStyle = level ? SKY : PAPER;
  c.stroke(trace);
}

/** A value as a line in a gray band of twice its error; an angle's over a dashed zero. */
function drawValue(c, row, at, width, from, range) {
  const {top, high} = row, {low, high: most} = range || row.own, middle = top + high / 2;
  const y = (v) => top + high - 2 - Math.max(0, Math.min(1, (v - low) / (most - low))) * (high - 4);
  c.fillStyle = GROUND;
  c.fillRect(0, top, width, high);
  if (row.angle && range !== null && low <= 0 && most >= 0) {
    const zero = new Path2D(), at0 = Math.floor(y(0)) + 0.5;
    zero.moveTo(0, at0);
    zero.lineTo(width, at0);
    dashedLine(c, zero, SLATE);
  }
  for (const p of row.pieces) {
    const a = Math.max(0, at(p.from)), b = Math.min(width, at(p.to));
    if (p.key === "gap") { c.fillStyle = GROUND; c.fillRect(a, top, b - a, high); amber(c, a, middle - 4, b - a, 8); }
    else if (p.key === "short") shortGap(c, a, b, top, high, middle - 1);
  }
  let run = [];
  const end = () => {  // each stretch by itself: nothing is drawn across what was not measured
    if (run.length) {
      if (run.length === 1) run.push([run[0][0] + STEP / MINUTE * width, ...run[0].slice(1)]);
      const band = new Path2D(), line = new Path2D();
      run.forEach(([x, v, e], k) => { band[k ? "lineTo" : "moveTo"](x, y(v + 2 * e)); line[k ? "lineTo" : "moveTo"](x, y(v)); });
      for (const [x, v, e] of run.reverse()) band.lineTo(x, y(v - 2 * e));
      c.fillStyle = QUIET;
      c.fill(band);
      c.strokeStyle = PAPER;
      c.lineWidth = 1.2;
      c.stroke(line);
    }
    run = [];
  };
  for (let number = Math.floor(from / STEP); newest && number <= newest.step; ++number) {
    const step = steps.get(number), pair = step && row.read(step);
    if (!pair || (row.angle && run.length && Math.abs(pair[0] - last(run)[1]) > 180)) end();  // from 180 left to 180 right is one way round
    if (pair) run.push([Math.max(0, at((number + 0.5) * STEP)), ...pair]);
  }
  end();
}

const clock = (lab, tenths) => {
  if (!lab) return "";
  const d = new Date(lab / 1000), two = (n) => String(n).padStart(2, "0");
  return `${two(d.getHours())}:${two(d.getMinutes())}` + (tenths === undefined ? "" : `:${two(d.getSeconds())}`)
    + (tenths ? `.${Math.floor(d.getMilliseconds() / 100)}` : "");
};
const ago = (us) => {
  const s = Math.max(0, Math.round(us / 1e6));
  return s < 60 ? `${s} s ago` : `${Math.floor(s / 60)} min ${s % 60} s ago`;
};
const since = (lab) => lab ? `, since ${clock(lab, false)}` : "";

/** Every reward since a minute ago, as a place in it; none while a side's lab time is unknown. */
function rewardMarks(from, now) {
  if (!labKnown() || !fresh(rewardsAt) || !rewards || rewards.some((r) => !r.lab_us)) return [];
  return rewards.map((r) => r.lab_us - basis).filter((t) => t > from && t <= now);
}

function drawMarks(marks, from, width) {
  const box = $("marks");
  let used = 0, right = -100;
  for (const t of marks) {
    const x = Math.max(18, Math.min(width - 18, (t - from) / MINUTE * width));
    if (x - right < 44) continue;  // its line is drawn; the word would run into the one before
    right = x;
    const label = box.children[used] || box.appendChild(make("span", "", "reward"));
    label.style.left = `${x}px`;
    label.hidden = false;
    ++used;
  }
  for (; used < box.children.length; ++used) box.children[used].hidden = true;
}

let stateStretches = [], sessionStretches = [], shownFrom = 0, sessionFrom = 0, shownNow = 0;

function draw() {
  if (laid !== fitted()) layRows();
  if (shared !== fitted()) layShares();
  const now = present();
  const at = now === null ? 0 : now;
  const from = at - MINUTE;
  shownFrom = from; shownNow = at;
  const pieces = now === null ? [{from: from, to: at, key: "not_measured", why: [NO_DATA]}] : combined(now);
  sessionStretches = pieces;
  stateStretches = pieces.filter((p) => p.to > from);
  if (stateStretches.length && stateStretches[0].from > from) stateStretches.unshift({from, to: stateStretches[0].from, key: "not_measured", why: [NO_DATA]});
  sessionFrom = pieces.length ? pieces[0].from : from;
  strip($("session"), pieces, sessionFrom, at);
  const axis = $("session-axis").children;
  say(axis[0], basis === null ? "lab time unknown" : clock(toLab(sessionFrom)));
  say(axis[1], basis === null ? "" : clock(toLab((sessionFrom + at) / 2)));

  const [top, x, high] = strip($("state"), stateStretches, from, at);
  // Each row's stretches, the hidden ones' too: what is said of gaps does not depend on what is drawn.
  for (const row of rows) row.pieces = stretchesOf(row.says, from, at);
  const width = $("rows").clientWidth, marks = rewardMarks(from, at);
  const charts = [[top, high], ...["rows", "values"].map((id) => drawChart(id, from, at)).map(([c, , deep]) => [c, deep])];
  for (const t of marks) for (const [c, deep] of charts) upright(c, x(t), deep, PAPER, 1, [1, 2]);
  drawMarks(marks, from, width);
  const line = back && back.at >= from ? x(back.at) : null;
  if (line !== null) for (const [c, deep] of charts) upright(c, line, deep, PAPER, 2.5, []);
  sayAxis(line, width, at);
  sayStates(last(pieces), pieces, at);
  sayGaps();
  sayRates(at);
  sayHead(at);
  sayCameras(at);
}

function sayAxis(line, width, now) {
  const [start, middle, end, mark] = $("axis").children;
  mark.hidden = line === null;
  let x = -1000;
  if (line !== null) {
    say(mark, ago(now - back.at));
    const half = 32;
    x = Math.max(half, Math.min(width - half, line));
    mark.style.left = `${x}px`;
  }
  start.style.visibility = x < 115 ? "hidden" : "";
  if (x === -1000) start.style.visibility = "";
  middle.style.visibility = Math.abs(x - width / 2) < 62 ? "hidden" : "";
  end.style.visibility = width - x < 75 ? "hidden" : "";
}

// ---- Words ------------------------------------------------------------------------------------------------------------

function chips(box, key) {
  if (box.dataset.key === key) return;
  box.dataset.key = key;
  box.replaceChildren(...key.split("+").map((s) => make("span", `chip ${s}`, NAME[s])));
}

/** `parts`, each [a name to stress or "", the words]. */
function phrases(box, parts) {
  const text = JSON.stringify(parts);
  if (box.dataset.said === text) return;
  box.dataset.said = text;
  box.replaceChildren(...parts.map(([strong, words]) => {
    const part = make("span");
    if (strong) part.append(make("b", "", strong), ` ${words}`); else part.append(words);
    return part;
  }));
  tighten();
}

/** Words of two lines take their room from the spaces around them, so that the cameras stay in the window. */
function tighten() {
  const panel = $("words").closest(".panel");
  panel.classList.remove("tight");
  panel.classList.toggle("tight", $("words").clientHeight > 20);
}
window.addEventListener("resize", tighten);

function restlessWords(sources) {
  const most = {};
  for (const {source, against, factor} of sources) {
    const kind = source === "shaking" ? "shaking" : "moving";
    most[kind] ??= {};
    if (factor !== null) most[kind][against] = Math.max(most[kind][against] || 0, factor);
  }
  const words = Object.entries(most).map(([kind, by]) => {
    const said = [];
    if (by.sessions) said.push(`${by.sessions.toFixed(1)} × its usual`);
    if (by.today) said.push(`${by.today.toFixed(1)} × the start of today`);
    return `${kind} ${said.join(", ") || "more than its usual"}`;
  });
  return words.join("; ") || "more than its usual";
}

/** The newest steps held, over the time a gap may last: what is said of them does not flicker with one step. */
function lately() {
  const held = [];
  for (let k = newest.step; k > newest.step - gapUs() / STEP; --k) if (steps.has(k)) held.push(steps.get(k));
  return held;
}

/** What one of the three is judged without, all of `lately`: "judged without body left (no picture from the camera)". */
function judgedWithout(i) {
  const step = current();
  if (!step || step.states[i].state === UNKNOWN) return "";
  const by = new Map(), held = lately();
  for (const {source, why} of step.states[i].out) {
    if (held.every((s) => s.states[i].out.some((o) => o.source === source))) by.set(why, [...(by.get(why) || []), source.replaceAll("_", " ")]);
  }
  const and = (names) => names.length < 2 ? names.join() : `${names.slice(0, -1).join(", ")} and ${last(names)}`;
  return by.size ? `judged without ${[...by].map(([why, names]) => `${and(names)} (${WHY[why]})`).join(", ")}` : "";
}

/** Restless as last judged, of `lately`. */
const lastJudged = () => lately().map((s) => s.states[1]).find((s) => s.usual.length);

/** The rates now, beside the state's badge. What is not measured is so at once, with its reason. */
function sayRates(now) {
  const step = heard(now), parts = worn.map(({key, short}) => {
    const {why, rate, rate_error} = step && step.body[key] || {why: NO_DATA, rate: null};
    return rate === null ? [`${short} not measured, ${BODY_WHY[why]}`] : [short, ...rateWords([rate, rate_error])];
  });
  const box = $("rates"), text = JSON.stringify(parts);
  if (box.dataset.said === text) return;
  box.dataset.said = text;
  box.replaceChildren(...parts.map(([words, rate, rest]) => {
    const part = make("span", rate ? "rate" : "rate out");
    if (rate) part.append(make("span", "", words), make("b", "", rate), make("span", "", rest)); else part.append(words);
    return part;
  }));
  box.hidden = !parts.length;
  $("state-top").classList.toggle("rated", parts.length > 0);
  tighten();
}

/** From when its "today" counts, if that was after the session's first minute; else "". */
function todayFrom() {
  const from = (lastJudged() || {}).today_from_us, start = told && told.session_start_us;
  return from && start && from - start >= MINUTE ? `today counted from ${clock(from)}` : "";
}

/** Which usual restless is judged against. */
function usualWords() {
  const judged = lastJudged();
  if (!current()) return "not known";
  if (!judged) return current().states[1].why === LEARNING ? "learning" : "not in use";
  return !judged.usual.includes("past") ? "not enough history" : judged.usual.includes("today") ? "past days and today" : "past days";
}

/** Why one of the three has not been judged for longer than the setting: its why, or 0. */
function longUnknown(i, now) {
  if (!runs.length) return NO_DATA;
  let from = now, why = now - last(runs).to > LATE ? NO_DATA : 0;
  if (why) from = last(runs).to;
  for (let k = runs.length - 1; k >= 0 && runs[k].why[i]; --k) { from = runs[k].from; why = Math.min(why || 99, runs[k].why[i]); }
  return now - from >= gapUs() ? why : 0;
}

function sayStates(piece, pieces, now) {
  const key = piece ? piece.key : "not_measured", parts = [], held = key.split("+");
  chips($("chips"), key);
  chips($("side-chips"), key);
  const startOf = (state) => {  // when the page saw it begin
    let from = now;
    for (let k = pieces.length - 1; k >= 0 && pieces[k].key.split("+").includes(state); --k) from = pieces[k].from;
    return toLab(from);
  };
  const said = (i) => current() && current().states[i].state === ON ? current().states[i] : null;
  const without = (i) => { const words = judgedWithout(i); return words && `, ${words}`; };
  const silent = !newest || now - (newest.step + 1) * STEP >= gapUs();
  if (silent) parts.push(["", newest && basis !== null ? `Nothing received from the camera computer since ${clock(toLab((newest.step + 1) * STEP), false)}`
    : "Nothing received from the camera computer"]);
  if (held.includes("drowsy")) {
    const faces = said(0), eyes = within(eyesOf(now).drowsy, now);
    const by = [faces && "the face cameras", eyes && "the eye tracker"].filter(Boolean).join(" and ") || "the face cameras";
    parts.push(["Drowsy", `lids low, seen by ${by}${since(faces && faces.since_lab_us || startOf("drowsy"))}${without(0)}`]);
  }
  if (held.includes("restless")) {
    const state = said(1);
    parts.push(["Restless", `${state ? restlessWords(state.from) : "until a moment ago"}${since(state && state.since_lab_us || startOf("restless"))}${without(1)}`]);
  }
  if (held.includes("not_drinking")) parts.push(["Not drinking", `no licks after its rewards${since(startOf("not_drinking"))}`]);
  if (held.includes("looking_away")) parts.push(["Looking away", `head turned from the screen${since((said(2) || {}).since_lab_us || startOf("looking_away"))}${without(2)}`]);
  if (key === "calm") parts.push(["", "No state holds"]);
  if (!silent) {
    const eyesJudge = within(eyesOf(now).judging, now), from = told && told.not_drinking && told.not_drinking.judged_from_us;
    const dry = dryWhy(now, now), waiting = !dry && (!from || from > toLab(now)), off = [];
    const whys = JUDGED.map((_, i) => longUnknown(i, now));
    if (!whys[0] || eyesJudge) off.push("not drowsy");
    if (!whys[1]) off.push("not restless");
    if (!whys[2]) off.push("not looking away");
    // Something is not known, so "No state holds" cannot be said: what is known is.
    if (key === "not_measured" && off.length) parts.push(["", off.join(", ").replace(/^./, (c) => c.toUpperCase())]);
    JUDGED.forEach((state, i) => {
      const why = whys[i];
      if (!why && !held.includes(state) && judgedWithout(i)) parts.push([`${NAME[state]}:`, judgedWithout(i)]);
      if (why && !held.includes(state)) parts.push([`${NAME[state]}:`, i === 0 && eyesJudge ? `${WHY[why]}, judged by the eye tracker alone`
        : i === 2 && (why === 5 || why === 6) ? "not set up yet" : `not measured, ${WHY[why]}`]);
    });
    if (dry) parts.push(["Not drinking:", `not known, ${WHY[dry]}`]);
    if (waiting) parts.push(["Not drinking:", "no reward yet"]);
  }
  phrases($("words"), parts);

  // The numbers come from the camera program by wl-xcon: with either of them silent they are not known.
  const known = !silent && told && told.recording && fresh(toldAt) ? told.recording : null, warn = (node, text, bad) => { say(node, text); node.classList.toggle("warned", bad); };
  warn($("lost"), known ? `${known.pictures_lost_percent.toFixed(1)} %` : "not known", !known || known.pictures_lost_percent > 0);
  warn($("age"), silent ? newest && present() !== null ? ago(now - (newest.step + 1) * STEP).replace(" ago", " old") : "none" : known ? `${known.points_age_ms} ms old` : "not known", silent || !known);
  const all = page.table.cameras.length;
  warn($("recorded"), known ? known.cameras === all ? `all ${all} cameras` : `${known.cameras} of ${all} cameras` : "not known", !known || known.cameras !== all);
  $("recorded").classList.toggle("fine", Boolean(known) && known.cameras === all);
  const usual = silent ? "not known" : usualWords();
  warn($("usual"), usual, !usual.startsWith("past days"));
  const today = silent ? "" : todayFrom();
  say($("today-from"), today);
  $("today-from").hidden = !today;
  const own = told && fresh(toldAt) ? told.own_model : null;
  $("model").hidden = own === true;
  say($("model"), own === false ? "Not this animal’s own model" : "This animal’s own model: not known");
  warn($("hours"), known ? `${known.hours_left} h` : "not known", !known);
  warn($("files"), known ? String(known.files_waiting) : "not known", !known);
  shares.forEach(({of, name, node}) => {
    const held = known && known[of], share = held && Object.hasOwn(held, name) ? held[name] : undefined;
    warn(node, share === undefined ? "not known" : `${share.toFixed(1)} %`, share === undefined || share >= 5);
  });
}

/** Why rows of the last minute are amber, in words: the signals of each reason together, a hidden one always by its name. */
function sayGaps() {
  const by = new Map(), values = new Map(), parts = [];
  for (const row of rows) {
    const gap = row.pieces.filter((p) => p.key === "gap").pop();
    if (!gap) continue;
    if (row.about) values.set(whyOf(row, gap.why), new Set(values.get(whyOf(row, gap.why))).add(row.about));
    else by.set(gap.why, [...(by.get(gap.why) || []), row]);
  }
  if (!labKnown()) parts.push(["", "Lab time unknown: no reward lines"]);
  else if (!fresh(rewardsAt)) parts.push(["", "Rewards not known: no reward lines"]);
  else if (rewards.some((r) => !r.lab_us)) parts.push(["", "The rewards’ lab time unknown: no reward lines"]);
  for (const [why, out] of [...by].sort((a, b) => b[1].length - a[1].length)) {
    const all = out.length === page.signals.length && out.length > 1;
    const first = [...out].sort((a, b) => hidden.has(b.key) - hidden.has(a.key)), away = first.filter((r) => hidden.has(r.key)).length;
    const named = first.slice(0, out.length > 3 ? Math.max(2, away) : out.length).map((r) => r.name), more = out.length - named.length;
    parts.push([all ? "All signals" : more ? `${named.join(", ")} and ${more} more` : named.join(", "), WHY[why]]);
  }
  for (const [why, about] of values) parts.push([[...about].join(", "), why]);
  phrases($("gaps"), parts);
}

// ---- The free head ----------------------------------------------------------------------------------------------------

/** With the head posted the message has no head, and the eyes keep their place. The table does not say which of the two it is. */
const headFree = () => free === true;

/** Whether the head's error is above what the signal file allows (`error_most`). The camera program judged it: the head's
 *  signals that "looking away" reads are then not measured, too rough. Without `[looking_away]` nothing here can tell. */
const tooRough = ({out}) => out.some((o) => o.why === TOO_ROUGH);

// The head as balls: where (x to the animal's left, which is right in the picture; y up; z to the screen), how big, its class.
const BALLS = [[[0, 0.12, -0.12], 1, "skull"], ...[-1, 1].flatMap((s) => [[[s * 1.02, 0.1, -0.2], 0.27, "ear"],
  [[s * 1.08, 0.1, -0.1], 0.15, "skull"], [[s * 0.36, 0.2, 0.5], 0.42, "brow"]]), [[0, -0.12, 0.55], 0.46, "brow"],
  ...[0.6, 0.72, 0.84, 0.96].map((z) => [[0, -0.4, z], 0.42 - 0.06 * (z - 0.6), "muzzle"])];
const DOTS = [-1, 1].flatMap((s) => [[[s * 0.33, 0.24, 0.92], 0.085], [[s * 0.09, -0.25, 1.34], 0.035]]);  // eyes, nostrils
const SIZE = 54, CENTER = [110, 98];

/** R = Ry(turn) Rx(-nod) Rz(tilt), as the design has it: a place on the head to where it is, turned. */
function turner(deg) {
  const [[sa, ca], [sb, cb], [sc, cc]] = deg.map((d) => d * Math.PI / 180).map((r) => [Math.sin(r), Math.cos(r)]);
  return ([x, y, z]) => {
    [x, y] = [x * cc - y * sc, x * sc + y * cc];
    [y, z] = [y * cb + z * sb, -y * sb + z * cb];
    return [x * ca + z * sa, y, -x * sa + z * ca];
  };
}

function drawHead(box, deg) {
  const key = deg ? deg.map(Math.round).join() : "none";
  if (box.dataset.key === key) return;
  box.dataset.key = key;
  const shape = (tag, name, given) => {
    const made = document.createElementNS(SVG, tag);
    made.setAttribute("class", name);
    for (const [k, v] of Object.entries(given)) made.setAttribute(k, v);
    return made;
  };
  const place = ([x, y]) => [CENTER[0] + SIZE * x, CENTER[1] - SIZE * y].map((v) => Math.round(v * 10) / 10);
  const ball = (q, size, name) => { const [cx, cy] = place(q); return shape("circle", name, {cx, cy, r: SIZE * size}); };
  if (!deg) { box.replaceChildren(ball([0, 0.12], 1, "nohead")); return; }
  const turn = turner(deg), parts = [];  // [how near, what]
  for (const [p, size, name] of BALLS) { const q = turn(p); parts.push([q[2] + Math.max(size * 0.6, 0.2), ball(q, size, name)]); }  // the inner ear before the ear
  // What is on the skin is seen while the skin there faces the camera.
  for (const [p, size] of DOTS) { const q = turn(p); if (q[2] > 0.1) parts.push([q[2] + 1.2, ball(q, size, "hole")]); }
  const lips = [];
  for (let k = -6; k <= 6; ++k) {
    const t = k / 6 * 0.95;
    if (turn([Math.sin(t), 0, Math.cos(t)])[2] > 0) lips.push(place(turn([0.38 * Math.sin(t), -0.55 - 0.03 * Math.cos(t), 0.96 + 0.38 * Math.cos(t)])).join(" "));
  }
  if (lips.length > 1) parts.push([3, shape("path", "mouth", {d: `M${lips.join("L")}`})]);
  const a = place(turn([0, -0.3, 1.36])), b = place(turn([0, -0.3, 2.05])), long = Math.hypot(b[0] - a[0], b[1] - a[1]);
  if (long > 24) {  // where it points, once that is well to a side
    const [u, v] = [(b[0] - a[0]) / long, (b[1] - a[1]) / long], e = [b[0] - 9 * u, b[1] - 9 * v];
    parts.push([4, shape("path", "way", {d: `M${a}L${e}`})]);
    parts.push([5, shape("path", "tip", {d: `M${b}L${e[0] - 6 * v} ${e[1] + 6 * u}L${e[0] + 6 * v} ${e[1] - 6 * u}Z`})]);
  }
  box.replaceChildren(...parts.sort((p, q) => p[0] - q[0]).map((p) => p[1]));
}

/** "yes, for 4 s", counted back over the steps held; "over" when it was on in all of them. A missing step ends the count. */
function forHowLong(i) {
  let first = newest.step;
  for (let s = steps.get(first - 1); s && s.signals[i][0] === ON; s = steps.get(first - 1)) --first;
  const long = Math.floor((newest.step - first + 1) * STEP / 1e6), over = first === steps.keys().next().value ? "over " : "";
  return long < 1 ? "yes" : `yes, for ${over}${long < 60 ? `${long} s` : `${Math.floor(long / 60)} min`}`;
}

/** Whether the head is still, by the signal the table names for it; no line without one. */
function sayStill(silent) {
  const i = page.table.signals.findIndex((s) => s.name === page.table.head_still), box = $("head-still");
  $("head-still-line").hidden = i < 0;
  if (i < 0) return;
  const [state, why] = silent ? [UNKNOWN, NO_DATA] : current().signals[i];
  say(box, state === UNKNOWN ? "not measured" : state === ON ? forHowLong(i) : "no, moving");
  box.className = state === UNKNOWN ? "num quiet" : "num";
  box.title = state === UNKNOWN ? WHY[why] : "";
}

/** The free head's panel, in the eyes' place. What is not measured is so at once: the last angles are never left standing. */
function sayHead(now) {
  $("head").hidden = !headFree();
  $("eyes").hidden = free !== false;  // no step yet: neither is claimed, for a free head has no eye tracker
  if (!headFree()) return;
  const step = heard(now), silent = step === null;
  const {state, why, deg, deg_error, provisional, side} = silent ? {state: UNKNOWN, why: NO_DATA, side: null} : step.head;
  const known = state !== UNKNOWN, rough = known && tooRough(step.states[2]), away = known && step.states[2].state === ON;
  const pill = $("head-pill");
  say(pill, !known ? "Not measured" : rough ? "Unsure" : side ? `Turned ${side}` : "Measured");
  pill.className = `pill ${!known || rough ? "warn" : side ? "neutral" : "ok"}`;
  HEAD_ANGLES.forEach(([name], axis) => say($(`head-${name}`), known ? angleWords(axis, [signed(axis, deg[axis]), deg_error[axis]]) : "–"));
  sayStill(silent);
  say($("head-note"), !known ? `Not measured: ${WHY[why]}${side ? `. Last seen turned ${side}` : ""}`
    : rough ? "Large error: more than the signals allow" : away ? "Looking away from the screen" : "");
  $("head-shape").hidden = !provisional;
  const box = $("head-drawn");
  drawHead(box, known ? deg : null);
  box.setAttribute("aria-label", known ? `the head, turned ${$("head-turn").textContent}` : "the head is not measured");
}

// ---- The cameras ------------------------------------------------------------------------------------------------------

const SVG = "http://www.w3.org/2000/svg";
const FRONT = 4;  // the front face camera's slot; its picture stands between the two side ones
const PLACES = [0, FRONT, 1, 2, 3];
const cameras = [];
const title = (role) => { const text = role.replaceAll("_", " "); return text[0].toUpperCase() + text.slice(1); };

/** One place a camera's picture is shown, with its points on it. */
class View {
  constructor(slot, button) {
    const {role, keypoints} = page.table.cameras[slot];
    this.slot = slot;
    this.token = 0;
    this.box = make("div", "view");
    this.frame = make(button ? "button" : "div", "cam");
    this.image = make("img");
    this.image.alt = "";
    this.marks = document.createElementNS(SVG, "svg");
    this.nothing = make("div", "nothing");
    this.frame.append(this.image, this.marks, this.nothing);
    if (button) this.frame.setAttribute("aria-label", `${title(role)}: enlarge`);
    this.under = make("div", "under");
    this.time = make("span", "num");
    this.under.append(make("span", "", title(role)), this.time);
    this.box.append(this.frame, this.under);
    this.links = LINKS.filter((l) => l.every((n) => keypoints.includes(n))).map((l) => l.map((n) => keypoints.indexOf(n)));
    this.lines = this.links.map(() => this.marks.appendChild(document.createElementNS(SVG, "line")));
    this.dots = keypoints.map(() => this.marks.appendChild(document.createElementNS(SVG, "circle")));
    this.square = slot === FRONT;
    this.shape(role.startsWith("body") ? 200 : 320, role.startsWith("body") ? 320 : 200);
    this.none("No picture yet");
  }

  shape(width, height) {  // side by side at one height: each as wide as its pictures ask
    if (this.width === width && this.height === height) return;
    this.width = width; this.height = height;
    const wide = this.square ? 1 : width / height;  // the front picture stands whole in a square, whatever its own shape
    this.box.style.flex = `${wide} 1 0`;
    this.frame.style.aspectRatio = String(wide);
    this.marks.setAttribute("viewBox", `0 0 ${width} ${height}`);
  }

  none(...lines) {
    ++this.token;
    this.image.hidden = this.marks.toggleAttribute("hidden", true);
    this.image.removeAttribute("src");
    this.nothing.hidden = false;
    const text = lines.join("\n");
    if (this.nothing.dataset.said !== text) { this.nothing.dataset.said = text; this.nothing.replaceChildren(...lines.map((l) => make("span", "", l))); }
    say(this.time, "");
  }

  /** The picture and its own points together, once it is ready; `past` puts its time under it. */
  show(blob, notice, past) {
    const token = ++this.token, url = URL.createObjectURL(blob), ready = new Image();
    ready.onload = ready.onerror = (e) => {
      if (token !== this.token || e.type === "error") { URL.revokeObjectURL(url); return; }
      this.shape(ready.naturalWidth, ready.naturalHeight);
      ready.alt = "";
      this.image.replaceWith(ready);
      this.image = ready;
      URL.revokeObjectURL(url);
      this.points(notice);
      this.marks.removeAttribute("hidden");
      this.nothing.hidden = true;
      say(this.time, past ? clock(notice.lab_us, true) : "");
    };
    ready.src = url;
  }

  points({keypoints, scale}) {
    const floors = page.table.cameras[this.slot].floors, at = [];
    keypoints.forEach(([x, y, likely], i) => {
      const dot = this.dots[i], floor = floors[i] ?? page.display_floor;
      if (!dot) return;
      const shown = x !== null && y !== null, sure = likely !== null && likely >= floor;
      dot.toggleAttribute("hidden", !shown);
      if (!shown) return;
      at[i] = sure ? [x * scale, y * scale] : null;
      dot.setAttribute("cx", x * scale);
      dot.setAttribute("cy", y * scale);
      dot.setAttribute("r", sure ? 4.4 : 5);
      dot.setAttribute("class", sure ? "" : "unsure");
    });
    this.links.forEach(([a, b], k) => {
      const line = this.lines[k], both = at[a] && at[b];
      line.toggleAttribute("hidden", !both);
      if (both) [["x1", at[a][0]], ["y1", at[a][1]], ["x2", at[b][0]], ["y2", at[b][1]]].forEach(([n, v]) => line.setAttribute(n, v));
    });
  }
}

/** One camera: its newest picture, and the views of it. While looking back only the side column's stays live. */
class Camera {
  constructor(slot) {
    this.slot = slot;
    this.main = new View(slot, true);
    this.main.frame.addEventListener("click", () => enlarge(slot));
    this.side = slot !== FRONT && page.table.cameras[slot].role.startsWith("face") ? new View(slot, false) : null;
    this.big = null;
    this.clear();
  }

  clear() {
    this.next = this.latest = this.past = null;
    this.busy = false;
    this.heard = null;
    this.run = {};  // what is still on its way for the run before is not for this one
    for (const view of this.views(true)) view.none("No picture yet");
  }

  views(all) { return [...(back && !all ? [] : [this.main, this.big]), this.side].filter(Boolean); }

  hear(notice) { this.next = notice; if (!this.busy) this.fetch(); }

  async fetch() {  // one at a time: when the page falls behind, pictures get fewer
    const run = this.run;
    this.busy = true;
    while (this.next && run === this.run) {
      const notice = this.next;
      this.next = null;
      const blob = await picture(notice);
      if (run !== this.run) return;
      if (!blob) continue;
      this.latest = {blob, notice};
      this.heard = performance.now();
      this.lost = false;
      for (const view of this.views()) view.show(blob, notice, false);
    }
    if (run === this.run) this.busy = false;
  }

  /** A camera that stopped does not leave its last picture standing as live. */
  check() {
    if (this.heard === null || this.lost || performance.now() - this.heard < page.gap_s * 1000) return;
    this.lost = true;
    this.lostWords = ["No picture", ...(this.latest.notice.lab_us ? [`since ${clock(this.latest.notice.lab_us, false)}`] : [])];
    for (const view of this.views()) view.none(...this.lostWords);
  }

  /** {blob, notice}; null: none kept; undefined: no answer. With nothing given, it is still being looked for. */
  showPast(...found) {
    this.past = found.length ? {found: found[0]} : null;
    for (const view of [this.main, this.big].filter(Boolean)) this.pastIn(view);
  }

  pastIn(view) {
    if (!this.past) view.none("Looking");
    else if (this.past.found) view.show(this.past.found.blob, this.past.found.notice, true);
    else view.none(this.past.found === null ? "No pictures kept" : "No answer");
  }

  liveIn(view) {
    if (this.lost) view.none(...this.lostWords);
    else if (this.latest) view.show(this.latest.blob, this.latest.notice, false);
    else view.none("No picture yet");
  }
}

async function picture({slot, set}) {
  try { const got = await fetch(`${SERVER}/picture/${slot}/${set}.jpg`); return got.ok ? await got.blob() : null; } catch { return null; }
}

function layCameras() {
  if ($("big").open) $("big").close();
  cameras.splice(0, cameras.length, ...page.table.cameras.map((_, slot) => new Camera(slot)));
  $("pictures").replaceChildren(...PLACES.map((slot) => cameras[slot].main.box));
  $("faces").replaceChildren(...cameras.filter((c) => c.side).map((c) => c.side.box));
}

/** The pictures nearest to a lab time, one a camera, as Camera.showPast takes them. */
async function pastPictures(lab) {
  const signal = AbortSignal.timeout(ANSWER_MS);
  let found;
  try {
    const got = await fetch(`${SERVER}/past?lab_us=${Math.max(0, Math.round(lab))}`, {signal});
    if (!got.ok) return cameras.map(() => undefined);
    found = await got.json();
  } catch { return cameras.map(() => undefined); }
  return Promise.all(cameras.map(async (_, slot) => {
    const notice = found[slot];
    if (!notice) return null;
    try {
      const got = await fetch(`${SERVER}/picture/${slot}/${notice.set}.jpg`, {signal});
      return got.ok ? {blob: await got.blob(), notice} : got.status === 404 ? null : undefined;  // 404: it has just gone
    } catch { return undefined; }
  }));
}

let looking = 0;
async function lookBack(at) {
  if (!page) return;
  const now = present(), token = ++looking;
  // From live, the live pictures go at once: none may stand under "Not live".
  if (!back) for (const camera of cameras) camera.showPast();
  back = {at: Math.min(at, now === null ? at : now), until: performance.now() + page.live_after_s * 1000};
  $("cameras").classList.add("past");
  $("live-hint").hidden = true;
  $("back-row").hidden = false;
  sayCameras(now ?? back.at);
  const lab = toLab(back.at);
  const got = lab === null ? cameras.map(() => null) : await pastPictures(lab);  // of an unknown lab time none is kept
  if (token === looking && back) got.forEach((g, slot) => cameras[slot] && cameras[slot].showPast(g));
}

/** Earlier stops at what is kept. A click on the chart may ask for more, and is told that nothing is kept. */
const keptFrom = () => (present() ?? 0) - page.keep_s * 1e6;
const move = (seconds) => {
  const at = back.at + seconds * 1e6;
  lookBack(seconds < 0 ? Math.max(at, Math.min(back.at, keptFrom())) : at);
};

function goLive() {
  ++looking;
  for (const camera of cameras) for (const view of [camera.main, camera.big].filter(Boolean)) view.none("Going live");  // the past picture goes first
  back = null;
  for (const camera of cameras) { camera.past = null; for (const view of [camera.main, camera.big].filter(Boolean)) camera.liveIn(view); }
  $("cameras").classList.remove("past");
  $("live-hint").hidden = false;
  $("back-row").hidden = true;
  sayCameras(present() ?? 0);
}

function sayCameras(now) {
  const words = back ? ago(now - back.at) : "live";
  say($("cameras-title"), `Cameras, ${words}`);
  for (const id of ["earlier", "far-earlier"]) $(id).disabled = Boolean(back) && back.at <= keptFrom();
  const open = cameras.find((c) => c.big);
  if (open) say($("big-title"), `${title(page.table.cameras[open.slot].role)}, ${words}${back ? ", not live" : ""}`);
}

function enlarge(slot) {
  const camera = cameras[slot], view = camera.big = new View(slot, false);
  $("big-view").replaceChildren(view.box);
  view.box.style.width = `min(100%, calc(80vh * ${view.square ? 1 : camera.main.width / camera.main.height}))`;
  if (back) camera.pastIn(view); else camera.liveIn(view);
  sayCameras(present() ?? 0);
  $("big").showModal();
}

// ---- The page ---------------------------------------------------------------------------------------------------------

/** The hidden rows' keys as the browser kept them; none when it keeps nothing, or something else. */
function keptHidden() {
  try {
    const kept = JSON.parse(localStorage.getItem(KEPT));
    return new Set(Array.isArray(kept) ? kept.filter((k) => typeof k === "string") : []);
  } catch { return new Set(); }
}

/** Hiding is this page's drawing only: every row goes on being judged, counted and named. */
function hide(change) {
  change();
  if (zoomed && hidden.has(zoomed.key)) zoomed = null;
  try { localStorage.setItem(KEPT, JSON.stringify([...hidden])); } catch { /* then all are shown at the next visit */ }
  layRows();
}

function zoom(key) {
  zoomed = key === null || (zoomed && zoomed.key === key) ? null : {key, range: null, at: 0};
  layRows();
}

function rowLabel(row) {
  const label = make("div", `lab${row.chart === "values" ? " two" : ""}`), box = make("input"), name = make("button", "", row.name);
  const open = Boolean(zoomed) && zoomed.key === row.key;
  box.type = "checkbox";
  box.checked = true;
  box.title = "Untick to hide this row";
  box.setAttribute("aria-label", `Show ${row.name}`);
  box.addEventListener("change", () => hide(() => hidden.add(row.key)));
  name.type = "button";
  name.title = open ? "Back to its own range" : "Zoom its range";
  name.setAttribute("aria-expanded", String(open));
  name.addEventListener("click", () => zoom(row.key));
  if (row.note && !open) name.append(make("small", "", row.note));  // open, the range stands at the axis
  label.append(box, name);
  label.classList.toggle("open", open);
  if (open) label.append(make("span", "top-end"), make("span", "low-end"));
  return label;
}

/** Lays out the rows that are not hidden. Called again when the table, the zoom, what is hidden or what the rig has (a free
 *  head, a sensor of the body) changes. The row that had the keyboard's focus keeps it, or passes it to the one that stands there now; after the last
 *  one it goes to "Show all". */
function layRows() {
  const controls = () => [...$("minute").querySelectorAll(".labels input, .labels button")];
  const held = document.activeElement, focus = controls().indexOf(held), kept = focus < 0 ? null : rows.find((r) => r.label && r.label.contains(held));
  rows = [...signalRows(), ...bodyRows(), ...(headFree() ? headRows() : [])];
  laid = fitted();
  if (zoomed && !rows.some((r) => r.key === zoomed.key)) zoomed = null;
  for (const row of rows) row.pieces = [];
  for (const chart of ["rows", "values"]) {
    let top = 0, before = null;
    $(chart === "rows" ? "labels" : "value-labels").replaceChildren(...drawn(chart).map((row) => {
      row.label = rowLabel(row);
      if (before && row.group !== before.group) { top += GROUP + (chart === "values" ? BETWEEN : 0); row.label.classList.add("apart"); }
      else if (before && chart === "values") top += BETWEEN;
      row.top = top;
      row.high = highOf(row);
      top += row.high;
      before = row;
      return row.label;
    }));
  }
  const signals = drawn("rows"), many = signals.length > MOST_ROWS;
  const all = controls();
  $("value-box").hidden = !drawn("values").length;
  $("values").setAttribute("aria-label", `over the last minute: ${drawn("values").map((r) => r.name).join(", ")}`);
  $("value-key").hidden = !rows.some((r) => r.chart === "values");
  $("scroll").classList.toggle("many", many);
  if (many) {  // room for the first 16, and for a zoomed one wherever it is
    const end = signals[MOST_ROWS - 1], beyond = signals.slice(MOST_ROWS).some((r) => r.high === OPEN);
    $("scroll").style.maxHeight = `${end.top + end.high + (beyond ? OPEN - ROW : 0)}px`;
  } else $("scroll").style.maxHeight = "";
  // A scroll bar with a width of its own narrows the rows: what stands over and under them keeps to the same width.
  $("minute").style.setProperty("--bar", `${$("scroll").offsetWidth - $("scroll").clientWidth}px`);
  const gone = rows.filter((r) => hidden.has(r.key)).length;
  say($("hidden-count"), gone ? `${gone} ${gone === 1 ? "row" : "rows"} hidden` : "");
  $("show-all").hidden = !gone;
  if (focus < 0) return;
  const same = kept && rows.find((r) => r.label && r.key === kept.key);
  const next = same ? same.label.querySelector(held.tagName) : all[focus] || (gone ? $("show-all") : last(all));
  if (next) next.focus({preventScroll: true});
}

let shares = [];  // {of: its list in wl-xcon's answer, name: its name there, node: where it is said}
/** The signals' shares and the body's, in two lists: a signal may be called "heart" too. */
function layShares() {
  const lines = [...page.signals.map((s) => ["not_measured_percent", s.name, s.label]), ...worn.map((s) => ["body_not_measured_percent", s.key, s.name])];
  shared = fitted();
  shares = lines.map(([of, name]) => ({of, name, node: make("span", "num", "not known")}));
  $("shares").replaceChildren(...lines.map(([, , label], i) => {
    const row = make("div", "kv");
    row.append(make("span", "", label), shares[i].node);
    return row;
  }));
}

let mouse = null;  // where it points at a chart: what is under it moves on
function tip(event, words) {
  const box = $("tip");
  box.hidden = !words;
  if (!words) return;
  say(box, words);
  const {width, height} = box.getBoundingClientRect();
  box.style.left = `${Math.max(4, Math.min(event.clientX + 12, document.documentElement.clientWidth - width - 8))}px`;
  box.style.top = `${event.clientY + 16 + height > window.innerHeight ? event.clientY - height - 10 : event.clientY + 16}px`;
}

const times = (p) => basis === null ? "" : `, ${clock(toLab(p.from), false)} to ${p.to >= shownNow - LATE ? "now" : clock(toLab(p.to), false)}`;

function pointed(event) {
  const {canvas} = event, box = canvas.getBoundingClientRect(), share = (event.clientX - box.left) / box.width;
  const from = canvas.id === "session" ? sessionFrom : shownFrom, at = from + share * (shownNow - from);
  if (canvas.id !== "rows" && canvas.id !== "values") {
    const slack = (shownNow - from) / box.width * 2;  // a stretch drawn wider than it lasted
    const list = canvas.id === "session" ? sessionStretches : stateStretches;
    const p = list.find((q) => q.key !== "calm" && q.from <= at && at < Math.max(q.to, q.from + slack)) || list.find((q) => q.from <= at && at < q.to);
    return p && p.key.split("+").map((s) => NAME[s]).join(" and ") + (p.key === "not_measured" ? `: ${WHY[Math.min(...p.why.filter(Boolean))]}` : "") + times(p);
  }
  const y = event.clientY - box.top, row = drawn(canvas.id).find((r) => y >= r.top && y < r.top + r.high);
  const p = row && row.pieces.find((q) => q.from <= at && at < q.to);
  if (!p) return "";
  const step = steps.get(Math.floor(at / STEP)), pair = row.words && step && row.read(step);
  if (pair) return `${row.name}: ${row.words(pair)}${basis === null ? "" : `, ${clock(toLab(at), false)}`}`;
  return `${row.name}: ${{on: "on", off: "off", short: `a short gap, ${whyOf(row, p.why)}`, gap: `not measured, ${whyOf(row, p.why)}`}[p.key]}${times(p)}`;
}

$("key").replaceChildren(...["calm", ...ORDER, "not_measured"].map((s) => {
  const entry = make("span");
  entry.append(make("i", `sw ${s}`), NAME[s]);
  return entry;
}));
for (const id of ["session", "state", "rows", "values"]) {
  $(id).addEventListener("mousemove", (e) => {
    mouse = {canvas: e.currentTarget, clientX: e.clientX, clientY: e.clientY};
    tip(mouse, page && pointed(mouse));
  });
  $(id).addEventListener("mouseleave", () => { mouse = null; $("tip").hidden = true; });
}
for (const id of ["state", "rows", "values"]) $(id).addEventListener("click", (e) => {
  const box = e.currentTarget.getBoundingClientRect();
  lookBack(shownFrom + (e.clientX - box.left) / box.width * MINUTE);
});
for (const [id, seconds] of [["far-earlier", -FAR_S], ["earlier", -MOVE_S], ["later", MOVE_S], ["far-later", FAR_S]]) {
  $(id).addEventListener("click", () => move(seconds));
}
$("to-live").addEventListener("click", goLive);
$("show-all").addEventListener("click", () => {
  hide(() => { for (const row of rows) hidden.delete(row.key); });
  const first = $("minute").querySelector(".labels input");
  if (first) first.focus({preventScroll: true});
});
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && zoomed && !$("big").open) zoom(null); });
$("big-close").addEventListener("click", () => $("big").close());
$("big").addEventListener("close", () => { for (const camera of cameras) camera.big = null; $("big-view").replaceChildren(); });

chips($("chips"), "not_measured");
chips($("side-chips"), "not_measured");
say($("words"), "Nothing received from the camera computer");

let drawnAt = 0;
function tick(time) {
  requestAnimationFrame(tick);
  if (!page || time - drawnAt < 45) return;
  drawnAt = time;
  if (back && performance.now() >= back.until) goLive();
  for (const camera of cameras) camera.check();
  draw();
  if (mouse) tip(mouse, pointed(mouse));
}
requestAnimationFrame(tick);
listen();
ask();
setInterval(ask, 1000);

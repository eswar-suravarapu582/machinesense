import { RATE, readModel, usable } from "./detector.js";
import { startFactory } from "./factory.js";
import { drawFlat, loose, pattern } from "./pattern.js";
import { CHECKS, MACHINES, TEXT } from "./text.js";

const $ = (id) => document.getElementById(id);
const clamp = (x, low, high) => Math.min(Math.max(x, low), high);
const percent = (x) => `${100 * x}%`;

const query = new URLSearchParams(location.search);
const state = {
  language: query.get("lang") ?? (navigator.language.startsWith("ja") ? "ja" : "en"),
  machine: `${query.get("machine") ?? "slider-06"}`.replace("-", "-id_"),
  clip: query.get("clip") === "normal" ? "normal" : "anomaly",
  upload: null, // { name, audio } once the visitor has chosen a file
  result: null,
};
if (!Object.hasOwn(TEXT, state.language)) state.language = "en";

const t = (key, ...values) => {
  const text = TEXT[state.language][key] ?? TEXT.en[key];
  return typeof text === "function" ? text(...values) : text;
};

const fixed = [...document.querySelectorAll("[data-t]")].map((element) => [element, element.dataset.t, element.textContent]);
/** Put the fixed text in the chosen language. This runs before any download, so nobody sees the wrong language first. */
function translate() {
  const { language } = state;
  document.documentElement.lang = language;
  document.title = t("page_title");
  for (const [element, key, english] of fixed) element.textContent = language === "en" ? english : TEXT[language][key];
  for (const link of document.querySelectorAll(".languages a")) {
    if (link.lang === language) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }
}
translate();

const info = await fetch("data/model.json").then((r) => r.json()).catch((error) => {
  $("problem").textContent = t("no_data");
  $("result").hidden = true;
  throw error;
});
if (!Object.hasOwn(info.machines, state.machine)) state.machine = "slider-id_06";

const kindOf = (machine) => machine.split("-")[0];
const nameOf = (machine) => `${MACHINES[kindOf(machine)][state.language]} ${machine.slice(-2)}`;

/* ---------- Loading and scoring ---------- */

const loaded = new Map();
/** Fetch each file once. A failed download is forgotten, so pressing the light again retries it. */
function load(url, read) {
  if (!loaded.has(url)) {
    const file = fetch(url)
      .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(url))))
      .then(read);
    file.catch(() => loaded.delete(url));
    loaded.set(url, file);
  }
  return loaded.get(url);
}

/** Decode the part of a sound file that counts, up to a minute, to one channel at 16 kHz. */
async function decode(buffer) {
  const sound = await new OfflineAudioContext(1, 1, RATE).decodeAudioData(buffer);
  const audio = new Float32Array(usable(sound.length));
  for (let c = 0; c < sound.numberOfChannels; c++) {
    const channel = sound.getChannelData(c);
    for (let i = 0; i < audio.length; i++) audio[i] += channel[i] / sound.numberOfChannels;
  }
  return audio;
}

let worker;
let giveUp;
function startWorker() {
  worker = new Worker("worker.js", { type: "module" });
  worker.onerror = () => {
    worker = null;
    giveUp?.(new Error("The worker stopped"));
  };
}
startWorker();

/** Score and draw a recording in the worker, so a long file doesn't freeze the page. */
async function score(audio, machine, model) {
  if (!worker) startWorker();
  const { picture, strangeness, start, end, ...found } = await new Promise((resolve, reject) => {
    const { port1, port2 } = new MessageChannel();
    port1.onmessage = ({ data }) => resolve(data);
    giveUp = reject;
    const { limits } = info.machines[machine];
    worker.postMessage({ audio, model, limits, filters: info.filters, percentile: info.bursty[kindOf(machine)] }, [port2]);
  });
  const round = (hz) => (10 * Math.round(hz / 10)).toLocaleString("en");
  return {
    ...found, audio, machine, strangeness, start, end,
    picture: URL.createObjectURL(picture),
    count: model.count,
    low: round(info.edges[start]),
    high: round(info.edges[end + 1]),
  };
}

/** The finished result, unless it belongs to an earlier choice. */
const current = () => (state.result?.machine === state.machine && state.result.from === state.clip ? state.result : null);

let latest = 0;
/** Score the chosen recording on the chosen machine, then show it unless a newer choice was made. */
async function update() {
  const turn = ++latest;
  const { machine, clip, upload } = state;
  stop();
  say("");
  $("upload").hidden = clip !== "upload";
  showBoard();
  showAnswer(); // the samples' scores are already here, so the plate doesn't wait for the recording
  if (clip === "upload" && !upload) {
    state.result = null;
    return show();
  }
  try {
    const [model, audio] = await Promise.all([
      load(`data/${machine}.bin`, readModel),
      clip === "upload" ? upload.audio : load(`data/samples/${machine}-${clip}.flac`, decode),
    ]);
    if (turn !== latest) return;
    const result = await score(audio, machine, model);
    if (turn !== latest) return URL.revokeObjectURL(result.picture);
    if (state.result) URL.revokeObjectURL(state.result.picture);
    state.result = { ...result, from: clip };
    show();
  } catch {
    if (turn !== latest) return;
    $("result").hidden = !state.result;
    say("offline");
  }
}

async function readFile(file) {
  if (!file) return;
  state.clip = "upload";
  state.upload = null;
  let problem = "";
  if (file.size > 12 * 1024 * 1024) problem = "too_big";
  else {
    const audio = await file.arrayBuffer().then(decode).catch(() => null);
    const loudest = audio?.reduce((most, x) => Math.max(most, Math.abs(x)), 0);
    if (!audio || !Number.isFinite(loudest)) problem = "bad_file";
    else if (audio.length < RATE) problem = "too_short";
    else if (loudest < 1e-4) problem = "silent";
    else state.upload = { name: file.name, audio };
  }
  await update();
  say(problem);
  if (problem) $("problem").scrollIntoView({ block: "nearest" });
}

let problemShown = "";
function say(problem) {
  problemShown = problem;
  $("problem").textContent = problem ? t(problem) : "";
}

/* ---------- The plate and its sand ---------- */

const styles = getComputedStyle(document.body);
const PAINT = ["--steel-rgb", "--sand-rgb", "--alarm-rgb"].map((name) => styles.getPropertyValue(name).match(/\d+/g).map(Number));
const stages = [...document.querySelectorAll(".stage")];
const steps = [...document.querySelectorAll("[data-plate]")];
let plate = null;
let flat = [];
/** Without WebGL, the page draws the pattern flat in each place the plate would be. */
function drawWithoutWebGL() {
  plate = null;
  shown = "";
  document.documentElement.classList.add("flat");
  flat = stages.map((stage) => stage.appendChild(document.createElement("canvas")));
}

/** The pattern for a machine: its usual sound, plus what is new in this recording. */
function patternOf(machine) {
  const { usual, gaps } = info.machines[machine];
  const mine = machine === state.machine ? current() : null;
  if (state.clip === "upload") return pattern(usual, mine?.gaps ?? usual, mine?.strangeness ?? 0);
  return pattern(usual, gaps[state.clip], info.machines[machine][state.clip]);
}

/** Show what the page is talking about: the result, or one of the steps under "How it decides". */
function showPlate() {
  if (!plate && !flat.length) return; // bringPlate comes back here when there is something to draw on
  const step = steps.findLast((s) => s.querySelector("p").getBoundingClientRect().top < 0.7 * innerHeight)?.dataset.plate ?? "now";
  const what = [step, state.machine, state.clip, state.clip === "upload" && current()?.strangeness].join();
  if (what === shown) return;
  shown = what;
  const { usual } = info.machines[state.machine];
  const field = step === "loose" ? loose() : step === "usual" ? pattern(usual, usual, 0) : patternOf(state.machine);
  plate?.show(field);
  for (const canvas of flat) drawFlat(canvas, field, PAINT);
}
addEventListener("scroll", showPlate, { passive: true });
let shown = "";

/** The plate comes after the answer, because the graphics card needs a moment to prepare it. */
async function bringPlate() {
  try {
    const { startPlate } = await import("./plate.js");
    plate = await startPlate($("plate"), stages, $("floor"));
  } catch (error) {
    console.warn("WebGL failed:", error);
  }
  if (!plate) drawWithoutWebGL();
  plate?.listen(loudnessNow);
  shown = "";
  showPlate();
}
$("plate").addEventListener("webglcontextlost", () => {
  drawWithoutWebGL();
  showPlate();
});

/** How loud each 1/50 of a second is, from 0 to 1. */
function loudnessOf(audio) {
  const size = RATE / 50;
  const levels = Array.from({ length: Math.ceil(audio.length / size) }, (_, i) =>
    Math.sqrt(audio.subarray(i * size, (i + 1) * size).reduce((sum, x) => sum + x * x, 0) / size),
  );
  const loudest = Math.max(...levels);
  return levels.map((x) => x / loudest);
}

/* ---------- The board ---------- */

for (const kind of Object.keys(MACHINES)) {
  const row = document.createElement("div");
  row.className = "row";
  row.innerHTML = `<span class="kind" data-kind="${kind}"></span>`;
  for (const machine of Object.keys(info.machines).filter((m) => kindOf(m) === kind)) {
    const lamp = document.createElement("label");
    lamp.className = "lamp";
    lamp.innerHTML = `<input type="radio" name="machine" value="${machine}"><canvas></canvas><b>${machine.slice(-2)}</b><span class="state"></span>`;
    row.append(lamp);
  }
  $("rows").append(row);
}
const lamps = [...document.querySelectorAll(".lamp")];

let drawn = "";
/** Draw one crest per frame, so 16 of them don't hold up the page. */
function drawCrests() {
  const what = state.clip + (state.clip === "upload" ? state.machine + current()?.strangeness : "");
  if (what === drawn) return;
  drawn = what;
  const next = (i) => {
    if (drawn !== what || !lamps[i]) return;
    drawFlat(lamps[i].querySelector("canvas"), patternOf(lamps[i].firstChild.value), PAINT);
    requestAnimationFrame(() => next(i + 1));
  };
  next(0);
}

function showBoard() {
  let alarms = 0;
  for (const lamp of lamps) {
    const input = lamp.firstChild;
    const mine = input.value === state.machine;
    let strangeness = info.machines[input.value][state.clip];
    if (state.clip === "upload") strangeness = mine ? current()?.strangeness : undefined;
    const light = strangeness === undefined ? "off" : strangeness > 1 ? "alarm" : "ok";
    alarms += light === "alarm";
    lamp.dataset.light = light;
    lamp.lastChild.textContent = t(`lamp_${light}`);
    input.checked = mine;
    input.setAttribute("aria-label", `${nameOf(input.value)}, ${t(`lamp_${light}`)}`);
  }
  drawCrests();
  $("count").textContent = t(state.clip !== "upload" ? `count_${state.clip}` : state.upload ? "count_upload" : "count_waiting", alarms, nameOf(state.machine));
}

/* ---------- The result ---------- */

const TICKS = [250, 500, 1000, 2000, 4000];
/** Where a pitch sits between the lowest band (0) and the highest (1). */
function placeOf(hz) {
  const above = info.edges.findIndex((edge) => edge > hz);
  const [low, high] = [info.edges[above - 1], info.edges[above]];
  return (above - 1 + (hz - low) / (high - low) - 0.5) / (info.edges.length - 2);
}
for (const hz of TICKS) {
  const label = document.createElement("li");
  label.textContent = hz.toLocaleString("en");
  label.style.setProperty("--at", percent(placeOf(hz)));
  $("pitches").append(label);
  $("tones").append(label.cloneNode(true));
}

/** The question's answer and the plate. */
function showAnswer() {
  const result = current();
  const { machine } = state;
  const strangeness = state.clip === "upload" ? result?.strangeness : info.machines[machine][state.clip];
  const light = strangeness === undefined ? "off" : strangeness > 1 ? "alarm" : "ok";
  document.body.dataset.light = light;
  const empty = state.clip === "upload" && !state.upload;
  $("machine-name").textContent = empty ? t("waiting_for", nameOf(machine)) : nameOf(machine);
  $("play").hidden = $("clock").hidden = empty; // nothing to play yet, so the upload button stands alone
  $("verdict").textContent = t(`lamp_${light}`);
  for (const button of plays) button.disabled = !result;
  showPlate();
}

function showResult() {
  const result = current();
  $("result").hidden = state.clip === "upload" && !result;
  $("chart").hidden = !result;
  $("step2").textContent = t("step2", result?.count ?? info.machines[state.machine].learned);
  if (!result) return;
  const { strangeness, machine, start, end, louder, low, high, clip, normal, pieces } = result;
  const alarm = strangeness > 1;
  const facts = info.machines[machine];
  const bands = clip.length;

  $("needle").style.left = percent(clamp(strangeness / 3, 0, 1));
  $("score").textContent = t("score", strangeness.toFixed(2));
  $("truth").textContent =
    state.clip === "upload" ? state.upload.name : t(alarm === (state.clip === "anomaly") ? "right" : "wrong", t(`truth_${state.clip}`));
  $("trust").textContent = t("trust", facts.caught[pieces - 1], facts.false_alarms[pieces - 1], 10 * pieces);

  $("picture").style.backgroundImage = `url(${result.picture})`;
  $("picture").setAttribute("aria-label", t("picture"));
  for (const id of ["band", "chart-band", "checks", "incident"]) $(id).hidden = !alarm;
  $("band").style.bottom = percent(start / bands);
  $("band").style.height = percent((end - start) / bands);
  $("band").firstChild.textContent = `${low}〜${high} Hz`.replace("〜", state.language === "ja" ? "〜" : " to ");
  $("finding").textContent = alarm ? t("finding", low, high, Math.abs(louder).toFixed(0), louder > 0) : t("nothing");
  $("check-list").replaceChildren(
    ...CHECKS[kindOf(machine)][state.language].map((check) => Object.assign(document.createElement("li"), { textContent: check })),
  );

  const lowest = Math.min(...clip, ...normal);
  const range = Math.max(...clip, ...normal) - lowest;
  const line = (values) => "M" + Array.from(values, (v, i) => `${i} ${(96 - (92 * (v - lowest)) / range).toFixed(2)}`).join("L");
  $("line-clip").setAttribute("d", line(clip));
  $("line-normal").setAttribute("d", line(normal));
  $("lines").setAttribute("aria-label", t("chart"));
  $("key-clip").textContent = t("key_clip");
  $("chart-band").style.left = percent(start / bands);
  $("chart-band").style.width = percent((end - start) / bands);
  showTime();
}

/* ---------- Playing the recording ---------- */

const player = new Audio();
const plays = [...document.querySelectorAll(".play")];
const clocks = [...document.querySelectorAll(".clock")];
let playing = null; // the recording the player holds
let levels = [];
const loudnessNow = () => (player.paused ? 0 : (levels[Math.floor(player.currentTime * 50)] ?? 0));

/** Wrap the samples as a WAV file, which every browser can play. */
function wav(audio) {
  const view = new DataView(new ArrayBuffer(44));
  const text = (at, letters) => [...letters].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  text(0, "RIFF");
  view.setUint32(4, 36 + 2 * audio.length, true);
  text(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // one channel
  view.setUint32(24, RATE, true);
  view.setUint32(28, 2 * RATE, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, "data");
  view.setUint32(40, 2 * audio.length, true);
  const samples = new Int16Array(audio.length);
  for (let i = 0; i < audio.length; i++) samples[i] = clamp(audio[i], -1, 1) * 32767;
  return new Blob([view, samples], { type: "audio/wav" });
}

function prepare() {
  if (playing === state.result.audio) return;
  URL.revokeObjectURL(player.src);
  player.src = URL.createObjectURL(wav(state.result.audio));
  playing = state.result.audio;
  levels = loudnessOf(playing);
}

function stop() {
  player.pause();
  playing = null;
}

const length = () => state.result.audio.length / RATE;
const now = () => (playing ? clamp(player.currentTime, 0, length()) : 0);

let timeShown = "";
function showTime() {
  if (!state.result) return;
  const seconds = t("seconds", now().toFixed(1), length().toFixed(0));
  $("playhead").style.transform = `translateX(${percent(now() / length())})`;
  if (!player.paused) requestAnimationFrame(showTime);
  const what = [seconds, player.paused, state.language].join();
  if (what === timeShown) return; // the text changes ten times a second, not in every frame
  timeShown = what;
  for (const clock of clocks) clock.textContent = seconds;
  for (const button of plays) {
    button.textContent = t(player.paused ? "play" : "pause");
    button.dataset.playing = !player.paused;
  }
  $("seek").setAttribute("aria-label", t("seek"));
  $("seek").setAttribute("aria-valuemax", length().toFixed(1));
  $("seek").setAttribute("aria-valuenow", now().toFixed(1));
  $("seek").setAttribute("aria-valuetext", seconds);
}

function seekTo(seconds) {
  prepare();
  player.currentTime = clamp(seconds, 0, length());
  showTime();
}

for (const button of plays) {
  button.onclick = () => {
    prepare();
    if (player.paused) player.play().catch(() => {}); // a second click stops it before it starts
    else player.pause();
    plate?.wake();
  };
}
for (const event of ["play", "pause", "ended", "seeked"]) player.addEventListener(event, showTime);

const seekToPointer = (event) => {
  const box = $("seek").getBoundingClientRect();
  seekTo((length() * (event.clientX - box.left)) / box.width);
};
$("seek").onpointerdown = (event) => {
  $("seek").setPointerCapture(event.pointerId);
  seekToPointer(event);
};
$("seek").onpointermove = (event) => event.buttons && seekToPointer(event);
$("seek").onkeydown = (event) => {
  const to = { ArrowLeft: now() - 1, ArrowRight: now() + 1, Home: 0, End: length() }[event.key];
  if (to !== undefined) seekTo(to);
  else if (event.key === " ") $("play").click();
  else return;
  event.preventDefault();
};

/* ---------- The incident report ---------- */

function reportRows() {
  const { strangeness, machine, low, high, louder } = state.result;
  return [
    [t("time"), new Date().toLocaleString(state.language, { dateStyle: "long", timeStyle: "short" })],
    [t("machine"), nameOf(machine)],
    [t("sound"), state.clip === "upload" ? state.upload.name : t(`sound_${state.clip}`)],
    [t("verdict"), t(strangeness > 1 ? "alarm" : "ok")],
    [t("strangeness"), strangeness.toFixed(2)],
    [t("heard"), t("finding", low, high, Math.abs(louder).toFixed(0), louder > 0)],
  ];
}

function writeReport() {
  if (!state.result) return;
  const make = (tag, text, ...children) => {
    const element = document.createElement(tag);
    element.textContent = text;
    element.append(...children);
    return element;
  };
  const sound = $("sound").cloneNode(true);
  sound.querySelector(".playhead").remove();
  $("paper").replaceChildren(
    make("h1", $("incident").querySelector("h3").textContent),
    make("p", "MachineSense"),
    make("dl", "", ...reportRows().flatMap(([name, value]) => [make("dt", name), make("dd", value)])),
    sound,
    make("h2", $("checks").querySelector("h3").textContent),
    $("check-list").cloneNode(true),
    make("dl", "", ...["inspector", "action"].flatMap((key) => [make("dt", t(key)), make("dd", "")])),
  );
}

addEventListener("beforeprint", writeReport);
$("print").onclick = () => print();
$("csv").onclick = () => {
  const rows = [...reportRows(), [$("checks").querySelector("h3").textContent, CHECKS[kindOf(state.machine)][state.language].join(" / ")]];
  const lines = rows.map((row) => row.map((cell) => `"${cell.replaceAll('"', '""')}"`).join(","));
  const link = document.createElement("a");
  // Excel needs the \uFEFF marker to show Japanese
  link.href = URL.createObjectURL(new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv" }));
  link.download = `machinesense-${state.machine.replace("id_", "")}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
};

/* ---------- Language and page state ---------- */

function showTable() {
  const cell = (tag, text) => Object.assign(document.createElement(tag), { textContent: text });
  $("table").replaceChildren(
    ...Object.keys(MACHINES).map((kind) => {
      const { auc, official, caught, false_alarms } = info.results[kind];
      const row = document.createElement("tr");
      const name = cell("th", MACHINES[kind][state.language]);
      name.scope = "row";
      row.append(name, ...[caught, false_alarms, auc, official].map((x) => cell("td", `${x.toFixed(0)}%`)));
      // 100 dots in rows of 20, with the first ones filled
      [caught, false_alarms].forEach((share, i) => {
        const dots = document.createElement("i");
        dots.className = "dots";
        dots.style.setProperty("--full", percent(Math.floor(Math.round(share) / 20) / 5));
        dots.style.setProperty("--more", percent((Math.round(share) % 20) / 20));
        row.children[i + 1].append(dots);
      });
      return row;
    }),
  );
  // On a phone the column names are hidden, and each cell shows its own
  for (const table of document.querySelectorAll("table")) {
    const labels = [...table.tHead.rows[0].cells].map((th) => th.textContent);
    for (const row of table.tBodies[0].rows) [...row.cells].forEach((cell, i) => (cell.dataset.label = labels[i]));
  }
}

// The small crests further down the page, drawn from the real machines when they come near the screen
const nearby = new IntersectionObserver((entries) => {
  for (const { target, isIntersecting } of entries) {
    if (!isIntersecting) continue;
    nearby.unobserve(target);
    const { usual, gaps } = info.machines[target.dataset.draw];
    drawFlat(target, pattern(usual, gaps.anomaly, "broken" in target.dataset ? 1.5 : 0), PAINT);
  }
}, { rootMargin: "50%" });
for (const canvas of document.querySelectorAll("[data-draw]")) nearby.observe(canvas);

function show() {
  const { language, clip, machine } = state;
  translate();
  for (const kind of document.querySelectorAll("[data-kind]")) kind.textContent = MACHINES[kind.dataset.kind][language];
  $("file-name").textContent = state.upload?.name ?? t("choose");
  document.querySelector(`[name=clip][value=${clip}]`).checked = true;
  say(problemShown);
  showBoard();
  showAnswer();
  showResult();
  showTable();
  showFactory?.();

  const address = new URLSearchParams({ lang: language, machine: machine.replace("id_", "") });
  if (clip === "normal") address.set("clip", clip);
  history.replaceState(null, "", `?${address}${location.hash}`);
}

for (const link of document.querySelectorAll(".languages a")) {
  link.onclick = (event) => {
    event.preventDefault();
    state.language = link.lang;
    show();
  };
}
$("rows").onchange = (event) => {
  state.machine = event.target.value;
  update();
};
$("rows").onclick = (event) => {
  // On a phone the plate is above the machines. Arrow keys click the input itself, so they don't scroll.
  if (event.target.tagName !== "INPUT" && $("verdict").getBoundingClientRect().top < 0) scrollTo({ top: 0 });
};
document.querySelector(".choice").onchange = (event) => {
  state.clip = event.target.value;
  update();
};
$("file").onchange = (event) => readFile(event.target.files[0]);
$("send").onclick = () => $("file").click();
// A file can be dropped anywhere, because a near miss would make the browser leave the page
document.ondragover = (event) => event.preventDefault();
document.ondrop = (event) => {
  event.preventDefault();
  readFile(event.dataTransfer.files[0]);
};

let showFactory;
show();
update();
bringPlate();

fetch("data/alarms.json")
  .then((r) => r.json())
  .then((data) => (showFactory = startFactory({ data, machines: info.machines, t, language: () => state.language, paint: PAINT })))
  .catch((error) => {
    console.warn("The alarm rules couldn't be loaded:", error);
    $("room").hidden = $("money").hidden = true;
  });

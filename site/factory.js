// "Is it the machine, or the room?": five simulated days with four sister machines, and what each alarm rule costs.
import { RULES, smooth, yearlyCost } from "./alarms.js";
import { drawFlat, pattern } from "./pattern.js";
import { MACHINES } from "./text.js";

const $ = (id) => document.getElementById(id);
const HOURS_A_SECOND = 10;
const LIMITS = { check: 1e6, fault: 1e9, faults: 365, noisy: 100 }; // the largest numbers the calculator takes

/** Returns a function that writes both sections again, for when the language changes. */
export function startFactory({ data, machines, t, language, paint }) {
  const picked = (name) => document.querySelector(`[name=${name}]:checked`).value;
  const canvases = [...document.querySelectorAll("#sisters canvas")];
  const strips = [...document.querySelectorAll("#strips canvas")];
  const cells = [...document.querySelectorAll("#sisters li")];
  const rows = [...document.querySelectorAll("#strips li")];
  const clock = $("hour");
  let days; // the chosen days as the chosen rule sees them
  let drawn = [];
  let timer = null;

  function choose() {
    const kind = picked("kind");
    const happens = picked("happens");
    const rule = picked("rule");
    const { scores, limits, sister_limit, failing } = data.machines[kind];
    const views = RULES[rule](smooth(scores[happens]), sister_limit);
    const names = Object.keys(machines).filter((name) => name.startsWith(`${kind}-`));
    const broken = happens === "fault" || happens === "both" ? failing : -1;
    // 1 is the alarm limit, as everywhere on this page
    days = { kind, names, broken, happens, levels: views.map((row) => row.map((x) => x / limits[rule])) };
    drawn = [];
    drawStrips();
    showHour();
  }

  const alarmAt = (machine, hour) => days.levels[machine][hour] > 1;
  /** Before the fault starts, an alarm on the machine that breaks later is a false one too. */
  const isReal = (machine, hour) => machine === days.broken && hour >= data.start;

  function drawStrips() {
    const [, , red] = paint;
    const hours = days.levels[0].length;
    strips.forEach((canvas, machine) => {
      canvas.width = hours;
      canvas.height = 1;
      const context = canvas.getContext("2d");
      for (let hour = 0; hour < hours; hour++) {
        if (!alarmAt(machine, hour)) continue;
        context.fillStyle = isReal(machine, hour) ? `rgb(${red})` : "#f5f1e8";
        context.fillRect(hour, 0, 1, 1);
      }
    });
  }

  function showHour() {
    const hour = Number(clock.value);
    const name = (machine) => `${MACHINES[days.kind][language()]} ${days.names[machine].slice(-2)}`;
    let real = 0;
    let wrong = 0;
    days.levels.forEach((levels, machine) => {
      levels.forEach((_, h) => {
        if (alarmAt(machine, h)) isReal(machine, h) ? real++ : wrong++;
      });
      const on = alarmAt(machine, hour);
      cells[machine].dataset.light = on ? "alarm" : "ok";
      cells[machine].querySelector("b").textContent = days.names[machine].slice(-2);
      cells[machine].querySelector("span").textContent = t(on ? "sim_alarm" : "sim_ok");
      rows[machine].querySelector("b").textContent = days.names[machine].slice(-2);
      rows[machine].querySelector("span").textContent = machine === days.broken ? t("sim_broken") : "";
      const level = Math.max(levels[hour], 0);
      if (drawn[machine] === level) return;
      drawn[machine] = level;
      const { usual, gaps } = machines[days.names[machine]];
      drawFlat(canvases[machine], pattern(usual, gaps.anomaly, level), paint);
    });

    const breaking = days.broken >= 0 && hour >= data.start;
    const found = breaking && alarmAt(days.broken, hour);
    const others = days.levels.filter((_, machine) => alarmAt(machine, hour) && !isReal(machine, hour)).length;
    const what = found ? (others ? "sim_everyone" : "sim_found") : others ? (breaking ? "sim_wrong_one" : "sim_false") : breaking ? "sim_not_yet" : "sim_fine";
    $("sim-now").textContent = t(what, breaking ? name(days.broken) : "", others);
    $("sim-total").textContent = t(days.broken < 0 ? "sim_total_healthy" : "sim_total", wrong, real);
    const time = t("sim_time", 1 + Math.floor(hour / 24), `${hour % 24}:00`);
    $("sim-time").textContent = time;
    clock.setAttribute("aria-valuetext", time);
    $("strips").style.setProperty("--now", hour / (clock.max - clock.min));
    clock.setAttribute("aria-label", t("sim_clock"));
    $("run").textContent = t(timer ? "pause" : "play");
    $("run").dataset.playing = Boolean(timer);
  }

  function stop() {
    clearInterval(timer);
    timer = null;
    showHour();
  }

  $("run").onclick = () => {
    if (timer) return stop();
    if (clock.value === clock.max) clock.value = 0;
    timer = setInterval(() => {
      clock.value = Number(clock.value) + 1;
      if (clock.value === clock.max) stop();
      else showHour();
    }, 1000 / HOURS_A_SECOND);
    showHour();
  };
  clock.oninput = () => (timer ? stop() : showHour());
  $("sim").onchange = (event) => event.target.type === "radio" && choose();

  /* ---------- What it costs ---------- */

  const form = $("costs");
  function showCosts() {
    const values = {};
    for (const [name, most] of Object.entries(LIMITS)) {
      const input = form.elements[name];
      const value = input.valueAsNumber;
      const wrong = !(value >= 0 && value <= most); // also true for an empty field
      input.setAttribute("aria-invalid", wrong);
      values[name] = wrong ? NaN : value;
    }
    for (const name of ["check", "fault"]) $(`${name}-value`).textContent = values[name] >= 0 ? t("yen_exact", values[name].toLocaleString("en")) : "";
    $("noisy-value").textContent = `${values.noisy}%`;
    const usable = Object.values(values).every(Number.isFinite);
    $("cost-problem").textContent = usable ? "" : t("cost_problem");
    $("cost-result").hidden = !usable;
    if (!usable) return;

    values.noisy /= 100;
    const costs = [["none", null], ...Object.entries(data.rates)].map(([rule, rates]) => {
      const { checks, missed } = yearlyCost(rates, values);
      return { rule, checks, missed, total: checks + missed };
    });
    const most = Math.max(...costs.map((c) => c.total));
    const [best, second] = costs.toSorted((a, b) => a.total - b.total);
    const totalOf = (rule) => costs.find((c) => c.rule === rule).total;
    const nameOf = (rule) => t("rules")[rule][0];

    $("cost-best").textContent = most === 0 ? t("cost_zero") : t(best.rule === "none" ? "cost_none" : "cost_best", nameOf(best.rule), t("yen", best.total));
    const close = most > 0 && second.total < 1.1 * best.total;
    $("cost-close").textContent = close ? t("cost_close", nameOf(second.rule)) : "";
    const saved = totalOf("fixed") - totalOf("peer check");
    $("cost-peer").textContent = saved ? t("cost_peer", t("yen", Math.abs(saved)), saved > 0) : "";
    $("cost-table").replaceChildren(
      ...costs.map(({ rule, checks, missed, total }) => {
        const row = document.createElement("tr");
        const name = document.createElement("th");
        name.scope = "row";
        const [title, how] = t("rules")[rule];
        const note = document.createElement("small");
        note.textContent = how;
        name.append(title, note);
        const bar = document.createElement("td");
        const track = document.createElement("div");
        track.className = "bar-track";
        for (const [part, value] of [["visits", checks], ["missed", missed]]) {
          if (!value) continue;
          const piece = document.createElement("i");
          piece.className = part;
          piece.style.width = `${most ? (100 * value) / most : 0}%`;
          track.append(piece);
        }
        const labels = [...$("cost-table").parentElement.tHead.rows[0].cells].map((cell) => cell.textContent);
        bar.dataset.label = labels[1];
        const text = document.createElement("span");
        text.textContent = t("cost_parts", t("yen", checks), t("yen", missed));
        bar.append(track, text);
        const sum = document.createElement("td");
        sum.textContent = t("yen", total);
        sum.dataset.label = labels[2];
        row.append(name, bar, sum);
        if (rule === best.rule && most > 0) row.className = "best";
        return row;
      }),
    );
  }
  form.oninput = showCosts;
  form.onsubmit = (event) => event.preventDefault();

  function show() {
    const { rates } = data;
    const share = (rule, which) => Number((100 * rates[rule][which]).toFixed(1));
    $("sim-all").textContent = t("sim_all", share("peer check", 3), share("fixed", 3), share("vote", 3), share("peer check", 1), share("fixed", 1), share("vote", 1));
    showHour();
    showCosts();
  }
  choose();
  show();
  return show;
}

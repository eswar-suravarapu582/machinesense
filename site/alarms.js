// The Python alarm rules (machinesense/alarms.py), rewritten for the browser. The notes there explain each rule.
// tests/test_site.py checks that both give the same scores.
// `scores` has one array per machine with one score per hour. NaN means the machine sent no clip.

const present = (values) => values.filter((x) => !Number.isNaN(x));
const mean = (values) => values.reduce((a, b) => a + b, 0) / values.length; // NaN if there are none

/** The middle score, leaving out missing clips. If all are missing it is 0, the usual score. */
function middle(values) {
  const sorted = present(values).sort((a, b) => a - b);
  const half = sorted.length >> 1;
  if (!sorted.length) return 0;
  return sorted.length % 2 ? sorted[half] : (sorted[half - 1] + sorted[half]) / 2;
}

/** Average each score with the few hours before it, so one odd clip can't raise an alarm. */
export const smooth = (scores, hours = 5) =>
  scores.map((row) => row.map((_, hour) => mean(present(row.slice(Math.max(0, hour - hours + 1), hour + 1)))));

/** For each machine, the middle score of the other machines at the same hour. */
export const sisters = (scores) =>
  scores.map((row, machine) => row.map((_, hour) => middle(scores.filter((_, m) => m !== machine).map((other) => other[hour]))));

function subtract(scores) {
  const others = sisters(scores);
  return scores.map((row, m) => row.map((x, hour) => x - others[m][hour]));
}

function vote(scores) {
  const less = subtract(scores);
  return scores.map((row, m) => row.map((x, hour) => Math.min(x, less[m][hour])));
}

const delayed = (scores, wait = 24, hours = 24) =>
  scores.map((row) =>
    row.map((x, hour) => (hour < wait ? x : x - middle(row.slice(Math.max(0, hour - wait - hours + 1), hour - wait + 1)))),
  );

function peerCheck(scores, sisterLimit, learn = 12, calm = 5) {
  const others = sisters(scores);
  return scores.map((row, m) => {
    let began = null;
    let normalHours = 0;
    return row.map((x, hour) => {
      if (others[m][hour] > sisterLimit) {
        began ??= hour;
        normalHours = 0;
      } else if (++normalHours >= calm) began = null;
      return began === null ? x : x - middle(row.slice(began, Math.min(hour + 1, began + learn)));
    });
  });
}

export const RULES = {
  fixed: (scores) => scores,
  "always adapts": (scores) => delayed(scores, 0),
  delayed: (scores) => delayed(scores),
  vote,
  subtract,
  "peer check": peerCheck,
};

const SHIFTS = 3 * 365; // of 8 hours in a year, for machines that run day and night
const MACHINES = 4;

/** What a rule costs in a year for four machines: checks after false alarms, and faults nobody noticed.
 *  `rates` are the shares from scripts/build_alarms.py. Without rates there is no monitoring. */
export function yearlyCost(rates, { check, fault, faults, noisy }) {
  if (!rates) return { checks: 0, missed: faults * fault };
  const [falseQuiet, falseNoisy, foundQuiet, foundNoisy] = rates;
  return {
    checks: check * MACHINES * SHIFTS * ((1 - noisy) * falseQuiet + noisy * falseNoisy),
    missed: fault * faults * ((1 - noisy) * (1 - foundQuiet) + noisy * (1 - foundNoisy)),
  };
}

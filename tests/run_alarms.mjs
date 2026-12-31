// Used by test_site.py: run the website's alarm rules and cost sums on the cases it gets as JSON.
import { readFileSync } from "node:fs";
import { RULES, sisters, smooth, yearlyCost } from "../site/alarms.js";

const { cases, rates, costs } = JSON.parse(readFileSync(0, "utf8"));
const numbers = (rows) => rows.map((row) => row.map((x) => x ?? NaN)); // JSON has no NaN, so null stands for it
const results = cases.map(({ scores, limit }) => {
  const smoothed = smooth(numbers(scores));
  const rules = Object.fromEntries(Object.entries(RULES).map(([name, rule]) => [name, rule(smoothed, limit)]));
  return { smoothed, sisters: sisters(smoothed), ...rules };
});
console.log(JSON.stringify({ results, costs: costs.map((c) => [null, ...Object.values(rates)].map((r) => yearlyCost(r, c))) }));

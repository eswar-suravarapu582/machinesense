"""Save what the website's peer check and cost calculator need. Run after run_experiment final.

Run from the repo folder: python -m scripts.build_alarms
It counts false alarms by shift, because an alarm that stays on for hours brings one visit. It uses the
runs and limits of the main test, and stops if they don't give the numbers in alarm_rules_final.csv.
"""

import csv
import json

import numpy as np

from machinesense import alarms
from machinesense.data import MACHINE_TYPES
from machinesense.timeline import START
from scripts.run_experiment import LAST, MAIN, RESULTS, judge, play, write_table

SHIFT = 8  # hours
SHOWN = ("quiet", "noise", "fault", "both")
COLUMNS = ["rule", "false_shifts_quiet_%", "false_shifts_noise_%", "faults_found_quiet_%", "faults_found_noise_%"]


def shifts_with_alarm(on):
    """Share of the 8-hour shifts in which an alarm goes off, one number per run."""
    shifts = on[..., START:].reshape(*on.shape[:2], -1, SHIFT)
    return shifts.any(-1).mean((1, 2))


def found(on, sick):
    """Whether only the broken machine still gives the alarm at the end, one number per run."""
    still = on[..., -LAST:].mean(-1) >= 0.5
    return still[np.arange(len(sick)), sick] & (still.sum(1) == 1)


def count(saved):
    """Return {rule: the four shares, one row per run} and check them against the published table."""
    shares, measures = {rule: [] for rule in alarms.RULES}, {rule: [] for rule in alarms.RULES}
    for kind in MACHINE_TYPES:
        days = play(kind, "final", MAIN[0])
        failing = days.pop("failing")
        smoothed = {name: [alarms.smooth(x) for x in runs] for name, runs in days.items()}
        for rule, apply in alarms.RULES.items():
            adjusted = {s: np.array([apply(x, saved[kind]["sister_limit"]) for x in runs]) for s, runs in smoothed.items()}
            limit = saved[kind]["limits"][rule]
            on = {name: scores > limit for name, scores in adjusted.items()}
            shares[rule].append([shifts_with_alarm(on["quiet"]), shifts_with_alarm(on["noise"]),
                                 found(on["fault"], failing[:, 0]), found(on["both"], failing[:, 0])])  # fmt: skip
            measures[rule].append(judge(adjusted, failing, limit))

    with open(RESULTS / "tables/alarm_rules_final.csv", encoding="utf-8") as f:
        published = {r["rule"]: r for r in csv.DictReader(f) if r["machines"] == "all" and r["noise_db"] == str(MAIN[0])}
    for rule, kinds in measures.items():
        for measure in ("false_alarms_quiet", "false_alarms_noise", "faults_still_alarming", "faults_found_in_noise"):
            mean = np.mean([m[measure] for m in kinds])
            if abs(mean - float(published[rule][measure])) > 0.051:  # the table has one decimal
                raise SystemExit(f"{rule}, {measure}: {mean:.2f} here, {published[rule][measure]} in the table")
    return {rule: np.concatenate(kinds, axis=1) for rule, kinds in shares.items()}


def main():
    demo = json.loads((RESULTS / "demo_timelines.json").read_text(encoding="utf-8"))
    # Rounded once, so the page and the table can't round the same share in two ways
    rates = {rule: [round(float(x), 6) for x in runs.mean(axis=1)] for rule, runs in count(demo["machines"]).items()}
    write_table("alarm_costs.csv", COLUMNS, [[rule, *(f"{100 * x:.1f}" for x in r)] for rule, r in rates.items()])

    machines = {
        kind: {**m, "scores": {name: m["scores"][name] for name in SHOWN}, "failing": m["failing"][0]}
        for kind, m in demo["machines"].items()
    }
    text = json.dumps({"start": demo["start"], "machines": machines, "rates": rates}, separators=(",", ":"))
    (RESULTS.parent / "site/data/alarms.json").write_text(text + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

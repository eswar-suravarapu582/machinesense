"""Compare the alarm rules on simulated days.

Run from the repo folder: python -m scripts.run_experiment
That uses the half of the clips meant for choosing how the rules work. Add `final` for the
other half, which is only meant to be used once.
"""

import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from threadpoolctl import threadpool_limits

from machinesense import alarms
from machinesense.data import DATA_DIR, MACHINE_TYPES, MANIFEST, load_manifest
from machinesense.features import load_clip
from machinesense.timeline import FULL, HALVES, HOURS, START, Machine, choose, factory_noise, quiet_days, simulate

RESULTS = MANIFEST.parent / "results"
LEVELS = (-10, -5, 0)  # noise loudness in dB, compared with the machines
RUNS = {"develop": 20, "final": 50}
QUIET_RUNS = 200
LAST = 20  # hours at the end in which a fault should still raise the alarm
# Alarms allowed in a quiet room, in % of the hours. A stricter limit gives fewer of them
ALLOWED = (0.2, 0.5, 1, 2, 3, 5, 8, 12, 20)
MAIN = (-5, 1)  # noise level and allowed alarms of the main test
MEASURES = ["false_alarms_quiet", "false_alarms_noise", "faults_noticed", "hours_to_notice",
            "faults_still_alarming", "faults_found_in_noise", "both_failing_still_alarming"]  # fmt: skip


def play(kind, half, level=None, factory=False):
    """Simulate all runs at one noise level, or quiet days if there is none, and keep the scores.

    The noise is the sound of another machine, or with `factory` noise from a real factory.
    """
    name = f"{kind}_{half}_{'quiet' if level is None else level}{'_factory' if factory else ''}"
    file = DATA_DIR / "timelines" / f"{name}.npz"
    if not file.exists():
        clips, noise = choose(load_manifest(), kind, half)
        machines = [Machine(c, kind, lambda p: load_clip(DATA_DIR / p)) for c in clips.values()]
        seed = [MACHINE_TYPES.index(kind), list(HALVES).index(half)]
        if level is None:
            rng = np.random.default_rng([*seed, 99])
            out = {"quiet": np.array([quiet_days(machines, rng) for _ in range(QUIET_RUNS)])}
        else:
            noise, count = (factory_noise(half), RUNS["final"]) if factory else (noise, RUNS[half])
            runs = [simulate(machines, noise, level, np.random.default_rng([*seed, level + 100, run])) for run in range(count)]
            out = {name: np.array([days[name] for days, _ in runs]) for name in runs[0][0]}
            out["failing"] = np.array([failing for _, failing in runs])
        file.parent.mkdir(exist_ok=True)
        np.savez_compressed(file, **out)
    return dict(np.load(file))


def judge(days, failing, limit):
    """Return {measure: one number per run}. `days` has one rule's scores in each situation."""
    sick, second = failing.T
    run = np.arange(len(sick))
    on = {name: scores > limit for name, scores in days.items()}
    still = {name: a[..., -LAST:].mean(-1) >= 0.5 for name, a in on.items()}
    fault = on["fault"][run, sick, START:]
    lasting = fault[:, :-2] & fault[:, 1:-1] & fault[:, 2:]  # three hours in a row
    return {
        "false_alarms_quiet": 100 * on["quiet"][..., START:].mean((1, 2)),
        "false_alarms_noise": 100 * on["noise"][..., START:].mean((1, 2)),
        "faults_noticed": 100.0 * lasting.any(1),
        "hours_to_notice": np.where(lasting.any(1), lasting.argmax(1) + 2.0, HOURS - START),
        "faults_still_alarming": 100.0 * still["fault"][run, sick],
        # An alarm on every machine doesn't tell anyone which one is broken
        "faults_found_in_noise": 100.0 * (still["both"][run, sick] & (still["both"].sum(1) == 1)),
        "both_failing_still_alarming": 50.0 * still["two"][run, sick] + 50.0 * still["two"][run, second],
    }


def study(kind, half):
    """Return {(level, allowed, rule): measures} for one kind of machine, and its first run for the demo."""
    # Limits always come from the first half, so the final test can't set its own
    quiet = [alarms.smooth(x) for x in play(kind, "develop")["quiet"]]
    sister_limit = np.quantile([alarms.sisters(x)[:, START:] for x in quiet], 0.99)
    usual = {name: [rule(x, sister_limit)[:, START:] for x in quiet] for name, rule in alarms.RULES.items()}
    limits = {(allowed, name): np.quantile(x, 1 - allowed / 100) for allowed in ALLOWED for name, x in usual.items()}
    results = {}
    for level in LEVELS:
        days = play(kind, half, level)
        failing = days.pop("failing")
        if level == MAIN[0]:
            example = {
                "sister_limit": round(sister_limit, 3),
                "limits": {name: round(limits[MAIN[1], name], 3) for name in alarms.RULES},
                "failing": failing[0].tolist(),
                "scores": {name: runs[0].round(2).tolist() for name, runs in days.items()},
            }
        smoothed = {name: [alarms.smooth(x) for x in runs] for name, runs in days.items()}
        for name, rule in alarms.RULES.items():
            adjusted = {s: np.array([rule(x, sister_limit) for x in runs]) for s, runs in smoothed.items()}
            for allowed in ALLOWED:
                results[level, allowed, name] = judge(adjusted, failing, limits[allowed, name])
    return results, example


def compare(half):
    """Return the results of each kind of machine and of "all" together, and the examples."""
    days = [(k, "develop", None) for k in MACHINE_TYPES] + [(k, half, level) for level in LEVELS for k in MACHINE_TYPES]
    with ProcessPoolExecutor(8, initializer=threadpool_limits, initargs=(1,)) as pool:
        for _ in pool.map(play, *zip(*days)):
            pass
        found = dict(zip(MACHINE_TYPES, pool.map(study, MACHINE_TYPES, [half] * len(MACHINE_TYPES))))
    results = {kind: r for kind, (r, _) in found.items()}
    together = {key: {m: np.concatenate([r[key][m] for r in results.values()]) for m in MEASURES} for key in results["fan"]}
    return {"all": together, **results}, {kind: example for kind, (_, example) in found.items()}


def difference(results, other, measure):
    """The peer check minus another rule in the main test: the average, and its 95% range.

    The range comes from drawing the runs again 5000 times.
    """
    gap = results[*MAIN, "peer check"][measure] - results[*MAIN, other][measure]
    draws = np.random.default_rng(0).integers(len(gap), size=(5000, len(gap)))
    return gap.mean(), *np.quantile(gap[draws].mean(axis=1), [0.025, 0.975])


def verdict(results):
    """Check the conditions written in docs/log.md before the first run. {condition: passed}"""
    false_alarms = {name: results[*MAIN, name]["false_alarms_noise"].mean() for name in ("peer check", "fixed")}
    passed = {
        "at most half the false alarms of the fixed limit": false_alarms["peer check"] <= false_alarms["fixed"] / 2,
        "slow faults within 5 points of the fixed limit": difference(results, "fixed", "faults_still_alarming")[0] >= -5,
    }
    for other in ("vote", "subtract"):
        wrong, _, wrong_high = difference(results, other, "false_alarms_noise")
        found, found_low, _ = difference(results, other, "faults_found_in_noise")
        passed[f"better than {other}"] = (wrong_high < 0 and found >= -5) or (found_low > 0 and wrong <= 5)
    return {condition: bool(ok) for condition, ok in passed.items()}


def write_table(name, header, rows):
    with open(RESULTS / "tables" / name, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([header, *rows])
    print(name, header, *rows, sep="\n", end="\n\n")


def typical(measures):
    """Averages over the runs, but the middle one for the hours, where never noticed counts as 80."""
    return [f"{np.median(measures[m]) if m == 'hours_to_notice' else measures[m].mean():.1f}" for m in MEASURES]


def main(half="develop"):
    results, examples = compare(half)
    write_table(f"alarm_rules_{half}.csv", ["machines", "noise_db", "rule", *MEASURES],
                [[kind, level, name, *typical(m)] for kind, r in results.items()
                 for (level, allowed, name), m in r.items() if allowed == MAIN[1]])  # fmt: skip
    results = results["all"]
    write_table(f"alarm_limits_{half}.csv", ["rule", "allowed_%", *MEASURES],
                [[name, allowed, *typical(results[MAIN[0], allowed, name])] for name in alarms.RULES for allowed in ALLOWED])  # fmt: skip
    write_table(f"alarm_differences_{half}.csv", ["peer_check_minus", "measure", "difference", "low", "high"],
                [[other, m, *(f"{x:.1f}" for x in difference(results, other, m))] for other in ("fixed", "vote", "subtract")
                 for m in ("false_alarms_noise", "faults_still_alarming", "faults_found_in_noise")])  # fmt: skip
    for condition, ok in verdict(results).items():
        print("PASSED" if ok else "FAILED", condition)

    if half == "final":
        demo = {"noise_db": MAIN[0], "start": START, "full": FULL, "machines": examples}
        text = json.dumps(demo, separators=(",", ":"))
        (RESULTS / "demo_timelines.json").write_text(text + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(*sys.argv[1:])

"""Choose how the paper's three new alarm rules work, on the 16 machines we already know.

Run from the repo folder: python -m scripts.choose_paper_rules
It compares six versions of each rule on the first half of the clips, with noise from a real
factory, and takes one of each in the way written in docs/log.md (step 9). Add `rehearse` to run
all nine rules once on the second half, in the way the paper's test will judge them.
"""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np
from threadpoolctl import threadpool_limits

from machinesense import alarms
from machinesense.data import MACHINE_TYPES
from machinesense.timeline import START
from scripts.run_experiment import MAIN, MEASURES, RESULTS, judge, play, typical, write_table

OURS = "careful peer check"


def peer(share, use_sisters, scores, limits):
    return alarms.careful_peer_check(scores, limits["sisters"], limits["gap"][share], use_sisters)


def alone(hours, part, scores, limits):
    return alarms.careful_alone(scores, part * limits["alone"][hours], hours)


def gate(part, move, scores, limits):
    return alarms.group_gate(scores, part * limits["group"], limits["usual"], move)


VERSIONS = {
    **{
        ("careful peer check", f"learns up to {share}%, until then {'the sisters' if s else 'its old normal'}"): partial(peer, share, s)
        for share in (90, 95, 99)
        for s in (False, True)
    },
    **{
        ("careful alone", f"remembers {hours} hours, trusts below {part:.0%}"): partial(alone, hours, part)
        for hours in (12, 24, 48)
        for part in (1, 0.65)
    },
    **{
        ("group gate", f"trusts below {part:.0%}, moves by {move}"): partial(gate, part, move)
        for part in (0.65, 0.8, 1)
        for move in (0.58, 0.29)
    },
}
OLD = {(name, ""): lambda scores, limits, rule=rule: rule(scores, limits["sisters"]) for name, rule in alarms.RULES.items()}


def smaller_groups(days, failing):
    """Leave out one machine that never fails, and then the other one. Returns both groups."""
    runs, groups = np.arange(len(failing)), []
    healthy = np.array([[m for m in range(4) if m not in pair] for pair in failing])
    for out in healthy.T:
        keep = np.array([[m for m in range(4) if m != o] for o in out])
        groups.append(({name: x[runs[:, None], keep] for name, x in days.items()}, failing - (failing > out[:, None])))
    return groups


def measure(kind, half, size, rules):
    """Return {rule: {measure: one number per run}} for groups of three or four of the old machines."""
    quiet = [alarms.smooth(x) for x in play(kind, "develop")["quiet"]]  # limits never come from the days we judge
    if size == 3:
        quiet = [np.delete(x, run % 4, axis=0) for run, x in enumerate(quiet)]
    days = play(kind, half, MAIN[0], factory=True)
    failing = days.pop("failing")
    days = {name: np.array([alarms.smooth(x) for x in runs]) for name, runs in days.items()}
    return judge_rules(quiet, smaller_groups(days, failing) if size == 3 else [(days, failing)], rules)


def judge_rules(quiet, groups, rules):
    """The same from smoothed scores: `quiet` days for the limits, and the (days, failing) of each group."""
    limits, found = alarms.learn_limits(quiet, START), {}
    for name in rules:
        rule = {**OLD, **VERSIONS}[name]
        limit = np.quantile([rule(x, limits)[:, START:] for x in quiet], 1 - MAIN[1] / 100)
        judged = [judge({s: np.array([rule(x, limits) for x in runs]) for s, runs in d.items()}, f, limit) for d, f in groups]
        found[name] = {m: np.mean([j[m] for j in judged], axis=0) for m in MEASURES}
    return found


def compare(half, size, rules):
    """The same for all kinds of machine, one after the other in each list of runs."""
    parts = [list(rules)[i::4] for i in range(4)]  # the slow rules are spread over the processes
    jobs = [(kind, half, size, part) for kind in MACHINE_TYPES for part in parts if part]
    with ProcessPoolExecutor(8, initializer=threadpool_limits, initargs=(1,)) as pool:
        list(pool.map(play, MACHINE_TYPES, [half] * 4, [MAIN[0]] * 4, [True] * 4))
        done = list(pool.map(measure, *zip(*jobs)))
    return {name: {m: np.concatenate([d[name][m] for d in done if name in d]) for m in MEASURES} for name in rules}


def choose(results, rule):
    """Pick a version of one rule, as written in docs/log.md before the first run.

    If none is good enough, the version that finds the most faults is reported as well, so a rule
    isn't judged only by its most careful version. Returns {version: "yes" or "also reported"}.
    """
    mean = {name: {m: x.mean() for m, x in r.items()} for name, r in results.items()}
    versions = [name for name in mean if name[0] == rule and name[1]]
    wrong, found = "false_alarms_noise", "faults_found_in_noise"
    good = [
        v
        for v in versions
        if mean[v][wrong] <= mean["vote", ""][wrong]
        and mean[v]["faults_still_alarming"] >= mean["fixed", ""]["faults_still_alarming"] - 5
    ]
    if good:
        most = max(mean[v][found] for v in good)
        versions = [v for v in good if mean[v][found] >= most - 2]
    also = {} if good else {max(versions, key=lambda v: mean[v][found]): "also reported"}
    return also | {min(versions, key=lambda v: mean[v][wrong]): "yes"}


def difference(results, rule, other, measure, sick):
    """One rule minus another: the average, and its 95% range.

    `sick` names the machine that fails in each run. The range comes from drawing these machines
    again 5000 times, and then the runs of each.
    """
    gap = results[rule][measure] - results[other][measure]
    runs = [gap[sick == machine] for machine in np.unique(sick)]
    rng, draws = np.random.default_rng(0), []
    for _ in range(5000):
        picked = [runs[i] for i in rng.integers(len(runs), size=len(runs))]
        draws.append(np.concatenate([r[rng.integers(len(r), size=len(r))] for r in picked]).mean())
    return gap.mean(), *np.quantile(draws, [0.025, 0.975])


def verdict(results, sick):
    """Check the four conditions of docs/log.md (step 9). {condition: passed}"""
    wrong, still, found = "false_alarms_noise", "faults_still_alarming", "faults_found_in_noise"
    passed = {
        "1. at most half the false alarms of the fixed limit": results[OURS][wrong].mean() <= results["fixed"][wrong].mean() / 2,
        "2. slow faults within 5 points of the fixed limit": difference(results, OURS, "fixed", still, sick)[0] >= -5,
    }
    for other in ("vote", "subtract"):
        more_wrong, _, more_wrong_high = difference(results, OURS, other, wrong, sick)
        more_found, more_found_low, _ = difference(results, OURS, other, found, sick)
        passed[f"3. better than {other}"] = (more_wrong_high < 0 and more_found >= -5) or (more_found_low > 0 and more_wrong <= 5)
    passed["4. finds more faults in noise than the peer check"] = difference(results, OURS, "peer check", found, sick)[1] > 0
    return {condition: bool(ok) for condition, ok in passed.items()}


def nine_rules():
    """The rules of the paper: {(rule, version): its name in the tables}. Two rules have a second version."""
    with open(RESULTS / "tables/paper_rules_choice.csv", encoding="utf-8") as f:
        chosen = {(r["rule"], r["version"]): r["chosen"] for r in csv.DictReader(f) if r["chosen"]}
    return {name: name[0] if chosen.get(name, "yes") == "yes" else ", ".join(name) for name in [*OLD, *chosen]}


def rehearse():
    names = nine_rules()
    results = {names[name]: r for name, r in compare("final", 3, names).items()}
    write_table("paper_rules_rehearsal.csv", ["rule", *MEASURES], [[name, *typical(r)] for name, r in results.items()])
    sick = np.concatenate([4 * i + play(kind, "final", MAIN[0], True)["failing"][:, 0] for i, kind in enumerate(MACHINE_TYPES)])
    for other in results:
        for measure in ("false_alarms_noise", "faults_still_alarming", "faults_found_in_noise"):
            if other != OURS:
                print(f"{OURS} minus {other}, {measure}: {{:.1f}} ({{:.1f}} to {{:.1f}})".format(*difference(results, OURS, other, measure, sick)))
    for condition, ok in verdict(results, sick).items():
        print("PASSED" if ok else "FAILED", condition)


def main():
    rows = []
    for size in (3, 4):
        results = compare("develop", size, {**OLD, **VERSIONS})
        if size == 3:
            chosen = choose(results, OURS) | choose(results, "careful alone") | choose(results, "group gate")
        rows += [[size, *name, chosen.get(name, "") if size == 3 else "", *typical(r)] for name, r in results.items()]
    write_table("paper_rules_choice.csv", ["machines_in_group", "rule", "version", "chosen", *MEASURES], rows)


if __name__ == "__main__":
    rehearse() if "rehearse" in sys.argv else main()

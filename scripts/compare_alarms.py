"""Give the simple alarm rules, vote and subtract, the same worker as our careful peer check.

Run from the repo folder: python -m scripts.compare_alarms
It chooses how each rule works with a worker on the first half of the old clips. Add `compare` to
run all of them on the days of the final test and on the second half of the old clips. We had this
idea after the final test. The rules are in docs/log.md (step 9).
"""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from threadpoolctl import threadpool_limits

from machinesense import alarms
from machinesense.data import MACHINE_TYPES
from scripts import choose_asking as asking
from scripts import choose_paper_rules as rules
from scripts import final_test
from scripts.choose_asking import FOUND, MAIN_QUESTIONS, MISTAKES, REPAIRED, REPAIRS, STILL, WRONG
from scripts.run_experiment import RESULTS, write_table

SIMPLE = {"vote": alarms.vote, "subtract": alarms.subtract}
WORKERS = {"notices halfway": {}, "1 in 10 wrong": MISTAKES}
OLD, NEW = "16 old machines, second half", "main test"
JUDGED = [(f"{rule}, {questions}", MAIN_QUESTIONS) for rule in SIMPLE for questions in ("ours", "random")]
ANSWERS = (1, 2)


def simple_systems(rule, answers, repair):
    """A simple rule with a worker, for each way of choosing the question."""
    ours = asking.repaired_systems(asking.chosen_settings(), answers, repair, [MAIN_QUESTIONS])
    return {(name.replace("repaired", rule), q): system._replace(alarm=SIMPLE[rule]) for (name, q), system in ours.items()}


def pick(results):
    """Choose first the answers and then the repair, like we did for our own alarm. `results` is for one rule."""
    worth = {answers: (results[answers, REPAIRS[0]][FOUND] - results[answers, REPAIRS[0]][WRONG]).mean() for answers in ANSWERS}
    answers = 2 if worth[2] > worth[1] else 1
    return answers, asking.pick_repair({repair: results[answers, repair] for repair in REPAIRS})


def main():
    versions = {
        (rule, answers, repair): simple_systems(rule, answers, repair)[f"{rule}, ours", MAIN_QUESTIONS]
        for rule in SIMPLE for answers in ANSWERS for repair in REPAIRS
    }  # fmt: skip
    results = asking.compare("develop", versions, **MISTAKES)
    chosen = {rule: pick({name[1:]: r for name, r in results.items() if name[0] == rule}) for rule in SIMPLE}
    yes = {True: "yes", False: "no"}
    write_table("simple_alarms_choice.csv", ["rule", "answers", "healthy_counts", "broken_one_stays_a_sister", "chosen", *asking.ASKING],
                [[rule, answers, yes[r[0]], yes[r[1]], "yes" if chosen[rule] == (answers, r) else "", *asking.row(x)]
                 for (rule, answers, r), x in results.items()])  # fmt: skip


def chosen_systems():
    """Both simple rules as chosen above, and ours as it was in the final test."""
    systems = asking.repaired_systems(asking.chosen_settings(), asking.chosen_answers(), asking.chosen_repair(), [MAIN_QUESTIONS])
    with open(RESULTS / "tables/simple_alarms_choice.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["chosen"]:
                systems |= simple_systems(r["rule"], int(r["answers"]), (r["healthy_counts"] == "yes", r["broken_one_stays_a_sister"] == "yes"))
    return systems


def verdict(results, other, sick):
    """Compare ours with one simple system. Each can be better at one thing."""
    ours = (REPAIRED, MAIN_QUESTIONS)
    first, second = asking.better(results, ours, other, sick), asking.better(results, other, ours, sick)
    return {(True, False): "ours is better", (False, True): "the simple one is better", (True, True): "each is better at one thing"}.get(
        (bool(first), bool(second)), "neither is better"
    )


def compare():
    systems = chosen_systems()
    jobs = {(setting, "notices halfway"): {} for setting in final_test.SETTINGS if setting != final_test.BEATS}
    jobs[NEW, "1 in 10 wrong"] = MISTAKES
    parts = [dict(list(systems.items())[i::3]) for i in range(3)]
    with ProcessPoolExecutor(8, initializer=threadpool_limits, initargs=(1,)) as pool:
        waiting = {
            (setting, worker): [[pool.submit(final_test.ask, kind, setting, False, part, habits) for kind in MACHINE_TYPES] for part in parts]
            for (setting, worker), habits in jobs.items()
        }
        found = {}
        for where, thirds in waiting.items():
            results = {name: r for kinds in thirds for name, r in final_test.together([job.result() for job in kinds]).items()}
            found[where] = {name: results[name] for name in systems}
    found |= {(OLD, worker): asking.compare("final", systems, **habits) for worker, habits in WORKERS.items()}
    new = [3 * i + final_test.hear(kind, NEW, False)["failing"][:, 0] for i, kind in enumerate(MACHINE_TYPES)]
    sick = {NEW: np.concatenate(new), OLD: asking.who_fails("final")}

    write_table("simple_alarms.csv", ["setting", "worker", "system", "questions_allowed", *asking.ASKING],
                [[*where, *name, *asking.row(r)] for where, results in found.items() for name, r in results.items()])  # fmt: skip
    ours = (REPAIRED, MAIN_QUESTIONS)
    write_table("simple_alarms_differences.csv", ["setting", "worker", "ours_minus", "measure", "difference", "low", "high", "verdict"],
                [[setting, worker, other[0], m, *(f"{x:.1f}" for x in rules.difference(found[setting, worker], ours, other, m, sick[setting])),
                  verdict(found[setting, worker], other, sick[setting])]
                 for setting in (NEW, OLD) for worker in WORKERS for other in JUDGED for m in (WRONG, STILL, FOUND)])  # fmt: skip


if __name__ == "__main__":
    {"": main, "compare": compare}[" ".join(sys.argv[1:])]()

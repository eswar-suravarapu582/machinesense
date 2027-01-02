"""Compare ways of asking a person if a machine is healthy, on the 16 machines we already know.

Run from the repo folder: python -m scripts.choose_asking
It compares four versions of Hitachi's way and of ours on the first half of the clips, and takes
one of each in the way written in docs/log.md (step 9). Add `rehearse` to run all systems once on
the second half, in the way the paper's test will judge them. `join` and `join rehearse` do the same
for the systems in which the careful peer check raises the alarm, and `repair` and `repair rehearse`
for their repaired versions.
"""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.spatial.distance import cdist
from threadpoolctl import threadpool_limits

from machinesense import alarms
from machinesense.asking import Learner, Limits, System, play_days
from machinesense.data import DATA_DIR, MACHINE_TYPES, load_manifest
from machinesense.detectors import NearestNeighbour
from machinesense.features import load_clip
from machinesense.timeline import FULL, HALVES, HOURS, START, Machine, choose, factory_noise, quiet_days, simulate
from scripts import choose_paper_rules as rules
from scripts.build_replay import Recorder
from scripts.run_experiment import MAIN, MEASURES, QUIET_RUNS, RESULTS, RUNS, judge, play, typical, write_table

MAIN_QUESTIONS = 2  # a day, for a group of three machines
NOTICED = 0.5  # the worker calls a machine broken when its fault has grown this far
VERSIONS = [(step, close) for close in (False, True) for step in (0.01, 0.05)]
ASKING = [*MEASURES, "faults_confirmed_in_noise", "questions_a_day"]
JOINED, REPAIRED = "joined, ours", "repaired, ours"
REPAIRS = [(healthy_counts, stays_sister) for healthy_counts in (False, True) for stays_sister in (False, True)]
MISTAKES = {"wrong": 0.1}  # a worker who is wrong 1 time in 10
WORKERS = {"notices early": {"noticed": 0.25}, "notices late": {"noticed": 0.75}, "1 in 10 wrong": MISTAKES}
WRONG, STILL, FOUND = "false_alarms_noise", "faults_still_alarming", "faults_found_in_noise"


def hear(kind, half):
    """The fingerprints of the days that choose_paper_rules.py scored. Saved, because hearing them is slow."""
    file = DATA_DIR / "timelines" / f"{kind}_{half}_prints.npz"
    if not file.exists():
        heard = []

        def load(path):
            heard.append(path)
            return load_clip(DATA_DIR / path)

        clips, _ = choose(load_manifest(), kind, half)
        machines = [Recorder(c, kind, load) for c in clips.values()]
        seed = [MACHINE_TYPES.index(kind), list(HALVES).index(half)]
        out = {f"normal_{i}": m.detector.normal for i, m in enumerate(machines)}
        out["usual"] = np.array([(m.middle, m.span) for m in machines])
        if half == "develop":  # the alarm limits never come from the days we judge
            rng = np.random.default_rng([*seed, 99])
            out["limit_days"] = np.array([quiet_days(machines, rng) for _ in range(QUIET_RUNS)], dtype="float32")
        runs, noise = [], factory_noise(half)
        out["room"] = np.full((RUNS["final"], HOURS), -1)  # which noise recording plays in each hour
        for run in range(RUNS["final"]):
            heard.clear()
            runs.append(simulate(machines, noise, MAIN[0], np.random.default_rng([*seed, MAIN[0] + 100, run])))
            out["room"][run, START:] = [noise[0].index(path) for path in heard if path in noise[0]]
        out |= {name: np.array([days[name] for days, _ in runs], dtype="float32") for name in runs[0][0]}
        out["failing"] = np.array([failing for _, failing in runs])
        same_days(kind, half, out, machines)
        np.savez(file, **out)
    return dict(np.load(file))


def same_days(kind, half, prints, machines):
    """Stop if the fingerprints don't give the scores we already have. They are rounded, so allow a little."""
    saved = play(kind, half, MAIN[0], factory=True)
    pairs = [(prints[name], saved[name]) for name in saved]
    if half == "develop":
        pairs.append((prints["limit_days"], play(kind, half)["quiet"]))
    for now, before in pairs:
        if now.ndim == 4:
            now = np.stack([[Machine.scores(m, day) for day in now[:, i]] for i, m in enumerate(machines)], axis=1)
        if np.abs(now - before).max() > 0.001:
            raise SystemExit(f"{kind}, {half}: these aren't the days we scored before")


def same_recordings(quiet, now):
    """Which hours of one machine share a recording, normal or faulty. `now` may have a growing fault."""
    same = cdist(quiet, quiet) == 0
    hours = slice(START + 1, HOURS)  # the hours in which the faulty recording can be heard
    grown = np.clip((np.arange(HOURS) - START) / (FULL - START), 0, 1)[hours, None]
    faulty = (now[hours] - (1 - grown) * quiet[hours]) / grown  # simulate() mixed the two like this
    same[hours, hours] |= cdist(faulty, faulty) < 0.1  # rounding gives up to 0.001, and two recordings differ by 1.5 or more
    return same


def learners(days, name, run, heard):
    """The machines of one run, ready to learn from its days."""
    rooms = np.broadcast_to(days["room"][run] if name in ("noise", "both") else -1, (len(heard), HOURS))
    out = []
    for m, room in enumerate(rooms):
        same_noise = (room[:, None] == room) & (room >= 0)
        quiet = days["limit_days" if name == "limit_days" else "quiet"][run, m]
        now = days[{"both": "fault", "noise": "quiet"}.get(name, name)][run, m]  # the same without the noise
        out.append(Learner(heard[m], days[name][run, m], *days["usual"][m], same_recordings(quiet, now) | same_noise))
    return out


def measure(kind, half, systems, noticed=NOTICED, wrong=0.0):
    """Return {system: {measure: one number per run}} for groups of three of the old machines."""
    days = hear(kind, half)
    everyone = np.tile(np.arange(4), (RUNS["final"], 1))
    groups = [(d["machine"], failing) for d, failing in rules.smaller_groups({"machine": everyone}, days["failing"])]
    # Quiet days: one healthy machine is left out in turn, as in choose_paper_rules.py
    calm = [[m for m in range(4) if m != run % 4] for run in range(QUIET_RUNS)]
    return ask(kind, hear(kind, "develop"), play(kind, "develop")["quiet"], calm, days, groups, systems, noticed, wrong)


def ask(kind, first, quiet, calm_groups, days, groups, systems, noticed=NOTICED, wrong=0.0):
    """The same from saved fingerprints.

    The alarm limits come from the `limit_days` in `first`, their scores in `quiet`, and the three
    machines of each run in `calm_groups`. `groups` has the machines of each run and which ones fail.
    """
    detectors = [NearestNeighbour().fit(days[f"normal_{m}"]) for m in range(len(days["usual"]))]
    luck = np.random.default_rng([95, MACHINE_TYPES.index(kind)]).random((QUIET_RUNS, HOURS, 3, 3))
    untouched = [x[three] for x, three in zip(quiet, calm_groups)]
    smoothed = [alarms.smooth(x) for x in untouched]
    compared = [np.minimum(x, alarms.subtract(x)) for x in untouched]
    limits = Limits(
        np.quantile([alarms.sisters(x)[:, START:] for x in smoothed], 0.99),
        np.quantile([alarms.subtract(x)[:, START:] for x in smoothed], 0.90),
        {"random": 0.9, "strangest": np.exp(np.quantile(untouched, 0.9)), "sisters": np.exp(np.quantile(compared, 0.9))},
    )
    healthy, calm = np.zeros((3, HOURS), dtype=bool), {name: [] for name in systems}
    for run in range(QUIET_RUNS):
        everyone = learners(first, "limit_days", run, detectors)
        three = [everyone[m] for m in calm_groups[run]]
        for name, system in systems.items():
            calm[name].append(play_days(three, healthy, system, limits, luck[run])[0][:, START:])
    alarm = {name: np.quantile(x, 1 - MAIN[1] / 100) for name, x in calm.items()}

    grown = np.clip((np.arange(HOURS) - START) / (FULL - START), 0, 1) >= noticed
    situations = ("quiet", "noise", "fault", "both", "two")
    scores = {name: [{s: [] for s in situations} for _ in groups] for name in systems}
    questions = {name: np.zeros((len(days["failing"]), len(situations), len(groups))) for name in systems}
    for run in range(len(days["failing"])):
        for s, situation in enumerate(situations):
            everyone = learners(days, situation, run, detectors)
            for g, (machines, failing) in enumerate(groups):
                three, broken = [everyone[m] for m in machines[run]], healthy.copy()
                sick = {"quiet": 0, "noise": 0, "two": 2}.get(situation, 1)
                broken[failing[run][:sick]] = grown
                for name, system in systems.items():
                    result, questions[name][run, s, g] = play_days(three, broken, system, limits, luck[run], wrong)
                    scores[name][g][situation].append(result)
    found = {}
    for name in systems:
        judged = []
        for (_, failing), played in zip(groups, scores[name]):
            played = {s: np.array(x) for s, x in played.items()}
            confirmed = np.isinf(played["both"][np.arange(len(failing)), failing[:, 0], -1])
            judged.append({**judge(played, failing, alarm[name]), "faults_confirmed_in_noise": 100.0 * confirmed})
        found[name] = {m: np.mean([j[m] for j in judged], axis=0) for m in judged[0]}
        found[name]["questions_a_day"] = questions[name].mean((1, 2)) / (HOURS / 24)
    return found


def compare(half, systems, **worker):
    """The same for all kinds of machine, one after the other in each list of runs."""
    parts = [dict(list(systems.items())[i::2]) for i in range(2)]
    jobs = [(kind, half, part) for kind in MACHINE_TYPES for part in parts if part]
    with ProcessPoolExecutor(8, initializer=threadpool_limits, initargs=(1,)) as pool:
        done = [job.result() for job in [pool.submit(measure, *job, **worker) for job in jobs]]
    return {name: {m: np.concatenate([d[name][m] for d in done if name in d]) for m in ASKING} for name in systems}


def save_days(half):
    with ProcessPoolExecutor(4, initializer=threadpool_limits, initargs=(1,)) as pool:
        for kind, days in zip(MACHINE_TYPES, pool.map(hear, MACHINE_TYPES, [half] * 4)):
            print(f"{kind}, {half}: {len(days['failing'])} runs saved", flush=True)


def pick(results):
    """Choose the settings as written in docs/log.md before the first run. Returns {system: (step, close)}."""
    worth = {name: r[FOUND].mean() - r[WRONG].mean() for name, r in results.items()}
    hitachi = max(VERSIONS, key=lambda v: worth["Hitachi's way", v])
    return {"Hitachi's way": hitachi, "ours": max((v for v in VERSIONS if v[1] == hitachi[1]), key=lambda v: worth["ours", v])}


def all_systems(chosen, questions=(1, 2, 4)):
    """Every system of the comparison by name and questions a day."""
    (step, close), (our_step, _) = chosen["Hitachi's way"], chosen["ours"]
    systems = {("nobody is asked", 0): System(), ("ours, only answering", 0): System("", True, close=close)}
    for q in questions:
        systems["random", q] = System("fixed chance", False, q, close=close)
        systems["Hitachi's way", q] = System("strangest", False, q, step, close)
        systems["ours", q] = System("sisters", True, q, our_step, close)
        systems["ours, only choosing", q] = System("sisters", False, q, our_step, close)
    return systems


def joined_systems(chosen, answers, questions=(1, 2, 4)):
    """Random with a fair budget, and the systems in which the careful peer check raises the alarm."""
    (step, close), (our_step, _) = chosen["Hitachi's way"], chosen["ours"]
    systems = {}
    for q in questions:
        systems["random", q] = System("random", False, q, close=close)
        ways = {"random": systems["random", q], "Hitachi's": System("strangest", False, q, step), "ours": System("sisters", True, q, our_step)}
        systems |= {(f"joined, {who}", q): way._replace(joined=True, answers=answers) for who, way in ways.items()}
    return systems


def repaired_systems(chosen, answers, repair, questions=(1, 2, 4)):
    """The joined systems with one of the REPAIRS."""
    return {
        (name.replace("joined", "repaired"), q): system._replace(healthy_counts=repair[0], stays_sister=repair[1])
        for (name, q), system in joined_systems(chosen, answers, questions).items()
        if system.joined
    }


def pick_repair(results):
    """Choose the version as written in docs/log.md. The first one is the joined system as it is."""
    mean = {repair: {m: r[m].mean() for m in (WRONG, STILL, FOUND)} for repair, r in results.items()}
    allowed = [repair for repair in REPAIRS if mean[repair][STILL] >= mean[REPAIRS[0]][STILL] - 5]
    return max(allowed, key=lambda repair: mean[repair][FOUND] - mean[repair][WRONG])


def better(results, one, other, sick):
    """Better on false alarms or on faults found by more than chance, and not over 5 points worse on the other."""
    wrong, _, wrong_high = rules.difference(results, one, other, WRONG, sick)
    found, found_low, _ = rules.difference(results, one, other, FOUND, sick)
    return (wrong_high < 0 and found >= -5) or (found_low > 0 and wrong <= 5)


def success(results, sick, name="ours"):
    """Check the four conditions of docs/log.md (step 9, asking a person). {condition: passed}"""
    ours, theirs, half = (name, MAIN_QUESTIONS), ("Hitachi's way", MAIN_QUESTIONS), (name, MAIN_QUESTIONS / 2)
    mean = {name: {m: x.mean() for m, x in r.items()} for name, r in results.items()}
    passed = {}
    for other in (theirs, ("random", MAIN_QUESTIONS)):
        few = mean[ours]["questions_a_day"] <= 1.05 * mean[other]["questions_a_day"]
        passed[f"1. better than {other[0]} with as many questions"] = few and better(results, ours, other, sick)
    passed["2. as good as Hitachi's way with half the questions"] = (
        mean[half][WRONG] <= mean[theirs][WRONG] + 5
        and mean[half][FOUND] >= mean[theirs][FOUND] - 5
        and mean[half][STILL] >= mean[theirs][STILL] - 5
    )
    passed["3. slow faults within 5 points of Hitachi's way"] = mean[ours][STILL] >= mean[theirs][STILL] - 5
    passed["4. better than the careful peer check"] = better(results, ours, (rules.OURS, 0), sick)
    return {condition: bool(ok) for condition, ok in passed.items()}


def survives_mistakes(results, sick, name=JOINED):
    """Condition 5: with a worker who is sometimes wrong, still better, and not much louder in a quiet room."""
    ours, careful = (name, MAIN_QUESTIONS), (rules.OURS, 0)
    louder = (results[ours]["false_alarms_quiet"] - results[careful]["false_alarms_quiet"]).mean()
    return bool(louder <= 5 and better(results, ours, careful, sick))


def row(r):
    return [*typical(r), *(f"{r[m].mean():.2f}" for m in ASKING[len(MEASURES) :])]


def main():
    save_days("develop")
    ways = {"Hitachi's way": System("strangest", False, MAIN_QUESTIONS), "ours": System("sisters", True, MAIN_QUESTIONS)}
    systems = {(way, v): system._replace(step=v[0], close=v[1]) for way, system in ways.items() for v in VERSIONS}
    results = compare("develop", systems)
    chosen = pick(results)
    write_table("asking_choice.csv", ["system", "limit_moves_by", "learned_sound_counts", "chosen", *ASKING],
                [[way, v[0], "to its closest neighbour" if v[1] else "like a typical one", "yes" if chosen[way] == v else "", *row(r)]
                 for (way, v), r in results.items()])  # fmt: skip


def chosen_settings():
    with open(RESULTS / "tables/asking_choice.csv", encoding="utf-8") as f:
        return {r["system"]: (float(r["limit_moves_by"]), "closest" in r["learned_sound_counts"]) for r in csv.DictReader(f) if r["chosen"]}


def careful_peer_check(half):
    """The results of the chosen careful peer check, which asks nobody."""
    with open(RESULTS / "tables/paper_rules_choice.csv", encoding="utf-8") as f:
        peer = next((r["rule"], r["version"]) for r in csv.DictReader(f) if r["rule"] == rules.OURS and r["chosen"] == "yes")
    nobody = {FOUND.replace("found", "confirmed"): np.zeros(1), "questions_a_day": np.zeros(1)}
    return rules.compare(half, 3, [peer])[peer] | nobody


def who_fails(half):
    """The machine that fails in each run, numbered over all kinds."""
    return np.concatenate([4 * i + play(kind, half, MAIN[0], True)["failing"][:, 0] for i, kind in enumerate(MACHINE_TYPES)])


def rehearse():
    chosen = chosen_settings()
    save_days("final")
    results = compare("final", all_systems(chosen))
    results[rules.OURS, 0] = careful_peer_check("final")
    rows = [["notices halfway", *name, *row(r)] for name, r in results.items()]
    asked = {name: s for name, s in all_systems(chosen, [MAIN_QUESTIONS]).items() if name[0] in ("random", "Hitachi's way", "ours")}
    for worker, habits in WORKERS.items():
        rows += [[worker, *name, *row(r)] for name, r in compare("final", asked, **habits).items()]
    write_table("asking_rehearsal.csv", ["worker", "system", "questions_allowed", *ASKING], rows)

    sick = who_fails("final")
    ours = ("ours", MAIN_QUESTIONS)
    for other in results:
        for m in (WRONG, STILL, FOUND):
            if other != ours:
                print(f"ours minus {other}, {m}: {{:.1f}} ({{:.1f}} to {{:.1f}})".format(*rules.difference(results, ours, other, m, sick)))
    for condition, ok in success(results, sick).items():
        print("PASSED" if ok else "FAILED", condition)


def join():
    """Choose how many answers the joined systems need, with a worker who is wrong 1 time in 10."""
    versions = {answers: joined_systems(chosen_settings(), answers, [MAIN_QUESTIONS])[JOINED, MAIN_QUESTIONS] for answers in (1, 2)}
    results = {worker: compare("develop", versions, **habits) for worker, habits in {"1 in 10 wrong": MISTAKES, "always right": {}}.items()}
    worth = {answers: (r[FOUND] - r[WRONG]).mean() for answers, r in results["1 in 10 wrong"].items()}
    chosen = 2 if worth[2] > worth[1] else 1
    rows = [[worker, JOINED, answers, "yes" if answers == chosen else "", *row(r)] for worker, rs in results.items() for answers, r in rs.items()]
    rows.append(["nobody is asked", rules.OURS, "", "", *row(careful_peer_check("develop"))])
    write_table("joined_choice.csv", ["worker", "system", "answers", "chosen", *ASKING], rows)


def chosen_answers():
    with open(RESULTS / "tables/joined_choice.csv", encoding="utf-8") as f:
        return next(int(r["answers"]) for r in csv.DictReader(f) if r["chosen"])


def repair():
    """Choose the repair of the joined systems, with a worker who is wrong 1 time in 10."""
    versions = {r: repaired_systems(chosen_settings(), chosen_answers(), r, [MAIN_QUESTIONS])[REPAIRED, MAIN_QUESTIONS] for r in REPAIRS}
    results = {worker: compare("develop", versions, **habits) for worker, habits in {"1 in 10 wrong": MISTAKES, "always right": {}}.items()}
    chosen = pick_repair(results["1 in 10 wrong"])
    yes = {True: "yes", False: "no"}
    write_table("repaired_choice.csv", ["worker", "healthy_counts", "broken_one_stays_a_sister", "chosen", *ASKING],
                [[worker, yes[r[0]], yes[r[1]], "yes" if r == chosen else "", *row(x)] for worker, rs in results.items() for r, x in rs.items()])  # fmt: skip


def chosen_repair():
    with open(RESULTS / "tables/repaired_choice.csv", encoding="utf-8") as f:
        return next((r["healthy_counts"] == "yes", r["broken_one_stays_a_sister"] == "yes") for r in csv.DictReader(f) if r["chosen"])


def six_conditions(results, sick):
    """Check all conditions for the repaired system. `results` has one set of results for each worker."""
    usual, mistaken = results["notices halfway"], results["1 in 10 wrong"]
    passed = success(usual, sick, REPAIRED)
    passed["5. still better with a worker who is wrong 1 time in 10"] = survives_mistakes(mistaken, sick, REPAIRED)
    for worker, found in (("notices halfway", usual), ("1 in 10 wrong", mistaken)):
        passed[f"6. better than before the repair, worker: {worker}"] = bool(better(found, (REPAIRED, MAIN_QUESTIONS), (JOINED, MAIN_QUESTIONS), sick))
    return passed


def rehearse_repaired():
    settings, answers, sick, main_test = chosen_settings(), chosen_answers(), who_fails("final"), MAIN_QUESTIONS
    systems = {("Hitachi's way", main_test): all_systems(settings)["Hitachi's way", main_test]}
    joined = joined_systems(settings, answers, [main_test])
    systems |= {name: joined[name] for name in (("random", main_test), (JOINED, main_test))} | repaired_systems(settings, answers, chosen_repair())
    main_systems = {name: s for name, s in systems.items() if name[1] == main_test}
    results = {"notices halfway": compare("final", systems)}
    for worker, habits in WORKERS.items():
        results[worker] = compare("final", main_systems, **habits)
    careful = careful_peer_check("final")
    for found in results.values():
        found[rules.OURS, 0] = careful
    write_table("repaired_rehearsal.csv", ["worker", "system", "questions_allowed", *ASKING],
                [[worker, *name, *row(r)] for worker, found in results.items() for name, r in found.items()])  # fmt: skip

    ours = (REPAIRED, main_test)
    for worker in ("notices halfway", "1 in 10 wrong"):
        for other in [*main_systems, (rules.OURS, 0)]:
            for m in (WRONG, STILL, FOUND):
                if other != ours:
                    print(f"{worker}, {ours} minus {other}, {m}: {{:.1f}} ({{:.1f}} to {{:.1f}})".format(*rules.difference(results[worker], ours, other, m, sick)))
    for condition, ok in six_conditions(results, sick).items():
        print("PASSED" if ok else "FAILED", condition)
    for other in ("repaired, random", "repaired, Hitachi's"):
        print("ours chooses better than", other, better(results["notices halfway"], ours, (other, main_test), sick))


def rehearse_joined():
    answers = chosen_answers()
    chosen, sick, main_test = chosen_settings(), who_fails("final"), MAIN_QUESTIONS
    before = {name: s for name, s in all_systems(chosen).items() if name[0] == "Hitachi's way" or name in (("ours", main_test), ("random", main_test))}
    before["random, fixed chance", main_test] = before.pop(("random", main_test))
    systems = before | joined_systems(chosen, answers)
    results = {"notices halfway": compare("final", systems)}
    main_systems = {name: s for name, s in systems.items() if name[1] == main_test}
    for worker, habits in WORKERS.items():
        results[worker] = compare("final", main_systems, **habits)
    careful = careful_peer_check("final")
    for found in results.values():
        found[rules.OURS, 0] = careful
    write_table("joined_rehearsal.csv", ["worker", "system", "questions_allowed", *ASKING],
                [[worker, *name, *row(r)] for worker, found in results.items() for name, r in found.items()])  # fmt: skip

    ours = (JOINED, main_test)
    for worker in ("notices halfway", "1 in 10 wrong"):
        for other in [*main_systems, (rules.OURS, 0)]:
            for m in (WRONG, STILL, FOUND):
                if other != ours:
                    print(f"{worker}, {ours} minus {other}, {m}: {{:.1f}} ({{:.1f}} to {{:.1f}})".format(*rules.difference(results[worker], ours, other, m, sick)))
    passed = success(results["notices halfway"], sick, JOINED)
    passed["5. still better with a worker who is wrong 1 time in 10"] = survives_mistakes(results["1 in 10 wrong"], sick)
    for condition, ok in passed.items():
        print("PASSED" if ok else "FAILED", condition)
    for other in ("joined, random", "joined, Hitachi's"):
        print("ours chooses better than", other, better(results["notices halfway"], ours, (other, main_test), sick))


if __name__ == "__main__":
    steps = {"": main, "rehearse": rehearse, "join": join, "join rehearse": rehearse_joined}
    steps |= {"repair": repair, "repair rehearse": rehearse_repaired}
    steps[" ".join(sys.argv[1:])]()

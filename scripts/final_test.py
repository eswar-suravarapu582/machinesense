"""The paper's test: all alarm rules, and the systems that ask a worker, on 12 machines we never used.

Run from the repo folder: python -m scripts.final_test
It needs the recordings of prepare_paper_data.py and BEATs, and it downloads the list that says
which test clips are faulty. The rules of the test are in docs/log.md (step 9). Add `practice` to
run the same code on 12 of the old machines instead, to find mistakes before the real test.
"""

import csv
import sys
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from copy import copy

import numpy as np
from threadpoolctl import threadpool_limits

from machinesense import alarms
from machinesense.asking import System
from machinesense.data import DATA_DIR, MACHINE_TYPES, load_manifest, split
from machinesense.features import load_clip
from machinesense.timeline import HOURS, START, Machine, choose, factory_noise, halve, quiet_days, simulate
from scripts import choose_asking as asking
from scripts import choose_paper_rules as rules
from scripts.build_replay import Recorder
from scripts.choose_asking import FOUND, MAIN_QUESTIONS, REPAIRED, STILL, WRONG
from scripts.prepare_data import digest
from scripts.prepare_paper_data import NEW_MACHINES, NOISE, URL
from scripts.run_experiment import MEASURES, QUIET_RUNS, RESULTS, RUNS, typical, write_table

ANSWERS = NEW_MACHINES / "eval_data_list.csv"
ANSWERS_MD5 = "f16aaa185df9906e588864aaf7cb58ea"
# How loud the noise is in dB, compared with the machines, and where it is heard
SETTINGS = {
    "main test": (-5, "whole room"),
    "noise at 0 dB": (0, "whole room"),
    "noise at -10 dB": (-10, "whole room"),
    "noise only in the day shift": (-5, "day shift"),
    "noise near one machine": (-5, "one machine"),
    "main test with BEATs": (-5, "whole room"),
}
BEATS = "main test with BEATs"  # only for the alarm rules, because nobody is asked there


class BeatsRecorder(Recorder):
    """The same machine, heard through BEATs."""

    net = None

    def hear(self, path, noise=0):
        from machinesense.deep import Beats, summarise  # the other settings work without PyTorch

        BeatsRecorder.net = self.net or Beats()
        return summarise(self.net((self.load(path) + noise).astype("float32")[None])[0], self.kind)


def faulty_clips():
    """Return {kind: the test clips that the organisers call faulty}."""
    if not ANSWERS.exists():
        urllib.request.urlretrieve(URL.format(3951620, ANSWERS.name), ANSWERS)
    if digest(ANSWERS, "md5") != ANSWERS_MD5:
        raise SystemExit(f"{ANSWERS} is damaged. Delete it and run this again.")
    return read_answers(ANSWERS)


def read_answers(file):
    """A line with one word starts a kind of machine. The others are: clip, its old name, 1 if it is faulty."""
    labels, kind = {}, None
    with open(file, encoding="utf-8", newline="") as f:
        for row in csv.reader(f):
            if any(row[1:]):
                labels[kind][row[0]] = {"0": False, "1": True}[row[2]]
            elif row:
                kind = row[0]
                labels[kind] = {}
    faulty = {}
    for kind in MACHINE_TYPES:
        if labels[kind].keys() != {p.name for p in (file.parent / kind / "test").glob("*.wav")}:
            raise SystemExit(f"{kind}: the list and the folder don't have the same clips")
        faulty[kind] = [f"{kind}/test/{name}" for name, is_faulty in sorted(labels[kind].items()) if is_faulty]
    return faulty


def clips_of(kind, faulty):
    """Return the clips of the three new machines by role. `calm` is only for setting the alarm limits."""
    groups = split([p.relative_to(NEW_MACHINES).as_posix() for p in (NEW_MACHINES / kind / "train").glob("*.wav")])
    machines = []
    for name in ("id_01", "id_03", "id_05"):
        own = {g: [p for p in sorted(groups) if groups[p] == g and name in p] for g in ("train", "limit", "timeline")}
        roles = {"train": own["train"], "limit": own["limit"], "calm": halve(own["timeline"], "develop"),
                 "normal": halve(own["timeline"], "final"), "faulty": [p for p in faulty[kind] if name in p]}  # fmt: skip
        machines.append({role: [f"{NEW_MACHINES.name}/{p}" for p in paths] for role, paths in roles.items()})
    return machines


def noise_sources():
    """The gearbox clips, and the three kinds of noise in the fan clips."""
    patterns = ("gearbox/supplemental/*.wav", "fan/supplemental/*_A.wav", "fan/supplemental/*_B.wav", "fan/supplemental/*_C.wav")
    return [sorted(p.relative_to(DATA_DIR).as_posix() for p in NOISE.glob(pattern)) for pattern in patterns]


def old_clips_of(kind):
    """Three old machines in the same roles, for the practice."""
    first, second = (choose(load_manifest(), kind, half)[0] for half in ("develop", "final"))
    return [{**second[name], "calm": first[name]["normal"]} for name in sorted(second)[1:]]


def scored(machines, prints):
    return np.array([Machine.scores(m, x) for m, x in zip(machines, prints)])


def hear(kind, setting, practice):
    """Simulate all days of one setting, or load them. Returns the scores, and the fingerprints except for BEATs."""
    name = f"{'practice' if practice else 'paper'}_{kind}_{setting.replace(' ', '_')}"
    file, part = (DATA_DIR / "timelines" / f"{name}{end}.npz" for end in ("", ".part"))
    if file.exists():
        return dict(np.load(file))
    heard = []

    def load(path):
        heard.append(path)
        return load_clip(DATA_DIR / path)

    clips, noise = (old_clips_of(kind), factory_noise("final")) if practice else (clips_of(kind, faulty_clips()), noise_sources())
    machines = [(BeatsRecorder if setting == BEATS else Recorder)(c, kind, load) for c in clips]
    number = {path: i for i, path in enumerate(path for source in noise for path in source)}
    level, where = SETTINGS[setting]
    seed, kept, scores = [MACHINE_TYPES.index(kind), 2], {}, {}

    def keep(name, prints):
        scores.setdefault(f"{name}_scores", []).append(scored(machines, prints))
        if setting != BEATS:  # its fingerprints are 48 times as large
            kept.setdefault(name, []).append(prints.astype("float32"))

    calm = [copy(m) for m in machines]
    for m, c in zip(calm, clips):
        m.normal = np.array([m.hear(path) for path in c["calm"]])
    rng = np.random.default_rng([*seed, 99])
    for _ in range(QUIET_RUNS):
        keep("limit_days", quiet_days(calm, rng))
    rooms, failing = [], []
    for run in range(RUNS["final"]):
        heard.clear()
        days, pair = simulate(machines, noise, level, np.random.default_rng([*seed, level + 100, run]), where)
        for name, prints in days.items():
            keep(name, prints)
        room = np.full((len(machines), HOURS), -1)  # which noise recording each machine hears
        room[:, START:] = [number[path] for path in heard if path in number]
        rooms.append(np.where((days["noise"] != days["quiet"]).any(-1), room, -1))
        failing.append(pair)
    out = {name: np.array(x) for name, x in (kept | scores).items()} | {"room": np.array(rooms), "failing": np.array(failing)}
    out |= {f"normal_{i}": m.detector.normal for i, m in enumerate(machines)}
    out["usual"] = np.array([(m.middle, m.span) for m in machines])
    np.savez(part, **out)
    part.replace(file)
    return out


def prepare(kinds, setting, practice):
    """Simulate the days of some kinds, one after the other. Returns the machine that fails in each run."""
    return [hear(kind, setting, practice)["failing"][:, 0] for kind in kinds]


def alarm_rules(kind, setting, practice):
    """Return {rule: {measure: one number per run}}."""
    days = hear(kind, setting, practice)
    smoothed = {name: np.array([alarms.smooth(x) for x in days[f"{name}_scores"]]) for name in ("quiet", "noise", "fault", "both", "two")}
    quiet = [alarms.smooth(x) for x in days["limit_days_scores"]]
    names = rules.nine_rules()
    return {names[name]: r for name, r in rules.judge_rules(quiet, [(smoothed, days["failing"])], names).items()}


def ask(kind, setting, practice, systems, habits):
    """Return {system: {measure: one number per run}} for one kind of worker."""
    days = hear(kind, setting, practice)
    three = [[0, 1, 2]] * QUIET_RUNS
    return asking.ask(kind, days, days["limit_days_scores"], three, days, [(three, days["failing"])], systems, **habits)


def all_systems():
    """Every system by name and questions a day, with the settings chosen on the old machines."""
    settings, answers = asking.chosen_settings(), asking.chosen_answers()
    first = asking.all_systems(settings)
    systems = {("nobody is asked", 0): System(), ("ours, first version", MAIN_QUESTIONS): first["ours", MAIN_QUESTIONS]}
    systems |= {name: system for name, system in first.items() if name[0] == "Hitachi's way"}
    return systems | asking.joined_systems(settings, answers) | asking.repaired_systems(settings, answers, asking.chosen_repair())


def together(parts):
    """Put the runs of all kinds of machine behind each other."""
    return {name: {m: np.concatenate([p[name][m] for p in parts]) for m in parts[0][name]} for name in parts[0]}


def run(practice):
    """Return the results of the rules, of the systems, and the machine that fails in each run."""
    if not practice:
        faulty_clips()  # download the list once, before several processes need it
    systems = all_systems()
    main_systems = {name: s for name, s in systems.items() if name[1] == MAIN_QUESTIONS}
    jobs = {(setting, "notices halfway"): (main_systems, {}) for setting in SETTINGS if setting != BEATS}
    jobs |= {("main test", worker): (main_systems, habits) for worker, habits in asking.WORKERS.items()}
    jobs["main test", "notices halfway"] = (systems, {})
    with ProcessPoolExecutor(8, initializer=threadpool_limits, initargs=(1,)) as pool:
        hearing = [pool.submit(prepare, MACHINE_TYPES, BEATS, practice)]  # one at a time on the graphics card
        hearing += [pool.submit(prepare, [kind], setting, practice) for setting in SETTINGS if setting != BEATS for kind in MACHINE_TYPES]
        sick = [3 * i + failing for i, failing in enumerate(hearing[0].result())]
        for job in hearing:
            job.result()
        by_rule = {s: [pool.submit(alarm_rules, kind, s, practice) for kind in MACHINE_TYPES] for s in SETTINGS}
        by_system = {
            (setting, worker): [[pool.submit(ask, kind, setting, practice, dict(list(todo.items())[i::3]), habits) for kind in MACHINE_TYPES] for i in range(3)]
            for (setting, worker), (todo, habits) in jobs.items()
        }
        by_rule = {setting: together([job.result() for job in parts]) for setting, parts in by_rule.items()}
        found = {}
        for (setting, worker), thirds in by_system.items():
            results = {name: r for parts in thirds for name, r in together([job.result() for job in parts]).items()}
            careful = by_rule[setting][rules.OURS] | {"faults_confirmed_in_noise": np.zeros(1), "questions_a_day": np.zeros(1)}
            found[setting, worker] = {name: results[name] for name in jobs[setting, worker][0]} | {(rules.OURS, 0): careful}
    return by_rule, found, np.concatenate(sick)


def differences(by_rule, by_worker, sick):
    """Our rule minus every other rule, and our system minus every other, with the 95% ranges."""
    compared = [("alarm rules", by_rule, rules.OURS)]
    for worker in ("notices halfway", "1 in 10 wrong"):
        alike = {name: r for name, r in by_worker[worker].items() if name[1] in (0, MAIN_QUESTIONS)}
        compared.append((f"asking, worker {worker}", alike, (REPAIRED, MAIN_QUESTIONS)))
    return [[part, other if part == "alarm rules" else other[0], m, *(f"{x:.1f}" for x in rules.difference(results, ours, other, m, sick))]
            for part, results, ours in compared for other in results if other != ours for m in (WRONG, STILL, FOUND)]  # fmt: skip


def main(practice=""):
    by_rule, found, sick = run(bool(practice))
    by_worker = {worker: results for (setting, worker), results in found.items() if setting == "main test"}
    folder = RESULTS / "tables"
    if practice:  # that isn't a result, so it stays out of the repo
        folder = DATA_DIR / "practice"
        folder.mkdir(exist_ok=True)
    write_table(folder / "final_rules.csv", ["setting", "rule", *MEASURES],
                [[setting, name, *typical(r)] for setting, results in by_rule.items() for name, r in results.items()])  # fmt: skip
    write_table(folder / "final_asking.csv", ["setting", "worker", "system", "questions_allowed", *asking.ASKING],
                [[*where, *name, *asking.row(r)] for where, results in found.items() for name, r in results.items()])  # fmt: skip
    write_table(folder / "final_differences.csv", ["part", "ours_minus", "measure", "difference", "low", "high"],
                differences(by_rule["main test"], by_worker, sick))  # fmt: skip
    conditions = {"alarm rules": rules.verdict(by_rule["main test"], sick), "asking": asking.six_conditions(by_worker, sick)}
    write_table(folder / "final_conditions.csv", ["part", "condition", "passed"],
                [[part, condition, "yes" if ok else "no"] for part, c in conditions.items() for condition, ok in c.items()])  # fmt: skip


if __name__ == "__main__":
    main(*sys.argv[1:])

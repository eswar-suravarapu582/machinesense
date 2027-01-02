"""Simulate five days in a factory: a few sister machines, one 10-second clip an hour.

The recordings are real. The noise, the slow fault and their timing are made up, because the
dataset has no timeline. The machines weren't recorded side by side either, so the room noise
is added to all of them here, a little louder for some than for others.
"""

import numpy as np

from machinesense.data import DATA_DIR, MACHINE_TYPES, describe
from machinesense.detectors import NearestNeighbour
from machinesense.features import fingerprint

HOURS = 120
START = 40  # noise and faults begin
FULL = 100  # from here a growing fault sounds like the faulty recording
DAY_SHIFT = range(6, 18)  # o'clock. The first hour of the five days starts at midnight
# develop: for choosing how the rules work. final: for the test, with clips kept apart until then
HALVES = {"develop": "tune", "final": "report"}


def rms(audio):
    return max(np.sqrt((audio**2).mean()), 1e-6)


def halve(paths, half):
    """Neighbouring clips come from the same recording session, so cut once and don't alternate."""
    middle = len(paths) // 2
    return paths[:middle] if half == "develop" else paths[middle:]


def choose(manifest, kind, half):
    """Return the clips of each machine by role, and the clips of other machines used as noise."""
    machines, noise = {}, []
    for t in MACHINE_TYPES:
        by_role = {}
        for path in sorted(manifest):
            d = describe(path)
            if d["type"] == t:
                by_role.setdefault(d["machine"], {}).setdefault((manifest[path]["group"], d["label"]), []).append(path)
        for name, clips in by_role.items():
            normal = halve(clips["timeline", "normal"], half)
            if t == kind:
                machines[name] = {
                    "train": clips["train", "normal"],
                    "limit": clips["limit", "normal"],
                    "normal": normal,
                    "faulty": clips[HALVES[half], "anomaly"],
                }
            else:
                noise.append(normal)
    return machines, noise


def factory_noise(half):
    """Noise from real factories, for choosing the paper's rules: the clips of the DCASE 2025 slide rail."""
    clips = sorted((DATA_DIR / "noise/slider/supplemental").glob("*.wav"))
    return [halve([c.relative_to(DATA_DIR).as_posix() for c in clips], half)]


class Machine:
    """One machine's detector, and the clips its simulated days are drawn from."""

    def __init__(self, clips, kind, load):
        self.kind, self.load, self.clips = kind, load, clips
        prints = {role: np.array([self.hear(p) for p in paths]) for role, paths in clips.items()}
        self.detector = NearestNeighbour().fit(prints["train"])
        usual = np.log(self.detector.score(prints["limit"]))
        self.middle, self.span = np.median(usual), np.quantile(usual, 0.95) - np.median(usual)
        self.normal, self.faulty = prints["normal"], prints["faulty"]
        self.loudness = [rms(load(p)) for p in clips["normal"][:25]]

    def hear(self, path, noise=0):
        return fingerprint(self.load(path) + noise, self.kind)

    def scores(self, prints):
        """0 is usual for this machine, and 1 is as strange as its strangest 5% of normal clips."""
        return (np.log(self.detector.score(prints)) - self.middle) / self.span


def quiet_days(machines, rng):
    """Scores of all machines when nothing happens, shape (machines, HOURS)."""
    return np.array([m.scores(m.normal[rng.integers(len(m.normal), size=HOURS)]) for m in machines])


def simulate(machines, noise, level, rng, where="whole room"):
    """Play the same five days in five situations.

    `level` is the noise loudness in dB, compared with the machines. It can also be heard only in the
    "day shift", or only by "one machine". Returns the scores of each situation, shape (machines,
    HOURS), and which two machines fail (the second only in "two").
    """
    sick, second = rng.choice(len(machines), 2, replace=False)
    source = noise[rng.integers(len(noise))]
    room = [machines[0].load(p) for p in rng.choice(source, HOURS - START)]
    loud = np.median(np.concatenate([m.loudness for m in machines]))
    room = [r * loud / rms(r) for r in room]
    gain = 10 ** ((level + rng.normal(0, 3, len(machines))) / 20)
    heard = np.zeros((len(machines), HOURS), dtype=bool)
    heard[:, START:] = True
    if where == "day shift":
        heard[:, [hour % 24 not in DAY_SHIFT for hour in range(HOURS)]] = False
    if where == "one machine":  # a separate draw, so the days stay the same as in the whole room
        heard[np.arange(len(machines)) != rng.spawn(1)[0].integers(len(machines))] = False
    worse = np.clip((np.arange(HOURS) - START) / (FULL - START), 0, 1)[:, None]

    days = {name: [] for name in ("quiet", "noise", "fault", "both", "two")}
    for i, m in enumerate(machines):
        clip, bad = rng.integers(len(m.normal), size=HOURS), rng.integers(len(m.faulty), size=HOURS)
        quiet, fault = m.normal[clip], (1 - worse) * m.normal[clip] + worse * m.faulty[bad]
        noisy, both = quiet.copy(), None
        for hour in np.flatnonzero(heard[i]):
            noisy[hour] = m.hear(m.clips["normal"][clip[hour]], gain[i] * room[hour - START])
        if i == sick:
            both = fault.copy()
            for hour in np.flatnonzero(heard[i]):
                broken = m.hear(m.clips["faulty"][bad[hour]], gain[i] * room[hour - START])
                both[hour] = (1 - worse[hour]) * noisy[hour] + worse[hour] * broken
        days["quiet"].append(m.scores(quiet))
        days["noise"].append(m.scores(noisy))
        days["fault"].append(m.scores(fault) if i == sick else days["quiet"][-1])
        days["both"].append(m.scores(both) if i == sick else days["noise"][-1])
        days["two"].append(m.scores(fault) if i in (sick, second) else days["quiet"][-1])
    return {name: np.array(rows) for name, rows in days.items()}, (int(sick), int(second))

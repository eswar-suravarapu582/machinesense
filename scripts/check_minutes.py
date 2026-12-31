"""Does a minute of sound catch more faults than 10 seconds?

A minute is up to six random recordings of the same machine, with their scores averaged.
Run from the repo folder: python -m scripts.check_minutes
It compares alarm limits on the tune clips. Add report to test the chosen one on the report clips.
"""

import csv
import random
import sys

import numpy as np

from machinesense.data import MANIFEST, SEED, describe, load_manifest
from machinesense.detectors import NearestNeighbour
from scripts.evaluate import clip_fingerprint, on_all_cores

OUT = MANIFEST.parent / "results/tables/minute_check.csv"
COLUMNS = ["machine", "recordings", "limit", "faults_caught_%", "false_alarms_%"]
RECORDINGS = 6
DRAWS = 2000
POINTS = (95, 96, 97, 98, 99)
POINT = 98  # the lowest of them with at most 5% false alarms for a minute on the tune clips


def score_clips(half):
    """Return {machine: {"limit" or label: scores}} for the clips that set the limit and one test half."""
    paths, places = [], []
    for path, clip in sorted(load_manifest().items()):
        d = describe(path)
        if clip["group"] in ("limit", half):
            paths.append(path)
            places.append((d["machine"], "limit" if clip["group"] == "limit" else d["label"]))
    prints = np.array(list(on_all_cores(clip_fingerprint, paths)), dtype="float32")
    scores = {}
    with np.load(MANIFEST.parent / "demo/model.npz") as model:
        for machine in sorted({m for m, _ in places}):
            detector = NearestNeighbour().fit(model[machine.replace("/", "-")])
            scores[machine] = {
                kind: detector.score(prints[[p == (machine, kind) for p in places]])
                for kind in ("limit", "normal", "anomaly")
            }
    return scores


def averages(scores, recordings, name):
    """Average scores of random groups of different recordings."""
    draw = random.Random(f"{SEED}/{name}/{recordings}")
    return np.array([np.mean(draw.sample(list(scores), recordings)) for _ in range(DRAWS)])


def check(scores, recordings, point):
    """Return one row per machine: limit, % of faults caught, % of false alarms."""
    rows = []
    for machine, s in scores.items():
        means = {kind: averages(s[kind], recordings, f"{machine}/{kind}") for kind in s}
        limit = round(float(np.percentile(means["limit"], point)), 3)
        rows.append((limit, 100 * np.mean(means["anomaly"] > limit), 100 * np.mean(means["normal"] > limit)))
    return np.array(rows)


def main(half="tune"):
    scores = score_clips(half)
    if half == "tune":
        for recordings in (1, RECORDINGS):
            for point in POINTS:
                _, caught, wrong = check(scores, recordings, point).T
                print(f"{10 * recordings} s, {point}%: caught {caught.sum() / 100:.1f} of 16, false alarms {wrong.mean():.1f}%")
        return
    rows = []
    for recordings in range(1, RECORDINGS + 1):
        for machine, (limit, caught, wrong) in zip(scores, check(scores, recordings, POINT)):
            rows.append([machine, recordings, f"{limit:.3f}", f"{caught:.1f}", f"{wrong:.1f}"])
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([COLUMNS, *rows])
    print(OUT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main(*sys.argv[1:])

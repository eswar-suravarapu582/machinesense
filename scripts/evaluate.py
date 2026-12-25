"""Score a detector on all 16 machines the way the official baseline is scored.

It learns from every normal training clip and is tested on every test clip.
Run from the repo folder: python -m scripts.evaluate
Add autoencoder or beats for the other two detectors, which need PyTorch.
"""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from sklearn.metrics import roc_auc_score
from threadpoolctl import threadpool_limits

from machinesense.cache import cached
from machinesense.data import DATA_DIR, MACHINE_TYPES, MANIFEST, describe, load_manifest
from machinesense.detectors import NearestNeighbour
from machinesense.features import fingerprint, load_clip, log_mel

# Average AUC and pAUC published for the DCASE 2020 baseline autoencoder
OFFICIAL = {"fan": (65.83, 52.45), "pump": (72.89, 59.99), "slider": (84.76, 66.53), "valve": (66.28, 50.98)}
FALSE_ALARMS = 0.05
COLUMNS = ["machine", "auc", "pauc", "auc_report_half", "faults_caught_%", "false_alarms_%", "official_auc", "official_pauc"]


def clip_fingerprint(path):
    return fingerprint(load_clip(DATA_DIR / path), describe(path)["type"])


def clip_picture(path):
    return log_mel(load_clip(DATA_DIR / path)).T


def on_all_cores(function, paths):
    with ProcessPoolExecutor(8, initializer=threadpool_limits, initargs=(1,)) as pool:
        yield from pool.map(function, paths, chunksize=100)


def prepare(name, paths):
    """Return the detector, its input for every clip, and which clips share one detector."""
    if name == "nearest_neighbour":
        return NearestNeighbour, np.array(list(on_all_cores(clip_fingerprint, paths))), "machine"
    from machinesense import deep

    if name == "autoencoder":
        # One for all four machines of a kind, like the baseline
        return deep.Autoencoder, cached("log_mel", paths, lambda p: on_all_cores(clip_picture, p)), "type"
    return NearestNeighbour, cached("beats", paths, deep.beats_fingerprints), "machine"


def score(make, clips, owner, learn):
    """Train one detector per owner on the clips marked `learn`, then score all the others."""
    scores = np.full(len(clips), np.nan)
    for name in np.unique(owner):
        mine = owner == name
        detector = make().fit(clips[mine & learn])
        scores[mine & ~learn] = detector.score(clips[mine & ~learn])
        print("scored", name, flush=True)
    return scores


def main(name="nearest_neighbour"):
    manifest = load_manifest()
    paths = sorted(manifest)
    info = [describe(p) for p in paths]
    machine = np.array([d["machine"] for d in info])
    test = np.array([d["folder"] == "test" for d in info])
    faulty = np.array([d["label"] == "anomaly" for d in info])
    group = np.array([manifest[p]["group"] for p in paths])

    make, clips, shared_by = prepare(name, paths)
    owner = np.array([d[shared_by] for d in info])
    scores = score(make, clips, owner, ~test)
    # An alarm limit needs normal clips the detector hasn't learned, so this one learns from fewer
    alarm = score(make, clips, owner, group == "train")

    rows = []
    for m in sorted(set(machine)):
        mine, unseen = test & (machine == m), (group == "report") & (machine == m)
        # pAUC looks only at the strictest settings, with at most 10% false alarms
        auc, pauc = (100 * roc_auc_score(faulty[mine], scores[mine], max_fpr=x) for x in (None, 0.1))
        # Settings were chosen on the tune half, so the report half is the stricter check
        half = 100 * roc_auc_score(faulty[unseen], scores[unseen])
        limit = np.quantile(alarm[(group == "limit") & (machine == m)], 1 - FALSE_ALARMS)
        caught, wrong = (100 * np.mean(alarm[unseen & (faulty == f)] > limit) for f in (True, False))
        rows.append([m, auc, pauc, half, caught, wrong])
    for t in MACHINE_TYPES:
        own = [r[1:] for r in rows if r[0].startswith(t + "/")]
        rows.append([f"{t} average", *np.mean(own, axis=0), *OFFICIAL[t]])

    out = MANIFEST.parent / f"results/tables/{name}_auc.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(COLUMNS)
        for m, *values in rows:
            writer.writerow([m] + [f"{v:.2f}" for v in values] + [""] * (len(COLUMNS) - 1 - len(values)))
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main(*sys.argv[1:])

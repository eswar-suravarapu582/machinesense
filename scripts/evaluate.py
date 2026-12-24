"""Score the detector on all 16 machines the way the official baseline is scored.

It learns from every normal training clip and is tested on every test clip.
Run from the repo folder: python -m scripts.evaluate
"""

import csv
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from sklearn.metrics import roc_auc_score
from threadpoolctl import threadpool_limits

from machinesense.data import DATA_DIR, MACHINE_TYPES, MANIFEST, describe, load_manifest
from machinesense.detectors import NearestNeighbour
from machinesense.features import fingerprint, load_clip

# Average AUC and pAUC published for the DCASE 2020 baseline autoencoder
OFFICIAL = {"fan": (65.83, 52.45), "pump": (72.89, 59.99), "slider": (84.76, 66.53), "valve": (66.28, 50.98)}


def clip_fingerprint(path):
    return fingerprint(load_clip(DATA_DIR / path), describe(path)["type"])


def main():
    manifest = load_manifest()
    paths = sorted(manifest)
    with ProcessPoolExecutor(8, initializer=threadpool_limits, initargs=(1,)) as pool:
        prints = np.array(list(pool.map(clip_fingerprint, paths, chunksize=100)))
    info = [describe(p) for p in paths]
    machine = np.array([d["machine"] for d in info])
    train = np.array([d["folder"] == "train" for d in info])
    final = np.array([manifest[p]["group"] == "report" for p in paths])
    faulty = np.array([d["label"] == "anomaly" for d in info])

    rows = []
    for name in sorted(set(machine)):
        test = (machine == name) & ~train
        scores = NearestNeighbour().fit(prints[(machine == name) & train]).score(prints[test])
        # pAUC looks only at the strictest settings, with at most 10% false alarms
        auc, pauc = (100 * roc_auc_score(faulty[test], scores, max_fpr=m) for m in (None, 0.1))
        # Settings were chosen on the tune half, so the report half is the stricter check
        unseen = 100 * roc_auc_score(faulty[test & final], scores[final[test]])
        rows.append([name, auc, pauc, unseen])
    for t in MACHINE_TYPES:
        own = [r[1:] for r in rows if r[0].startswith(t + "/")]
        rows.append([f"{t} average", *np.mean(own, axis=0), *OFFICIAL[t]])

    out = MANIFEST.parent / "results/tables/nearest_neighbour_auc.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["machine", "auc", "pauc", "auc_report_half", "official_auc", "official_pauc"])
        for name, *values in rows:
            writer.writerow([name] + [f"{v:.2f}" for v in values] + [""] * (5 - len(values)))
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

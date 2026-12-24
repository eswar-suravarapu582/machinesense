"""Turn the demo data into files the website can load. Run after build_demo.

Run from the repo folder: python -m scripts.build_site
"""

import csv
import json
import shutil

import librosa
import numpy as np

from machinesense.data import MACHINE_TYPES, MANIFEST
from machinesense.detectors import NearestNeighbour
from machinesense.features import BURSTY, MEL, RATE, fingerprint, load_clip

ROOT = MANIFEST.parent
OUT = ROOT / "site/data"


def read_table(name):
    with open(ROOT / "results/tables" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    shutil.copytree(ROOT / "demo/samples", OUT / "samples", dirs_exist_ok=True)
    limits = json.loads((ROOT / "demo/info.json").read_text(encoding="utf-8"))["limits"]

    machines = {}
    with np.load(ROOT / "demo/model.npz") as model:
        for name, facts in limits.items():
            file = name.replace("/", "-")
            detector = NearestNeighbour().fit(model[file])
            parts = detector.normal, detector.spread, detector.spacing
            np.concatenate([p.ravel() for p in parts]).astype("<f4").tofile(OUT / f"{file}.bin")
            kind = name.split("/")[0]
            clips = [fingerprint(load_clip(OUT / f"samples/{file}-{c}.flac"), kind) for c in ("normal", "anomaly")]
            scores, matches = detector.closest(clips)
            normal, anomaly = scores / facts["limit"]
            # For the sand patterns: the usual sound, and how far each tone of a sample is from its closest match
            gaps = (np.array(clips) - detector.normal[matches]) / detector.spread
            machines[file] = facts | {
                "learned": len(detector.normal),
                "normal": round(normal, 3),
                "anomaly": round(anomaly, 3),
                "usual": np.mean(detector.normal, axis=0).round(1).tolist(),
                "gaps": dict(zip(("normal", "anomaly"), gaps.round(1).tolist())),
            }

    # Each tone band listens to a few neighbouring frequencies: [first one, weight, weight, ...]
    filters = []
    for row in MEL:
        used = np.flatnonzero(row)
        filters.append([int(used[0]), *(float(f"{w:.7g}") for w in row[used[0] : used[-1] + 1])])

    auc = {r["machine"]: r for r in read_table("nearest_neighbour_auc.csv")}
    alarms = read_table("alarm_limit_check.csv")
    results = {}
    for kind in MACHINE_TYPES:
        rows = [r for r in alarms if r["machine"].startswith(kind)]
        average = auc[f"{kind} average"]
        results[kind] = {
            "auc": float(average["auc_report_half"]),
            "official": float(average["official_auc"]),
            "caught": np.mean([float(r["faults_caught_%"]) for r in rows]),
            "false_alarms": np.mean([float(r["false_alarms_%"]) for r in rows]),
        }

    edges = librosa.mel_frequencies(n_mels=len(MEL) + 2, fmax=RATE / 2)
    model = {
        "bursty": sorted(BURSTY),
        "edges": [round(float(e), 1) for e in edges],
        "filters": filters,
        "machines": machines,
        "results": results,
    }
    (OUT / "model.json").write_text(json.dumps(model, separators=(",", ":")), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

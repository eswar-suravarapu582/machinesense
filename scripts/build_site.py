"""Turn the demo data into files the website can load. Run after build_demo and check_minutes report.

It needs the dataset, because each sample is a minute made of six recordings.
Run from the repo folder: python -m scripts.build_site
"""

import csv
import json
import random

import librosa
import numpy as np
import soundfile as sf

from machinesense.data import DATA_DIR, MACHINE_TYPES, MANIFEST, SEED, describe, load_manifest
from machinesense.detectors import NearestNeighbour
from machinesense.features import BURSTY, MAX_SECONDS, MEL, RATE, fingerprint
from scripts.check_minutes import RECORDINGS

ROOT = MANIFEST.parent
OUT = ROOT / "site/data"


def read_table(name):
    with open(ROOT / "results/tables" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def judge(audio, kind, detector):
    """Score each 10 seconds by itself and average: (score, fingerprint, closest normal one).

    The same as `judge` in site/detector.js. Seconds left over at the end don't count.
    """
    size = MAX_SECONDS * RATE
    pieces = [audio[i : i + size] for i in range(0, max(len(audio) - size, 0) + 1, size)][:RECORDINGS]
    clips = np.array([fingerprint(p, kind) for p in pieces])
    scores, matches = detector.closest(clips)
    return scores.mean(), clips.mean(axis=0), detector.normal[matches].mean(axis=0)


def write_samples(first):
    """Make each 10-second demo sample a minute, with five more random recordings from the report half."""
    groups = {}
    for path, clip in sorted(load_manifest().items()):
        if clip["group"] == "report":
            d = describe(path)
            groups.setdefault((d["machine"], d["label"]), []).append(path)
    (OUT / "samples").mkdir(parents=True, exist_ok=True)
    for name, path in first.items():
        d = describe(path)
        others = [p for p in groups[d["machine"], d["label"]] if p != path]
        # Drawn once, so the website shows the detector's mistakes too
        more = random.Random(f"{SEED}/{d['machine']}/{d['label']}/minute").sample(others, RECORDINGS - 1)
        parts = [sf.read(DATA_DIR / p, dtype="int16")[0] for p in (path, *more)]
        assert all(len(p) == MAX_SECONDS * RATE for p in parts), name
        sf.write(OUT / "samples" / name, np.concatenate(parts), RATE)


def main():
    info = json.loads((ROOT / "demo/info.json").read_text(encoding="utf-8"))
    write_samples(info["samples"])
    minutes = {}
    for row in read_table("minute_check.csv"):
        minutes.setdefault(row["machine"], []).append(row)

    machines = {}
    with np.load(ROOT / "demo/model.npz") as model:
        for name, rows in minutes.items():
            file = name.replace("/", "-")
            detector = NearestNeighbour().fit(model[file])
            parts = detector.normal, detector.spread, detector.spacing
            np.concatenate([p.ravel() for p in parts]).astype("<f4").tofile(OUT / f"{file}.bin")
            kind = name.split("/")[0]
            # One number for each length, from one 10-second recording to six
            machines[file] = {
                "limits": [float(r["limit"]) for r in rows],
                "caught": [round(float(r["faults_caught_%"])) for r in rows],
                "false_alarms": [round(float(r["false_alarms_%"])) for r in rows],
                "learned": len(detector.normal),
                "usual": np.mean(detector.normal, axis=0).round(1).tolist(),
                "gaps": {},
            }
            for label in ("normal", "anomaly"):
                audio = sf.read(OUT / f"samples/{file}-{label}.flac", dtype="float32")[0]
                score, clip, normal = judge(audio, kind, detector)
                machines[file][label] = round(score / machines[file]["limits"][-1], 3)
                # For the sand patterns: how far each tone is from the most similar normal recordings
                machines[file]["gaps"][label] = ((clip - normal) / detector.spread).round(1).tolist()

    # Each tone band listens to a few neighbouring frequencies: [first one, weight, weight, ...]
    filters = []
    for row in MEL:
        used = np.flatnonzero(row)
        filters.append([int(used[0]), *(float(f"{w:.7g}") for w in row[used[0] : used[-1] + 1])])

    auc = {r["machine"]: r for r in read_table("nearest_neighbour_auc.csv")}
    alarms = [r for r in read_table("minute_check.csv") if int(r["recordings"]) == RECORDINGS]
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
        "bursty": BURSTY,
        "edges": [round(float(e), 1) for e in edges],
        "filters": filters,
        "machines": machines,
        "results": results,
    }
    (OUT / "model.json").write_text(json.dumps(model, separators=(",", ":")), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

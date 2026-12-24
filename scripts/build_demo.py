"""Save what the web demo needs: normal fingerprints, alarm limits and sample clips.

Run from the repo folder: python -m scripts.build_demo
"""

import csv
import json
import random
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits

from machinesense.data import DATA_DIR, MANIFEST, SEED, describe, load_manifest
from machinesense.detectors import NearestNeighbour
from machinesense.features import RATE
from scripts.evaluate import clip_fingerprint

DEMO = MANIFEST.parent / "demo"
FALSE_ALARMS = 0.05  # the limit lets through 95% of the normal clips kept for setting it


def main():
    groups = {}
    for path, clip in sorted(load_manifest().items()):
        d = describe(path)
        if clip["group"] in ("train", "limit", "report"):
            groups.setdefault(d["machine"], {}).setdefault((clip["group"], d["label"]), []).append(path)

    paths = [p for g in groups.values() for ps in g.values() for p in ps]
    with ProcessPoolExecutor(8, initializer=threadpool_limits, initargs=(1,)) as pool:
        prints = dict(zip(paths, pool.map(clip_fingerprint, paths, chunksize=100)))

    (DEMO / "samples").mkdir(parents=True, exist_ok=True)
    model, limits, samples, rows = {}, {}, {}, []
    for machine, g in groups.items():
        normal = np.array([prints[p] for p in g["train", "normal"]], dtype="float32")
        detector = NearestNeighbour().fit(normal)
        score = lambda ps: detector.score(np.array([prints[p] for p in ps], dtype="float32"))
        limit = float(np.quantile(score(g["limit", "normal"]), 1 - FALSE_ALARMS))
        caught = 100 * np.mean(score(g["report", "anomaly"]) > limit)
        wrong = 100 * np.mean(score(g["report", "normal"]) > limit)
        model[machine.replace("/", "-")] = normal
        limits[machine] = {"limit": round(limit, 3), "caught": round(caught), "false_alarms": round(wrong)}
        rows.append([machine, f"{limit:.2f}", f"{caught:.1f}", f"{wrong:.1f}"])

        for label in ("normal", "anomaly"):
            # Picked at random, so the demo shows the detector's mistakes too
            path = random.Random(f"{SEED}/{machine}/{label}").choice(g["report", label])
            name = f"{machine.replace('/', '-')}-{label}.flac"
            sf.write(DEMO / "samples" / name, sf.read(DATA_DIR / path, dtype="int16")[0], RATE)
            samples[name] = path

    np.savez_compressed(DEMO / "model.npz", **model)
    info = {"limits": limits, "samples": samples}
    (DEMO / "info.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")
    out = MANIFEST.parent / "results/tables/alarm_limit_check.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([["machine", "limit", "faults_caught_%", "false_alarms_%"], *rows])
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

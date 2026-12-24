"""Measure how long one clip takes on one processor core, from file to score.

Run from the repo folder, with other programs closed: python -m scripts.benchmark
"""

import json
import platform
import time

import numpy as np
import psutil
from threadpoolctl import threadpool_limits

from machinesense.data import DATA_DIR, MANIFEST, describe, load_manifest
from machinesense.detectors import NearestNeighbour
from machinesense.features import fingerprint, load_clip

CLIPS = 500
MACHINE = "valve/id_00"


def clip_fingerprint(path):
    return fingerprint(load_clip(DATA_DIR / path), MACHINE.split("/")[0])


def main():
    paths = [p for p in sorted(load_manifest()) if describe(p)["machine"] == MACHINE]
    train = [p for p in paths if "/train/" in p]
    test = [p for p in paths if "/test/" in p]
    with threadpool_limits(1):
        detector = NearestNeighbour().fit([clip_fingerprint(p) for p in train])
        times = []
        for i in range(CLIPS + 20):
            start = time.perf_counter()
            detector.score([clip_fingerprint(test[i % len(test)])])
            times.append(1000 * (time.perf_counter() - start))
    times = times[20:]  # the first few include one-time setup

    memory = psutil.Process().memory_info()
    slow = float(np.percentile(times, 95))
    result = {
        "computer": f"laptop, {platform.processor()}, one core",
        "clips": CLIPS,
        "ms_per_clip_median": round(float(np.median(times)), 2),
        "ms_per_clip_95th_percentile": round(slow, 2),
        "clips_per_second": round(1000 / float(np.median(times)), 1),
        "peak_memory_mb": round(getattr(memory, "peak_wset", memory.rss) / 2**20),
        # A machine sends a 10 s clip every 10 s. Use the slow clips and keep half the time spare.
        "machines_per_core": int(10_000 / slow / 2),
    }
    out = MANIFEST.parent / "results/tables/nearest_neighbour_speed.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

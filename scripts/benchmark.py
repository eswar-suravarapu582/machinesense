"""Measure how long one clip takes from file to score, on one processor core or on the graphics card.

Run from the repo folder, with other programs closed: python -m scripts.benchmark
For the detectors that need PyTorch, add autoencoder or beats, then cpu or cuda.
"""

import json
import platform
import sys
import time

import numpy as np
import psutil
from threadpoolctl import threadpool_limits

from machinesense.data import DATA_DIR, MANIFEST, describe, load_manifest
from machinesense.detectors import NearestNeighbour
from machinesense.features import fingerprint, load_clip, log_mel

SECONDS = 30  # long enough for about 40 clips with the slowest detector
MACHINE = "valve/id_00"
KIND = MACHINE.split("/")[0]


def prepare(name, device):
    """Return the detector, the steps from sound to its input, and how many clips to train on."""
    if name == "nearest_neighbour":
        return NearestNeighbour(), lambda audio: fingerprint(audio, KIND), None
    import torch

    from machinesense import deep

    torch.set_num_threads(1)
    if name == "autoencoder":
        # How well it's trained doesn't change how long scoring takes
        return deep.Autoencoder(epochs=1, device=device), lambda audio: log_mel(audio).T, 20
    beats = deep.Beats(device=device)
    return NearestNeighbour(), lambda audio: deep.summarise(beats(audio[None])[0], KIND), 20


def main(name="nearest_neighbour", device="cpu"):
    paths = [p for p in sorted(load_manifest()) if describe(p)["machine"] == MACHINE]
    train = [p for p in paths if "/train/" in p]
    test = [p for p in paths if "/test/" in p]
    with threadpool_limits(1):
        detector, listen, few = prepare(name, device)
        known = [listen(load_clip(DATA_DIR / p)) for p in train[:few]]
        # Searching takes as long as with real fingerprints, and making 891 of them would take minutes
        if name == "beats":
            known = np.resize(known, (len(train), len(known[0]))) + np.random.default_rng(0).normal(size=(len(train), 1))
        detector.fit(known)
        times, begin = [], time.perf_counter()
        while time.perf_counter() - begin < SECONDS:
            start = time.perf_counter()
            detector.score([listen(load_clip(DATA_DIR / test[len(times) % len(test)]))])
            times.append(1000 * (time.perf_counter() - start))
    times = times[5:]  # the first few include one-time setup

    memory = psutil.Process().memory_info()
    slow = float(np.percentile(times, 95))
    result = {
        "computer": f"laptop, {platform.processor()}, one core",
        "clips": len(times),
        "ms_per_clip_median": round(float(np.median(times)), 2),
        "ms_per_clip_95th_percentile": round(slow, 2),
        "clips_per_second": round(1000 / float(np.median(times)), 1),
        "peak_memory_mb": round(getattr(memory, "peak_wset", memory.rss) / 2**20),
        # A machine sends a 10 s clip every 10 s. Use the slow clips and keep half the time spare.
        "machines_per_core": int(10_000 / slow / 2),
    }
    if device == "cuda":
        import torch

        result["computer"] += f", {torch.cuda.get_device_name()}"
        result["graphics_memory_mb"] = round(torch.cuda.max_memory_reserved() / 2**20)
        result["machines_per_card"] = result.pop("machines_per_core")
    out = MANIFEST.parent / f"results/tables/{name}_speed{'_gpu' if device == 'cuda' else ''}.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])

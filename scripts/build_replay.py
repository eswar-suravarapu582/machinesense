"""Save what the live version needs: five days of fingerprints, and the settings of each machine.

Run from the repo folder: python -m scripts.build_replay
It plays the first run of the final test again, the noisy one in which one machine of each kind
breaks. If the scores aren't the ones in results/demo_timelines.json, it stops.
"""

import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from threadpoolctl import threadpool_limits

from machinesense.data import DATA_DIR, MACHINE_TYPES, load_manifest
from machinesense.features import load_clip
from machinesense.timeline import HALVES, Machine, choose, simulate
from scripts.run_experiment import MAIN, RESULTS

PIPELINE = RESULTS.parent / "pipeline"
SHOWN = ("fixed", "peer check")  # the rules the live screen compares


class Recorder(Machine):
    """A machine that returns the fingerprints themselves, where the experiment wants scores."""

    def scores(self, prints):
        return prints


def rebuild(kind, saved):
    """Return the fingerprints of one kind, shape (machines, hours, 128), and its settings."""
    clips, noise = choose(load_manifest(), kind, "final")
    machines = [Recorder(c, kind, lambda p: load_clip(DATA_DIR / p)) for c in clips.values()]
    seed = [MACHINE_TYPES.index(kind), list(HALVES).index("final"), MAIN[0] + 100, 0]
    prints = simulate(machines, noise, MAIN[0], np.random.default_rng(seed))[0]["both"].astype("float32")

    scores = np.array([Machine.scores(m, p) for m, p in zip(machines, prints)])
    if np.abs(scores - saved["scores"]["both"]).max() > 0.0051:  # the saved ones have two decimals
        raise SystemExit(f"{kind}: these aren't the days in results/demo_timelines.json")
    return prints, {
        "sister_limit": saved["sister_limit"],
        "limits": {rule: saved["limits"][rule] for rule in SHOWN},
        "machines": {name: {"usual": round(m.middle, 6), "spread": round(m.span, 6)} for name, m in zip(clips, machines)},
    }


def main():
    saved = json.loads((RESULTS / "demo_timelines.json").read_text(encoding="utf-8"))["machines"]
    with ProcessPoolExecutor(4, initializer=threadpool_limits, initargs=(1,)) as pool:
        rebuilt = dict(zip(MACHINE_TYPES, pool.map(rebuild, MACHINE_TYPES, [saved[kind] for kind in MACHINE_TYPES])))
    np.savez_compressed(PIPELINE / "replay.npz", **{kind: prints for kind, (prints, _) in rebuilt.items()})
    text = json.dumps({kind: settings for kind, (_, settings) in rebuilt.items()}, indent=1)
    (PIPELINE / "settings.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()

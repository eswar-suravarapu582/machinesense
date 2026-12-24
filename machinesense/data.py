"""Find the DCASE 2020 clips and split them into groups that never overlap."""

import json
import os
import random
import re
from pathlib import Path

DATA_DIR = Path(
    os.environ.get(
        "MACHINESENSE_DATA",
        "C:/data/machinesense" if os.name == "nt" else "data/raw",
    )
)
MANIFEST = Path(__file__).parent.parent / "splits_manifest.json"
MACHINE_TYPES = ("fan", "pump", "slider", "valve")
SEED = 2020

# The training folder has only normal clips. The test folder has normal and faulty ones.
SHARES = {
    "train": {"train": 0.6, "limit": 0.1, "timeline": 0.3},
    "test": {"tune": 0.5, "report": 0.5},
}
NAME = re.compile(r"(normal|anomaly)_(id_\d\d)_\d+\.wav")


def describe(path):
    """'fan/test/anomaly_id_00_00000000.wav' -> its type, folder, label and machine."""
    machine_type, folder, name = path.split("/")
    match = NAME.fullmatch(name)
    if not match:
        raise ValueError(f"Unexpected file name: {path}")
    return {
        "type": machine_type,
        "folder": folder,
        "label": match[1],
        "machine": f"{machine_type}/{match[2]}",
    }


def split(paths, seed=SEED):
    """Return {path: group}. Each machine and label is shuffled and divided separately."""
    batches = {}
    for path in sorted(paths):
        d = describe(path)
        batches.setdefault((d["machine"], d["folder"], d["label"]), []).append(path)

    groups = {}
    for key, clips in batches.items():
        random.Random(f"{seed}/{'/'.join(key)}").shuffle(clips)
        start, total = 0, 0.0
        for group, share in SHARES[key[1]].items():
            total += share
            end = round(total * len(clips))
            groups.update(dict.fromkeys(clips[start:end], group))
            start = end
    return groups


def load_manifest():
    """Return {path: {"group": ..., "sha256": ...}} for every clip."""
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["clips"]

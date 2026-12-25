"""Compute something slow for every clip once, and keep it on disk next to the dataset."""

import numpy as np

from machinesense.data import DATA_DIR

FOLDER = DATA_DIR / "features"


def cached(name, paths, compute):
    """Return one row per path. `compute` yields the rows in order and runs only the first time."""
    file, part = FOLDER / f"{name}.npy", FOLDER / f"{name}.part.npy"
    if not file.exists():
        FOLDER.mkdir(exist_ok=True)
        rows = iter(compute(paths))
        first = np.asarray(next(rows), dtype="float16")
        out = np.lib.format.open_memmap(part, "w+", "float16", (len(paths), *first.shape))
        out[0] = first
        for i, row in enumerate(rows, 1):
            out[i] = row
        assert i == len(paths) - 1, f"{name}: {i + 1} rows for {len(paths)} clips"
        out.flush()
        del out
        part.rename(file)
    data = np.load(file, mmap_mode="r")
    if len(data) != len(paths):
        raise ValueError(f"{file} was made from other clips. Delete it and run this again.")
    return data

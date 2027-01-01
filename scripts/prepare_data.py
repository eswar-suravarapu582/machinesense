"""Download the recordings, check them, and write splits_manifest.json.

Run from the repo folder: python -m scripts.prepare_data
"""

import hashlib
import json
import urllib.request
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from machinesense.data import DATA_DIR, MACHINE_TYPES, MANIFEST, SEED, describe, split

URL = "https://zenodo.org/records/3678171/files/dev_data_{}.zip?download=1"
MD5 = {
    "fan": "649bdfc06263ae7a838963f43b6641e6",
    "pump": "90e7091ef722b7238a7f1009365779cd",
    "slider": "da24a757719f0d94d5aa2d646bbfdc86",
    "valve": "34d2672f55bb041589ef79c10dc89934",
}


def digest(path, method):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, method).hexdigest()


def fetch(url, archive, md5, folder):
    """Download one zip if needed, check its MD5 and unpack it into the folder."""
    if not archive.exists():
        part = archive.with_suffix(".part")
        done = part.stat().st_size if part.exists() else 0
        request = urllib.request.Request(url, headers={"Range": f"bytes={done}-"})
        with urllib.request.urlopen(request, timeout=60) as r, open(part, "ab" if r.status == 206 else "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        if r.length:  # the connection closed early
            raise SystemExit(f"{archive.name}: download stopped early. Run this again to continue.")
        part.replace(archive)
    if digest(archive, "md5") != md5:
        raise SystemExit(f"{archive} is damaged. Delete it and run this again.")
    with zipfile.ZipFile(archive) as z:
        z.extractall(folder)
    print(f"{archive.name}: MD5 correct, unpacked", flush=True)


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda t: fetch(URL.format(t), DATA_DIR / f"dev_data_{t}.zip", MD5[t], DATA_DIR), MACHINE_TYPES))
        paths = [p.relative_to(DATA_DIR).as_posix() for t in MACHINE_TYPES for p in DATA_DIR.glob(f"{t}/*/*.wav")]
        groups = split(paths)
        hashes = pool.map(lambda p: digest(DATA_DIR / p, "sha256"), groups)
        clips = {p: {"group": g, "sha256": h} for (p, g), h in zip(groups.items(), hashes)}

    lines = ",\n".join(f"{json.dumps(p)}: {json.dumps(c)}" for p, c in sorted(clips.items()))
    MANIFEST.write_text(f'{{"seed": {SEED}, "clips": {{\n{lines}\n}}}}\n', encoding="utf-8", newline="\n")

    counts = Counter((describe(p)["machine"], c["group"], describe(p)["label"]) for p, c in clips.items())
    columns = [("train", "normal"), ("limit", "normal"), ("timeline", "normal"),
               ("tune", "normal"), ("tune", "anomaly"), ("report", "normal"), ("report", "anomaly")]
    table = ["machine," + ",".join(f"{g}_{label}" for g, label in columns)]
    for machine in sorted({m for m, _, _ in counts}):
        table.append(machine + "," + ",".join(str(counts[machine, *c]) for c in columns))
    out = MANIFEST.parent / "results/tables/clip_counts.csv"
    out.write_text("\n".join(table) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(table))


if __name__ == "__main__":
    main()

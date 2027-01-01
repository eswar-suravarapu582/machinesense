"""Download the recordings for the paper's test: 12 new machines and real factory noise.

Run from the repo folder: python -m scripts.prepare_paper_data

The list that says which test clips are faulty is left out on purpose. We download it only after
the rules and the code are frozen (docs/log.md, step 9).
"""

import hashlib
import io
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

from machinesense.data import DATA_DIR
from scripts.prepare_data import fetch

# Separate folders, because the new zips use the same folder names as the 16 old machines.
NEW_MACHINES = DATA_DIR / "new_machines"
NOISE = DATA_DIR / "noise"
URL = "https://zenodo.org/records/{}/files/{}?download=1"

ZIPS = {
    "eval_data_train_fan.zip": (3727685, "567798854130c8019df8b664c095ed1e"),
    "eval_data_train_pump.zip": (3727685, "4e33ae9c0db5cc88437675f5e317caee"),
    "eval_data_train_slider.zip": (3727685, "f84f186f4295fc23754abcdd1b0580a7"),
    "eval_data_train_valve.zip": (3727685, "057cdd560caffb8305449541afd28c6d"),
    "eval_data_test_fan.zip": (3841772, "1eb9356a768cadfd0f2e59a5c57e578b"),
    "eval_data_test_pump.zip": (3841772, "23a8f8f924be218c69df67fe07360348"),
    "eval_data_test_slider.zip": (3841772, "0193c769073840332ce3aad84b1ccaa2"),
    "eval_data_test_valve.zip": (3841772, "f69c551d2088691050d20cccca9d631c"),
}
# We take 100 noise clips from each zip and leave the rest, so there is no MD5 to compare with.
# These are the SHA-256 of the 100 clips together, from our first download.
NOISE_SHA256 = {
    "slider": "be1085576bc149ba176e23f9dbdda3f8f7c225868bdf079ad04cb2a7899966c5",
    "fan": "445e1fe16175b5d20878f050654d6d83cbcf70ee7c6f8aad9b5d7745b8a59351",
    "gearbox": "65fd00c620f1893484b8a7fe944f186ee88d66c6b4261524de3a0948b186199c",
}


class RemoteFile(io.RawIOBase):
    """A file on a website that can be read in pieces."""

    def __init__(self, url):
        self.url, self.place, self.size = url, 0, 1
        self.size = int(self.request(1).headers["Content-Range"].split("/")[1])

    def request(self, length):
        span = {"Range": f"bytes={self.place}-{self.place + length - 1}"}
        return urllib.request.urlopen(urllib.request.Request(self.url, headers=span), timeout=60)

    def readable(self):
        return True

    def seekable(self):
        return True

    def seek(self, offset, whence=io.SEEK_SET):
        self.place = offset + {io.SEEK_SET: 0, io.SEEK_CUR: self.place, io.SEEK_END: self.size}[whence]
        return self.place

    def readinto(self, buffer):
        length = min(len(buffer), self.size - self.place)
        if length <= 0:
            return 0
        with self.request(length) as r:
            data = r.read()
        buffer[: len(data)] = data
        self.place += len(data)
        return len(data)


def fetch_noise(name):
    """Take only the noise clips out of a zip of DCASE 2025."""
    url = URL.format(15097779, f"dev_{name}.zip")
    with zipfile.ZipFile(io.BufferedReader(RemoteFile(url), 8 << 20)) as z:
        clips = sorted(c for c in z.namelist() if "/supplemental/" in c and c.endswith(".wav"))
        z.extractall(NOISE, clips)
    together = hashlib.sha256(b"".join((NOISE / c).read_bytes() for c in clips)).hexdigest()
    if together != NOISE_SHA256[name]:
        raise SystemExit(f"noise from {name}: {len(clips)} clips, SHA-256 {together} isn't the one we expected.")
    print(f"noise from {name}: {len(clips)} clips, SHA-256 correct", flush=True)


def main():
    NEW_MACHINES.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        zips = pool.map(lambda z: fetch(URL.format(z[1][0], z[0]), DATA_DIR / z[0], z[1][1], NEW_MACHINES), ZIPS.items())
        noise = pool.map(fetch_noise, NOISE_SHA256)
        list(zips)
        list(noise)


if __name__ == "__main__":
    main()

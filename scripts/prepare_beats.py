"""Download Microsoft's BEATs model (363 MB) and its code, and check every file.

Run from the repo folder: python -m scripts.prepare_beats
"""

import urllib.request

from machinesense.deep import BEATS_DIR
from scripts.prepare_data import digest

CODE = "https://raw.githubusercontent.com/microsoft/unilm/732d834db70ee0fc3886b4bcbcfb4ce7fb829be2/beats/"
# Microsoft's own link refuses scripts. This is a copy, and a second uploader's copy has the same SHA-256.
MODEL = (
    "https://huggingface.co/camenduru/beats/resolve/6e898b79eed92c81c4bb43a21f52fc39f4f849f0/"
    "BEATs_iter3_plus_AS2M_finetuned_on_AS2M_cpt2.pt"
)
FILES = {
    "code/BEATs.py": (CODE + "BEATs.py", "27f289db7c56ce26f2ceb50d3719854b91b2dec1c2830d8b1dd8de1bbee19eeb"),
    "code/backbone.py": (CODE + "backbone.py", "31c0378379a7e0f1d1069f9da444fb86890fe1ea078959a2dcd39640cdcadbaa"),
    "code/modules.py": (CODE + "modules.py", "edeb6b6cd6a784da749f932c3e0783c0bce556fc768d0d23a4d53d4b819eb424"),
    "model.pt": (MODEL, "e5815275a04b6885e7b8af63d120b29bffae2cd2225cf4915e1ec6d819d3022c"),
}


def main():
    (BEATS_DIR / "code").mkdir(parents=True, exist_ok=True)
    for name, (url, sha256) in FILES.items():
        file, part = BEATS_DIR / name, BEATS_DIR / f"{name}.part"
        if not file.exists():
            urllib.request.urlretrieve(url, part)
            if digest(part, "sha256") != sha256:
                raise SystemExit(f"{part} isn't the file we expected. Delete it and run this again.")
            part.replace(file)
        elif digest(file, "sha256") != sha256:
            raise SystemExit(f"{file} has changed. Delete it and run this again.")
        print(f"{name}: SHA-256 correct", flush=True)


if __name__ == "__main__":
    main()

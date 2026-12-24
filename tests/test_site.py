import json
import shutil
import subprocess

import numpy as np
import pytest
from fontTools.ttLib import TTFont

from machinesense.data import MANIFEST
from machinesense.detectors import NearestNeighbour
from machinesense.features import biggest_difference, fingerprint, load_clip
from scripts.build_fonts import FONTS, letters

ROOT = MANIFEST.parent


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_website_and_python_give_the_same_answers(tmp_path):
    info = json.loads((ROOT / "demo/info.json").read_text(encoding="utf-8"))
    model = np.load(ROOT / "demo/model.npz")
    expected, clips = [], []
    for name in info["samples"]:
        machine = name.rsplit("-", 1)[0]
        audio = load_clip(ROOT / "demo/samples" / name)
        audio.astype("<f4").tofile(tmp_path / f"{name}.raw")
        clips.append(f"{machine}={tmp_path / f'{name}.raw'}")

        detector = NearestNeighbour().fit(model[machine])
        clip = fingerprint(audio, machine.split("-")[0])
        scores, matches = detector.closest([clip])
        limit = info["limits"][machine.replace("-", "/")]["limit"]
        expected.append([scores[0] / limit, *biggest_difference(clip, detector.normal[matches[0]], detector.spread)])

    done = subprocess.run(["node", ROOT / "tests/score_clip.mjs", *clips], capture_output=True, text=True, check=True)
    assert len(expected) == 32
    np.testing.assert_allclose(json.loads(done.stdout), expected, rtol=1e-3, atol=1e-3)


def test_the_website_fonts_have_every_letter_it_uses():
    for group, characters in letters().items():
        for name in FONTS:
            font = TTFont(ROOT / f"site/fonts/{name}-{group}.woff2")
            missing = characters - {chr(code) for code in font.getBestCmap()}
            assert not missing, f"{name}-{group}: run python -m scripts.build_fonts"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_only_a_strange_sound_breaks_the_crest():
    subprocess.run(["node", ROOT / "tests/pattern.mjs"], check=True)

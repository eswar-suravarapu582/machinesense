import json
import shutil
import subprocess

import numpy as np
import pytest
import soundfile as sf
from fontTools.ttLib import TTFont

from machinesense.data import MANIFEST
from machinesense.detectors import NearestNeighbour
from machinesense.features import RATE, biggest_difference
from scripts.build_fonts import FONTS, letters
from scripts.build_site import judge

ROOT = MANIFEST.parent


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_website_and_python_give_the_same_answers(tmp_path):
    machines = json.loads((ROOT / "site/data/model.json").read_text(encoding="utf-8"))["machines"]
    model = np.load(ROOT / "demo/model.npz")
    minutes = {p.stem: sf.read(p, dtype="float32")[0] for p in sorted((ROOT / "site/data/samples").glob("*.flac"))}
    assert len(minutes) == 32
    assert all(len(audio) == 60 * RATE for audio in minutes.values())
    # Uploads can have any length: (seconds, how many pieces of 10 seconds count)
    tests = [(name, audio, 6) for name, audio in minutes.items()]
    for name in ("pump-id_00-anomaly", "valve-id_00-normal"):
        longest = np.concatenate([minutes[name], minutes[name][: 30 * RATE]])
        tests += [(name, longest[: s * RATE], pieces) for s, pieces in ((5, 1), (10, 1), (25, 2), (90, 6))]

    expected, clips = [], []
    for i, (name, audio, pieces) in enumerate(tests):
        machine, label = name.rsplit("-", 1)
        audio.astype("<f4").tofile(tmp_path / f"{i}.raw")
        clips.append(f"{machine}={tmp_path / f'{i}.raw'}")

        detector = NearestNeighbour().fit(model[machine])
        score, clip, normal = judge(audio, machine.split("-")[0], detector)
        strangeness = score / machines[machine]["limits"][pieces - 1]
        expected.append([strangeness, *biggest_difference(clip, normal, detector.spread)])
        if pieces == 6:
            assert strangeness == pytest.approx(machines[machine][label], abs=1e-3)

    done = subprocess.run(["node", ROOT / "tests/score_clip.mjs", *clips], capture_output=True, text=True, check=True)
    assert len(expected) == 40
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

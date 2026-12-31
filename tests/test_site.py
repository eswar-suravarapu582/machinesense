import json
import re
import shutil
import subprocess

import numpy as np
import pytest
import soundfile as sf
from fontTools.ttLib import TTFont

from machinesense import alarms
from machinesense.data import MANIFEST
from machinesense.detectors import NearestNeighbour
from machinesense.features import RATE, biggest_difference
from scripts.build_fonts import FONTS, letters
from scripts.build_site import judge

ROOT = MANIFEST.parent
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")


@needs_node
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


@needs_node
def test_every_text_on_the_website_has_japanese():
    code = "import('./site/text.js').then(({ TEXT }) => console.log(JSON.stringify([TEXT.en, TEXT.ja].map(Object.keys))))"
    done = subprocess.run(["node", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
    english, japanese = map(set, json.loads(done.stdout))
    page = set(re.findall(r'data-t="(\w+)"', (ROOT / "site/index.html").read_text(encoding="utf-8")))
    assert len(page) > 50
    assert not (english | page) - japanese


@needs_node
def test_only_a_strange_sound_breaks_the_crest():
    subprocess.run(["node", ROOT / "tests/pattern.mjs"], check=True)


@needs_node
@pytest.mark.filterwarnings("ignore:All-NaN", "ignore:Mean of empty")
def test_website_and_python_give_the_same_alarms():
    saved = json.loads((ROOT / "site/data/alarms.json").read_text(encoding="utf-8"))
    cases = [(np.array(s), m["sister_limit"]) for m in saved["machines"].values() for s in m["scores"].values()]
    assert len(cases) == 16
    rng = np.random.default_rng(0)
    for gaps in (0, 0, 0.05, 0.4, 1):  # the share of missing clips
        scores = rng.normal(0, 1, (4, 120)) + np.where(np.arange(120) >= 40, 2, 0)
        scores[rng.random(scores.shape) < gaps] = np.nan
        cases.append((scores, 1.0))
    scores = cases[-4][0].copy()
    scores[2, 30:70] = scores[0, 41] = np.nan  # more than a day, and one clip
    cases.append((scores, 1.0))

    # (cost of a check, cost of a missed fault, faults a year, share of the time with noise)
    costs = [(5000, 1_000_000, 2, 0.3), (0, 0, 0, 0), (1, 10**9, 365, 1), (123.5, 77, 0.5, 0.01)]
    names = ("check", "fault", "faults", "noisy")
    sent = {
        "cases": [{"scores": [[None if np.isnan(x) else x for x in row] for row in s], "limit": limit} for s, limit in cases],
        "rates": saved["rates"],
        "costs": [dict(zip(names, c)) for c in costs],
    }
    run = ["node", ROOT / "tests/run_alarms.mjs"]
    got = json.loads(subprocess.run(run, input=json.dumps(sent), capture_output=True, text=True, check=True).stdout)

    for (scores, limit), result in zip(cases, got["results"], strict=True):
        smoothed = alarms.smooth(scores)
        expected = {"smoothed": smoothed, "sisters": alarms.sisters(smoothed)}
        expected |= {name: rule(smoothed, limit) for name, rule in alarms.RULES.items()}
        assert result.keys() == expected.keys()
        for name, values in expected.items():
            np.testing.assert_allclose(np.array(result[name], dtype=float), values, atol=1e-9, err_msg=name)

    for (check, fault, faults, noisy), rows in zip(costs, got["costs"], strict=True):
        assert rows[0] == {"checks": 0, "missed": faults * fault}
        for (false_quiet, false_noisy, found_quiet, found_noisy), row in zip(saved["rates"].values(), rows[1:], strict=True):
            shifts = 4 * 365 * 24 / 8
            visits = shifts * (false_quiet * (1 - noisy) + false_noisy * noisy)
            missed = faults * (1 - found_quiet * (1 - noisy) - found_noisy * noisy)
            assert row["checks"] == pytest.approx(visits * check)
            assert row["missed"] == pytest.approx(missed * fault, rel=1e-9, abs=1e-6)

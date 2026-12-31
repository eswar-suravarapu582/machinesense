import numpy as np
import pytest
import soundfile as sf

from machinesense.detectors import NearestNeighbour
from machinesense.features import RATE, biggest_difference, fingerprint, load_clip


def tone(hz, seconds=1, rate=RATE):
    return np.sin(2 * np.pi * hz * np.arange(int(seconds * rate)) / rate).astype("float32")


def test_silence_gives_usable_numbers():
    print_ = fingerprint(np.zeros(RATE, dtype="float32"), "pump")
    assert print_.shape == (128,)
    assert np.isfinite(print_).all()


def test_too_short_clip_is_refused():
    with pytest.raises(ValueError, match="too short"):
        fingerprint(np.zeros(100, dtype="float32"), "pump")


def test_higher_tone_lands_in_a_higher_band():
    assert fingerprint(tone(400), "pump").argmax() < fingerprint(tone(4000), "pump").argmax()


def test_stereo_and_other_rates_are_converted(tmp_path):
    file = tmp_path / "stereo.wav"
    sf.write(file, np.column_stack([tone(1000, rate=44100)] * 2), 44100)
    audio = load_clip(file)
    assert audio.shape == (RATE,)
    assert fingerprint(audio, "pump").argmax() == fingerprint(tone(1000), "pump").argmax()


def test_strange_sound_scores_higher():
    detector = NearestNeighbour().fit([fingerprint(tone(hz), "pump") for hz in (400, 410, 420)])
    normal, strange = detector.score([fingerprint(tone(405), "pump"), fingerprint(tone(3000), "pump")])
    assert strange > normal


def test_a_short_click_shows_up_only_for_bursty_machines():
    quiet = 0.001 * tone(400, seconds=10)
    click = quiet.copy()
    click[:RATE] += tone(3000)  # one second out of ten
    band = fingerprint(tone(3000), "pump").argmax()
    change = {t: (fingerprint(click, t) - fingerprint(quiet, t))[band] for t in ("pump", "valve")}
    assert change["valve"] > 2 * change["pump"]


def test_a_valve_hears_a_click_but_not_a_short_bang():
    band = fingerprint(tone(3000), "pump").argmax()
    quiet = 0.001 * tone(400, seconds=10)

    def change(seconds, machine_type):
        sound = quiet.copy()
        sound[: int(seconds * RATE)] += tone(3000, seconds)
        return (fingerprint(sound, machine_type) - fingerprint(quiet, machine_type))[band]

    assert change(0.3, "valve") > 100
    assert change(0.3, "slider") < 10  # hidden, because it is shorter than the loudest 5% of the time
    assert change(0.05, "valve") < 10


def test_score_accounts_for_band_spread_and_spacing():
    # Band 0 normally varies ten times more than band 1. The last clip is normal but isolated.
    normal = np.array([[0, 0], [10, 1], [20, 0], [30, 1], [200, 0]], dtype=float)
    detector = NearestNeighbour().fit(normal)
    wide, narrow = detector.score([[5, 0], [0, 5]])
    assert narrow > wide
    near_isolated, near_crowd = detector.score([[206, 0], [-6, 0]])
    assert near_isolated < near_crowd


def test_biggest_difference_reports_the_tone_that_stands_out():
    normal, spread = np.zeros(128), np.ones(128)
    clip = normal.copy()
    clip[40], clip[41:49] = 8, -1  # one tone much louder, its neighbours a little quieter
    low, high, louder = biggest_difference(clip, normal, spread)
    assert louder == 8
    assert low < high

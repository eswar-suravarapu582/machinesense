import numpy as np
import pytest

from machinesense import cache

torch = pytest.importorskip("torch")
from machinesense.deep import BEATS_DIR, WINDOW, Autoencoder, Beats, summarise  # noqa: E402

torch.set_num_threads(1)  # on a busy computer, many threads mostly wait for each other


def clips(pattern, count, seed):
    """Pictures of 40 frames that repeat one tone pattern, with a little noise."""
    return (pattern + np.random.default_rng(seed).normal(0, 0.1, (count, 40, 128))).astype("float16")


def test_autoencoder_scores_a_strange_sound_higher():
    normal, strange = np.sin(np.arange(128) / 5), np.cos(np.arange(128) / 5)
    detector = Autoencoder(epochs=15, batch=64, device="cpu").fit(clips(normal, 30, seed=0))
    assert detector.score(clips(strange, 5, seed=1)).min() > 2 * detector.score(clips(normal, 5, seed=2)).max()


def test_autoencoder_windows_stay_inside_one_clip():
    pictures = torch.arange(3 * 10 * 128).reshape(3, 10, 128)
    window = Autoencoder(device="cpu")._windows(pictures, torch.tensor([1]), torch.tensor([10 - WINDOW]))
    assert (window[0] == pictures[1, -WINDOW:].flatten()).all()


def test_autoencoder_repeats_with_the_same_seed():
    normal = clips(np.zeros(128), 5, seed=0)
    first, second = (Autoencoder(epochs=1, device="cpu").fit(normal).score(normal) for _ in range(2))
    assert np.array_equal(first, second)


def test_a_short_click_counts_more_for_bursty_machines():
    moments = torch.zeros(10, 8, 768)
    moments[3] = 1  # one moment out of ten
    assert summarise(moments, "pump").max() == pytest.approx(0.1)
    assert summarise(moments, "valve").min() > 0.3


@pytest.mark.skipif(not (BEATS_DIR / "model.pt").exists(), reason="run scripts.prepare_beats first")
def test_beats_gives_usable_numbers():
    beats = Beats(layers=1, device="cpu")
    out = beats(np.zeros((1, 16000 * 10), dtype="float32"))
    assert out.shape == (1, 62, 8, 768)
    assert torch.isfinite(out).all()
    with pytest.raises(ValueError, match="one second"):
        beats(np.zeros((1, 100), dtype="float32"))


def test_cache_computes_once_and_notices_other_clips(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "FOLDER", tmp_path / "features")
    calls = []

    def compute(paths):
        calls.append(paths)
        yield from ([len(p), 1] for p in paths)

    for _ in range(2):
        assert cache.cached("x", ["a", "bb"], compute).tolist() == [[1, 1], [2, 1]]
    assert len(calls) == 1
    with pytest.raises(ValueError, match="other clips"):
        cache.cached("x", ["a"], compute)

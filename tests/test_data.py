import pytest

from machinesense.data import MANIFEST, describe, load_manifest, split

PATHS = [f"fan/train/normal_id_00_{i:08}.wav" for i in range(100)] + [
    f"fan/test/{label}_id_00_{i:08}.wav" for label in ("normal", "anomaly") for i in range(10)
]


def test_split_sizes_and_repeatability():
    groups = split(PATHS)
    sizes = {g: list(groups.values()).count(g) for g in groups.values()}
    assert sizes == {"train": 60, "limit": 10, "timeline": 30, "tune": 10, "report": 10}
    assert split(reversed(PATHS)) == groups
    assert split(PATHS, seed=1) != groups


def test_unexpected_name_is_refused():
    with pytest.raises(ValueError):
        describe("fan/train/notes.wav")


@pytest.mark.skipif(not MANIFEST.exists(), reason="run scripts.prepare_data first")
def test_real_split():
    clips = load_manifest()
    assert len({describe(p)["machine"] for p in clips}) == 16
    assert {p: c["group"] for p, c in clips.items()} == split(clips)
    for path, clip in clips.items():
        d = describe(path)
        assert (d["folder"] == "test") == (clip["group"] in ("tune", "report"))
        assert d["label"] == "normal" or d["folder"] == "test"
    # The same audio under two names would leak between groups.
    owner = {}
    for clip in clips.values():
        assert owner.setdefault(clip["sha256"], clip["group"]) == clip["group"]

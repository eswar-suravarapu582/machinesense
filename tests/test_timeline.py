import zlib

import numpy as np
import pytest

from machinesense.data import MACHINE_TYPES, load_manifest
from machinesense.features import RATE
from machinesense.timeline import HOURS, START, Machine, choose, simulate


def test_the_two_halves_share_no_clips():
    manifest, used = load_manifest(), {}
    for half in ("develop", "final"):
        machines, noise = choose(manifest, "pump", half)
        assert len(machines) == 4 and len(noise) == 12
        used[half] = {p for m in machines.values() for role in ("normal", "faulty") for p in m[role]} | {p for n in noise for p in n}
    assert not used["develop"] & used["final"]
    assert not any(manifest[p]["group"] == "report" for p in used["develop"])


def test_a_simulated_day_never_uses_clips_the_detector_learned():
    for kind in MACHINE_TYPES:
        for clips in choose(load_manifest(), kind, "final")[0].values():
            assert not {*clips["train"], *clips["limit"]} & {*clips["normal"], *clips["faulty"]}


def sound(name):
    """A hum with a little hiss. Faulty clips hum at another pitch."""
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    hum = np.sin(2 * np.pi * (3000 if "bad" in name else 400) * np.arange(RATE) / RATE)
    return (0.1 * hum + rng.normal(0, 0.02 * rng.uniform(0.8, 1.2), RATE)).astype("float32")


@pytest.fixture(scope="module")
def days():
    roles = {"train": 12, "limit": 8, "normal": 10, "faulty": 5}
    machines = [Machine({r: [f"{'bad' if r == 'faulty' else r}{m}-{i}" for i in range(n)] for r, n in roles.items()}, "pump", sound) for m in range(4)]
    noise = [[f"room-bad{i}" for i in range(5)]]
    return [simulate(machines, noise, 0, np.random.default_rng(1)) for _ in range(2)]


def test_the_same_seed_gives_the_same_days(days):
    (first, sick), (second, again) = days
    assert sick == again
    assert all(np.array_equal(first[name], second[name]) for name in first)


def test_nothing_happens_before_the_start(days):
    scores, _ = days[0]
    for name in scores:
        assert scores[name].shape == (4, HOURS)
        assert np.allclose(scores[name][:, :START], scores["quiet"][:, :START], atol=1e-3)


def test_noise_reaches_all_machines_and_a_fault_only_the_failing_ones(days):
    scores, (sick, second) = days[0]
    changed = lambda name: {int(m) for m in np.flatnonzero((scores[name] != scores["quiet"]).any(axis=1))}
    assert changed("noise") == {0, 1, 2, 3}
    assert changed("fault") == {sick}
    assert changed("two") == {sick, second}
    assert scores["fault"][sick, -20:].mean() > scores["quiet"][sick, -20:].mean() + 1

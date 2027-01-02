import csv

import numpy as np
import pytest

from machinesense.data import MACHINE_TYPES
from machinesense.timeline import DAY_SHIFT, HOURS, START, Machine, simulate
from scripts import final_test
from scripts.choose_asking import JOINED, REPAIRED
from tests.test_timeline import sound


@pytest.fixture
def new_machines(tmp_path, monkeypatch):
    """Empty files with the names of the new recordings, and a made-up list of answers."""
    monkeypatch.setattr(final_test, "NEW_MACHINES", tmp_path)
    rows = []
    for kind in (*MACHINE_TYPES, "ToyCar"):
        rows.append([kind])
        for folder in ("train", "test"):
            (tmp_path / kind / folder).mkdir(parents=True)
        for machine in ("id_01", "id_03", "id_05"):
            for i in range(20):
                (tmp_path / kind / "train" / f"normal_{machine}_{i:08}.wav").touch()
            for i in range(6):
                name = f"{machine}_{i:08}.wav"
                if kind != "ToyCar":  # the list has more machines than we downloaded
                    (tmp_path / kind / "test" / name).touch()
                rows.append([name, f"{'anomaly' if i % 2 else 'normal'}_{name}", i % 2])
    with open(tmp_path / "answers.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    return tmp_path


def test_the_answers_are_read_as_their_description_says(new_machines):
    faulty = final_test.read_answers(new_machines / "answers.csv")
    assert list(faulty) == list(MACHINE_TYPES)
    assert faulty["fan"][:4] == ["fan/test/id_01_00000001.wav", "fan/test/id_01_00000003.wav", "fan/test/id_01_00000005.wav", "fan/test/id_03_00000001.wav"]
    (new_machines / "pump/test/id_01_00000099.wav").touch()
    with pytest.raises(SystemExit):
        final_test.read_answers(new_machines / "answers.csv")


def test_no_clip_has_two_roles(new_machines):
    machines = final_test.clips_of("valve", final_test.read_answers(new_machines / "answers.csv"))
    assert [{role: len(paths) for role, paths in m.items()} for m in machines] == [{"train": 12, "limit": 2, "calm": 3, "normal": 3, "faulty": 3}] * 3
    used = [path for m in machines for paths in m.values() for path in paths]
    assert len(used) == len(set(used))
    for name, m in zip(("id_01", "id_03", "id_05"), machines):
        assert all(name in path for paths in m.values() for path in paths)
        assert all("/train/" in path for role in ("train", "limit", "calm", "normal") for path in m[role])


def test_noise_can_stop_at_night_or_stay_near_one_machine():
    roles = {"train": 12, "limit": 8, "normal": 10, "faulty": 5}
    machines = [Machine({r: [f"{'bad' if r == 'faulty' else r}{m}-{i}" for i in range(n)] for r, n in roles.items()}, "pump", sound) for m in range(3)]
    noise = [[f"room-bad{i}" for i in range(5)]]
    everywhere, pair = simulate(machines, noise, 0, np.random.default_rng(1))
    shift, same = simulate(machines, noise, 0, np.random.default_rng(1), "day shift")
    near, again = simulate(machines, noise, 0, np.random.default_rng(1), "one machine")
    assert pair == same == again
    for name in ("quiet", "fault", "two"):
        assert np.array_equal(everywhere[name], shift[name]) and np.array_equal(everywhere[name], near[name])
    day = np.array([hour >= START and hour % 24 in DAY_SHIFT for hour in range(HOURS)])
    assert day.sum() == 38
    for name, without in (("noise", "quiet"), ("both", "fault")):
        assert np.array_equal(shift[name][:, day], everywhere[name][:, day])
        assert np.array_equal(shift[name][:, ~day], everywhere[without][:, ~day])
        changed = np.flatnonzero((near[name] != everywhere[without]).any(axis=1))
        assert len(changed) == 1 and np.array_equal(near[name][changed], everywhere[name][changed])


def test_the_systems_are_the_ones_chosen_in_the_log():
    systems = final_test.all_systems()
    ours, before = systems[REPAIRED, 2], systems[JOINED, 2]
    assert ours == before._replace(stays_sister=True) and not ours.healthy_counts
    assert before.joined and before.answers == 2 and before.sisters_answer and before.step == 0.01
    assert len(systems) == 2 + 3 + 3 + 9 + 9

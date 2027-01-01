import numpy as np

from machinesense import timeline
from machinesense.data import describe, load_manifest
from scripts.choose_paper_rules import VERSIONS, choose, difference, smaller_groups, verdict


def test_choosing_uses_no_recording_kept_for_the_test(tmp_path, monkeypatch):
    for kind in ("slider", "fan", "gearbox"):
        folder = tmp_path / "noise" / kind / "supplemental"
        folder.mkdir(parents=True)
        for number in range(6):
            (folder / f"{number}.wav").touch()
    monkeypatch.setattr(timeline, "DATA_DIR", tmp_path)
    first, second = (timeline.factory_noise(half)[0] for half in ("develop", "final"))
    assert len(first) == len(second) == 3 and not {*first} & {*second}
    assert all(clip.startswith("noise/slider/") for clip in first + second)
    assert {describe(path)["machine"][-5:] for path in load_manifest()} == {"id_00", "id_02", "id_04", "id_06"}


def test_smaller_groups_keep_both_failing_machines():
    scores = np.arange(8).reshape(2, 4, 1)  # two runs, four machines, one hour
    failing = np.array([[2, 0], [1, 3]])
    first, second = smaller_groups({"both": scores}, failing)
    assert first[0]["both"][..., 0].tolist() == [[0, 2, 3], [5, 6, 7]]  # without machine 1, without machine 0
    assert second[0]["both"][..., 0].tolist() == [[0, 1, 2], [4, 5, 7]]  # without machine 3, without machine 2
    for days, now in (first, second):
        picked = np.take_along_axis(days["both"][..., 0], now, axis=1)
        assert picked.tolist() == [[2, 0], [5, 7]]


def test_every_new_rule_has_six_versions():
    names = [rule for rule, _ in VERSIONS]
    assert {rule: names.count(rule) for rule in names} == {"careful peer check": 6, "careful alone": 6, "group gate": 6}


def results(**versions):
    """Made-up averages of (false alarms in noise, slow faults, faults found in noise)."""
    measures = ("false_alarms_noise", "faults_still_alarming", "faults_found_in_noise")
    old = {("vote", ""): (9, 80, 40), ("fixed", ""): (60, 85, 5)}
    return {name: {m: np.array([x]) for m, x in zip(measures, values)} for name, values in (old | {("new", v): x for v, x in versions.items()}).items()}


def test_the_choice_follows_the_log():
    # b finds most, but c is within 2 points and has fewer false alarms
    assert choose(results(a=(4, 85, 30), b=(8, 85, 41), c=(5, 85, 39)), "new") == {("new", "c"): "yes"}
    # too many false alarms, or too many lost slow faults, doesn't count
    assert choose(results(a=(4, 85, 30), b=(9.1, 85, 60), c=(5, 79.9, 50)), "new") == {("new", "a"): "yes"}
    # nothing is good enough: the fewest false alarms, and the one that finds most is shown too
    assert choose(results(a=(20, 85, 30), b=(15, 85, 10)), "new") == {("new", "b"): "yes", ("new", "a"): "also reported"}


SICK = np.repeat(np.arange(12), 20)
SCATTER = np.random.default_rng(0).normal(0, 5, 240)


def nine(**rules):
    """Made-up results for the verdict: a clear win, except where a rule is given."""
    values = {"careful_peer_check": (4, 84, 60), "peer_check": (4, 85, 30), "fixed": (60, 85, 5), "vote": (9, 85, 60), "subtract": (6, 80, 55)}
    measures = ("false_alarms_noise", "faults_still_alarming", "faults_found_in_noise")
    return {name.replace("_", " "): {m: x + np.roll(SCATTER, i) for m, x in zip(measures, v)} for i, (name, v) in enumerate((values | rules).items())}


def test_the_verdict_checks_each_condition():
    assert all(verdict(nine(), SICK).values())
    lost = [{"fixed": (7, 85, 5)}, {"fixed": (60, 90, 5)}, {"vote": (9, 85, 66)}, {"subtract": (4, 80, 60)}, {"peer_check": (4, 85, 60)}]
    for number, change in enumerate(lost):
        assert [ok for ok in verdict(nine(**change), SICK).values()] == [i != number for i in range(5)]


def test_a_gap_from_a_single_machine_gives_a_wide_range():
    """Drawing only the runs again would call this gap sure, though one machine makes all of it."""
    zero = np.zeros(240)
    results = {"a": {"x": np.where(SICK == 0, 50.0, 0)}, "b": {"x": zero}}
    average, low, high = difference(results, "a", "b", "x", SICK)
    assert average == 50 / 12 and low == 0 and high > 8

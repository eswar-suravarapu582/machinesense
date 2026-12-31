import json
import shutil

import numpy as np

from machinesense import alarms
from machinesense.data import MACHINE_TYPES, MANIFEST
from scripts import draw_figures
from scripts.run_experiment import MAIN, judge, verdict

SCATTER = np.random.default_rng(0).normal(0, 5, 200)


def results(**rules):
    """Made-up averages of (false alarms in noise, slow faults, faults found in noise)."""
    measures = ("false_alarms_noise", "faults_still_alarming", "faults_found_in_noise")
    return {(*MAIN, name.replace("_", " ")): {m: v + SCATTER for m, v in zip(measures, values)} for name, values in rules.items()}


def test_verdict_passes_a_clear_win():
    assert all(verdict(results(peer_check=(5, 70, 50), fixed=(60, 70, 0), vote=(10, 70, 50), subtract=(5, 60, 40))).values())


def test_verdict_fails_each_condition_by_itself():
    good = {"peer_check": (5, 70, 50), "fixed": (60, 70, 0), "vote": (10, 70, 50), "subtract": (5, 60, 40)}
    for number, change in enumerate([{"fixed": (9, 70, 0)}, {"fixed": (60, 80, 0)}, {"vote": (5, 70, 50)}, {"subtract": (10, 60, 60)}]):
        assert [ok for ok in verdict(results(**good | change)).values()].index(False) == number


def days(**alarms):
    """Scores of one run: 5 on the listed machines from hour 40 on, and 0 everywhere else."""
    scores = {name: np.zeros((1, 4, 120)) for name in ("quiet", "noise", "fault", "both", "two")}
    for name, machines in alarms.items():
        scores[name][0, machines, 40:] = 5
    return scores


def test_an_alarm_on_every_machine_finds_nothing():
    failing = np.array([[2, 1]])
    assert judge(days(both=[0, 1, 2, 3]), failing, 1)["faults_found_in_noise"] == 0
    assert judge(days(both=[1]), failing, 1)["faults_found_in_noise"] == 0
    assert judge(days(both=[2]), failing, 1)["faults_found_in_noise"] == 100


def test_noticing_a_fault_takes_three_hours_in_a_row():
    scores = days(fault=[2])
    scores["fault"][0, 2, 42] = 0  # on for hours 40 and 41, then again from 43
    assert judge(scores, np.array([[2, 1]]), 1)["hours_to_notice"] == 5
    never = judge(days(), np.array([[2, 1]]), 1)
    assert never["hours_to_notice"] == 80 and never["faults_noticed"] == 0


def test_false_alarms_count_all_machines():
    assert judge(days(noise=[0, 3]), np.array([[2, 1]]), 1)["false_alarms_noise"] == 50
    assert judge(days(two=[2]), np.array([[2, 1]]), 1)["both_failing_still_alarming"] == 50


def test_saved_timelines_work_with_the_rules():
    file = MANIFEST.parent / "results/demo_timelines.json"
    assert file.stat().st_size < 200_000
    demo = json.loads(file.read_text(encoding="utf-8"))
    assert set(demo["machines"]) == set(MACHINE_TYPES)
    for d in demo["machines"].values():
        assert set(d["limits"]) == set(alarms.RULES)
        scores = alarms.smooth(np.array(d["scores"]["noise"]))
        on = {name: (rule(scores, d["sister_limit"]) > d["limits"][name])[:, demo["start"] :].mean() for name, rule in alarms.RULES.items()}
        assert on["peer check"] < on["fixed"] / 2


def test_graphs_can_be_drawn_from_the_saved_results(tmp_path, monkeypatch):
    for folder in ("tables", "demo_timelines.json"):
        source = MANIFEST.parent / "results" / folder
        (shutil.copytree if source.is_dir() else shutil.copy)(source, tmp_path / folder)
    (tmp_path / "figures").mkdir()
    monkeypatch.setattr(draw_figures, "RESULTS", tmp_path)
    draw_figures.main()
    assert {f.name for f in (tmp_path / "figures").iterdir()} == {"alarm_limits.png", "alarm_example.png"}

import numpy as np
import pytest

from machinesense.alarms import smooth, subtract, vote
from machinesense.asking import play_days
from scripts import choose_paper_rules
from scripts.choose_asking import REPAIRED, REPAIRS, chosen_settings, repaired_systems
from scripts.compare_alarms import ANSWERS, JUDGED, SIMPLE, pick, simple_systems, verdict
from tests.test_asking import LIMITS, broken, group, luck, made_up

RULES = {"vote": vote, "subtract": subtract}


def results(**systems):
    return {name: {m: np.array([x]) for m, x in made_up(*values).items()} for name, values in systems.items()}


@pytest.mark.parametrize("rule", SIMPLE)
def test_only_the_alarm_is_different(rule):
    for answers in ANSWERS:
        for repair in REPAIRS:
            ours = repaired_systems(chosen_settings(), answers, repair, [2])
            simple = simple_systems(rule, answers, repair)
            assert [name for name, _ in simple] == [f"{rule}, random", f"{rule}, Hitachi's", f"{rule}, ours"]
            assert [s._replace(alarm=None) for s in simple.values()] == list(ours.values())
            assert {s.alarm for s in simple.values()} == {RULES[rule]}


@pytest.mark.parametrize("rule", SIMPLE)
def test_the_simple_rule_raises_the_alarm_until_a_fault_is_confirmed(rule):
    for name, system in simple_systems(rule, 2, (False, True)).items():
        machines = group(louder=5, fault=12)
        alone = RULES[rule](smooth(np.array([m.start(False) for m in machines])))
        for learner in machines:
            learner.learn = None  # nobody may teach the detector
        busy = system._replace(per_day=6)
        assert np.array_equal(play_days(machines, broken(), busy, LIMITS, luck())[0], alone)
        scores = play_days(machines, broken(30, None), busy, LIMITS, luck())[0]
        confirmed = np.isinf(scores[0]).argmax()
        assert confirmed >= 30, name
        assert np.isinf(scores[0, confirmed:]).all() and np.array_equal(scores[0, :confirmed], alone[0, :confirmed])
        assert np.array_equal(scores[1:], alone[1:])  # the broken one stays a sister


def test_a_simple_rule_chooses_its_settings_like_ours():
    def chosen(one, *two):
        values = {(1, r): one for r in REPAIRS} | {(2, r): v for r, v in zip(REPAIRS, two)}
        return pick({name: {m: np.array([x]) for m, x in made_up(*v).items()} for name, v in values.items()})

    assert chosen((30, 99, 43), (9, 95, 75), (9, 95, 83), (5, 87, 90), (5, 87, 80)) == (2, (False, True))  # the third loses slow faults
    assert chosen((30, 99, 43), (9, 95, 75), (9, 95, 83), (5, 92, 90), (5, 87, 80)) == (2, (True, False))
    assert chosen((10, 99, 90), (9, 95, 75), (9, 95, 99), (5, 92, 90), (5, 87, 80)) == (1, (False, False))


def test_the_verdict_works_in_both_directions(monkeypatch):
    def gap(both, one, other, measure, sick):  # the real ranges are tested in test_paper_rules.py
        average = (both[one][measure] - both[other][measure]).mean()
        return average, average - 2, average + 2

    monkeypatch.setattr(choose_paper_rules, "difference", gap)
    other = JUDGED[0]

    def judged(ours, simple):
        both = results(ours=ours, simple=simple)
        return verdict({(REPAIRED, 2): both["ours"], other: both["simple"]}, other, None)

    assert judged((10, 98, 82), (11, 98, 81)) == "neither is better"
    assert judged((10, 98, 82), (11, 98, 75)) == "ours is better"
    assert judged((10, 98, 75), (11, 98, 82)) == "the simple one is better"
    assert judged((7, 98, 78), (10, 98, 82)) == "each is better at one thing"
    assert judged((10, 98, 82), (25, 98, 90)) == "neither is better"  # much louder, but it finds more

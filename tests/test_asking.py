import numpy as np
import pytest

from machinesense.asking import Budget, Learner, Limits, System, play_days
from machinesense.detectors import NearestNeighbour
from scripts import choose_paper_rules
from scripts.choose_asking import VERSIONS, all_systems, pick, success

HOURS = 60
LIMITS = Limits(1.0, 0.5, {"strangest": np.e, "sisters": np.e})
SYSTEMS = [system for system in all_systems({"Hitachi's way": (0.01, False), "ours": (0.05, False)}, [6]).values()]
SYSTEMS += [system._replace(close=True) for system in SYSTEMS]


def group(louder=0.0, fault=0.0, seed=0):
    """Three machines. From hour 20 the room gets louder, and machine 0 has a growing fault."""
    rng = np.random.default_rng(seed)
    machines = []
    for m in range(3):
        detector = NearestNeighbour().fit(rng.normal(size=(40, 6)))
        sounds = rng.normal(size=(HOURS, 6))
        sounds[20:, 0] += louder
        if m == 0:
            sounds[20:, 3] += np.linspace(0, fault, HOURS - 20)
        usual = np.log(detector.score(rng.normal(size=(40, 6))))
        machines.append(Learner(detector, sounds, np.median(usual), np.quantile(usual, 0.95) - np.median(usual), np.eye(HOURS, dtype=bool)))
    return machines


def luck(seed=0):
    return np.random.default_rng(seed).random((HOURS, 3, 3))


def broken(*hours):
    truth = np.zeros((3, HOURS), dtype=bool)
    truth[0, slice(*hours) if hours else slice(0)] = True
    return truth


def test_without_questions_and_answers_nothing_changes():
    machines = group(louder=5, fault=9)
    scores, questions = play_days(machines, broken(40, None), System(), LIMITS, luck())
    assert questions == 0
    assert np.array_equal(scores, [m.start(False) for m in machines])


def test_an_untouched_learner_scores_like_the_detector():
    rng = np.random.default_rng(1)
    detector, sounds = NearestNeighbour().fit(rng.normal(size=(40, 6))), rng.normal(size=(HOURS, 6))
    for close in (False, True):
        scores = Learner(detector, sounds, 0.3, 2.0, np.eye(HOURS, dtype=bool)).start(close)
        assert np.allclose(scores, (np.log(detector.score(sounds)) - 0.3) / 2)


def test_learning_is_the_same_as_fitting_the_detector_again():
    rng = np.random.default_rng(2)
    detector, sounds = NearestNeighbour().fit(rng.normal(size=(40, 6))), rng.normal(size=(HOURS, 6))
    learner = Learner(detector, sounds, 0, 1, np.eye(HOURS, dtype=bool))
    learner.start(True)
    learned = [3, 11, 4, 30]
    for hour in learned:
        learner.learn(hour)
    again = NearestNeighbour()
    again.fit(np.concatenate([detector.normal, sounds[learned]]) / detector.spread)  # all tones at the old scale
    again.index.fit(again.normal)
    again.spread, again.spacing = np.ones(6), np.maximum(again.index.kneighbors()[0][:, 0], 1e-6)
    rest = [h for h in range(HOURS) if h not in learned]
    assert np.allclose(learner.score(rest), np.log(again.score(sounds[rest] / detector.spread)))


def test_a_learned_recording_never_judges_an_hour_with_the_same_one():
    rng = np.random.default_rng(3)
    detector, sounds = NearestNeighbour().fit(rng.normal(size=(40, 6))), rng.normal(size=(HOURS, 6)) + 9
    sounds[7] = sounds[5]
    repeats = np.eye(HOURS, dtype=bool)
    repeats[5, 7] = repeats[7, 5] = True
    learner = Learner(detector, sounds, 0, 1, repeats)
    before = learner.start(False).copy()
    learner.learn(5)
    after = learner.score(slice(None))
    assert after[7] == before[7] and after[8] < before[8]


def test_the_budget_follows_algorithm_2():
    """Worked out by hand: a tenth of the sounds may be asked about, over a window of 10 sounds."""
    budget = Budget(0.1, 2.0, 0.01, window=10)
    assert not budget.ask(99, 0)  # all is spent, so even a very strange sound has to wait
    assert budget.limit == pytest.approx(1.98) and budget.spent == pytest.approx(0.09)
    assert not budget.ask(1.97, 0.89)  # not strange enough, and no luck: 0.89 is below 0.09 / 0.1
    assert budget.limit == pytest.approx(1.9998) and budget.spent == pytest.approx(0.081)
    assert budget.ask(1.0, 0.82)  # a random question: 0.82 is above 0.081 / 0.1
    assert budget.limit == pytest.approx(2.019798) and budget.spent == pytest.approx(0.1729)
    budget.spent = 0.05
    assert budget.ask(2.02, 0)  # strange enough


def test_the_number_of_questions_stays_near_the_budget():
    for system in SYSTEMS:
        asked = [play_days(group(louder=5, seed=s), broken(), system, LIMITS, luck(s))[1] for s in range(20)]
        allowed = system.per_day * HOURS / 24
        assert np.mean(asked) <= allowed * 1.25 + 1
        assert bool(np.sum(asked)) == bool(system.per_day)


@pytest.mark.parametrize("system", SYSTEMS)
def test_no_system_uses_the_future(system):
    """The same days with another ending give the same scores until then."""
    one, other = group(5, 9), group(5, 9)
    for learner in other:
        learner.to_normal[45:] *= 3
        learner.between[45:] = learner.between[:, 45:] = 50
    first, second = (play_days(g, broken(40, None), system, LIMITS, luck())[0] for g in (one, other))
    assert np.array_equal(first[:, :45], second[:, :45])


@pytest.mark.parametrize("system", SYSTEMS)
def test_the_truth_is_only_used_when_a_question_is_asked(system):
    truth, asked = broken(40, None), []

    class Watched(np.ndarray):
        def __getitem__(self, place):
            asked.append(place)
            return np.asarray(self)[place]

    _, questions = play_days(group(5, 9), truth.view(Watched), system, LIMITS, luck())
    assert len(asked) == questions


def test_a_machine_known_to_be_broken_stays_in_alarm_and_is_never_learned():
    for system in SYSTEMS:
        if not system.per_day:
            continue
        machines, learned = group(5, 12), []
        machines[0].learn = lambda hour: learned.append(hour)
        scores, _ = play_days(machines, broken(30, None), system, LIMITS, luck())
        alarm = np.isinf(scores[0])
        assert alarm.any() and alarm[alarm.argmax() :].all() and not alarm[:30].any()
        assert not learned or max(learned) < alarm.argmax()
        assert not np.isinf(scores[1:]).any()


def test_the_sisters_answer_for_a_louder_room_but_not_for_one_strange_machine():
    answering = System("", True)
    louder = group(louder=8)
    before = np.array([m.start(False)[30:] for m in louder]).mean(1)
    after = play_days(louder, broken(), answering, LIMITS, luck())[0][:, 30:].mean(1)
    assert after[0] == before[0]  # the noise reaches this one more than its sisters
    assert (before[1:] > 1).all() and (after[1:] < 0.5).all()
    alone = group(fault=12)
    untouched = alone[0].start(False)
    assert np.allclose(play_days(alone, broken(), answering, LIMITS, luck())[0][0, 40:], untouched[40:])


def made_up(wrong, still, found, questions=2.0):
    return {"false_alarms_noise": wrong, "faults_still_alarming": still, "faults_found_in_noise": found, "questions_a_day": questions}


def test_the_settings_are_chosen_as_written_in_the_log():
    worth = {("Hitachi's way", v): x for v, x in zip(VERSIONS, (20, 25, 30, 10))} | {("ours", v): x for v, x in zip(VERSIONS, (90, 80, 40, 50))}
    results = {name: {m: np.array([x]) for m, x in made_up(5, 80, x + 5).items()} for name, x in worth.items()}
    assert pick(results) == {"Hitachi's way": (0.01, True), "ours": (0.05, True)}  # not ours' best one, because that learns differently


def test_each_condition_can_fail(monkeypatch):
    def gap(results, one, other, measure, sick):  # the real ranges are tested in test_paper_rules.py
        average = (results[one][measure] - results[other][measure]).mean()
        return average, average - 2, average + 2

    monkeypatch.setattr(choose_paper_rules, "difference", gap)
    good = {("ours", 2): (5, 84, 80), ("ours", 1): (6, 84, 70), ("Hitachi's way", 2): (20, 84, 60), ("random", 2): (20, 84, 60), ("careful peer check", 0): (8, 84, 45)}

    def passed(**change):
        names = {"ours": ("ours", 2), "half": ("ours", 1), "theirs": ("Hitachi's way", 2), "random": ("random", 2), "peer": ("careful peer check", 0)}
        values = {**good, **{names[k]: v for k, v in change.items()}}
        results = {n: {m: np.array([x]) for m, x in made_up(*v).items()} for n, v in values.items()}
        return [int(c[0]) for c, ok in success(results, None).items() if not ok]

    assert passed() == []
    assert passed(ours=(5, 84, 80, 2.2)) == [1, 1]  # asked too often
    assert passed(random=(5, 84, 80)) == [1]
    assert passed(half=(6, 84, 54)) == passed(half=(26, 84, 70)) == passed(half=(6, 78, 70)) == [2]
    assert passed(theirs=(20, 90, 60), half=(6, 90, 70)) == [3]
    assert passed(peer=(5, 84, 80)) == [4]

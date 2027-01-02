import numpy as np
import pytest

from machinesense.alarms import careful_peer_check, smooth
from machinesense.asking import Budget, Learner, Limits, System, play_days
from machinesense.detectors import NearestNeighbour
from scripts import choose_paper_rules
from scripts.choose_asking import (
    REPAIRS,
    VERSIONS,
    all_systems,
    joined_systems,
    pick,
    pick_repair,
    repaired_systems,
    same_recordings,
    success,
    survives_mistakes,
)

HOURS = 60
LIMITS = Limits(1.0, 0.5, {"random": 0.9, "strangest": np.e, "sisters": np.e})
CHOSEN = {"Hitachi's way": (0.01, False), "ours": (0.05, False)}
SYSTEMS = list(all_systems(CHOSEN, [6]).values())
SYSTEMS += [system._replace(close=True) for system in SYSTEMS]
JOINED = [s for answers in (1, 2) for s in joined_systems(CHOSEN, answers, [6]).values() if s.joined]
SYSTEMS += [joined_systems(CHOSEN, 1, [6])["random", 6], *JOINED]
REPAIRED = [s for repair in REPAIRS[1:] for s in repaired_systems(CHOSEN, 2, repair, [6]).values()]
SYSTEMS += REPAIRED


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
    assert np.array_equal(scores, smooth(np.array([m.start(False) for m in machines])))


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
    before = smooth(np.array([m.start(False) for m in louder]))[:, 30:].mean(1)
    after = play_days(louder, broken(), answering, LIMITS, luck())[0][:, 30:].mean(1)
    assert after[0] == before[0]  # the noise reaches this one more than its sisters
    assert (before[1:] > 1).all() and (after[1:] < 0.5).all()
    alone = group(fault=12)
    untouched = smooth(alone[0].start(False)[None])[0]
    assert np.allclose(play_days(alone, broken(), answering, LIMITS, luck())[0][0, 45:], untouched[45:])


def careful(machines):
    return careful_peer_check(smooth(np.array([m.start(False) for m in machines])), LIMITS.sisters, LIMITS.gap, use_sisters=True)


@pytest.mark.parametrize("system", JOINED)
def test_a_joined_system_is_the_careful_peer_check_until_a_fault_is_confirmed(system):
    machines = group(louder=5, fault=9)
    for learner in machines:
        learner.learn = None  # nobody may teach the detector
    scores, questions = play_days(machines, broken(), system, LIMITS, luck())
    assert questions and np.array_equal(scores, careful(machines))  # a worker who is right never adds an alarm
    assert np.array_equal(play_days(machines, broken(30, None), system._replace(choose=""), LIMITS, luck())[0], careful(machines))
    scores = play_days(machines, broken(30, None), system, LIMITS, luck())[0]
    confirmed = np.isinf(scores[0]).argmax()
    assert confirmed >= 30 and np.array_equal(scores[:, :confirmed], careful(machines)[:, :confirmed])


def test_the_first_repair_is_the_joined_system_as_it_is():
    joined, repaired = joined_systems(CHOSEN, 2), repaired_systems(CHOSEN, 2, REPAIRS[0])
    assert [joined["joined, " + name.split(", ")[1], q] for name, q in repaired] == list(repaired.values()) and len(repaired) == 9


def test_healthy_calms_the_alarm_until_the_sound_gets_clearly_stranger():
    """Only machine 0 hears the noise, so its sisters can't calm it, but a worker can."""
    calmed = repaired_systems(CHOSEN, 2, (True, False), [6])["repaired, ours", 6]
    machines = group()
    machines[0].to_normal[20:] += 9  # louder from hour 20 on, and it stays like that
    machines[0].to_normal[45:] += 40  # much louder from hour 45 on
    before = play_days(machines, broken(), calmed._replace(healthy_counts=False), LIMITS, luck())[0]
    after = play_days(machines, broken(), calmed, LIMITS, luck())[0]
    assert (after <= before).all() and (before[0, 30:45] > 1).all() and (after[0, 35:45] < 1).all()
    assert (after[0, 45:50] > 1).any()  # a score is the average of five hours, so this takes a moment


def test_a_broken_machine_can_stay_a_sister():
    for stays in (False, True):
        system = repaired_systems(CHOSEN, 2, (False, stays), [6])["repaired, ours", 6]
        machines = group(louder=5, fault=12)
        scores = play_days(machines, broken(30, None), system, LIMITS, luck())[0]
        confirmed = np.isinf(scores[0]).argmax()
        assert confirmed >= 30 and np.isinf(scores[0, confirmed:]).all()
        assert np.array_equal(scores[1:], careful(machines)[1:]) == stays


def test_the_repair_is_chosen_as_written_in_the_log():
    def chosen(*values):
        return pick_repair({r: {m: np.array([x]) for m, x in made_up(*v).items()} for r, v in zip(REPAIRS, values)})

    assert chosen((8, 90, 70), (8, 90, 77), (4, 90, 72), (4, 90, 71)) == (False, True)
    assert chosen((8, 90, 70), (8, 84, 77), (4, 90, 72), (4, 90, 71)) == (True, False)  # the second one loses slow faults
    assert chosen((8, 90, 70), (8, 90, 70), (8, 90, 70), (8, 90, 70)) == (False, False)


def test_a_repeated_faulty_recording_is_recognised():
    """Nothing may be judged by its own recording. In hour 50 and 110 the same faulty one plays."""
    rng = np.random.default_rng(0)
    normal, faulty = rng.normal(-50, 5, (120, 128)), rng.normal(-30, 5, (120, 128))
    normal[7], faulty[110] = normal[3], faulty[50]
    grown = np.clip((np.arange(120) - 40) / 60, 0, 1)[:, None]
    now = ((1 - grown) * normal + grown * faulty).astype("float32")
    normal = normal.astype("float32")
    pairs = lambda same: {(int(a), int(b)) for a, b in np.argwhere(same) if a < b}
    assert pairs(same_recordings(normal, now)) == {(3, 7), (50, 110)}
    assert pairs(same_recordings(normal, normal)) == {(3, 7)}


def test_two_answers_must_follow_each_other():
    """The worker is wrong in one hour only. One answer is enough for a false alarm there, and two are not."""
    system = joined_systems(CHOSEN, 2, [72])["joined, random", 72]  # so many questions that every hour has one
    hours = range(20, 40)
    for hour in hours:
        one = play_days(group(), broken(hour, hour + 1), system._replace(answers=1), LIMITS, luck())[0]
        two, asked = play_days(group(), broken(hour, hour + 1), system, LIMITS, luck())
        assert not np.isinf(two).any()
        if np.isinf(one).any():
            scores, again = play_days(group(), broken(hour, hour + 2), system, LIMITS, luck())
            assert np.isinf(scores[0]).argmax() == hour + 1 and np.isinf(one[0]).argmax() == hour
            break
    else:
        raise AssertionError("no question was ever asked in these hours")


def test_random_asks_as_often_as_the_others_and_about_every_machine():
    systems, asked = joined_systems(CHOSEN, 1, [6]), {}
    for name, system in systems.items():
        asked[name] = np.mean([play_days(group(seed=s), broken(), system, LIMITS, luck(s))[1] for s in range(30)])
    assert max(asked.values()) < 1.1 * min(asked.values())
    places = []

    class Watched(np.ndarray):
        def __getitem__(self, place):
            places.append(place[0])
            return np.asarray(self)[place]

    for seed in range(30):
        play_days(group(fault=9), broken().view(Watched), systems["random", 6], LIMITS, luck(seed))
    assert np.bincount(places, minlength=3).min() > 0.25 * len(places)


def made_up(wrong, still, found, questions=2.0, quiet=1.0):
    return {"false_alarms_quiet": quiet, "false_alarms_noise": wrong, "faults_still_alarming": still, "faults_found_in_noise": found, "questions_a_day": questions}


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

    def survives(*ours):
        both = {("joined, ours", 2): made_up(*ours), ("careful peer check", 0): made_up(8, 84, 45)}
        return survives_mistakes({n: {m: np.array([x]) for m, x in values.items()} for n, values in both.items()}, None)

    assert survives(12, 84, 70, 2, 5)
    assert not survives(14, 84, 70, 2, 5) and not survives(12, 84, 46, 2, 5) and not survives(12, 84, 70, 2, 6.5)

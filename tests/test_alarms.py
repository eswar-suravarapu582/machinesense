import numpy as np
import pytest

from machinesense import alarms
from scripts.choose_paper_rules import VERSIONS

HOUR = np.arange(100.0)
pytestmark = pytest.mark.filterwarnings("ignore:All-NaN", "ignore:Mean of empty")


def four(*rows):
    """Scores of four machines, or of three. A single number stands for the same score in every hour."""
    return np.array([np.full(100, row) if np.isscalar(row) else row for row in rows], dtype=float)


def test_smooth_averages_the_last_five_hours():
    assert alarms.smooth(four(HOUR, 0, 0, 0))[0, [0, 3, 50]].tolist() == [0, 1.5, 48]


def test_smooth_skips_a_missing_clip():
    gap = np.where(HOUR == 50, np.nan, HOUR)
    assert alarms.smooth(four(gap, 0, 0, 0))[0, [50, 52]].tolist() == [47.5, 50]


def test_sisters_is_the_middle_of_the_other_three():
    assert alarms.sisters(four(1, 2, 3, 10))[:, 0].tolist() == [3, 3, 2, 2]


def test_sisters_leaves_out_a_machine_that_sent_nothing():
    assert alarms.sisters(four(1, np.nan, 3, 10))[0, 0] == 6.5
    assert alarms.sisters(four(5, np.nan, np.nan, np.nan))[0, 0] == 0  # nobody to compare with


def test_fixed_changes_nothing():
    scores = four(1, 2, 3, HOUR)
    assert np.array_equal(alarms.fixed(scores), scores)


def test_vote_takes_the_lower_number():
    assert alarms.vote(four(5, 1, 1, 1))[0, 0] == 4  # sisters a bit strange: 5 or 5 - 1
    assert alarms.vote(four(5, -2, -2, -2))[0, 0] == 5  # sisters very normal: 5 or 5 + 2


def test_subtract_takes_the_sisters_away():
    assert alarms.subtract(four(5, 1, 1, 1))[0, 0] == 4
    assert alarms.subtract(four(5, -2, -2, -2))[0, 0] == 7


@pytest.mark.parametrize(
    "hour, expected",
    [
        (10, 10),  # nothing is 24 hours old yet
        (24, 24 - 0),  # only hour 0 is old enough
        (30, 30 - 3),  # hours 0 to 6
        (60, 60 - 24.5),  # hours 13 to 36
    ],
)
def test_delayed_uses_an_earlier_day(hour, expected):
    assert alarms.delayed(four(HOUR, 0, 0, 0))[0, hour] == expected


@pytest.mark.parametrize("hour, expected", [(0, 0), (10, 10 - 5), (50, 50 - 38.5)])
def test_always_adapts_uses_the_last_day(hour, expected):
    assert alarms.always_adapts(four(HOUR, 0, 0, 0))[0, hour] == expected


def test_peer_check_keeps_a_fault_that_only_one_machine_has():
    scores = four(0, 0, HOUR / 20, 0)
    assert np.array_equal(alarms.peer_check(scores, sister_limit=1), scores)


def test_peer_check_adapts_when_the_whole_room_changes():
    room = np.where(HOUR >= 40, 3, 0)
    adjusted = alarms.peer_check(four(room, room + 1, room, room), sister_limit=1)
    assert (adjusted[0] == 0).all()
    assert (adjusted[1, :40] == 1).all() and (adjusted[1, 40:] == 0).all()


def test_peer_check_still_shows_a_fault_that_grows_during_the_noise():
    room = np.where(HOUR >= 40, 3, 0)
    fault = np.where(HOUR >= 60, 4, 0)
    adjusted = alarms.peer_check(four(room, room, room + fault, room), sister_limit=1)
    assert (adjusted[2, 60:] == 4).all()
    assert (adjusted[[0, 1, 3]] == 0).all()


def test_peer_check_learns_from_the_first_hours_only():
    room = np.where(HOUR >= 40, 3, 0)
    rising = np.where(HOUR >= 40, HOUR - 38, 0)  # 2, 3, 4 and so on from hour 40
    adjusted = alarms.peer_check(four(rising, room, room, room), sister_limit=1)
    assert adjusted[0, 42] == 4 - 3  # the middle of 2, 3, 4
    assert adjusted[0, 90] == 52 - 7.5  # the middle of 2 to 13, the first 12 hours


def test_peer_check_goes_back_after_five_normal_hours():
    room = np.where((HOUR >= 40) & (HOUR < 60), 3, 0) + np.where(HOUR >= 80, 6, 0)
    adjusted = alarms.peer_check(four(room, room, room, room), sister_limit=1)
    assert (adjusted[:, 60:64] == -3).all()  # not sure yet, so the new level stays
    assert (adjusted[:, 64:80] == 0).all()
    assert (adjusted[:, 80:] == 0).all()  # a second change is learned from the start


def test_peer_check_ignores_short_pauses_in_the_noise():
    pauses = np.isin(HOUR, [50, 51, 52, 56, 57, 58])  # six normal hours, but never five in a row
    room = np.where((HOUR >= 40) & ~pauses, 3, 0)
    adjusted = alarms.peer_check(four(room + np.where(HOUR >= 60, 4, 0), room, room, room), sister_limit=1)
    assert (adjusted[0, 60:] == 4).all()


def test_a_change_ends_after_enough_normal_hours():
    assert alarms.change_began([0, 1, 0, 0, 1, 0, 0, 0, 1], calm=3) == [None, 1, 1, 1, 1, 1, 1, None, 8]


ROOM = np.where(HOUR >= 40, 3, 0)


@pytest.mark.parametrize("machines", [3, 4])
def test_careful_peer_check_adapts_when_the_whole_room_changes(machines):
    scores = four(ROOM, ROOM + 1, ROOM, ROOM)[:machines]
    adjusted = alarms.careful_peer_check(scores, sister_limit=1, gap_limit=1.5)
    assert (adjusted[1, :40] == 1).all() and (adjusted[:, 40:] == 0).all()


@pytest.mark.parametrize("machines", [3, 4])
def test_careful_peer_check_never_learns_a_fault(machines):
    """The noise stops for a while. When it is back, the peer check learns the fault and the careful one doesn't."""
    room = np.where((HOUR >= 40) & ((HOUR < 60) | (HOUR >= 70)), 3, 0)
    scores = four(room + np.where(HOUR >= 65, 4, 0), room, room, room)[:machines]
    careful = alarms.careful_peer_check(scores, sister_limit=1, gap_limit=1)
    with_sisters = alarms.careful_peer_check(scores, sister_limit=1, gap_limit=1, use_sisters=True)
    assert (alarms.peer_check(scores, sister_limit=1)[0, 70:] == 0).all()
    assert (careful[0, 70:] == 7).all()  # its old normal
    assert (with_sisters[0, 70:] == 4).all()  # only what the sisters don't have
    assert (careful[1, 75:] == 0).all()


def test_careful_peer_check_skips_the_strange_hours():
    bang = np.where((HOUR >= 40) & (HOUR < 50), 5, 0)
    adjusted = alarms.careful_peer_check(four(ROOM + bang, ROOM, ROOM), sister_limit=1, gap_limit=1)
    assert (adjusted[0, 40:50] == 8).all() and (adjusted[0, 50:] == 0).all()


def test_careful_alone_follows_a_slow_change_but_not_a_jump():
    slow, jump = HOUR / 50, np.where(HOUR >= 40, 3, 0)
    adjusted = alarms.careful_alone(four(slow, jump, 0), trust_limit=1, hours=12)
    assert adjusted[0, 99] == pytest.approx(99 / 50 - 92.5 / 50)  # the middle of hours 87 to 98
    assert (adjusted[1, 40:] == 3).all()  # it alarms, so it never learns the new level


USUAL = np.random.default_rng(1).normal(0, 0.5, 1000)


@pytest.mark.parametrize("machines", [3, 4])
def test_group_gate_learns_what_the_whole_room_does(machines):
    scores = np.random.default_rng(2).normal(0, 0.3, (machines, 100)) + np.where(HOUR >= 40, 1, 0)
    limit = np.quantile(alarms.group_gate(scores[:, :40], np.inf, USUAL), 0.995)
    result = alarms.group_gate(scores, 0.65 * limit, USUAL)
    assert np.median(result[:, 40]) > limit / 2  # the first hour still looks strange
    assert (result[:, 70:] > limit).mean() < 0.05


@pytest.mark.parametrize("machines", [3, 4])
def test_one_strange_machine_cannot_open_the_group_gate(machines):
    scores = np.random.default_rng(2).normal(0, 0.05, (machines, 100))
    broken = scores.copy()
    broken[0, 40:] += 4
    before, after = (alarms.group_gate(s, 1, USUAL) for s in (scores, broken))
    assert (after[0, 40:] > 5).all()
    assert np.abs(after[1:, 40:] - before[1:, 40:]).max() < 0.1


def test_group_gate_by_hand():
    """One hour, everybody at twice the usual width, before the gate can open."""
    usual = np.array([-1.0, 0, 1] * 100)
    width = 1.4826 * np.median(np.abs(alarms.typical(usual, 28)))
    result = alarms.group_gate(np.full((3, 1), 2 * width), np.inf, usual)
    assert result == pytest.approx(np.full((3, 1), 2.0))  # 2 alone, 2 in the group, and 2 is their mean


NEW_LIMITS = {"sisters": 1, "gap": {90: 1, 95: 1.5, 99: 2}, "alone": {12: 2, 24: 2, 48: 2}, "group": 3, "usual": USUAL}
EVERY_RULE = alarms.RULES | {" ".join(name): lambda s, _, rule=rule: rule(s, NEW_LIMITS) for name, rule in VERSIONS.items()}


@pytest.mark.parametrize("name", EVERY_RULE)
@pytest.mark.parametrize("machines", [3, 4])
class TestEveryRule:
    scores = np.random.default_rng(0).normal(0, 1, (4, 100)) + np.where(HOUR >= 40, 2, 0)

    def test_never_uses_the_future(self, name, machines):
        changed = self.scores.copy()
        changed[:, 70:] += 50
        before, after = (EVERY_RULE[name](s[:machines], 1)[:, :70] for s in (self.scores, changed))
        assert np.array_equal(before, after)

    def test_leaves_the_original_scores_alone(self, name, machines):
        original = self.scores.copy()
        EVERY_RULE[name](self.scores[:machines], 1)
        assert np.array_equal(self.scores, original)

    def test_only_the_missing_hours_stay_missing(self, name, machines):
        gaps = self.scores[:machines].copy()
        gaps[0, 50] = gaps[1, 30:60] = gaps[-1] = np.nan  # one clip, more than a day, a whole machine
        assert np.array_equal(np.isnan(EVERY_RULE[name](gaps, 1)), np.isnan(gaps))

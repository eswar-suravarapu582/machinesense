import numpy as np
import pytest

from machinesense import alarms

HOUR = np.arange(100.0)
pytestmark = pytest.mark.filterwarnings("ignore:All-NaN", "ignore:Mean of empty")


def four(*rows):
    """Scores of four machines. A single number stands for the same score in every hour."""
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


@pytest.mark.parametrize("name", alarms.RULES)
class TestEveryRule:
    scores = np.random.default_rng(0).normal(0, 1, (4, 100)) + np.where(HOUR >= 40, 2, 0)

    def test_never_uses_the_future(self, name):
        changed = self.scores.copy()
        changed[:, 70:] += 50
        before, after = (alarms.RULES[name](s, 1)[:, :70] for s in (self.scores, changed))
        assert np.array_equal(before, after)

    def test_leaves_the_original_scores_alone(self, name):
        original = self.scores.copy()
        alarms.RULES[name](self.scores, 1)
        assert np.array_equal(self.scores, original)

    def test_only_the_missing_hours_stay_missing(self, name):
        gaps = self.scores.copy()
        gaps[0, 50] = gaps[1, 30:60] = gaps[3] = np.nan  # one clip, more than a day, a whole machine
        assert np.array_equal(np.isnan(alarms.RULES[name](gaps, 1)), np.isnan(gaps))

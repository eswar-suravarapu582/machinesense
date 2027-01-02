"""Ask a person whether a machine is healthy, and let its detector learn from the answer.

Hitachi's way asks about the strangest sounds and a few random ones. Ours also looks at the sister
machines: they help to choose the question, and they answer some of them. In a joined system the
careful peer check raises the alarm, and the person only confirms which machine is broken. The
rules are in docs/log.md (step 9).
"""

from collections.abc import Callable
from typing import NamedTuple

import numpy as np
from scipy.spatial.distance import cdist

from machinesense.alarms import careful_peer_check, sisters, smooth


class System(NamedTuple):
    choose: str = ""  # which sounds to ask about: "random", "fixed chance", "strangest", "sisters", or none
    sisters_answer: bool = False
    per_day: float = 0  # questions a day for the whole group
    step: float = 0.01  # how fast the asking limit moves
    close: bool = False  # a learned sound counts as far as its closest neighbour, not like a typical one
    joined: bool = False  # the careful peer check raises the alarm, and the detector learns nothing
    alarm: Callable = None  # in a joined system, another rule from alarms.py instead of the careful peer check
    answers: int = 1  # how often in a row a person must say "broken"
    healthy_counts: bool = False  # after "healthy", only a sound clearly stranger than that one gives an alarm
    stays_sister: bool = False  # a machine confirmed as broken is still compared with the others


class Limits(NamedTuple):
    sisters: float  # above this, the sisters' middle score says that the room has changed
    gap: float  # up to this far above its sisters, a machine isn't stranger than they are
    asking: dict  # where the asking limit starts, for each way of choosing


class Learner:
    """One machine's detector and the sounds of its days. It can learn some of them as normal."""

    def __init__(self, detector, sounds, middle, span, repeats):
        """`repeats[a, b]` is true if the hours a and b share a recording, so one can't judge the other."""
        sounds = sounds / detector.spread
        self.to_normal = cdist(sounds, detector.normal / detector.spread)
        self.between = np.where(repeats, np.inf, cdist(sounds, sounds))
        self.first_spacing, self.middle, self.span = detector.spacing, middle, span

    def start(self, close):
        """Forget everything learned, and return the scores of all hours."""
        self.close = close
        self.match, self.distance = self.to_normal.argmin(axis=1), self.to_normal.min(axis=1)
        typical = np.full(len(self.distance), np.median(self.first_spacing))
        self.spacing = np.concatenate([self.first_spacing, self.distance if close else typical])
        return self.score(slice(None))

    def score(self, hour):
        """The same score as `Machine.scores`, with the learned sounds among the normal ones."""
        return (np.log(self.distance[hour] / self.spacing[self.match[hour]]) - self.middle) / self.span

    def learn(self, hour):
        """From now on, the sound of this hour is a normal one."""
        normal = len(self.first_spacing)
        closer = self.between[:, hour] < self.distance
        self.distance[closer], self.match[closer] = self.between[closer, hour], normal + hour
        if self.close:  # the new sound can be the closest neighbour of the others
            self.spacing[:normal] = np.minimum(self.spacing[:normal], self.to_normal[hour])
            self.spacing[normal:] = np.minimum(self.spacing[normal:], self.between[hour])


class Budget:
    """Decide if a sound is worth a question, like algorithm 2 of Ho and others (2024)."""

    def __init__(self, share, limit, step, window=200):
        self.share, self.limit, self.step, self.window = share, limit, step, window
        self.spent = share  # theirs starts at 0, but our days are a piece of a longer time

    def ask(self, strangeness, chance):
        asked = False
        if self.spent < self.share:
            asked = strangeness > self.limit or chance > self.spent / self.share
            self.limit *= 1 + self.step
        else:
            self.limit *= 1 - self.step
        self.count(asked)
        return asked

    def count(self, asked):
        """Move on by one sound."""
        self.spent = ((self.window - 1) * self.spent + asked) / self.window


def play_days(learners, broken, system, limits, luck, wrong=0.0):
    """Play the days of one group, and let a person and the sisters answer.

    `broken[machine, hour]` is what a person would hear, and `luck` holds three random numbers from
    0 to 1 for each hour and machine. A share of `wrong` answers is turned around. Returns the scores
    for the alarm, infinite once a machine is confirmed as broken, and the number of questions.
    """
    untouched = np.array([learner.start(system.close) for learner in learners])
    steady = smooth(untouched)
    others, steady_others = sisters(untouched), sisters(steady)
    scores, known, questions = np.empty_like(untouched), set(), 0
    said_broken, approved = [0] * len(learners), np.full_like(untouched, np.nan)
    share = system.per_day / (24 * len(learners))
    budget = Budget(share, limits.asking.get(system.choose, 0), system.step)
    for hour, (order, chance, mistake) in enumerate(luck):
        scores[:, hour] = [np.inf if m in known else learner.score(hour) for m, learner in enumerate(learners)]
        for m in np.argsort(order):
            room_changed = steady_others[m, hour] > limits.sisters
            if m in known:
                budget.count(False)
                continue
            if said_broken[m]:  # ask again, whatever the budget says
                asked = True
                budget.count(True)
            elif system.sisters_answer and room_changed and steady[m, hour] - steady_others[m, hour] <= limits.gap:
                if not system.joined:
                    learners[m].learn(hour)
                budget.count(False)
                continue
            elif system.choose == "fixed chance":
                asked = chance[m] < share
            elif system.choose == "random":
                asked = budget.ask(order[m], chance[m])  # the order of the hour has nothing to do with the sound
            elif system.choose:
                strange = scores[m, hour]
                if system.choose == "sisters":
                    strange = min(strange, untouched[m, hour] - others[m, hour])
                asked = budget.ask(np.exp(strange), chance[m])
            else:
                asked = False
            if not asked:
                continue
            questions += 1
            says_broken = broken[m, hour] != (mistake[m] < wrong)
            said_broken[m] = said_broken[m] + 1 if says_broken else 0
            if said_broken[m] == system.answers:
                known.add(m)
                scores[m, hour] = np.inf
                if not system.stays_sister:
                    untouched[m, hour + 1 :] = steady[m, hour + 1 :] = np.nan
                    others, steady_others = sisters(untouched), sisters(steady)
            elif not says_broken:
                approved[m, hour:] = steady[m, hour]
                if not system.joined:
                    learners[m].learn(hour)
    if system.joined:
        alarm = system.alarm(steady) if system.alarm else careful_peer_check(steady, limits.sisters, limits.gap, use_sisters=True)
        if system.healthy_counts:
            alarm = np.fmin(alarm, steady - approved)  # without an answer yet, the alarm stays as it is
        return np.where(np.isinf(scores), np.inf, alarm), questions
    return smooth(scores), questions

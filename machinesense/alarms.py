"""Alarm rules for four sister machines.

`scores` has one row per machine and one column per hour. 0 is usual for that machine, and
1 is as strange as its strangest 5% of normal clips. NaN means the machine sent no clip.
Every rule returns new scores of the same shape, and the alarm goes off where they are above a
limit. In a factory the future isn't known yet, so a rule may only use the current hour and
earlier ones.
"""

import numpy as np


def smooth(scores, hours=5):
    """Average each score with the few hours before it, so one odd clip can't raise an alarm."""
    smoothed = np.zeros_like(scores)
    for hour in range(scores.shape[1]):
        oldest = max(0, hour - hours + 1)
        smoothed[:, hour] = np.nanmean(scores[:, oldest : hour + 1], axis=1)
    return smoothed


def middle(scores, axis):
    """The middle score, leaving out missing clips. If all are missing it is 0, the usual score."""
    return np.nan_to_num(np.nanmedian(scores, axis=axis))


def sisters(scores):
    """For each machine, the middle score of the other machines at the same hour."""
    return np.array([middle(np.delete(scores, machine, axis=0), axis=0) for machine in range(len(scores))])


def fixed(scores):
    """Never adapt: return the scores as they are."""
    return scores


def vote(scores):
    """Alarm only if a machine is strange both by itself and compared with its sisters."""
    return np.minimum(scores, subtract(scores))


def subtract(scores):
    """Take the sisters' middle score away from each score."""
    return scores - sisters(scores)


def delayed(scores, hours=24, wait=24):
    """Take away each machine's own usual score from an earlier day.

    The usual score is the middle one of `hours` hours, and the newest of them is `wait` hours
    old. Early on, use as many of those hours as exist. If there are none, change nothing.
    """
    adjusted = scores.copy()
    for hour in range(wait, scores.shape[1]):
        newest = hour - wait
        oldest = max(0, newest - hours + 1)
        adjusted[:, hour] -= middle(scores[:, oldest : newest + 1], axis=1)
    return adjusted


def always_adapts(scores):
    """The same, but without waiting: the usual score of the last 24 hours, this one included."""
    return delayed(scores, wait=0)


def peer_check(scores, sister_limit, learn=12, calm=5):
    """Adapt only when the sister machines changed too.

    The room has changed from the first hour in which the sisters' middle score is above
    `sister_limit`, and is normal again after `calm` hours in a row in which it isn't. While the
    room is changed, take away the machine's new usual score: the middle one of the first `learn`
    hours of the change, or of as many as have passed. After that it stays the same, so a fault
    that grows later still stands out.
    """
    sisters_changed = sisters(scores) > sister_limit
    adjusted = scores.copy()
    for machine in range(len(scores)):
        began, normal_hours = None, 0
        for hour in range(scores.shape[1]):
            if sisters_changed[machine, hour]:
                began = hour if began is None else began
                normal_hours = 0
            else:
                normal_hours += 1
                if normal_hours >= calm:
                    began = None
            if began is not None:
                adjusted[machine, hour] -= middle(scores[machine, began : hour + 1][:learn], axis=0)
    return adjusted


# Name of each rule, and how to call it with the scores and the sisters' limit
RULES = {
    "fixed": lambda scores, sister_limit: fixed(scores),
    "always adapts": lambda scores, sister_limit: always_adapts(scores),
    "delayed": lambda scores, sister_limit: delayed(scores),
    "vote": lambda scores, sister_limit: vote(scores),
    "subtract": lambda scores, sister_limit: subtract(scores),
    "peer check": peer_check,
}

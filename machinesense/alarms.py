"""Alarm rules for a group of sister machines.

`scores` has one row per machine and one column per hour. 0 is usual for that machine, and
1 is as strange as its strangest 5% of normal clips. NaN means the machine sent no clip.
Every rule returns new scores of the same shape, and the alarm goes off where they are above a
limit. In a factory the future isn't known yet, so a rule may only use the current hour and
earlier ones.
"""

from collections import deque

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


def change_began(changed, calm):
    """For each hour, the hour in which the present change of the room began, or None.

    The room is normal again after `calm` hours in a row without a change.
    """
    began, normal_hours, hours = None, 0, []
    for hour, now in enumerate(changed):
        normal_hours = 0 if now else normal_hours + 1
        if now and began is None:
            began = hour
        elif normal_hours >= calm:
            began = None
        hours.append(began)
    return hours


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
        for hour, began in enumerate(change_began(sisters_changed[machine], calm)):
            if began is not None:
                adjusted[machine, hour] -= middle(scores[machine, began : hour + 1][:learn], axis=0)
    return adjusted


def careful_peer_check(scores, sister_limit, gap_limit, use_sisters=False, learn=12, calm=5):
    """The peer check, but a machine learns nothing while it is stranger than its sisters.

    It learns only from hours in which its score is at most `gap_limit` above the sisters' middle
    score. Until the change has such an hour, it keeps its old normal. With `use_sisters` it takes
    away the sisters' present level instead.
    """
    others = sisters(scores)
    trusted = scores - others <= gap_limit
    adjusted = scores.copy()
    for machine in range(len(scores)):
        for hour, began in enumerate(change_began(others[machine] > sister_limit, calm)):
            if began is None:
                continue
            learned = scores[machine, began : hour + 1][trusted[machine, began : hour + 1]][:learn]
            if len(learned):
                adjusted[machine, hour] -= np.median(learned)
            elif use_sisters:
                adjusted[machine, hour] -= others[machine, hour]
    return adjusted


def careful_alone(scores, trust_limit, hours=24):
    """Take away each machine's usual score: the middle one of the last `hours` hours it trusted.

    It trusts an hour if the score that is left is at most `trust_limit`. It never looks at the
    sisters.
    """
    adjusted = scores.copy()
    for machine in range(len(scores)):
        trusted = deque(maxlen=hours)
        for hour in range(scores.shape[1]):
            if trusted:
                adjusted[machine, hour] -= np.median(trusted)
            if adjusted[machine, hour] <= trust_limit:
                trusted.append(scores[machine, hour])
    return adjusted


def typical(usual, count):
    """`count` scores that are spread like the usual ones, in a mixed but always equal order."""
    return np.random.default_rng(0).permutation(np.quantile(usual, (np.arange(count) + 0.5) / count))


def group_gate(scores, trust_limit, usual, move=0.58):
    """The rule of Trinh and others (2026), rebuilt for one score per machine and hour.

    If most of the group moves the same way for two hours, the group's shift is taken away from
    every machine that moved with it. Each machine and the group learn only from hours with a
    result below `trust_limit`. The numbers are the paper's, except where docs/log.md (step 9) says
    otherwise. `usual` are scores from quiet days, for the time before the first hour.
    """
    smallest = 0.5 * 1.4826 * np.median(np.abs(usual - np.median(usual)))

    def level(history):
        center = np.median(history)
        return center, max(1.4826 * np.median(np.abs(history - center)), smallest)

    own = [deque(typical(usual, 28), maxlen=28) for _ in scores]
    group = deque(typical(usual, 18 * len(scores)).reshape(18, -1), maxlen=18)  # one entry an hour
    result = np.full_like(scores, np.nan)
    in_a_row = hold = shift = 0
    for hour, now in enumerate(scores.T):
        here = np.flatnonzero(~np.isnan(now))
        if not len(here):
            continue
        center, width = level(np.concatenate(group))
        moved = (now - center) / width
        together = np.median(moved[here])
        agree = np.mean((np.sign(moved[here]) == np.sign(together)) & (np.abs(moved[here]) >= 0.25))
        clear = abs(together) > 0.55 and agree >= 0.58
        in_a_row = in_a_row + 1 if clear and agree >= 0.62 and abs(together) * agree > move else 0
        hold = 10 if in_a_row >= 2 else hold - 1
        target = np.clip(together, -2.2, 2.2) * width if clear else 0
        shift = 0.55 * shift + 0.45 * target if hold > 0 else 0

        trusted = []
        for machine in here:
            with_group = np.sign(moved[machine]) == np.sign(shift) and abs(moved[machine]) >= 0.25
            left = now[machine] - shift * with_group
            own_center, own_width = level(np.array(own[machine]))
            alone, among = max(0, (left - own_center) / own_width), max(0, (left - center) / width)
            result[machine, hour] = (0.34 * alone + 0.30 * among + 0.14 * np.sqrt(alone * among)) / 0.78
            if result[machine, hour] < trust_limit:
                own[machine].append(now[machine])
                trusted.append(now[machine])
        if trusted:
            group.append(np.array(trusted))
    return result


def learn_limits(quiet, start):
    """What the careful rules need to know, from smoothed scores of quiet days, hour `start` on."""
    gaps = np.array([subtract(x) for x in quiet])[..., start:]
    usual = np.quantile(np.array(quiet)[..., start:], np.linspace(0, 1, 1001))  # enough to know their spread
    alone = {}
    for hours in (12, 24, 48):
        alone[hours] = np.inf  # first trust every hour, then only those without an alarm
        for _ in range(3):
            alone[hours] = np.quantile([careful_alone(x, alone[hours], hours)[:, start:] for x in quiet], 0.99)
    return {
        "sisters": np.quantile([sisters(x)[:, start:] for x in quiet], 0.99),
        "gap": {share: np.quantile(gaps, share / 100) for share in (90, 95, 99)},
        "alone": alone,
        "usual": usual,
        "group": np.quantile([group_gate(x, np.inf, usual)[:, start:] for x in quiet], 0.995),
    }


# Name of each rule, and how to call it with the scores and the sisters' limit
RULES = {
    "fixed": lambda scores, sister_limit: fixed(scores),
    "always adapts": lambda scores, sister_limit: always_adapts(scores),
    "delayed": lambda scores, sister_limit: delayed(scores),
    "vote": lambda scores, sister_limit: vote(scores),
    "subtract": lambda scores, sister_limit: subtract(scores),
    "peer check": peer_check,
}

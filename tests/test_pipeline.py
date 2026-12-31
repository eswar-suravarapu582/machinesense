import json
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from pydantic import ValidationError

from machinesense.alarms import RULES, smooth
from machinesense.data import MACHINE_TYPES, MANIFEST
from pipeline.consumer import HOUR, decide, score
from pipeline.producer import REPLAY, START, broken, message, messages
from pipeline.schemas import MACHINES, SETTINGS, Clip

SAVED = json.loads((MANIFEST.parent / "results/demo_timelines.json").read_text(encoding="utf-8"))["machines"]


@pytest.fixture(scope="module")
def scores():
    """Every score of the replay, worked out the way the worker does it."""
    with np.load(REPLAY) as replay:
        return {kind: np.array([score(m, p) for m, p in zip(SETTINGS[kind]["machines"], replay[kind])]) for kind in SETTINGS}


def as_clips(kind, scores):
    """The clips in the order they arrive: all four sisters of the first hour, then the second."""
    return [(m, START + h * HOUR, scores[row, h]) for h in range(scores.shape[1]) for row, m in enumerate(SETTINGS[kind]["machines"])]


def one_by_one(kind, clips):
    """Decide after every single clip, like the live worker."""
    decisions, last = [], None
    for number in range(1, len(clips) + 1):
        new = decide(kind, clips[:number], last)
        decisions += new
        last = max([hour for _, hour, *_ in new], default=last)
    return decisions


def test_the_worker_gives_the_scores_of_the_experiment(scores):
    assert set(scores) == set(MACHINE_TYPES)
    for kind, own in scores.items():
        assert np.abs(own - SAVED[kind]["scores"]["both"]).max() <= 0.0051  # saved with two decimals


@pytest.mark.parametrize("kind", MACHINE_TYPES)
def test_deciding_clip_by_clip_gives_the_alarms_of_the_whole_run(kind, scores):
    decisions = one_by_one(kind, as_clips(kind, scores[kind]))
    live = {(machine, hour, rule): alarm for machine, hour, rule, *_, alarm in decisions}
    assert len(decisions) == len(live) == 4 * 120 * 2  # each hour is decided once
    for rule, limit in SETTINGS[kind]["limits"].items():
        whole = RULES[rule](smooth(scores[kind]), SETTINGS[kind]["sister_limit"]) > limit
        for (machine, hour, _), alarm in zip(as_clips(kind, whole), whole.T.ravel()):
            assert live[machine, hour, rule] == alarm


def test_an_hour_waits_for_all_four_sisters_or_for_the_next_hour(scores):
    clips = as_clips("pump", scores["pump"][:, :3])
    assert decide("pump", clips[:3]) == []
    assert {hour for _, hour, *_ in decide("pump", clips[:4])} == {START}
    without_one = clips[:3] + clips[4:5]  # pump/id_06 never sent its first clip
    decided = decide("pump", without_one)
    assert {hour for _, hour, *_ in decided} == {START}
    assert [(level, alarm) for m, _, _, level, _, alarm in decided if m == "pump/id_06"] == [(None, False)] * 2


def test_a_late_clip_changes_no_decision(scores):
    clips = as_clips("pump", scores["pump"][:, :2])
    assert decide("pump", clips, decided=START + HOUR) == []


def test_the_replay_sends_every_clip_once_and_three_broken_ones():
    good, bad = [], []
    for _, kind, value in messages():
        try:
            good.append(Clip.model_validate_json(value))
            assert good[-1].machine_id.startswith(kind)
        except ValidationError:
            bad.append(value)
    assert len(bad) == 3
    assert len({(clip.machine_id, clip.clip_timestamp) for clip in good}) == len(good) == len(MACHINES) * 120


def test_the_numbers_survive_the_trip():
    with np.load(REPLAY) as replay:
        sent = replay["valve"][2, 7]
    received = Clip.model_validate_json(message("valve/id_04", 7, sent))
    assert np.array_equal(np.array(received.fingerprint, "float32"), sent)
    assert received.clip_timestamp == START + 7 * HOUR


GOOD = {"machine_id": "fan/id_02", "clip_timestamp": "2026-12-21T05:00:00Z", "fingerprint": [0.5] * 128}


def test_a_correct_message_passes():
    assert Clip.model_validate_json(json.dumps(GOOD)).clip_timestamp == datetime(2026, 12, 21, 5, tzinfo=UTC)


@pytest.mark.parametrize(
    "change",
    [
        {"fingerprint": [0.5] * 127},
        {"fingerprint": [0.5] * 129},
        {"fingerprint": [0.5] * 127 + ["0.5"]},
        {"fingerprint": [0.5] * 127 + [float("nan")]},
        {"machine_id": "fan/id_99"},
        {"clip_timestamp": "2026-12-21T05:00:00"},
        {"clip_timestamp": "2026-12-21T05:07:00Z"},
        {"clip_timestamp": (datetime.now(UTC) + timedelta(days=2)).strftime("%Y-%m-%dT%H:00:00Z")},
        {"clip_timestamp": "1970-01-01T05:00:00Z"},
        {"clip_timestamp": "yesterday"},
        {"temperature": 40},
    ],
)
def test_a_wrong_message_is_refused(change):
    with pytest.raises(ValidationError):
        Clip.model_validate_json(json.dumps(GOOD | change))


def test_broken_messages_name_their_problem():
    reasons = []
    for value in broken(message("pump/id_00", 0, np.zeros(128, "float32"))).values():
        with pytest.raises(ValidationError) as caught:
            Clip.model_validate_json(value)
        reasons.append(caught.value.errors()[0]["msg"])
    assert "EOF" in reasons[0] and "unknown machine" in reasons[1] and "timezone" in reasons[2]

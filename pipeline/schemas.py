"""What travels through Kafka: the queues, a correct message, and what to do if one gets lost."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from confluent_kafka import KafkaException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, FiniteFloat, field_validator

CLIPS = "machinesense.clips"
BAD = "machinesense.dlq"
# {kind: its alarm limits, and what is usual for each of its machines}
SETTINGS = json.loads(Path(__file__).with_name("settings.json").read_text(encoding="utf-8"))
MACHINES = [machine for settings in SETTINGS.values() for machine in settings["machines"]]


class Clip(BaseModel):
    """One 10-second clip, already turned into its 128 numbers next to the machine.

    Anything that doesn't fit goes to the bad-message queue.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    machine_id: str
    clip_timestamp: AwareDatetime
    fingerprint: Annotated[list[FiniteFloat], Field(min_length=128, max_length=128)]

    @field_validator("machine_id")
    @classmethod
    def is_known(cls, machine):
        if machine not in MACHINES:
            raise ValueError("unknown machine")
        return machine

    @field_validator("clip_timestamp")
    @classmethod
    def is_a_past_hour(cls, time):
        if time.minute or time.second or time.microsecond:
            raise ValueError("not a full hour")
        # One clock running ahead would close the hours its sisters are still sending
        if time > datetime.now(UTC):
            raise ValueError("in the future")
        # A clock that lost its battery starts at 1970, and the worker would fill in every hour since then
        if time.year < 2026:
            raise ValueError("too old")
        return time


def raise_error(error, _=None):
    """Kafka's library reports a problem here and would otherwise carry on without a word."""
    if error:
        raise KafkaException(error)

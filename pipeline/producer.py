"""Play five saved days into Kafka, as if the 16 machines were sending their clips now.

One hour of the replay takes a second. Three broken messages are mixed in on purpose.
"""

import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
from confluent_kafka import Producer

from pipeline.schemas import CLIPS, SETTINGS, Clip, raise_error

REPLAY = Path(__file__).with_name("replay.npz")
START = datetime(2026, 12, 21, tzinfo=UTC)  # made up, because the recordings have no dates


def message(machine, hour, fingerprint):
    # str() gives the shortest text that turns back into exactly the same number
    numbers = [float(str(x)) for x in fingerprint]
    return Clip(machine_id=machine, clip_timestamp=START + timedelta(hours=hour), fingerprint=numbers).model_dump_json().encode()


def broken(good):
    """{hour: message} for three things that go wrong with real sensors."""
    return {
        20: good[: len(good) // 2],  # the connection dropped
        50: good.replace(b"id_00", b"id_99"),  # a machine nobody registered
        80: good.replace(b"Z", b""),  # a clock without a time zone
    }


def messages():
    """Yield (hour, kind, message) in the order the machines would send them."""
    with np.load(REPLAY) as replay:
        days = {kind: replay[kind] for kind in SETTINGS}
    for hour in range(days["pump"].shape[1]):
        for kind, settings in SETTINGS.items():
            for machine, fingerprints in zip(settings["machines"], days[kind]):
                yield hour, kind, message(machine, hour, fingerprints[hour])
        bad = broken(message("pump/id_00", hour, days["pump"][0, hour]))
        if hour in bad:
            yield hour, "pump", bad[hour]


def main():
    pause = 1 / float(os.environ["HOURS_PER_SECOND"])
    producer = Producer({"bootstrap.servers": os.environ["KAFKA"], "enable.idempotence": True})
    now = 0
    for hour, kind, value in messages():
        if hour != now:
            producer.flush()
            time.sleep(pause)
            now = hour
        # Messages with the same key stay in order, and the four sisters are judged together
        producer.produce(CLIPS, value, kind, on_delivery=raise_error)
    if producer.flush(30):
        raise RuntimeError("Kafka didn't take all the messages")
    print("The replay is over")


if __name__ == "__main__":
    main()

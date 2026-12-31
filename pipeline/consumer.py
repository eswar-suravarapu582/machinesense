"""The worker: take clips from Kafka, score them, decide each hour's alarms and save both.

A clip and the decisions it leads to are saved together, and only then does Kafka hear that the
message is done. If the worker dies in between, the message comes again and changes nothing.
"""

import os
import socket
from datetime import timedelta
from functools import cache
from pathlib import Path

import numpy as np
import psycopg
from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from confluent_kafka.admin import AdminClient, NewTopic
from pydantic import ValidationError

from machinesense.alarms import RULES, smooth
from machinesense.detectors import NearestNeighbour
from pipeline.schemas import BAD, CLIPS, SETTINGS, Clip, raise_error

MODEL = Path(__file__).parent.parent / "demo/model.npz"
ALIVE = Path("/tmp/alive")  # touched in every loop, so Docker can see that the worker still runs
HOUR = timedelta(hours=1)


@cache
def detector(machine):
    with np.load(MODEL) as model:
        return NearestNeighbour().fit(model[machine.replace("/", "-")])


def score(machine, fingerprints):
    """0 is usual for this machine, and 1 is as strange as its strangest 5% of normal clips."""
    own = SETTINGS[machine.split("/")[0]]["machines"][machine]
    strange = detector(machine).score(np.array(fingerprints, dtype="float32"))
    # A copy of a clip the detector learned from scores 0, which has no logarithm
    return (np.log(np.maximum(strange, 1e-6)) - own["usual"]) / own["spread"]


def decide(kind, clips, decided=None):
    """Return the new decisions of four sisters as (machine, hour, rule, level, limit, alarm).

    `clips` are all their clips so far as (machine, hour, score), and `decided` is the last hour
    that already has a decision. An hour is ready when all four have reported or when a later
    hour has begun. A clip that comes after that no longer changes the hour's decision.
    """
    machines, limits = list(SETTINGS[kind]["machines"]), SETTINGS[kind]["limits"]
    hours = [hour for _, hour, _ in clips]
    first, newest = min(hours), max(hours)
    scores = np.full((len(machines), (newest - first) // HOUR + 1), np.nan)
    for machine, hour, value in clips:
        scores[machines.index(machine), (hour - first) // HOUR] = value

    start = 0 if decided is None else (decided - first) // HOUR + 1
    ready = scores.shape[1] - int(np.isnan(scores[:, -1]).any())
    if start >= ready:
        return []
    smoothed, rows = smooth(scores), []
    for rule, limit in limits.items():
        levels = RULES[rule](smoothed, SETTINGS[kind]["sister_limit"])
        for hour in range(start, ready):
            for machine, level in zip(machines, levels[:, hour]):
                # The level is empty if the machine has been silent for five hours
                level = None if np.isnan(level) else float(level)
                rows.append((machine, first + hour * HOUR, rule, level, limit, level is not None and level > limit))
    return rows


def save(db, clip):
    """Save a clip with its score, and every decision it makes possible, all or nothing."""
    kind = clip.machine_id.split("/")[0]
    sisters = list(SETTINGS[kind]["machines"])
    value = float(score(clip.machine_id, [clip.fingerprint])[0])
    with db.transaction():
        new = db.execute(
            "INSERT INTO clips (machine_id, clip_timestamp, score) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
            (clip.machine_id, clip.clip_timestamp, value),
        ).rowcount
        if not new:
            print(f"SEEN BEFORE {clip.machine_id} {clip.clip_timestamp:%Y-%m-%d %H:%M}")
            return
        # shortcut: reads every earlier hour, fine for a year or so. After that, save the rule's state too
        clips = db.execute("SELECT machine_id, clip_timestamp, score FROM clips WHERE machine_id = ANY(%s)", (sisters,)).fetchall()
        decided = db.execute("SELECT max(clip_timestamp) FROM decisions WHERE machine_id = ANY(%s)", (sisters,)).fetchone()[0]
        rows = decide(kind, clips, decided)
        if rows:
            db.cursor().executemany(
                "INSERT INTO decisions (machine_id, clip_timestamp, rule, level, alarm_limit, alarm) VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                rows,
            )
    for machine, hour, rule, level, _, alarm in rows:
        if alarm and rule == "peer check":
            print(f"{hour:%Y-%m-%d %H:%M} ALARM {machine} ({level:.2f})")


def set_aside(db, bad_queue, message, error):
    """Keep a message we can't use, and why, so that it doesn't stop the good ones behind it."""
    problem = error.errors()[0]
    reason = " ".join([*map(str, problem["loc"]), problem["msg"]])
    bad_queue.produce(BAD, message.value(), message.key(), headers={"reason": reason}, on_delivery=raise_error)
    if bad_queue.flush(30):
        raise RuntimeError("Kafka didn't take the bad message")
    db.execute(
        "INSERT INTO bad_messages (kafka_partition, kafka_offset, reason) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
        (message.partition(), message.offset(), reason),
    )
    print(f"BAD MESSAGE {reason}")


def create_topics(kafka):
    topics = [NewTopic(CLIPS, num_partitions=len(SETTINGS)), NewTopic(BAD, num_partitions=1)]
    admin = AdminClient(kafka)  # needs a name: without one Python drops it before Kafka answers
    for created in admin.create_topics(topics).values():
        try:
            created.result()
        except KafkaException as e:
            if e.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
                raise


def main():
    kafka = {"bootstrap.servers": os.environ["KAFKA"]}
    create_topics(kafka)
    bad_queue = Producer(kafka)
    consumer = Consumer(
        kafka
        | {
            "group.id": "machinesense",
            # The same name after a restart, so Kafka doesn't wait for the dead worker to come back
            "group.instance.id": socket.gethostname(),
            "enable.auto.commit": False,
            "auto.offset.reset": "earliest",
        }
    )
    consumer.subscribe([CLIPS])
    # The address and password come from the PG... variables in docker-compose.yml
    with psycopg.connect(autocommit=True) as db:
        while True:
            ALIVE.touch()
            message = consumer.poll(1)
            if message is None:
                continue
            raise_error(message.error())
            try:
                clip = Clip.model_validate_json(message.value() or b"")
            except ValidationError as error:
                set_aside(db, bad_queue, message, error)
            else:
                save(db, clip)
            consumer.commit(message, asynchronous=False)


if __name__ == "__main__":
    main()

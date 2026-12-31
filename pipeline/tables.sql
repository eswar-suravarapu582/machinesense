-- Runs once, when the database starts for the first time

CREATE TABLE clips (
    machine_id     text             NOT NULL,
    clip_timestamp timestamptz      NOT NULL,
    score          double precision NOT NULL,
    saved_at       timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (machine_id, clip_timestamp)  -- a clip that comes twice is saved once
);

CREATE TABLE decisions (
    machine_id     text             NOT NULL,
    clip_timestamp timestamptz      NOT NULL,
    rule           text             NOT NULL,
    level          double precision,          -- empty if the machine was silent for five hours
    alarm_limit    double precision NOT NULL,
    alarm          boolean          NOT NULL,
    saved_at       timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (machine_id, clip_timestamp, rule)
);

-- The messages themselves are in the queue machinesense.dlq
CREATE TABLE bad_messages (
    kafka_partition integer     NOT NULL,
    kafka_offset    bigint      NOT NULL,
    reason          text        NOT NULL,
    saved_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (kafka_partition, kafka_offset)
);

-- The live screen can look at the tables and change nothing
CREATE ROLE screen LOGIN PASSWORD 'screen';
GRANT SELECT ON clips, decisions, bad_messages TO screen;

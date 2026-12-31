"""Check the live version: kill the worker three times and compare with the offline run.

Run from the repo folder with Docker Desktop open: python -m scripts.check_pipeline
It starts from zero, so it deletes everything the live version has saved.
"""

import csv
import io
import json
import os
import subprocess
import time

import numpy as np

from machinesense.alarms import RULES, smooth
from pipeline.consumer import score
from pipeline.producer import REPLAY, START, broken, message
from pipeline.schemas import BAD, CLIPS, SETTINGS
from scripts.run_experiment import RESULTS

COMPOSE = ["docker", "compose", "-f", str(RESULTS.parent / "pipeline/docker-compose.yml")]
KILL_AFTER = (400, 900, 1500)  # clips saved
HOUR_NUMBER = f"(extract(epoch FROM clip_timestamp - '{START.isoformat()}'::timestamptz) / 3600)::int"


def docker(*command, speed=1):
    done = subprocess.run([*COMPOSE, *command], capture_output=True, text=True, encoding="utf-8", env=os.environ | {"HOURS_PER_SECOND": str(speed)})
    if done.returncode:
        raise RuntimeError(f"{' '.join(command)}\n{done.stdout}{done.stderr}")
    return done.stdout


def ask(sql):
    """Return the rows of a query. Every value is text."""
    return list(csv.reader(io.StringIO(docker("exec", "-T", "database", "psql", "-U", "machinesense", "--csv", "-t", "-c", sql))))


def kafka(tool, *options):
    return docker("exec", "-T", "-e", "KAFKA_HEAP_OPTS=-Xmx128m", "kafka", f"/opt/kafka/bin/{tool}.sh", "--bootstrap-server", "localhost:9092", *options)


def wait_for(what, ready, seconds=120):
    end = time.time() + seconds
    while not ready():
        if time.time() > end:
            raise TimeoutError(f"Waited {seconds} seconds for {what}")
        time.sleep(0.3)


def saved_clips():
    return int(ask("SELECT count(*) FROM clips")[0][0])


def offline():
    """The experiment's way: all hours at once, without Kafka or a database."""
    scores, alarms = {}, set()
    with np.load(REPLAY) as replay:
        for kind, settings in SETTINGS.items():
            machines = list(settings["machines"])
            own = np.array([score(m, prints) for m, prints in zip(machines, replay[kind])])
            scores |= {(m, hour): value for m, row in zip(machines, own) for hour, value in enumerate(row)}
            for rule, limit in settings["limits"].items():
                on = RULES[rule](smooth(own), settings["sister_limit"]) > limit
                alarms |= {(machines[row], int(hour), rule) for row, hour in np.argwhere(on)}
    return scores, alarms


def compare(scores, alarms):
    """Stop if the tables hold anything else than the offline run."""
    clips = {(m, int(hour)): float(value) for m, hour, value in ask(f"SELECT machine_id, {HOUR_NUMBER}, score FROM clips")}
    decisions = {(m, int(hour), rule): alarm == "t" for m, hour, rule, alarm in ask(f"SELECT machine_id, {HOUR_NUMBER}, rule, alarm FROM decisions")}
    assert clips.keys() == scores.keys(), "clips are missing or extra"
    assert max(abs(clips[key] - scores[key]) for key in scores) < 1e-6, "the scores differ"
    assert len(decisions) == 2 * len(scores), "decisions are missing"
    assert {key for key, alarm in decisions.items() if alarm} == alarms, "the alarms differ"


def everything():
    return [ask(f"SELECT * FROM {table} ORDER BY 1, 2") for table in ("clips", "decisions", "bad_messages")]


def main():
    scores, alarms = offline()

    docker("down", "-v")
    docker("up", "-d", "--build", speed=8)
    for clips in KILL_AFTER:
        wait_for(f"{clips} clips", lambda: saved_clips() >= clips)
        # No goodbye: the process is gone at once, and Docker has to notice and start it again
        docker("exec", "-T", "worker", "sh", "-c", "kill -9 -1")
    wait_for("the last clip", lambda: saved_clips() == len(scores))
    compare(scores, alarms)
    restarts = int(subprocess.check_output(["docker", "inspect", "-f", "{{.RestartCount}}", "machinesense-worker-1"], text=True))
    assert restarts == len(KILL_AFTER)
    # Killed after saving a clip and before telling Kafka, so the clip came twice
    twice = docker("logs", "worker").count("SEEN BEFORE")
    pause = float(ask("SELECT extract(epoch FROM max(gap)) FROM (SELECT saved_at - lag(saved_at) OVER (ORDER BY saved_at) AS gap FROM clips) AS gaps")[0][0])
    print(f"Killed {restarts} times: all {len(scores)} clips and {len(alarms)} alarms are right. {twice} came twice. Longest pause {pause:.1f} s")

    with np.load(REPLAY) as replay:
        first = replay["pump"][0]
    sent = {bad[hour] for hour in range(len(first)) if hour in (bad := broken(message("pump/id_00", hour, first[hour])))}
    queue = kafka("kafka-console-consumer", "--topic", BAD, "--from-beginning", "--timeout-ms", "5000").encode().splitlines()
    assert set(queue) == sent, "the bad-message queue holds something else"
    assert len(ask("SELECT * FROM bad_messages")) == len(sent)
    print(f"The bad-message queue holds the {len(sent)} broken messages and nothing else")

    usage = subprocess.check_output(["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}"], text=True)
    before = everything()
    docker("stop", "worker")
    rewind = ["--group", "machinesense", "--topic", CLIPS, "--reset-offsets", "--to-earliest", "--execute"]
    # Kafka refuses until it has noticed that the worker left, which takes it 45 seconds
    wait_for("the rewind", lambda: "inactive" not in kafka("kafka-consumer-groups", *rewind))
    docker("start", "worker")
    lag = lambda: [line.split()[5] for line in kafka("kafka-consumer-groups", "--describe", "--group", "machinesense").splitlines() if CLIPS in line]
    wait_for("every message to arrive again", lambda: set(lag()) == {"0"})
    assert everything() == before, "a repeated message changed something"
    print("Every message came twice, and nothing in the tables changed")

    docker("down", "-v")
    docker("up", "-d", speed=1000)
    wait_for("the last clip", lambda: saved_clips() == len(scores))
    compare(scores, alarms)
    seconds = float(ask("SELECT extract(epoch FROM max(saved_at) - min(saved_at)) FROM clips")[0][0])
    print(f"Without waiting between the hours: {len(scores) / seconds:.0f} clips a second")
    print(usage)

    result = {
        "clips": len(scores),
        "alarm_hours": {rule: sum(r == rule for *_, r in alarms) for rule in ("fixed", "peer check")},
        "kills": restarts,
        "came_twice": twice,
        "longest_pause_seconds": round(pause, 1),
        "bad_messages": len(sent),
        "clips_per_second": round(len(scores) / seconds),
        "memory": dict(line.removeprefix("machinesense-").split(" / ")[0].split(" ", 1) for line in usage.splitlines() if line.startswith("machinesense-")),
    }
    (RESULTS / "tables/pipeline_check.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

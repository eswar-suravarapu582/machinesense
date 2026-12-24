# MachineSense

A worn bearing usually sounds wrong before it fails. MachineSense listens to a machine, compares it with recordings of the same machine running normally, and raises an alarm when the sound drifts too far from them. It trains on normal recordings only, because faulty ones are rare in a real factory.

I'm building this as a final-year project. It covers four kinds of factory machine: pumps, valves, slide rails and industrial fans. The first detector works, and its results are below. The peer check, which is the main idea, comes later.

## The question

Detectors like this give false alarms when the surroundings change. If a noisy compressor starts up next to a healthy pump, the pump's recording changes too. Letting the alarm limit adapt helps with that, but a limit that adapts to everything can also get used to a slowly growing fault and miss it.

My idea is to check the sister machines before adapting. If the other pumps changed at the same time, the cause is probably the room, and the limit can move. If only one pump changed, the limit stays where it is and the alarm goes off.

I'll test this against a fixed limit, one that always adapts and one that adapts after a delay, counting false alarms, missed faults and how long each one takes to notice a fault. The dataset has no real timeline, so the gradual changes will be simulated.

## Results so far

The first detector turns each clip into 128 numbers, one loudness per tone band, and measures the distance to the closest normal clip. Pumps and fans run steadily, so it uses the average loudness. Slide rails and valves move in bursts, so it uses their loud moments (the 95th percentile).

These are average AUCs over four machines of each kind, where 50% is guessing and 100% is perfect:

| Machine | All test clips | Unseen half | Official DCASE baseline |
|---|---|---|---|
| Slide rails | 89.1% | 89.2% | 84.8% |
| Pumps | 85.2% | 84.8% | 72.9% |
| Fans | 79.3% | 77.3% | 65.8% |
| Valves | 75.9% | 74.9% | 66.3% |

I chose between the average and the loud moments by looking at half of the test clips, which the official baseline didn't do. The "unseen half" column covers only clips that played no part in that choice. All 16 machines are in [`nearest_neighbour_auc.csv`](results/tables/nearest_neighbour_auc.csv).

One clip takes about 8 ms from file to score on a single core of a Ryzen 7 6800H laptop with other programs open, using 164 MB of memory at most ([details](results/tables/nearest_neighbour_speed.json)).

## Data

The recordings are the pumps, valves, slide rails and fans from the [DCASE 2020 Task 2 development set](https://zenodo.org/records/3678171). There are four machines of each kind, 16 in total, in mono clips of about 10 seconds at 16 kHz. The training folder has only normal sounds; the test folder has both normal and faulty ones.

`python -m scripts.prepare_data` downloads them (about 4.4 GB), checks each file's MD5 and splits the clips. On Windows they go to `C:\data\machinesense`; set `MACHINESENSE_DATA` to use another folder.

| Group | Taken from | Used for |
|---|---|---|
| `train` | 60% of the normal training clips | Learning what normal sounds like |
| `limit` | 10% | Scaling the scores and setting the alarm limit |
| `timeline` | 30% | The simulated timeline |
| `tune` | Half of the test clips | Choosing settings |
| `report` | The other half | Final results only |

`splits_manifest.json` lists every clip with its group and SHA-256 hash, and a test checks that no recording is in two groups. The clip counts are in [`results/tables/clip_counts.csv`](results/tables/clip_counts.csv).

## Plan

- [x] Download, check and split the recordings
- [x] Simple detector: log-mel fingerprint and nearest neighbour
- [ ] Web demo in English and Japanese
- [ ] Autoencoder and a pretrained model (BEATs), compared with the [official baseline](https://dcase.community/challenge2020/task-unsupervised-detection-of-anomalous-sounds)
- [ ] Peer check against the other three alarm rules
- [ ] Live version with Kafka and PostgreSQL
- [ ] Paper

## Setup

Tested with Python 3.14 on Windows.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python -m scripts.prepare_data
python -m scripts.evaluate
pytest
```

## Folders

| Folder | Contents |
|---|---|
| `machinesense/` | The Python package |
| `scripts/` | `prepare_data`, `evaluate` and `benchmark` |
| `tests/` | Automatic checks |
| `data/` | The dataset on Linux and Mac, and computed features, all kept out of Git |
| `notebooks/` | Experiments, numbered in the order I ran them |
| `results/` | Tables and figures |
| `docs/papers/` | Notes on papers I've read |
| `pipeline/` | The live version |

## License

The code is under the [MIT License](LICENSE). The DCASE recordings have their own license, CC BY-NC-SA 4.0.

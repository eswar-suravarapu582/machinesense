# MachineSense

A worn bearing usually sounds wrong before it fails. MachineSense listens to a machine, compares it with recordings of the same machine running normally, and raises an alarm when the sound drifts too far from them. It trains on normal recordings only, because faulty ones are rare in a real factory.

I'm building this as a final-year project. It covers four kinds of factory machine: pumps, valves, slide rails and industrial fans. Nothing is trained yet, so there are no results to show.

## The question

Detectors like this give false alarms when the surroundings change. If a noisy compressor starts up next to a healthy pump, the pump's recording changes too. Letting the alarm limit adapt helps with that, but a limit that adapts to everything can also get used to a slowly growing fault and miss it.

My idea is to check the sister machines before adapting. If the other pumps changed at the same time, the cause is probably the room, and the limit can move. If only one pump changed, the limit stays where it is and the alarm goes off.

I'll test this against a fixed limit, one that always adapts and one that adapts after a delay, counting false alarms, missed faults and how long each one takes to notice a fault. The dataset has no real timeline, so the gradual changes will be simulated.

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
- [ ] Simple detector: average log-mel spectrum and nearest neighbour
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
pytest
```

## Folders

| Folder | Contents |
|---|---|
| `machinesense/` | The Python package |
| `scripts/` | Commands to run, starting with `prepare_data` |
| `tests/` | Automatic checks |
| `data/` | The dataset on Linux and Mac, and computed features, all kept out of Git |
| `notebooks/` | Experiments, numbered in the order I ran them |
| `results/` | Tables and figures |
| `docs/papers/` | Notes on papers I've read |
| `pipeline/` | The live version |

## License

The code is under the [MIT License](LICENSE). The DCASE recordings have their own license, CC BY-NC-SA 4.0.

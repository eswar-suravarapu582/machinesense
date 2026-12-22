# MachineSense

A worn bearing usually sounds wrong before it fails. MachineSense listens to a machine, compares it with recordings of the same machine running normally, and raises an alarm when the sound drifts too far from them. It trains on normal recordings only, because faulty ones are rare in a real factory.

I'm building this as a final-year research project. The repo is set up, but nothing is trained yet, so there are no results to show.

## The question

Detectors like this give false alarms when the surroundings change. If someone starts a noisy pump next to a healthy fan, the fan's recording changes too. Letting the alarm limit adapt helps with that, but a limit that adapts to everything can also get used to a slowly growing fault and miss it.

My idea is to check the other machines before adapting. If most of the fans changed at the same time, the cause is probably the room, and the limit can move. If only one fan changed, the limit stays where it is and the alarm goes off.

I'll test this against a fixed limit and a limit that always adapts, counting false alarms, missed faults and how long each one takes to notice a fault. The dataset has no real timeline, so the gradual changes will be simulated.

## Data

I'm using the fan recordings from the [DCASE 2020 Task 2 development set](https://zenodo.org/records/3678171). They cover four fans (IDs 00, 02, 04 and 06) in mono clips of about 10 seconds at 16 kHz. The training folder has only normal sounds; the test folder has both normal and faulty ones.

Download `dev_data_fan.zip` (1.4 GB) and unzip it into `data/raw/`. Git ignores that folder, so the audio never ends up in the repo.

## Plan

- [ ] Explore the recordings
- [ ] Simple detector: average log-mel spectrum and nearest neighbour
- [ ] Autoencoder, compared with the [official baseline](https://dcase.community/challenge2020/task-unsupervised-detection-of-anomalous-sounds) (average AUC of 65.83% on fans)
- [ ] Pretrained audio model (PANNs) with nearest neighbour
- [ ] Peer check against the fixed and always-adapting limits
- [ ] Live version with Kafka, Spark and Grafana
- [ ] Paper

## Setup

Tested with Python 3.14 on Windows.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Folders

| Folder | Contents |
|---|---|
| `data/` | The dataset (`raw/`) and features computed from it (`processed/`), both kept out of Git |
| `notebooks/` | Experiments, numbered in the order I ran them |
| `src/` | Code shared between notebooks |
| `results/` | Tables and figures |
| `docs/papers/` | Notes on papers I've read |
| `pipeline/` | The live version |

## License

The code is under the [MIT License](LICENSE). The DCASE recordings have their own license, CC BY-NC-SA 4.0.

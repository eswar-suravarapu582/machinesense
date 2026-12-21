# MachineSense

Unsupervised anomaly detection on industrial machine sounds, with a peer-machine check that decides when the alarm limit may adapt.

> Work in progress. Results will be added as each phase is finished.

## The idea

A detector learns what a healthy machine sounds like and raises an alarm when a new sound is too different.
The problem: sounds also change when the surroundings change (noise, temperature), which causes false alarms.

MachineSense compares each machine with its peers:

- Only one machine changed: probably a fault, so raise the alarm.
- Most machines changed together: probably the surroundings, so adjust the alarm limit.

## Dataset

DCASE 2020 Task 2 development set, fan only (`dev_data_fan.zip`, 1.4 GB, 4 fans: IDs 00, 02, 04, 06).
Download: https://zenodo.org/records/3678171 and unzip into `data/raw/`.
License: CC BY-NC-SA 4.0. The data is not stored in this repo.

## Folders

| Folder | What goes in it |
|---|---|
| `data/raw/` | Downloaded dataset (not uploaded to GitHub) |
| `data/processed/` | Saved fingerprints and spectrograms (not uploaded) |
| `notebooks/` | One notebook per phase, e.g. `03_explore_data.ipynb` |
| `src/` | Reusable Python code, once a notebook step is used more than once |
| `results/tables/` | Result tables (CSV) |
| `results/figures/` | Graphs |
| `docs/papers/` | Notes on related papers |
| `pipeline/` | Live streaming system: Kafka, Spark, Grafana (Phase 8) |

## Roadmap

- [ ] Phase 0: Setup
- [ ] Phase 1: Python basics (NumPy, Pandas, Matplotlib)
- [ ] Phase 2: Understand sound (librosa, log-mel spectrograms)
- [ ] Phase 3: Get and explore the data
- [ ] Phase 4: Simple detector (average log-mel + nearest neighbour, AUC)
- [ ] Phase 5: Autoencoder baseline (target: fan AUC about 65.83%)
- [ ] Phase 6: Pretrained model (PANNs) + nearest neighbour
- [ ] Phase 7: Peer-check alarm limit vs fixed and always-adapt limits (simulated)
- [ ] Phase 8: Live pipeline
- [ ] Phase 9: Write-up

## Setup

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

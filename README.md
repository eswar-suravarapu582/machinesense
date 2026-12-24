# MachineSense

A worn bearing usually sounds wrong before it fails. MachineSense listens to a machine, compares it with recordings of the same machine running normally, and raises an alarm when the sound drifts too far from them. It trains on normal recordings only, because faulty ones are rare in a real factory.

I'm building this as a final-year project. It covers four kinds of factory machine: pumps, valves, slide rails and industrial fans. The first detector works, and its results are below. The peer check, which is the main idea, comes later.

## The question

Detectors like this give false alarms when the surroundings change. If a noisy compressor starts up next to a healthy pump, the pump's recording changes too. Letting the alarm limit adapt helps with that, but a limit that adapts to everything can also get used to a slowly growing fault and miss it.

My idea is to check the sister machines before adapting. If the other pumps changed at the same time, the cause is probably the room, and the limit can move. If only one pump changed, the limit stays where it is and the alarm goes off.

I'll test this against a fixed limit, one that always adapts and one that adapts after a delay, counting false alarms, missed faults and how long each one takes to notice a fault. The dataset has no real timeline, so the gradual changes will be simulated.

## Results so far

The first detector turns each clip into 128 numbers, one loudness per tone band, and measures the distance to the closest normal clip. Pumps and fans run steadily, so it uses the average loudness. Slide rails and valves move in bursts, so it uses their loud moments (the 95th percentile). It also allows for bands that normally vary a lot, and for normal sounds that are rare.

These are average AUCs over four machines of each kind, where 50% is guessing and 100% is perfect:

| Machine | All test clips | Report half | Official DCASE baseline |
|---|---|---|---|
| Slide rails | 91.2% | 90.4% | 84.8% |
| Fans | 88.6% | 86.6% | 65.8% |
| Pumps | 87.1% | 86.9% | 72.9% |
| Valves | 80.1% | 79.2% | 66.3% |

I chose the settings by comparing scores on half of the test clips, which the official baseline didn't do. The "report half" column covers only the other half. All 16 machines are in [`nearest_neighbour_auc.csv`](results/tables/nearest_neighbour_auc.csv).

A good AUC doesn't mean the alarm catches everything. With the limit set so that about 5% of normal clips cross it, this is what happens on the report half:

| Machine | Faults caught | False alarms |
|---|---|---|
| Slide rails | 76% | 11% |
| Fans | 56% | 7% |
| Pumps | 43% | 6% |
| Valves | 30% | 7% |

So it still misses most valve faults. The next detectors have to improve on that ([all machines](results/tables/alarm_limit_check.csv)).

One clip takes about 4 ms from file to score on a single core of a Ryzen 7 6800H laptop, and up to twice that when the laptop is busy. It uses 166 MB of memory at most ([details](results/tables/nearest_neighbour_speed.json)).

## Web demo

**Try it: [English](https://eswar-suravarapu582.github.io/machinesense/?lang=en) or [日本語](https://eswar-suravarapu582.github.io/machinesense/?lang=ja).**

[![A black steel plate where gold sand forms a broken pattern, next to the question "Does this machine sound healthy?" and the answer "Unusual"](site/share.png)](https://eswar-suravarapu582.github.io/machinesense/)

Pick one of the 16 machines and play it a sample, or upload your own file. It shows the verdict, the tones that changed, what to check first, and an incident report as PDF and CSV. The detector runs in the browser, so uploads stay on the visitor's device. To run it yourself, start this and go to http://localhost:8600:

```powershell
python -m http.server 8600 --directory site
```

There is also a [plainer version in Python](https://machinesense.streamlit.app/), made with Streamlit. If it has gone to sleep, press the button to wake it, or run it yourself:

```powershell
streamlit run app.py
```

A test checks that the browser version and the Python version give the same scores on all 32 samples.

The website shows each result as sand on a vibrating steel plate, drawn with WebGL 2 and no libraries. A machine's usual sound makes a symmetrical crest, and the further a recording is from normal, the more the crest breaks. The drawing rule is in [site/pattern.js](site/pattern.js). It is a picture of the result, and nobody filmed a real plate.

Both work without the dataset, because the `demo/` and `site/` folders have everything they need. The samples were picked at random, so the detector gets some of them wrong, and the page says so when it does. The detector knows only these 16 machines and will probably call any other machine unusual.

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
- [x] Web demo in English and Japanese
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
| `scripts/` | `prepare_data`, `evaluate`, `benchmark`, `build_demo`, `build_site` and `build_fonts` |
| `demo/` | Sample clips, fingerprints and alarm limits for the web demo |
| `site/` | The website, with the detector rewritten in JavaScript |
| `tests/` | Automatic checks |
| `data/` | The dataset on Linux and Mac, and computed features, all kept out of Git |
| `notebooks/` | Experiments, numbered in the order I ran them |
| `results/` | Tables and figures |
| `docs/papers/` | Notes on papers I've read |
| `pipeline/` | The live version |

## License

The code is under the [MIT License](LICENSE). The DCASE recordings have their own license, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). It also covers the `demo/` and `site/data/` folders, which hold 32 of the recordings, converted to FLAC, and fingerprints made from the others. The fonts in `site/fonts/` are under the [SIL Open Font License](site/fonts/OFL.txt).

# MachineSense

**Try it in your browser: [English](https://eswar-suravarapu582.github.io/machinesense/?lang=en) or [日本語](https://eswar-suravarapu582.github.io/machinesense/?lang=ja).**

A worn bearing usually sounds wrong before it fails. MachineSense listens to a machine, compares it with recordings of the same machine running normally, and raises an alarm when the sound drifts too far from them. It trains on normal recordings only, because faulty ones are rare in a real factory.

I'm building this as a final-year project. It covers four kinds of factory machine: pumps, valves, slide rails and industrial fans. Three detectors work, and their results are below. The peer check, which is the main idea, comes later.

## The question

Detectors like this give false alarms when the surroundings change. If a noisy compressor starts up next to a healthy pump, the pump's recording changes too. Letting the alarm limit adapt helps with that, but a limit that adapts to everything can also get used to a slowly growing fault and miss it.

My idea is to check the sister machines before adapting. If the other pumps changed at the same time, the cause is probably the room, and the limit can move. If only one pump changed, the limit stays where it is and the alarm goes off.

Comparing a machine with others like it isn't new. It has been done with motors, buses and district heating. I haven't found a paper that uses the other machines to decide when an alarm limit may move, or one that does it with sound ([notes](docs/papers/sister-machines.md)).

I'll test this against a fixed limit, one that always adapts and one that adapts after a delay, counting false alarms, missed faults and how long each one takes to notice a fault. The dataset has no real timeline, so the gradual changes will be simulated.

## Results so far

I compared three detectors. All of them learn from normal recordings only.

- **Simple:** turns each clip into 128 numbers, one loudness per tone band, and measures the distance to the closest normal clip. Pumps and fans run steadily, so it uses the average loudness. Slide rails and valves move in bursts, so it uses their loud moments (the 95th percentile). It also allows for bands that normally vary a lot, and for normal sounds that are rare.
- **Autoencoder:** a small neural network that learns to compress normal sound and rebuild it. A clip it rebuilds badly counts as unusual. This is a copy of the official DCASE baseline, to check that my data and scoring work the same way.
- **BEATs:** Microsoft's audio model, already trained on about two million general clips. I don't train it further. It turns each clip into 6,144 numbers, and the simple detector's search for the closest normal clip does the rest.

The percentages are average AUCs over four machines of each kind, where 50% is guessing and 100% is perfect:

| | Simple | Autoencoder | BEATs | Official DCASE baseline |
|---|---|---|---|---|
| Slide rails | 91.2% | 87.0% | **94.5%** | 84.8% |
| Fans | **88.6%** | 65.9% | 84.1% | 65.8% |
| Pumps | 87.1% | 73.1% | **89.4%** | 72.9% |
| Valves | 80.1% | 67.1% | **87.7%** | 66.3% |
| Average | 86.8% | 73.3% | **88.9%** | 72.4% |
| Average, report half only | 85.8% | 71.7% | **88.2%** | |
| Time per clip, one processor core | 3.7 to 5.0 ms | 5.3 to 5.6 ms | 633 to 676 ms | |
| Time per clip, RTX 3050 | not needed | 4.8 to 5.5 ms | 34 ms | |
| Memory at most, on the processor | 166 MB | 723 MB | 1,403 MB | |

My autoencoder is within 2.3 points of the official one for every kind of machine, so my data and scoring match the official setup. I trained it once, and another random start could move its scores a little. BEATs is the best on slide rails, pumps and valves. The simple detector is still better on fans, and I don't know why yet.

The baseline is an easy target. It came 93rd of 117 entries in the [2020 challenge](https://dcase.community/challenge2020/task-unsupervised-detection-of-anomalous-sounds-results). On these same test clips the winner averaged 91.0%, and the best of the top ten reached 96.9%. BEATs, which came out two years later, gets 88.9% here. The baseline also learns one network for all four machines of a kind, while the simple detector and BEATs compare each machine only with its own recordings. The challenge allowed both, but part of the gain may come from that.

I chose the settings of the simple detector and BEATs by comparing scores on half of the test clips, which the official baseline didn't do. The "report half" row covers only the other half. All 16 machines are in the tables for the [simple detector](results/tables/nearest_neighbour_auc.csv), the [autoencoder](results/tables/autoencoder_auc.csv) and [BEATs](results/tables/beats_auc.csv).

A good AUC doesn't mean the alarm catches everything. With the limit set so that about 5% of normal clips cross it, this is what happens on the report half:

| Faults caught / false alarms | Simple | Autoencoder | BEATs |
|---|---|---|---|
| Slide rails | 76% / 11% | 45% / 10% | 73% / 9% |
| Fans | 56% / 7% | 12% / 10% | 37% / 5% |
| Pumps | 43% / 6% | 24% / 6% | 59% / 11% |
| Valves | 30% / 7% | 6% / 9% | 45% / 6% |

BEATs catches more valve faults than the simple detector but still misses over half. On pumps it also catches more, with about twice as many false alarms. The false alarms come out at 5% to 11% and not exactly 5%, probably in part because each limit is set from only 44 to 97 normal clips.

The times run from reading the file to getting the score, measured on a laptop with a Ryzen 7 6800H. They changed a little from run to run even when the laptop was quiet, so the table gives the range over [every run](results/tables/speed_runs.csv). BEATs takes roughly 150 times as long as the simple detector on one core. A machine sends a new 10-second clip every 10 seconds, so with half the time kept spare, one core can follow 6 or 7 machines with BEATs and the graphics card over 130. The website and the demo use the simple detector, because BEATs is also a 363 MB download.

## Web demo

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
- [x] Autoencoder and a pretrained model (BEATs), compared with the [official baseline](https://dcase.community/challenge2020/task-unsupervised-detection-of-anomalous-sounds)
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

The other two detectors need PyTorch. The commands above install the version for the processor. For an NVIDIA graphics card, run this before `pip install -r requirements-dev.txt`:

```powershell
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
```

Then download BEATs (363 MB) and score both. The computed features take up about 1.7 GB.

```powershell
python -m scripts.prepare_beats
python -m scripts.evaluate beats
python -m scripts.evaluate autoencoder
```

## Folders

| Folder | Contents |
|---|---|
| `machinesense/` | The Python package |
| `scripts/` | `prepare_data`, `prepare_beats`, `evaluate`, `benchmark`, `build_demo`, `build_site` and `build_fonts` |
| `demo/` | Sample clips, fingerprints and alarm limits for the web demo |
| `site/` | The website, with the detector rewritten in JavaScript |
| `tests/` | Automatic checks |
| `data/` | The dataset on Linux and Mac, and computed features, all kept out of Git |
| `results/` | Tables and figures |
| `docs/papers/` | Notes on related papers |
| `pipeline/` | Empty for now. The live version will go here |

## License

The code is under the [MIT License](LICENSE). The DCASE recordings have their own license, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). It also covers the `demo/` and `site/data/` folders, which hold 32 of the recordings, converted to FLAC, and fingerprints made from the others. BEATs is Microsoft's work ([paper](https://arxiv.org/abs/2212.09058)). Its code is under the [MIT License](https://github.com/microsoft/unilm/blob/master/LICENSE) and is downloaded, not copied into this repo. The fonts in `site/fonts/` are under the [SIL Open Font License](site/fonts/OFL.txt).

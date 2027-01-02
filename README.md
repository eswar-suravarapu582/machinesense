# MachineSense

**English** · [日本語](README.ja.md)

[![Tests](https://github.com/eswar-suravarapu582/machinesense/actions/workflows/tests.yml/badge.svg)](https://github.com/eswar-suravarapu582/machinesense/actions/workflows/tests.yml)

**[Try it in your browser](https://eswar-suravarapu582.github.io/machinesense/?lang=en)**

A worn bearing usually sounds wrong before it fails. MachineSense listens to a machine, compares it with recordings of the same machine running normally, and raises an alarm when the sound drifts too far from them. It trains on normal recordings only, because faulty ones are rare in a real factory.

I'm building this as a final-year project. It covers four kinds of factory machine: pumps, valves, slide rails and industrial fans. From a minute of sound, the simple detector catches 91% of the faults. Three detectors work, and I have tested the main idea, the peer check, on simulated days. In a noisy room it cut false alarms from 56% of the hours to 4%. Two simpler rules still find more of the faults that grow during the noise. A [live version](#live-version) runs the same rules on a stream of clips, with Kafka and PostgreSQL.

| If you have | Look at |
|---|---|
| One minute | [The website](https://eswar-suravarapu582.github.io/machinesense/?lang=en): play a machine, then try the peer check and the cost calculator |
| Five minutes | [Results](#results-so-far) and [whether the peer check works](#does-the-peer-check-work) |
| Ten minutes | [Design and test notes](docs/design.md), or the [log](docs/log.md) of what went wrong |
| A terminal open | [Live version](#live-version), which needs only Docker, or the full [setup](#setup) |

## The machines

These are small parts of a production line, but one that fails can stop all of it.

| Machine | What it does | If it fails |
|---|---|---|
| Pump | Moves water, coolant or oil through pipes | Cooling can stop, and machines overheat |
| Valve | Opens and closes to let liquid or air through | It leaks, or the pressure is wrong |
| Slide rail | Carries a platform back and forth along a straight track | Parts end up in the wrong place |
| Industrial fan | Keeps air moving to cool or ventilate the factory | Heat or fumes build up |

Researchers at Hitachi recorded them for the [MIMII dataset](https://arxiv.org/abs/1909.09347) and added background noise from real factories. The 2020 challenge also had a toy car and a toy conveyor, which I left out.

## The question

Detectors like this give false alarms when the surroundings change. If a noisy compressor starts up next to a healthy pump, the pump's recording changes too. Letting the alarm limit adapt helps with that, but a limit that adapts to everything can also get used to a slowly growing fault and miss it.

My idea is to check the sister machines before adapting. If the other pumps changed at the same time, the cause is probably the room, and the limit can move. If only one pump changed, the limit stays where it is and the alarm goes off.

Comparing a machine with others like it isn't new. It has been done with motors, buses, gas turbines and district heating. A paper from December 2026 also lets the group decide when to learn a new normal, but for computer users and with simulated data. I haven't found one that lets the group decide this for machine sound ([notes](docs/papers/sister-machines.md)).

I tested this against a fixed limit, one that always adapts, one that adapts after a delay, and two simpler ways to use the sister machines. The dataset has no real timeline, so the noise and the slow faults are simulated.

## Results so far

I compared three detectors. All of them learn from normal recordings only.

- **Simple:** turns each clip into 128 numbers, one loudness per tone band, and measures the distance to the closest normal clip. Pumps and fans run steadily, so it uses the average loudness. Slide rails and valves move in bursts, so it uses their loud moments: the 95th percentile for slide rails, and the 99th for valves, which only click. It also allows for bands that normally vary a lot, and for normal sounds that are rare.
- **Autoencoder:** a small neural network that learns to compress normal sound and rebuild it. A clip it rebuilds badly counts as unusual. This is a copy of the official DCASE baseline, to check that my data and scoring work the same way.
- **BEATs:** Microsoft's audio model, already trained on about two million general clips. I don't train it further. It turns each clip into 6,144 numbers, and the simple detector's search for the closest normal clip does the rest.

The percentages are average AUCs over four machines of each kind, where 50% is guessing and 100% is perfect:

| | Simple | Autoencoder | BEATs | Official DCASE baseline |
|---|---|---|---|---|
| Slide rails | 91.2% | 87.0% | **94.5%** | 84.8% |
| Fans | **88.6%** | 65.9% | 84.1% | 65.8% |
| Pumps | 87.1% | 73.1% | **89.4%** | 72.9% |
| Valves | **97.5%** | 67.1% | 87.7% | 66.3% |
| Average | **91.1%** | 73.3% | 88.9% | 72.4% |
| Average, report half only | **90.5%** | 71.7% | 88.2% | |
| Time per clip, one processor core | 3.7 to 5.0 ms | 5.3 to 5.6 ms | 633 to 676 ms | |
| Time per clip, RTX 3050 | not needed | 4.8 to 5.5 ms | 34 ms | |
| Memory at most, on the processor | 166 MB | 723 MB | 1,403 MB | |

My autoencoder is within 2.3 points of the official one for every kind of machine, so my data and scoring match the official setup. I trained it once, and another random start could move its scores a little. BEATs is the best on slide rails and pumps, and the simple detector on fans and valves. I don't know yet why it beats BEATs on fans.

The baseline is an easy target. It came 93rd of 117 entries in the [2020 challenge](https://dcase.community/challenge2020/task-unsupervised-detection-of-anomalous-sounds-results). On these same test clips the winner averaged 91.0%, and the best of the top ten reached 96.9%. The simple detector gets 91.1% here, and BEATs, which came out two years later, 88.9%. The baseline also learns one network for all four machines of a kind, while the simple detector and BEATs compare each machine only with its own recordings. The challenge allowed both, but part of the gain may come from that.

I chose the settings of the simple detector and BEATs by comparing scores on half of the test clips, which the official baseline didn't do. The "report half" row covers only the other half. All 16 machines are in the tables for the [simple detector](results/tables/nearest_neighbour_auc.csv), the [autoencoder](results/tables/autoencoder_auc.csv) and [BEATs](results/tables/beats_auc.csv).

A good AUC doesn't mean the alarm catches everything. With the limit set so that about 5% of normal clips cross it, this is what happens on the report half:

| Faults caught / false alarms | Simple | Autoencoder | BEATs |
|---|---|---|---|
| Slide rails | 76% / 11% | 45% / 10% | 73% / 9% |
| Fans | 56% / 7% | 12% / 10% | 37% / 5% |
| Pumps | 43% / 6% | 24% / 6% | 59% / 11% |
| Valves | 76% / 4% | 6% / 9% | 45% / 6% |

At first the simple detector used the 95th percentile for valves too, and caught only 30% of their faults. The clicks last only 0.3 to 0.5 seconds in a 10-second clip, and that percentile skips the loudest 0.5 seconds. The 99th skips only 0.1 seconds, so it hears the click and still ignores most short bangs, such as a dropped tool ([log](docs/log.md)). Pumps are now its weakest kind. BEATs catches more pump faults, with about twice as many false alarms. The false alarms come out at 4% to 11% and not exactly 5%, probably in part because each limit is set from only 44 to 97 normal clips.

The times run from reading the file to getting the score, measured on a laptop with a Ryzen 7 6800H. They changed a little from run to run even when the laptop was quiet, so the table gives the range over [every run](results/tables/speed_runs.csv). BEATs takes roughly 150 times as long as the simple detector on one core. A machine sends a new 10-second clip every 10 seconds, so with half the time kept spare, one core can follow 6 or 7 machines with BEATs and the graphics card over 130. The website and the demo use the simple detector, because BEATs is also a 363 MB download.

### A minute instead of 10 seconds

A factory microphone listens all day, so there is no need to decide after 10 seconds. The website gives the simple detector a minute: six recordings of the same machine, with their scores averaged.

| Faults caught / false alarms | 10 seconds | One minute |
|---|---|---|
| Slide rails | 76% / 11% | 99% / 13% |
| Fans | 56% / 7% | 80% / 3% |
| Pumps | 43% / 6% | 86% / 10% |
| Valves | 76% / 4% | 100% / 1% |
| All 16 machines | 63% / 7% | **91% / 7%** |

The one-minute numbers are averages over 2,000 random minutes for each machine, all from the report half. The minute has a stricter limit, which 2% of normal minutes from the `limit` group cross instead of 5%. I chose it on the tune half, because the usual limit gave false alarms on 6.8% of the normal minutes there. The [table](results/tables/minute_check.csv) has every machine and every length from 10 to 60 seconds, all with the stricter limit, so its 10-second rows are lower than the ones above.

What to keep in mind:

- The dataset has only 10-second recordings, so each minute is six separate ones put together. Neighbouring seconds of a real minute sound more alike, and that may make it harder.
- Two machines are still hard. It finds 39% of the faults on fan 00 and 51% on pump 02.
- Slide rail 06 gives the most false alarms, on 27% of its normal minutes.
- I had already used the report half to check the valve change, so this wasn't my first look at it.

## Does the peer check work?

It gives the fewest false alarms, but two simpler rules find more faults in noise. So it didn't meet every condition I had set.

I simulated five days in a factory with real recordings: four machines of the same kind, and one clip an hour from each. From hour 40 the room gets noisy, one machine slowly gets worse, or both. The simple detector scores every clip, and six rules decide when to raise the alarm. All of them are set to alarm in about 1% of the hours while the room is quiet.

| Rule | How it works | False alarms in noise | Slow faults still alarming at the end | Faults found in noise |
|---|---|---|---|---|
| Fixed limit | Never changes | 56.5% | 86.5% | 9.5% |
| Always adapts | Learns the last day as normal | 7.5% | 0.5% | 0% |
| Delayed | Learns the day before that as normal | 23.1% | 21.5% | 15.5% |
| Vote | The machine must be strange by itself and compared with its sisters | 8.9% | **87.0%** | **43.0%** |
| Subtract | Takes the sisters' score away from the machine's | 5.5% | 83.5% | 37.0% |
| Peer check | Learns a new normal only if the sisters changed too | **4.2%** | 85.5% | 26.0% |

These are averages of 200 runs, 50 for each kind of machine, with clips I had kept apart while choosing the rules. False alarms are the share of hours with one. A fault counts as found in noise only if the broken machine gives the alarm and its healthy sisters don't.

Before the test I wrote down what the peer check had to do: halve the false alarms of the fixed limit, keep its slow faults, and beat both vote and subtract. It did the first two, but it beat neither vote nor subtract. Subtract gives only 1.3 points more false alarms and finds 11 points more of the faults in noise. So it is the better choice, unless a false alarm costs far more than a missed fault.

The valves show why. In a noisy room the healthy valves cross their limit only now and then, and each time the peer check learns a new normal. If a fault has grown by then, it learns the broken sound as well. In 27 of the 50 valve runs it learned again that late, and only 3 of those faults still raised the alarm at the end. In the other 23 runs, 20 did. The next version should stop learning while a machine is stranger than its sisters. I need new recordings to test that, because I have already seen the results on these.

![Scores and alarms in four simulated runs, one for each kind of machine. After the noise starts, the fixed limit gives alarms on healthy machines most of the time, and the peer check almost never does.](results/figures/alarm_example.png)

This is the first run of each kind of machine, so I didn't pick the examples. The lines show the average score of the last five hours, which is what every rule looks at. A typical normal clip scores 0, and 1 normal clip in 20 goes above 1. The fixed limit gives alarms on the healthy machines too (orange). The peer check hardly does, but at the end it still alarms on only two of the four failing machines, the pump and the valve.

How strict the limit is also matters. If the peer check may give 7.9% false alarms in noise, it finds 40.5% of the faults there, close to vote, and notices slow faults after 21 hours instead of 24. It then alarms in 2.8% of the quiet hours instead of 1.0%. That comparison wasn't one of my conditions. The [graph](results/figures/alarm_limits.png) shows it for every rule.

What to keep in mind:

- The noise and the slow faults were mixed in by computer, and the four machines weren't recorded side by side. A real factory may behave differently.
- The valve part ran three times, because I improved the valve detector after the first run. In that first run no rule found more than 6% of the valve faults in noise, and the peer check did beat subtract. The other three kinds ran once.
- If two of the four machines fail together, the peer check alarms on 70% of them at the end, and the fixed limit on 86%.
- The runs use the same clips many times, so they aren't 200 separate tests.

The [table](results/tables/alarm_rules_final.csv) has every kind of machine and noise level. The [log](docs/log.md) has the conditions, the practice runs, the first results and what I tried.

### What it's worth in money

Fewer false alarms or more faults found: which is better depends on what each one costs. The [calculator on the website](https://eswar-suravarapu582.github.io/machinesense/?lang=en#money) works it out for your own numbers. Here are two examples for four machines, with a noisy room 30% of the time and ¥10 million for each missed fault:

| Cost in a year | ¥5,000 a check, two faults a year | ¥20,000 a check, one fault a year |
|---|---|---|
| No monitoring | ¥20.0 million | ¥10.0 million |
| Fixed limit | ¥13.3 million | ¥27.4 million |
| Vote | **¥7.4 million** | ¥11.2 million |
| Subtract | ¥7.8 million | ¥9.9 million |
| Peer check | ¥8.0 million | **¥9.5 million** |

So the peer check can be the cheapest when checks are expensive, and vote when missed faults matter more. If faults cost little enough, no alarm pays off. These are estimates from the 200 simulated runs. When two rules are less than 10% apart, the runs can't always show which one is cheaper. In the second example the peer check beats subtract by only 4%.

One visit is counted for each machine and 8-hour shift with a false alarm, because an alarm that stays on for hours brings one person, not several. The [table](results/tables/alarm_costs.csv) has the shares behind it. The example numbers are mine, except that a [survey by MISUMI](https://jp.misumi-ec.com/media/tech/5836/) (in Japanese) puts one stop caused by a missing spare part at about ¥11.5 million.

## Web demo

[![A black steel plate where gold sand forms a broken pattern, next to the question "Does this machine sound healthy?" and the answer "Unusual"](site/share.png)](https://eswar-suravarapu582.github.io/machinesense/)

Pick one of the 16 machines and play it a one-minute sample, or upload your own file. On the faulty samples the detector catches 14 of 16, and on the normal ones it gives one false alarm. It shows the verdict, the tones that changed, what to check first, and an incident report as PDF and CSV. The detector runs in the browser, so uploads stay on the visitor's device.

Further down you can play through five simulated days and switch between one machine alone and four machines together. The alarm rules run in the browser too. To run the website yourself, start this and go to http://localhost:8600:

```powershell
python -m http.server 8600 --directory site
```

[`app.py`](app.py) is an earlier version in Python, made with Streamlit. To run it:

```powershell
streamlit run app.py
```

Tests check that the browser version and the Python version give the same scores on all 32 samples and on uploads of different lengths, and the same alarms with all six rules.

The website shows each result as sand on a vibrating steel plate, drawn with WebGL 2 and no libraries. A machine's usual sound makes a symmetrical crest, and the further a recording is from normal, the more the crest breaks. The drawing rule is in [site/pattern.js](site/pattern.js). It is a picture of the result, and nobody filmed a real plate.

Both work without the dataset, because the `demo/` and `site/` folders have everything they need. The samples were picked at random and only once, so the detector gets some of them wrong, and the page says so when it does. The detector knows only these 16 machines and will probably call any other machine unusual.

## Live version

The experiment reads five saved days in one go. A factory sends its clips one by one, and computers crash. The live version does the same work with Kafka, PostgreSQL and Grafana, and it uses the same [`alarms.py`](machinesense/alarms.py) as the experiment.

![The live screen after five days. With the fixed limit almost every machine alarms once the noise starts. With the peer check there are only a few alarms, most of them on the pump and the valve that are breaking.](results/figures/live_screen.png)

With [Docker Desktop](https://www.docker.com/products/docker-desktop/) open, one command starts everything. It downloads about 1 GB the first time and doesn't need the dataset:

```powershell
docker compose -f pipeline/docker-compose.yml up --build
```

Docker Desktop may ask if it can share files from this folder. Choose Yes, because the start waits for your answer and the question can hide behind other windows.

Then open http://localhost:3000. The five days take two minutes. Ctrl+C stops it, and the same command with `down -v` instead of `up --build` deletes what it saved, so the next start plays the days again.

```mermaid
flowchart LR
    replay["Replay of<br/>16 machines"] -->|128 numbers per clip| kafka[("Kafka")]
    kafka --> worker["Worker: checks,<br/>scores, decides"]
    worker --> database[("PostgreSQL")]
    worker -->|broken messages| bad[("Bad-message queue")]
    database --> screen["Live screen<br/>(Grafana)"]
```

- Only the 128 numbers of the simple detector travel, about 1.6 KB per clip instead of 320 KB of sound.
- The worker checks every message. If one is broken, it goes to a separate queue with the reason, and the next ones carry on.
- An hour is decided when all four sister machines have sent their clip, or when the next hour begins.
- A clip and its decisions are saved together, and only then does Kafka hear that the message is done. After a crash the last message may come again, but the database takes each clip only once.

[`scripts/check_pipeline.py`](scripts/check_pipeline.py) tests this on the running system:

| Test | Result |
|---|---|
| Kill the worker three times while clips keep coming | All 1,920 clips and every alarm match the offline run. The longest pause was 1.7 seconds |
| Send every message a second time | Nothing in the tables changes |
| Send three broken messages | All three are in the bad-message queue, and nothing else is |
| Send the clips as fast as possible | 142 to 198 clips a second on my laptop with one worker, over four runs. While another program kept the processor busy, it was 61 |

All parts together used 580 to 910 MB of memory, depending on the run.

In this replay the fixed limit gives 881 alarm hours and the peer check 101. Of those, 669 and 25 are false. The peer check pays for that with fewer hours of real alarm, 76 against 212. It alarms on the failing valve for 42 hours and on the failing pump for 27, but on the failing fan for only 6 and on the failing slide rail for one.

What it doesn't do:

- It plays saved clips and has no microphones. The noise and the faults are the simulated ones from the experiment.
- It runs one worker and one Kafka server on one computer. A factory would want copies of both.
- A machine that goes silent doesn't raise an alarm.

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

For the paper there are 12 more machines of the same four kinds ([training clips](https://zenodo.org/records/3727685), [test clips](https://zenodo.org/records/3841772)), and the factory noise published with [DCASE 2025](https://zenodo.org/records/15097779). `python -m scripts.prepare_paper_data` downloads them (about 3.5 GB) into their own folders. No result on this page uses them. They were kept for one final test, and its rules and result are in the [log](docs/log.md#the-final-test).

## Plan

- [x] Download, check and split the recordings
- [x] Simple detector: log-mel fingerprint and nearest neighbour
- [x] Web demo in English and Japanese
- [x] Autoencoder and a pretrained model (BEATs), compared with the [official baseline](https://dcase.community/challenge2020/task-unsupervised-detection-of-anomalous-sounds)
- [x] Peer check against five other alarm rules, on simulated days
- [x] Live version with Kafka and PostgreSQL
- [ ] Paper

## Setup

Tested with Python 3.14 on Windows. GitHub also runs the tests on Linux, without PyTorch.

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

The alarm test uses the simple detector and doesn't need PyTorch. The first command took about 8 minutes on my laptop, and the second one draws the graphs:

```powershell
python -m scripts.run_experiment final
python -m scripts.draw_figures
```

## Folders

| Folder | Contents |
|---|---|
| `machinesense/` | The Python package |
| `scripts/` | `prepare_data`, `prepare_paper_data`, `prepare_beats`, `evaluate`, `benchmark`, `run_experiment`, `choose_paper_rules`, `choose_asking`, `final_test`, `compare_alarms`, `draw_figures`, `check_minutes`, `build_demo`, `build_site`, `build_alarms`, `build_fonts`, `build_replay` and `check_pipeline` |
| `demo/` | Sample clips, fingerprints and alarm limits for the web demo |
| `site/` | The website, with the detector and the alarm rules rewritten in JavaScript |
| `tests/` | Automatic checks |
| `data/` | The dataset on Linux and Mac, and computed features, all kept out of Git |
| `results/` | Tables, graphs and the simulated days for the demo |
| `docs/` | Design and test notes, the log, notes on related papers and a one-page summary in Japanese |
| `pipeline/` | The live version: replay, worker, tables, live screen and Docker setup |

## License

The code is under the [MIT License](LICENSE). The DCASE recordings have their own license, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). It also covers the `demo/` and `site/data/` folders, which hold 192 of the recordings, converted to FLAC, and fingerprints made from the others, and `pipeline/replay.npz`, which holds more fingerprints. BEATs is Microsoft's work ([paper](https://arxiv.org/abs/2212.09058)). Its code is under the [MIT License](https://github.com/microsoft/unilm/blob/master/LICENSE) and is downloaded, not copied into this repo. The fonts in `site/fonts/` are under the [SIL Open Font License](site/fonts/OFL.txt).

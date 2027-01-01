# Design and test notes

Why the project is built this way, and which test would notice if a part broke. The story of how we got here is in the [log](log.md).

## How the parts fit

```mermaid
flowchart TB
    clips["Clips, 10 seconds each"] --> features["features.py<br/>128 numbers"]
    features --> detector["detectors.py<br/>distance to the closest normal clip"]
    detector --> alarms["alarms.py<br/>six alarm rules"]
    alarms --> experiment["Experiment<br/>simulated days"]
    alarms --> live["Live version<br/>Kafka and PostgreSQL"]
    alarms -. rewritten in JavaScript .-> site["Website"]
    detector -. rewritten in JavaScript .-> site
```

The experiment and the live version import the same `alarms.py`. The website can't, so it has its own copy in JavaScript, and tests compare the two.

## Choices

| Choice | Why | What it costs |
|---|---|---|
| Learn from normal sounds only | A factory has few recordings of faults, and the next fault may be a new one | It can say that something changed, but not what broke |
| Closest normal clip, no neural network | It needs about 4 to 5 ms on one processor core. BEATs needs over 600 ms and scores lower on average | BEATs is better on pumps and slide rails |
| Average loudness for pumps and fans, a high percentile for slide rails and valves | Pumps and fans run steadily. A valve clicks for less than half a second, and an average hides that | One more setting for each kind of machine |
| 99th percentile for valves, not the loudest moment | One dropped tool would set off the loudest moment | It caught 76% of the valve faults, and the loudest moment 85% |
| One minute on the website, averaged | It catches 91% of the faults. Ten seconds catch 63% | The answer comes later, and the minute is six separate recordings |
| Four sister machines, and the middle of three scores | One broken sister can't pull the middle far | Two failing machines hide each other more often |
| A rule may use only this hour and earlier ones | A factory doesn't know the future | None |
| Kafka hears "done" only after the database has saved | After a crash a clip may come twice, but none is lost | The table must refuse the second copy, and its key does |
| Detector and rules run in the visitor's browser | Uploads stay on the device, and no server can go to sleep | Two versions of the same maths |
| A false alarm is counted once per 8-hour shift in the cost calculator | An alarm that stays on for five hours brings one visit, not five | One shift may need two visits |

## Keeping the test honest

- Each recording belongs to one group: `train`, `limit`, `timeline`, `tune` or `report`. Settings were chosen on `tune`, and the numbers for caught faults and false alarms come from `report`. The main AUC table uses all test clips, like the official baseline, and the README gives the `report` half next to it.
- The conditions for the alarm rules were written in the log before the results. Our rule failed one of them, and the README says so.
- The website's samples were drawn once with a fixed seed and stay as they are, wrong answers included.
- The valve detector was improved after its first results. The README and the log say which numbers that touches.

## What the tests protect

| If this breaks | This test fails |
|---|---|
| A recording ends up in two groups | `test_data.py`: `test_real_split` |
| The simulated days use clips the detector learned from | `test_timeline.py`: `test_a_simulated_day_never_uses_clips_the_detector_learned` |
| A valve click gets lost, or a short bang sets off the alarm | `test_detector.py`: `test_a_valve_hears_a_click_but_not_a_short_bang` |
| A rule looks into the future | `test_alarms.py`: `test_never_uses_the_future`, for every rule |
| A rule fails when a machine sends nothing | `test_alarms.py`: `test_only_the_missing_hours_stay_missing`, for every rule |
| A rule that alarms on every machine gets credit for finding the fault | `test_experiment.py`: `test_an_alarm_on_every_machine_finds_nothing` |
| The live version decides something else than the experiment | `test_pipeline.py`: `test_deciding_clip_by_clip_gives_the_alarms_of_the_whole_run` |
| A broken message gets into the database | `test_pipeline.py`: `test_a_wrong_message_is_refused` |
| Website and Python give different scores | `test_site.py`: `test_website_and_python_give_the_same_answers` |
| Website and Python give different alarms or costs | `test_site.py`: `test_website_and_python_give_the_same_alarms` |
| A letter is missing from the website's fonts | `test_site.py`: `test_the_website_fonts_have_every_letter_it_uses` |
| A text exists in only one language | `test_site.py`: `test_every_text_on_the_website_has_japanese`, and `test_app.py`: `test_every_text_has_both_languages` for the Python version |

GitHub runs the tests at every push. It doesn't have PyTorch, so the tests of the two neural networks are skipped there. Before a result changes, they have to pass on a computer that has it.

Two checks run by hand. `python -m scripts.check_pipeline` kills the worker of the live version three times and compares the database with the experiment. `python -m scripts.build_alarms` works out the published alarm table again and stops if a number differs.

## Known limits

- Real factory noise may behave differently from noise mixed in by a computer.
- The detector knows 16 machines. A new machine needs its own normal recordings first.
- One worker reads every earlier hour of its four machines for each decision. That is fine for about a year.
- A machine that goes silent raises no alarm.

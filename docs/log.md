# Problem log

What went wrong or changed, why, and what we did about it. Newest at the bottom.

## Step 1: data

**The first plan covered fans only.** The project is about factory machines, so it now covers all four industrial types in the dataset. The code is the same; only the list of folders grew.

**The test folder was too small for the timeline.** It has exactly 100 normal clips per machine, and the timeline needs more than that, with one clip standing for one hour. We keep back 30% of the normal training clips for it, and another 10% to set the alarm limit.

**OneDrive would have synced the dataset.** The project folder is inside OneDrive, so the recordings and the Python environment live in `C:\data` instead.

**A slow connection made the download fragile.** At under 2 MB per second the four files take most of an hour, and a dropped connection meant starting again. The script now continues from where it stopped and refuses a file whose MD5 is wrong.

**Some machines have far fewer recordings.** Slide rails 04 and 06 have 434 normal training clips each, while slide rail 00 has 968. That leaves 130 timeline clips for the two smaller ones, so the slide rail timeline can be at most 130 hours unless clips repeat. To settle in step 5.

## Step 2: simple detector

**Valves scored 55.7%, close to guessing.** The fingerprint averages 10 seconds of sound, but a valve only clicks for a moment, so the click disappears in the average. We tested this on the `tune` clips by keeping the loud moments (the 95th percentile of each tone band) in place of the average:

| Average AUC on `tune` clips | Average | Loud moments |
|---|---|---|
| Fans | 80.1% | 73.9% |
| Pumps | 84.6% | 82.2% |
| Slide rails | 75.0% | 88.6% |
| Valves | 54.6% | 77.0% |

Machines that run steadily do better with the average, and machines that move in bursts do better with the loud moments.

Our first idea was to give the detector both. On the same clips that averaged 78.9% over the four types, worse than the loud moments alone (80.4%). Using the average for pumps and fans and the loud moments for slide rails and valves gave 82.6%, so we kept that. On the `report` clips, which we hadn't looked at, valves score 74.9% and slide rails 89.2%.

**Was it only hearing that faulty machines are louder?** No. Using loudness alone gives 49% to 65%, and removing loudness changes the scores by less than 3 points. With shuffled labels the scores fall to between 48% and 55%, so the test itself isn't leaking the answers.

**The scoring got stuck.** One comparison ran for over five minutes when it should have taken half a minute. Eight worker processes had each started 16 math threads on an 8-core processor, so they mostly waited for each other. Each worker now uses one thread.

**The speed test gave two answers.** The first run measured 4.5 ms per clip and a later one 8.1 ms. The new step adds only about 0.4 ms. Loading the file and computing the spectrogram had slowed down too, because the laptop was busier. We report the slower number. The comparison in step 4 needs all detectors timed in one session.

## Step 3: web demo

**A good AUC hid a weak alarm.** To show a verdict, the demo needs an alarm limit. With the limit set so that about 5% of normal clips cross it, the step 2 detector caught only 10% of valve faults and 24% of fan faults on the `report` clips. AUC looks at every possible limit, so it hadn't shown this.

A few normal clips are unusual themselves and push the limit up for everyone. We tried ten versions on the `tune` clips and kept the best one. It makes two changes:

1. Divide each tone band by how much it normally varies.
2. Divide the distance by how far the matched normal clip is from its own closest neighbour.

| On `tune` clips | AUC | Faults caught | False alarms |
|---|---|---|---|
| Step 2 detector | 82.6% | 36% | 6% |
| Both changes | 87.5% | 53% | 5% |

On the `report` clips, valves went from 10% to 30% and fans from 24% to 56%. We had already seen the old detector's `report` results by then. They told us there was a problem, but the choice between versions used only `tune`.

**Some samples show the detector failing.** It gets 10 of the 32 samples wrong. We picked them at random and kept them, and the page says when the verdict is wrong.

**The detector can't name the fault.** The dataset doesn't say what was wrong in each clip. The list of things to check comes from the MIMII paper's table of faults for each machine type, and the page says so.

**The Japanese report ran off the page.** The PDF library breaks lines at spaces, and Japanese has none. We now break them ourselves. The Japanese text still needs a check by a Japanese speaker.

**A small upload can be huge once opened.** Compressed audio can unpack to many times its size, so the demo reads only the first minute and refuses files over 10 MB.

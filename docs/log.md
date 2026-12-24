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

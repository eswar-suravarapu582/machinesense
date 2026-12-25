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

**The PDF link broke after a second click.** On the live site, pressing a report button reloaded the page, and the reload replaced the PDF with a new one. A PDF fetched a few seconds after the click could then be "not found". The report buttons no longer reload the page.

### The website

**The detector now runs in the browser.** The Streamlit page goes to sleep and looks like every other Streamlit page, so we built a website and rewrote the detector in JavaScript. A test runs both versions on the 32 samples, and the scores agree to within 0.1%.

**A red light said "0 dB louder".** The page averaged the change over 16 tone bands, and the quieter bands cancelled out the louder ones. It now reports the band that stands out most. For slide rail 06 that is 17 dB.

**The first view took 3.3 seconds on a phone.** We measured this with Lighthouse, which simulates a slow phone. The page was waiting for a 340 KB list of Japanese fonts. We now keep our own copies, cut down to the letters the site uses, and the first view takes 1.1 seconds. A test fails if a letter is missing.

**Our first fix for a freeze didn't help.** The page also stopped responding for about half a second while it scored a clip. We made the calculation three times faster, but the freeze stayed. A profile showed that drawing the picture took as long as the calculation. Both now run in a background worker, so scoring no longer freezes the page.

**The first design looked like slides.** It was a board of 16 lights above a stack of flat sections. We replaced it with one scene: sand on a steel plate, which gathers into a pattern as in Chladni's experiment. Our first drawing rule used every tone the same way, and a normal sound looked as random as a faulty one. Now the usual tones make only symmetrical shapes and the changes make only lopsided ones. The detector's score sets how far the pattern breaks, so a fault the detector misses still looks almost whole.

**Preparing the plate froze the page.** On a simulated slow phone the page was blocked for 870 ms, because it waited for the graphics card to compile the programs that move the sand. The page now shows its answer first and asks the graphics card without waiting. On the public site the blocked time now changes a lot between runs, from 40 to 810 ms, and Lighthouse gave speed scores from 78 to 100 for that phone in five runs. A computer gets 100. The old flat page scored 100 on both, so the 3D still costs something on slow phones.

**The whole page turned orange for a fault.** It was tiring to look at, and the colour hid the detail that mattered. We tried four other colour sets on the real page and chose black, gold and red, from maki-e lacquer. The background now stays the same, and red marks only what the detector finds unusual.

**The plate was missing in small windows.** We had checked a few common sizes. At ten sizes, short and half-width windows showed only the answer, and a laptop window cut off the row of machines. The plate now sits beside the answer whenever the window is wider than it is tall. On phones it stays at the top while the steps scroll under it.

## Step 4: better detectors

**BEATs gave no usable numbers at first.** We ran it in half precision, which is meant to be faster on a graphics card. Every number came out as NaN, starting from its first layer. A check stopped the run on the first recordings. Full precision works and was just as fast here, so we use that.

**The last layers of BEATs aren't the best ones.** It has 12 layers. On the `tune` clips we compared all of them, with three ways to squeeze 10 seconds into one set of numbers: the average, the loudest moment, and how much each number varies. Layer 6 did best overall, with the average for pumps and fans and the variation for slide rails and valves. It scored 89.6%, and the simple detector scored 87.7% on the same clips. Stopping at layer 6 also skips half of the work.

**BEATs is better for three types and worse for fans.** These are average AUCs on the `report` clips:

| | Simple | BEATs |
|---|---|---|
| Fans | 86.6% | 83.5% |
| Pumps | 86.9% | 89.6% |
| Slide rails | 90.4% | 92.5% |
| Valves | 79.2% | 87.3% |

At the alarm limit it catches 45% of valve faults, up from 30%, but only 37% of fan faults, down from 56%. We don't know yet why fans got worse. Fan 04 lost the most, from 89.1% to 80.4%, and fan 00 stayed about the same.

**Our autoencoder matches the official one.** We copied the DCASE baseline to check our own data and scoring. It scored 65.9% on fans, 73.1% on pumps, 87.0% on slide rails and 67.1% on valves, all within 2.3 points of the published numbers. Both other detectors beat it on every type.

**Beating the baseline isn't much to be proud of.** We first compared our scores only with the official baseline, which came 93rd of 117 entries in 2020. On the same test clips the winner averaged 91.0% over these four types, and the best of the top ten 96.9%. BEATs gets 88.9%, which is higher than 88 of the 115 entries that published these scores. The README now says this next to the table.

**It caught no faults at all on valve 02.** It gave no false alarms there either, which looked like a bug. The alarm limit comes from only 61 normal clips, and three of them scored so high that the limit ended up above every test clip. The faulty clips also scored almost the same as the normal ones. The score is an average over 10 seconds, so a short click may get lost in it. A limit set from so few clips is fragile, and step 5 has to deal with that.

**The first speed numbers were useless.** We took them while other programs were running, and BEATs needed 2.6 seconds per clip. Later we waited until the laptop was quiet and ran every test twice. BEATs now takes about 0.64 seconds on one core and 0.034 on the graphics card. Part of the gain comes from stopping at layer 6, and the rest is probably from the quiet laptop.

**The simple detector's time wouldn't settle.** Two runs on a quiet laptop gave 4.2 and 3.7 ms. We blamed the test for being too short, about two seconds, and timed everything for 30 seconds instead. The gap stayed: 4.3 and 3.7 ms. So that guess was wrong. Over seven runs it was between 3.7 and 5.0 ms, and we report the range. The laptop may be changing its processor speed by itself, but we haven't checked.

**The graphics card hardly helps the autoencoder.** It takes 5.3 to 5.6 ms per clip on the processor and 4.8 to 5.5 ms on the card. The simple detector already needs about 4 ms, mostly to read the file and measure the tones, and the autoencoder has to do that too. BEATs is a much bigger model, so for it the card is about 19 times faster.

## Before step 5: a small test of the sister-machine idea

We tested the idea early, before building it properly. The pass rules were written down first. Each of the four machine types got ten simulated timelines at each noise level, using the simple detector and only `tune` faults. The same noise was added to all four machines, and one machine slowly got worse. Every rule was set to alarm in about 1% of quiet hours.

| Average of the four types, medium noise (-5 dB) | False alarms in noise | Slow faults still alarming at the end | Faults caught during noise |
|---|---|---|---|
| Fixed limit | 62% | 70% | 92% |
| Always adapts | 7% | 0% | 0% |
| Delayed | 23% | 0% | 5% |
| Vote | 10% | 70% | 42% |
| Subtract | 7% | 62% | 25% |
| Sister machines control the limit | 4% | 70% | 22% |

**Passed:** in medium and loud noise, the sister machines were raised in 83% to 99.8% of the hours when a machine crossed its limit. The new rule cut false alarms by far more than half and kept the slow faults.

**Not passed everywhere:** the new rule had to beat both vote and subtract. It did in loud noise (0 dB). In medium noise it had fewer false alarms but caught fewer faults during the noise than vote. In quiet noise (-10 dB) the simpler rules were better.

**Limits of this test:** with 40 timelines per level, the fault percentages can be off by 10 points or more. The fixed limit looks good during noise only because it alarms most of the time. The delayed rule often did alarm at first and then went quiet, so step 5 should count first alarms too.

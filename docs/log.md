# Problem log

What went wrong or changed, why, and what we did about it. Newest at the bottom. On 2 January 2027, after the final test, we changed the layout of this log and some first sentences. The rules, dates and numbers are the same, and the older versions are in the Git history.

## Step 1: data

The first plan covered fans only. The project is about factory machines, so it now covers all four industrial types in the dataset. The code is the same; only the list of folders grew.

The test folder was too small for the timeline. It has exactly 100 normal clips per machine, and the timeline needs more than that, with one clip standing for one hour. We keep back 30% of the normal training clips for it, and another 10% to set the alarm limit.

OneDrive would have synced the dataset. The project folder is inside OneDrive, so the recordings and the Python environment live in `C:\data` instead.

A slow connection made the download fragile. At under 2 MB per second the four files take most of an hour, and a dropped connection meant starting again. The script now continues from where it stopped and refuses a file whose MD5 is wrong.

Some machines have far fewer recordings. Slide rails 04 and 06 have 434 normal training clips each, while slide rail 00 has 968. That leaves 130 timeline clips for the two smaller ones, so the slide rail timeline can be at most 130 hours unless clips repeat. To settle in step 5.

## Step 2: simple detector

Valves scored 55.7%, close to guessing. The fingerprint averages 10 seconds of sound, but a valve only clicks for a moment, so the click disappears in the average. We tested this on the `tune` clips by keeping the loud moments (the 95th percentile of each tone band) in place of the average:

| Average AUC on `tune` clips | Average | Loud moments |
|---|---|---|
| Fans | 80.1% | 73.9% |
| Pumps | 84.6% | 82.2% |
| Slide rails | 75.0% | 88.6% |
| Valves | 54.6% | 77.0% |

Machines that run steadily do better with the average, and machines that move in bursts do better with the loud moments.

Our first idea was to give the detector both. On the same clips that averaged 78.9% over the four types, worse than the loud moments alone (80.4%). Using the average for pumps and fans and the loud moments for slide rails and valves gave 82.6%, so we kept that. On the `report` clips, which we hadn't looked at, valves score 74.9% and slide rails 89.2%.

Was it only hearing that faulty machines are louder? No. Using loudness alone gives 49% to 65%, and removing loudness changes the scores by less than 3 points. With shuffled labels the scores fall to between 48% and 55%, so the test itself isn't leaking the answers.

The scoring got stuck. One comparison ran for over five minutes when it should have taken half a minute. Eight worker processes had each started 16 math threads on an 8-core processor, so they mostly waited for each other. Each worker now uses one thread.

The speed test gave two answers. The first run measured 4.5 ms per clip and a later one 8.1 ms. The new step adds only about 0.4 ms. Loading the file and computing the spectrogram had slowed down too, because the laptop was busier. We report the slower number. The comparison in step 4 needs all detectors timed in one session.

## Step 3: web demo

A good AUC hid a weak alarm. To show a verdict, the demo needs an alarm limit. With the limit set so that about 5% of normal clips cross it, the step 2 detector caught only 10% of valve faults and 24% of fan faults on the `report` clips. AUC looks at every possible limit, so it hadn't shown this.

A few normal clips are unusual themselves and push the limit up for everyone. We tried ten versions on the `tune` clips and kept the best one. It makes two changes:

1. Divide each tone band by how much it normally varies.
2. Divide the distance by how far the matched normal clip is from its own closest neighbour.

| On `tune` clips | AUC | Faults caught | False alarms |
|---|---|---|---|
| Step 2 detector | 82.6% | 36% | 6% |
| Both changes | 87.5% | 53% | 5% |

On the `report` clips, valves went from 10% to 30% and fans from 24% to 56%. We had already seen the old detector's `report` results by then. They told us there was a problem, but the choice between versions used only `tune`.

Some samples show the detector failing. It gets 10 of the 32 samples wrong. We picked them at random and kept them, and the page says when the verdict is wrong.

The detector can't name the fault. The dataset doesn't say what was wrong in each clip. The list of things to check comes from the MIMII paper's table of faults for each machine type, and the page says so.

The Japanese report ran off the page. The PDF library breaks lines at spaces, and Japanese has none. We now break them ourselves. The Japanese text still needs a check by a Japanese speaker.

A small upload can be huge once opened. Compressed audio can unpack to many times its size, so the demo reads only the first minute and refuses files over 10 MB.

The PDF link broke after a second click. On the live site, pressing a report button reloaded the page, and the reload replaced the PDF with a new one. A PDF fetched a few seconds after the click could then be "not found". The report buttons no longer reload the page.

### The website

The detector now runs in the browser. The Streamlit page goes to sleep and looks like every other Streamlit page, so we built a website and rewrote the detector in JavaScript. A test runs both versions on the 32 samples, and the scores agree to within 0.1%.

A red light said "0 dB louder". The page averaged the change over 16 tone bands, and the quieter bands cancelled out the louder ones. It now reports the band that stands out most. For slide rail 06 that is 17 dB.

The first view took 3.3 seconds on a phone. We measured this with Lighthouse, which simulates a slow phone. The page was waiting for a 340 KB list of Japanese fonts. We now keep our own copies, cut down to the letters the site uses, and the first view takes 1.1 seconds. A test fails if a letter is missing.

Our first fix for a freeze didn't help. The page also stopped responding for about half a second while it scored a clip. We made the calculation three times faster, but the freeze stayed. A profile showed that drawing the picture took as long as the calculation. Both now run in a background worker, so scoring no longer freezes the page.

The first design looked like slides. It was a board of 16 lights above a stack of flat sections. We replaced it with one scene: sand on a steel plate, which gathers into a pattern as in Chladni's experiment. Our first drawing rule used every tone the same way, and a normal sound looked as random as a faulty one. Now the usual tones make only symmetrical shapes and the changes make only lopsided ones. The detector's score sets how far the pattern breaks, so a fault the detector misses still looks almost whole.

Preparing the plate froze the page. On a simulated slow phone the page was blocked for 870 ms, because it waited for the graphics card to compile the programs that move the sand. The page now shows its answer first and asks the graphics card without waiting. On the public site the blocked time now changes a lot between runs, from 40 to 810 ms, and Lighthouse gave speed scores from 78 to 100 for that phone in five runs. A computer gets 100. The old flat page scored 100 on both, so the 3D still costs something on slow phones.

The whole page turned orange for a fault. It was tiring to look at, and the colour hid the detail that mattered. We tried four other colour sets on the real page and chose black, gold and red, from maki-e lacquer. The background now stays the same, and red marks only what the detector finds unusual.

The plate was missing in small windows. We had checked a few common sizes. At ten sizes, short and half-width windows showed only the answer, and a laptop window cut off the row of machines. The plate now sits beside the answer whenever the window is wider than it is tall. On phones it stays at the top while the steps scroll under it.

## Step 4: better detectors

BEATs gave no usable numbers at first. We ran it in half precision, which is meant to be faster on a graphics card. Every number came out as NaN, starting from its first layer. A check stopped the run on the first recordings. Full precision works and was just as fast here, so we use that.

The last layers of BEATs aren't the best ones. It has 12 layers. On the `tune` clips we compared all of them, with three ways to squeeze 10 seconds into one set of numbers: the average, the loudest moment, and how much each number varies. Layer 6 did best overall, with the average for pumps and fans and the variation for slide rails and valves. It scored 89.6%, and the simple detector scored 87.7% on the same clips. Stopping at layer 6 also skips half of the work.

BEATs is better for three types and worse for fans. These are average AUCs on the `report` clips:

| | Simple | BEATs |
|---|---|---|
| Fans | 86.6% | 83.5% |
| Pumps | 86.9% | 89.6% |
| Slide rails | 90.4% | 92.5% |
| Valves | 79.2% | 87.3% |

At the alarm limit it catches 45% of valve faults, up from 30%, but only 37% of fan faults, down from 56%. We don't know yet why fans got worse. Fan 04 lost the most, from 89.1% to 80.4%, and fan 00 stayed about the same.

Our autoencoder matches the official one. We copied the DCASE baseline to check our own data and scoring. It scored 65.9% on fans, 73.1% on pumps, 87.0% on slide rails and 67.1% on valves, all within 2.3 points of the published numbers. Both other detectors beat it on every type.

Beating the baseline isn't much to be proud of. We first compared our scores only with the official baseline, which came 93rd of 117 entries in 2020. On the same test clips the winner averaged 91.0% over these four types, and the best of the top ten 96.9%. BEATs gets 88.9%, which is higher than 88 of the 115 entries that published these scores. The README now says this next to the table.

It caught no faults at all on valve 02. It gave no false alarms there either, which looked like a bug. The alarm limit comes from only 61 normal clips, and three of them scored so high that the limit ended up above every test clip. The faulty clips also scored almost the same as the normal ones. The score is an average over 10 seconds, so a short click may get lost in it. A limit set from so few clips is fragile, and step 5 has to deal with that.

The first speed numbers were useless. We took them while other programs were running, and BEATs needed 2.6 seconds per clip. Later we waited until the laptop was quiet and ran every test twice. BEATs now takes about 0.64 seconds on one core and 0.034 on the graphics card. Part of the gain comes from stopping at layer 6, and the rest is probably from the quiet laptop.

The simple detector's time wouldn't settle. Two runs on a quiet laptop gave 4.2 and 3.7 ms. We blamed the test for being too short, about two seconds, and timed everything for 30 seconds instead. The gap stayed: 4.3 and 3.7 ms. So that guess was wrong. Over seven runs it was between 3.7 and 5.0 ms, and we report the range. The laptop may be changing its processor speed by itself, but we haven't checked.

The graphics card hardly helps the autoencoder. It takes 5.3 to 5.6 ms per clip on the processor and 4.8 to 5.5 ms on the card. The simple detector already needs about 4 ms, mostly to read the file and measure the tones, and the autoencoder has to do that too. BEATs is a much bigger model, so for it the card is about 19 times faster.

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

Passed: in medium and loud noise, the sister machines were raised in 83% to 99.8% of the hours when a machine crossed its limit. The new rule cut false alarms by far more than half and kept the slow faults.

Not passed everywhere: the new rule had to beat both vote and subtract. It did in loud noise (0 dB). In medium noise it had fewer false alarms but caught fewer faults during the noise than vote. In quiet noise (-10 dB) the simpler rules were better.

This test has its limits. With 40 timelines per level, the fault percentages can be off by 10 points or more. The fixed limit looks good during noise only because it alarms most of the time. The delayed rule often did alarm at first and then went quiet, so step 5 should count first alarms too.

## Step 5: the alarm rules

### How we will judge

Written on 25 December 2026, before any result.

- The normal `timeline` clips are cut into two halves. We choose how the rules work on the first half with `tune` faults. The final test uses the second half with `report` faults, and we run it once.
- Every rule gets its alarm limit from quiet days in the first half, set to alarm in 1% of the hours.
- The main test is medium noise (-5 dB). Loud (0 dB) and quiet noise (-10 dB) are reported too, whatever they show.
- A fault counts as found during noise only if the failing machine alarms in at least half of the last 20 hours and no healthy sister does. A rule that alarms on every machine gets no credit.
- For slow faults without noise we report the first alarm that lasts three hours, and whether it is still alarming at the end.

The sister-machine rule works if all three are true in the final test:

1. It gives at most half as many false alarms in noise as the fixed limit.
2. The share of slow faults still alarming at the end is at most 5 points below the fixed limit.
3. Against vote and against subtract, it is better on false alarms in noise or on faults found during noise, by more than chance, and not worse by more than 5 points on the other.

If it fails, we say so.

### Practice runs

Written on 31 December 2026, before the final test. Each kind of machine got 20 simulated runs on the first half, 80 in all. This is medium noise:

| | False alarms in noise | Hours to notice a slow fault | Slow faults still alarming at the end | Faults found during noise |
|---|---|---|---|---|
| Fixed limit | 58.7% | 27 | 77.5% | 3.8% |
| Always adapts | 7.1% | 65.5 | 0% | 0% |
| Delayed | 22.8% | 27 | 7.5% | 7.5% |
| Vote | 9.7% | 28 | 71.2% | 31.2% |
| Subtract | 6.5% | 30 | 65.0% | 23.8% |
| Peer check | 3.8% | 28 | 73.8% | 20.0% |

The peer check meets the first two conditions and beats subtract. It doesn't beat vote. It gives fewer false alarms in noise, but it also finds fewer of the faults that grow during the noise.

We tried to improve it and stopped. On this half we changed how long it learns and how long it waits before going back. We also let it use the sisters' present level, and let it learn how much the scores scatter. The last idea found a few more faults in noise, but no more than chance could explain with 80 runs. We kept the simplest version.

Moving the limit shows another side of it. Suppose the peer check may give about 10% false alarms in noise, like vote. It then notices slow faults after 18.5 hours instead of 28, and finds 29% of the faults in noise against 31%. The price is an alarm in about 5% of the quiet hours instead of 1%. This comparison wasn't one of our conditions, so it can't count as a pass. We note it here to see whether it comes back.

Valves are the weak spot. No rule finds more than 5% of the valve faults in noise. The detector has trouble with valves even in a quiet room.

Some noticed faults are luck. A healthy machine in a quiet room gives three alarm hours in a row about 9% of the time in 80 hours. All the rules have the same problem.

We expect the final test to look the same: the first two conditions pass, subtract is beaten, and vote isn't.

### Final test, 31 December 2026

We ran it once. We froze the code and everything written above, then used the second half of the normal clips and the `report` faults. Each kind of machine got 50 runs, 200 in all. Medium noise:

| | False alarms in noise | Hours to notice a slow fault | Slow faults still alarming at the end | Faults found during noise |
|---|---|---|---|---|
| Fixed limit | 60.8% | 27 | 77.5% | 4.5% |
| Always adapts | 7.9% | 63 | 0% | 0% |
| Delayed | 24.9% | 26 | 9.5% | 3.0% |
| Vote | 8.7% | 26.5 | 76.0% | 25.5% |
| Subtract | 5.6% | 28 | 69.5% | 18.0% |
| Peer check | 3.3% | 27 | 75.0% | 15.5% |

1. Passed. It gives 3.3% false alarms in noise, against 60.8% for the fixed limit.
2. Passed. 75.0% of the slow faults still alarm at the end, 2.5 points below the fixed limit.
3. Not passed. It beats subtract: 2.3 points fewer false alarms (95% range 1.4 to 3.1), and 2.5 points fewer faults found. That is inside the 5 we allowed, though the range goes from 8.5 fewer to 3.5 more. Against vote it gives 5.4 points fewer false alarms (4.4 to 6.4), but it finds 10 points fewer faults (3.5 to 16.5).

So the sister-machine rule didn't pass our own test, as we expected after the practice runs. All four kinds of machine show the same thing: fewer false alarms than vote, and fewer faults found in noise.

In loud noise (0 dB) the peer check gives 2.4% false alarms against 11.5% for vote, and finds 8.0% of the faults against 11.5%. In quiet noise (-10 dB) it has no advantage. The false alarms are about the same, 6.8% and 6.6%, and vote finds 44.0% of the faults against 31.5%.

What we saw when moving the limit came back. With about 9% false alarms in noise, the peer check notices slow faults after 20 hours and vote after 26.5. It finds 34.0% of the faults in noise, and vote 25.5%. In practice the two were about equal there. The price is an alarm in 3.8% of the quiet hours instead of 0.7%.

Most faults in noise are missed because the noise covers them. The scores are scaled for each machine: 0 is a typical normal clip, and 1 normal clip in 20 goes above 1. In the practice runs a grown fault raised the score by 0.65 to 1.5 in a quiet room, depending on the kind of machine, and only by 0.2 to 0.6 in a noisy one. Even with much looser limits, no rule found more than 37% of them. A detector that hears better in noise would help every rule.

Two machines failing at once is harder for the peer check. At the end it alarmed on 62.0% of them, against 76.2% for the fixed limit and 68.0% for vote.

The next idea needs new recordings. The curves suggest a looser limit that applies only while the room is noisy. We got the idea from the final results, so these clips can't test it any more.

These numbers come with a warning. The noise and the slow faults were mixed in by computer, and the four machines weren't recorded together. The 200 runs also use the same clips many times, so the real uncertainty is larger than the ranges above.

One check looked like a bug. Playing a saved run again gave slightly different scores. The number of processor threads changes the rounding, by about 0.000001. With one thread, as in the experiment, the scores are identical.

## Step 6: live version

The alarm rules now run on a stream of clips: Kafka brings them, a Python worker scores them and decides, PostgreSQL keeps the results and Grafana shows them. We left out Spark, because 16 machines with one clip an hour don't need it.

The replay is the first run of the final test, with noise from hour 40 and one failing machine of each kind. We play it again from the experiment's own code, and the script stops if the scores aren't the saved ones. No setting was changed for it.

When is an hour finished? The peer check needs all four sisters, but in a live stream one of them may be late or silent. The worker decides when all four have reported, or when the first clip of the next hour comes. A clip that arrives later is saved and doesn't change that decision.

A wrong clock could have switched the alarms off. A clip dated next year would have closed every hour until then, and all the real clips after it would have been late. The worker now refuses clips from the future.

The worker stopped as soon as it met the real Kafka. The tests had passed, because they used a stand-in. The object that creates the queues had no name in the code, so Python removed it before Kafka could answer. It has a name now.

It needed 12 processor cores for 17 clips a second. The library that finds the closest normal clip started 16 threads for every single clip, and they mostly waited for each other. With one thread the worker uses about a fifth of one core at 64 clips a second.

Kafka's health check could have used up its memory. The check starts a second Java program with the same memory settings as Kafka. It has its own small limit now.

The kill test passed. `scripts/check_pipeline.py` kills the worker three times while clips keep coming. All 1,920 clips and all 980 alarm hours (916 for the fixed limit, 64 for the peer check) match the offline run. The longest pause was 1.9 seconds. Then it rewinds Kafka, so every message comes a second time, and nothing in the tables changes.

The kills missed the dangerous moment. The dangerous moment is after saving a clip and before telling Kafka. It is so short that none of the three kills landed in it, so no clip came twice by itself. The rewind covers that case, because then every message comes again after its clip was saved.

In the replay, 916 alarm hours come from the fixed limit, and 682 of them are false. For the peer check it is 16 of 64. The fixed limit also has more hours of real alarm, 234 against 48. The failing slide rail gives only one with the peer check. That fits the final test of step 5: few false alarms, but many faults in noise are missed.

Two things are still open. A machine that goes silent raises no alarm, and the worker reads all earlier hours for each decision, which is fine for a year or so but not for ever.

## After step 6: valves again

The website showed 8 of 16 faults caught, and that looked bad. The number was right. From one 10-second clip the simple detector caught about half of the faults. Valves were the worst with 30%, so we started there.

We had been skipping the click. In step 2 we compared the average with the loud moments (the 95th percentile) and tried nothing louder. In a normal valve clip the clicks last 0.3 to 0.5 seconds in total, and the 95th percentile skips the loudest 0.5 seconds. The loudest moment (the 100th) looked like the answer, and we had already repeated everything below with it when we asked what a dropped tool would do. We added one short bang to normal clips, 0.05 seconds long and as loud as a click:

| Valves, percentile | AUC | Faults caught | False alarms | False alarms with a bang |
|---|---|---|---|---|
| 95th | 82.0% | 35% | 6% | 7% |
| 99th | 96.6% | 82% | 6% | 9% |
| 100th | 96.0% | 83% | 4% | 27% |

The first three columns come from the `tune` clips and the last one from normal clips of the practice half. The 99th percentile skips only the loudest 0.1 seconds, so it keeps the click and drops the bang. We took that one and ran everything again. A bang four times as loud still gives 10% to 23% false alarms, depending on its length (0.05 to 0.4 seconds).

On the `report` clips valves went from 30% to 76% caught, and their false alarms from 6.5% to 3.5%. The loudest moment had caught 85% there. We didn't go back to it, because the choice has to come from `tune` and the bang test.

We tried a few other things and left them. Slide rails do better with the 95th percentile, and fans gained little from other numbers. Pumps have room to grow: averaging three detectors caught 59.3% of their `tune` faults against 42.5%. That is a bigger change, so we left it for later.

Longer recordings came out strange. The website and the demo used up to the first minute of an upload, but the detector has only learned from 10-second clips. When we joined normal clips to 20 to 60 seconds, 42% to 50% of the slide rail recordings gave a false alarm, against 12.5% of the single clips. Valves had the same problem. Both now use the first 10 seconds.

Is it only hearing that broken valves are louder or quieter? Loudness alone would nearly be enough for valves 00 and 02 (AUC 94% and 92%), but it says almost nothing about 04 and 06 (51% and 53%). With the loudness taken away, the new detector still gets 95% to 97% on all four.

### Step 5 again, for valves only

The alarm test uses the same detector, so we played its valve part again. The rules, the noise, the seeds and the other three kinds stay as they were. The final clips have now been used three times for valves: with the 95th percentile, the 100th and the 99th. For valves it is no longer a fresh test, and the first results stay in the log above. The practice half first, with medium noise and 80 runs:

| | False alarms in noise | Hours to notice a slow fault | Slow faults still alarming at the end | Faults found during noise |
|---|---|---|---|---|
| Fixed limit | 54.2% | 24 | 87.5% | 6.2% |
| Always adapts | 6.6% | 32 | 0% | 0% |
| Delayed | 21.4% | 24 | 20.0% | 22.5% |
| Vote | 9.2% | 24 | 83.8% | 53.8% |
| Subtract | 5.7% | 26 | 80.0% | 42.5% |
| Peer check | 4.4% | 24.5 | 85.0% | 35.0% |

The better detector shows a weakness in our own rule. Vote and subtract gain more from it than the peer check. For valves in noise, vote finds 90% of the faults, subtract 80% and the peer check 60%. The noise now pushes the healthy valves over their limit only part of the time, and each time it does, the peer check learns a new normal. In 10 of the 20 valve runs it did that again after hour 60, when the fault had already grown, and so it learned part of the fault as normal. Only 3 of those 10 faults were still alarming at the end, against 9 of the other 10. The old detector could hardly hear valve faults in noise, so this didn't show.

From the final half we expect that the first two conditions pass and that the peer check beats neither vote nor subtract. That isn't much of a prediction, because the run with the 100th percentile already looked like that.

The final half, with medium noise and 200 runs, of which only the 50 valve runs are new:

| | False alarms in noise | Hours to notice a slow fault | Slow faults still alarming at the end | Faults found during noise |
|---|---|---|---|---|
| Fixed limit | 56.5% | 24 | 86.5% | 9.5% |
| Always adapts | 7.5% | 31 | 0.5% | 0% |
| Delayed | 23.1% | 24 | 21.5% | 15.5% |
| Vote | 8.9% | 24 | 87.0% | 43.0% |
| Subtract | 5.5% | 25 | 83.5% | 37.0% |
| Peer check | 4.2% | 24 | 85.5% | 26.0% |

1. Passed. It gives 4.2% false alarms in noise, against 56.5% for the fixed limit.
2. Passed. 85.5% of the slow faults still alarm at the end, 1.0 point below the fixed limit.
3. Not passed. Against subtract it gives 1.3 points fewer false alarms (95% range 0.5 to 2.1) and finds 11 points fewer faults (3.5 to 19). Against vote it gives 4.8 points fewer false alarms (3.8 to 5.7) and finds 17 points fewer faults (9.5 to 24.5).

The result is clearer than before, and it goes against our own rule. With the first valve detector the peer check beat subtract, and with a better one it doesn't. The run with the 100th percentile said the same: 4.1% false alarms and 22.0% of the faults for the peer check, 4.9% and 40.0% for subtract, 7.8% and 47.0% for vote.

The weakness shows here too. In 27 of the 50 valve runs the peer check learned a new normal after hour 60, and only 3 of those faults were still alarming at the end. In the other 23 runs, 20 were.

We moved the limit here too. With 7.9% false alarms in noise the peer check finds 40.5% of the faults there and notices slow faults after 21 hours. Subtract finds 43.0% with the same 7.9%, after 23 hours, and vote 43.0% with 8.9%, after 24. The price in the quiet room is highest for the peer check: 2.8% of the hours, against 1.9% and 1.0%. No limit makes it clearly the best of the three.

Next, the peer check should stop learning while a machine is stranger than its sisters. We haven't tested that. These clips can't test it fairly any more, so it needs new recordings.

The live version's replay now has the new valve sounds, and the kill test passed again. All 1,920 clips and all 982 alarm hours (881 for the fixed limit, 101 for the peer check) match the offline run, and the longest pause was 1.8 seconds. Of those hours, 669 and 25 are false. The peer check gives 76 hours of real alarm now, up from 48, and 42 of them are on the failing valve. The worker did 183 clips a second. The kill test had also passed with the 100th percentile while another program kept the processor busy, but with 61 clips a second and a pause of 4.7 seconds.

## After step 6: the demo stopped by itself

The Streamlit demo goes to sleep when nobody visits it, and when it wakes up it installs its libraries again. After we put steps 5 and 6 online, it came back with an error from numba, which librosa needs. numba had called `row_stack`, a function that NumPy removed in version 2.5. On the laptop every test had passed.

The error didn't name any versions, but its line numbers fit only one pair: NumPy 2.6.0, which came out on 28 December, and numba 0.63.0b1, a test version from 2025. No finished numba accepts NumPy 2.6 yet. That test version sets no limit, so the installer took it.

The mistake was ours. `requirements.txt` named the libraries without versions, so every install could pick a different set. Now it names the exact versions that pass the tests, numba included, as the live version already did. We only noticed because we opened the public page after the push.

## One minute instead of 10 seconds

On the website the detector caught only 9 of the 16 faulty samples. A factory microphone listens all day, but we judged each machine from 10 seconds. So we want to judge a minute: six recordings of the same machine, with their scores averaged.

A quick look at the `tune` clips said this would help more than a better model. The detector caught 10.2 of 16 faults from 10 seconds and 15.1 from a minute. Adding BEATs to the 10 seconds gave 11.7. With the usual limit, though, slide rail 06 gave a false alarm in a third of its normal minutes.

We wrote down these rules before we used the `report` clips for this:

1. The detector stays as it is. A minute's score is the average of its six scores.
2. The alarm limit is the lowest of the 95, 96, 97, 98 and 99% points of random normal minutes that keeps false alarms at 5% or less on the `tune` clips. All machines use the same one.
3. If that catches fewer than 14 of 16 on average on the `tune` clips, we stop there.
4. The website keeps its 32 samples. Each gets five more recordings of the same machine from the `report` half, picked with a fixed seed.
5. We draw them once and show whatever comes out.

What the `tune` clips chose, averaged over 2,000 random minutes for each machine:

| Limit | Faults caught from a minute, of 16 | False alarms |
|---|---|---|
| 95% | 15.1 | 6.8% |
| 96% | 15.0 | 6.1% |
| 97% | 14.8 | 5.1% |
| **98%** | **14.6** | **4.2%** |
| 99% | 14.2 | 3.0% |

97% just misses rule 2, so the limit is the 98% point.

Then we ran the `report` clips once. A minute caught 91.3% of the faults, 14.6 of 16 on average, with 6.7% false alarms. Ten seconds with the usual limit caught 62.8% with 6.8% false alarms. So we find far more faults for the same number of false alarms. They were 4.2% on the `tune` clips, so the limit didn't hold as well as we hoped. Slide rail 06 (27%), pump 06 (20%), pump 00 (18%) and slide rail 02 (17%) give most of them.

| Length, all with the 98% limit | Faults caught | False alarms |
|---|---|---|
| 10 seconds | 47.1% | 4.1% |
| 20 seconds | 64.7% | 4.6% |
| 30 seconds | 77.4% | 4.9% |
| 40 seconds | 84.2% | 5.4% |
| 50 seconds | 88.9% | 6.3% |
| 60 seconds | 91.3% | 6.7% |

For the website's own samples, the one draw gave 14 of 16 faults and one false alarm, on slide rail 06. It misses fan 00 and pump 02, which are also the two weakest in the big test (39% and 51%).

Each minute is six separate recordings, though, and a real one is continuous. Its seconds sound more alike, so averaging them may help less. We also looked at the `report` clips before, for the valve fix.

## Step 7: peer check and costs on the website

Visitors can now play through five simulated days and switch between one machine alone and four together. A calculator turns the test results into yen. There is a Japanese README, a one-page summary in Japanese, [design notes](design.md), and tests that run on GitHub at every push.

The rules exist twice now. The website can't run Python, so `alarms.py` has a copy in JavaScript. A test runs all six rules in both on the four saved runs, on random scores and on scores with missing clips. We also put five mistakes into the JavaScript on purpose, one at a time, and the test failed each time.

Hours were the wrong unit for money. The alarm table counts hours. If an alarm stays on for a night, though, one person looks at the machine, not eight. So the calculator counts 8-hour shifts with a false alarm. This makes the fixed limit look worse in noise (80.5% of the shifts) and the peer check too (14.0%).

Which rule is cheapest depends on the prices. We tried a wide range. If missed faults cost much more than checks, vote wins. In a middle range, where a visit is expensive, the peer check wins, but often by less than 10% over subtract. If faults cost little enough, no alarm pays off. The calculator starts with a survey-based cost for a missed fault, and with those numbers vote wins, not our rule.

A made-up number almost stayed on the page. The first text said that two rules within 15% of each other can't be separated. Nobody had measured that. We drew the 200 runs again at random 1,000 times: from 10% on, the cheaper rule stayed cheaper in at least 95% of the draws, and below that not always. The page now says 10%.

The same share showed up as 22.6% and 22.7%. It was rounded once for the table and once more for the page. Both now start from the same rounded number.

Reading all the code again found five small bugs. We made each one happen before fixing it.

| What went wrong | Fix |
|---|---|
| Changing the language in the Python app jumped back to the first pump | Its fields have fixed names now, and a test changes the language |
| A machine whose clock falls back to 1970 would have made the live worker fill in every hour since then. One clip from five years ago already slowed every later one to 0.8 seconds | Clips from before 2026 go to the bad-message queue |
| If the calculation failed in the browser, the page waited forever | The error reaches the page now, and it shows a message |
| `?lang=constructor` or `?machine=constructor` in the address broke the page, because every JavaScript object has something with that name | The page looks only at its own names |
| Pressing play twice quickly left an error in the console | The page expects it |

After the clock fix we ran the kill test once more, and this time a clip came twice. All 1,920 clips and all 982 alarm hours are right, and the longest pause was 1.7 seconds. In step 6 no kill hit the moment between saving a clip and telling Kafka. This time one did: the clip came again, and the worker saw that it had it already. Without waiting between the hours it did 198 clips a second, the fastest of four runs.

Docker looked frozen, but it was asking a question. The live version didn't start from a new folder. Docker Desktop wants a Yes before it shares files from a folder it doesn't know, and that window was hidden behind the others. The README mentions it now.

## After step 7: the website was slow on a phone

On a phone the page lagged behind the finger. We measured the old and the new page in Chrome with the size of a phone and without a graphics card, which makes drawing very slow. Other programs were using the laptop's graphics cards, so measurements with them changed from run to run.

| Frames per second | Before | After |
|---|---:|---:|
| Scrolling the first half of the page | 8.5 | 127 |
| Scrolling the second half | 8.8 | 139 |
| The sand dancing to a recording | 4.4 | 32 |

Most of the time went into drawing the plate, and much of that drawing was unnecessary:

- The plate lay behind the whole page, and every bit of scrolling drew the full screen again. On a phone it now sits in the page like a picture, so the browser scrolls it and nothing is drawn. The plate no longer grows to fill the screen before the results there. A laptop still shows that.
- After a slow frame, the sand made up for the lost time with up to six steps at once, which made the next frame slow too. Now it makes at most two.
- If a visitor scrolled to the results while the sand was moving, the hidden plate was drawn again and again without an end. Now the drawing stops when nobody can see it.
- A device that still can't keep up gets fewer grains and a lower resolution.

These are numbers from a simulated phone. We still have to try it on a real one.

## Step 9: the rules of the test for the paper

Written on 1 January 2027, before we downloaded any of the new recordings.

A new search changed the plan. A paper from 15 December 2026 already lets a group of similar users decide when to learn a new normal, and it refuses to learn from suspicious days. That was going to be our next idea. It watches computer users, uses simulated data, and has 40 people in the group that changed ([notes](papers/sister-machines.md)). So the paper can't claim the idea itself. It can ask something they didn't: what happens with two sister machines, and with noise that raises the scores and hides the faults at the same time?

The question is this. A whole room gets louder. Which alarm rule gives few false alarms and still finds a fault that grows slowly, when each machine has only two sisters?

We had planned to use DCASE 2023, but it has only one machine of each kind, so there are no sisters to compare. Instead:

| For | Recordings | Why |
|---|---|---|
| Choosing how the rules work | The 16 machines we know, and the factory noise that comes with the slide rail of DCASE 2025 | We have seen their results already, so they can't test anything new |
| The test | 12 other machines from DCASE 2020, three each of pumps, fans, slide rails and valves, and the noise that comes with the fan and the gearbox of DCASE 2025 | Same collection and same kinds, and we have never used them |

The organisers published separately which test clips are faulty. We may use the normal training clips of the 12 machines to train their detectors and set their limits. We open the list of faults only after the rules and the code are frozen.

We compare the six rules from step 5 and three more:

- Careful peer check, our new one: like the peer check, but it learns nothing while a machine is stranger than its sisters.
- Careful alone: a machine learns its new normal without asking its sisters, but never from hours in which it alarms. A 2026 paper on satellites stops learning in the same way. It shows whether the sisters are needed.
- Group gate: the rule from the December paper, rebuilt for one score per machine.

How we will judge:

- The days are built as in step 5: five days, one clip an hour, noise from hour 40, a fault that grows until hour 100. The main test is again noise at -5 dB, with limits that allow 1% alarms in quiet hours.
- Each kind of machine gets 50 runs, 200 in all. Every rule gets the same runs and the same detector.
- There are only 12 machines, and many runs share the same ones. So the 95% ranges come from drawing the machines again, not only the runs. This makes them wider than in step 5.
- "Better by more than chance" means that this range doesn't include zero.

The careful peer check counts as a success if all four of these are true:

1. It gives at most half as many false alarms in noise as the fixed limit.
2. The share of slow faults still alarming at the end is at most 5 points below the fixed limit.
3. Against vote, and also against subtract, it is better on false alarms in noise or on faults found during noise, by more than chance, and not worse by more than 5 points on the other.
4. It finds more faults during noise than the old peer check, by more than chance.

The first three are the conditions of step 5, unchanged. If one fails, we say so, and the paper recommends the rule that did best.

What we also report, whatever it shows: noise at 0 and -10 dB, noise only during the day shift, noise near a single machine, two machines failing at once, and the main test again with BEATs as the detector. None of these can turn a failure into a success.

We promise that the test runs once. If we find a bug afterwards, we fix it, run it again and publish both results.

Some things this test can't show. The noise was recorded in real factories, but we mix it in by computer. The slow faults are simulated too, and the three machines were not recorded side by side.

### The new recordings

Downloaded on 1 January 2027, after the rules above were on GitHub (commit 2f1b213). `python -m scripts.prepare_paper_data` does it again.

| | Clips | Checked |
|---|---|---|
| 12 new machines, normal clips for training | 10,164 | The MD5 of every zip matches the one on Zenodo |
| 12 new machines, test clips | 3,893 | Same |
| Factory noise from the slide rail, for choosing | 100 | We saved a SHA-256, and a second download gave the same one |
| Factory noise from the fan and the gearbox, for the test | 200 | Same |

All clips of the new machines have the format of the old ones: 10 seconds, one channel, 16 kHz. No clip appears twice, and none is from the old 16 machines. The names of the test clips don't say which are faulty, and we haven't downloaded the list that does.

We also checked that no noise clip for choosing shares a piece of sound with a clip for the test, by comparing every pair at every time shift. We found none, though a shared piece shorter than about half a second could stay hidden. They may still come from the same factories: the [paper on an earlier version of this collection](https://arxiv.org/abs/2205.13879) mentions only three. So the test shows how the rules handle new recordings of noise, maybe not noise from a new factory.

### Gaps we found in the rules

Written on 1 January 2027, after the download and before we scored any of the new clips. We read the rules again and looked for gaps. The question, the nine rules and the four conditions stay as they are. These points were missing or unclear:

- As with the old machines, 60% of the training clips train the detector, 10% set its scale and 30% make the simulated days. The first half of that 30% only sets the alarm limits, and the second half is for the test. The faults come from all the faulty test clips of the same machine.
- In step 5 the noise was the sound of another kind of machine. Now it is factory noise. Each run uses one of four sources: the gearbox clips, or one of the three kinds of noise in the fan clips.
- The old machines come in groups of four, so each has three sisters. The new ones have two. We will choose the settings with groups of three old machines as well.
- Conditions 1 and 2 and "not worse by more than 5 points" use the averages, as in step 5. Only "by more than chance" uses the range.
- When we draw the machines again, a run belongs to the machine that fails in it. We draw 12 of these machines at random, so one can come up twice, and then draw again from the runs of each. The ranges can still be a little too narrow, because all three machines of a kind take part in each of its runs.
- At -5 dB the noise is 5 dB quieter than a typical clip of these machines. The clips already contain some factory noise of their own, so the whole background is louder than that.
- "Frozen" means that all code and settings are on GitHub before we download the list of faulty clips, and we write down that commit here.

The new ranges are strict. We tried them on the results of step 5. There the peer check found 11 points fewer faults in noise than subtract. Drawing only the runs again gave a range from 3.5 to 19 fewer. Drawing the machines too gives a range from about 26 fewer to 3 more, so that gap could be chance. The gap of 17 points to vote is still more than chance, from about 3 to 32 fewer. With so few machines, a difference in faults found has to be about 15 points before we can call it more than chance. For false alarms about 1.5 points are enough. If a difference is smaller than that, the condition isn't met, and we'll say that the test couldn't decide.

### Choosing the three new rules

Written on 1 January 2027, before any of these rules had run. We use only the 16 old machines and the slide rail noise. Each new rule gets six versions, so none has more chances than the others.

| Rule | What changes between the six versions |
|---|---|
| Careful peer check | A machine stops learning when its gap to the sisters is larger than in 90, 95 or 99% of the quiet hours. Until it has learned something, it keeps its old normal or takes away the sisters' present level |
| Careful alone | It remembers the last 12, 24 or 48 hours it trusted. It trusts an hour below 100% or 65% of its alarm limit |
| Group gate | It trusts an hour below 65% (as in the paper), 80% or 100% of its limit. The group has to move by 0.58 (as in the paper) or by half of that |

The days have noise at -5 dB, now from a real factory: 50 of the 100 slide rail clips for choosing and the other 50 for a rehearsal. Each kind of machine gets 50 runs, 200 in all, from the first half of the old clips. We judge every run in groups of three, leaving out one machine that never fails, and do that for both such machines. Groups of four are reported too.

All limits allow 1% alarms in quiet hours. We look at the versions that give no more false alarms in noise than vote, and whose slow faults are at most 5 points below the fixed limit. Of these we take the one that finds the most faults in noise. If others are within 2 points of it, we take the one with the fewest false alarms. If no version manages both conditions, we take the one with the fewest false alarms in noise.

After that comes one rehearsal with all nine rules on the second half of the old clips. It shows what to expect, but it isn't evidence for the paper, because we know these machines already. We add no more versions after seeing it.

#### How we rebuilt the group gate

The paper watches nine things about each user once a day. We have one score per machine and hour, so some parts had to change:

- We leave out the part about the time of day and scale the other three weights up to a total of 1.
- Only a higher score counts as strange. A low score means very normal.
- The history starts with typical scores from the quiet days, where the paper uses its first 30 days.
- The paper doesn't say how far one user must move to count as agreeing with the group. We use 0.25, which it does give for a similar step.
- It sets a smallest width for the usual scores but doesn't give the number. We use half the width of the quiet days.
- The paper limits how far its alarm limit can move. With a history of trusted scores only, ours would always sit at the lower end, so we keep it there.

#### What we chose

Written before the rehearsal. `python -m scripts.choose_paper_rules` makes the full [table](../results/tables/paper_rules_choice.csv) with all 18 versions. Groups of three, 200 runs:

| | False alarms in noise | Slow faults still alarming at the end | Faults found during noise |
|---|---|---|---|
| Fixed limit | 57.0% | 84.5% | 17.5% |
| Vote | 10.0% | 81.8% | 48.2% |
| Subtract | 5.8% | 77.2% | 39.5% |
| Peer check | 5.4% | 84.0% | 32.2% |
| **Careful peer check**, learns up to 90%, until then takes the sisters' level away | 7.9% | 84.0% | 49.5% |
| **Careful alone**, remembers 12 hours, trusts below 100% | 8.8% | 20.0% | 23.2% |
| **Group gate**, trusts below 100%, moves by 0.29 | 2.3% | 25.8% | 10.5% |

All six versions of the careful peer check met both conditions. They found 43.8 to 50.8% of the faults in noise, so the idea helps whatever the settings are.

Our way of choosing had a flaw. No version of the other two rules kept the slow faults, so the choice fell on the version with the fewest false alarms. That is a version that hardly ever gives an alarm. We don't change the choice now that we have seen the numbers. But judging a rule only by its most careful version would be unfair, above all for the group gate, which is someone else's idea. So for these two we also report the version that found the most faults, in the rehearsal and in the final test. For careful alone that is 48 hours and 65% (10.9% false alarms, 38.5% of the faults). For the group gate it is exactly the paper's own setting, 65% and 0.58 (5.6% and 25.0%). None of this changes our four conditions, because they don't use these rules.

In the rehearsal we expect conditions 1 and 2 to pass. The other two are close: the careful peer check finds about as many faults as vote with 2 points fewer false alarms, and 10 points more than subtract with 2 points more.

#### The rehearsal

Run once on 1 January 2027. Second half of the old clips, the other 50 noise clips, groups of three, 200 runs ([table](../results/tables/paper_rules_rehearsal.csv)):

| | False alarms in noise | Hours to notice a slow fault | Slow faults still alarming at the end | Faults found during noise |
|---|---|---|---|---|
| Fixed limit | 58.3% | 23 | 86.5% | 14.8% |
| Always adapts | 7.8% | 30 | 0% | 0% |
| Delayed | 23.9% | 24 | 21.0% | 17.5% |
| Vote | 9.9% | 24 | 86.8% | 49.0% |
| Subtract | 5.7% | 26 | 82.5% | 40.5% |
| Peer check | 5.6% | 23 | 86.2% | 33.2% |
| **Careful peer check** | 8.2% | 23 | 86.2% | 46.8% |
| Careful alone | 11.6% | 80 | 16.5% | 16.5% |
| Careful alone, the version that finds most | 13.1% | 56.5 | 44.5% | 43.8% |
| Group gate | 2.8% | 35 | 29.2% | 7.2% |
| Group gate with the paper's setting | 7.6% | 28 | 59.8% | 23.5% |

1. Passed. 8.2% false alarms in noise, against 58.3% for the fixed limit.
2. Passed. 86.2% of the slow faults still alarm at the end, 0.2 points below the fixed limit.
3. Passed against vote, not against subtract. Vote gives 1.7 points more false alarms (95% range 0.6 to 2.8) and finds 2.2 points more faults (from 7.3 fewer to 10.2 more). Against subtract ours finds 6.2 points more faults, but the range goes from 0.5 fewer to 14.5 more. It also gives 2.5 points more false alarms (1.2 to 3.9).
4. Passed. It finds 13.5 points more faults in noise than the old peer check (5.9 to 22.9). The price is 2.7 points more false alarms.

So the rule doesn't meet all our conditions in the rehearsal. What we learned:

- Not learning while strange repairs the weakness of step 5. For valves the peer check finds 47% of the faults in noise and the careful one 83%.
- The sisters are needed. Without them, a careful machine loses most slow faults, because a fault that grows slowly never looks strange enough from one hour to the next.
- The group gate loses many slow faults too. It learns from every hour it trusts, also in a quiet room. It was made for 40 people, and here it has three machines, so this says nothing about its own use.
- The gain over subtract comes from a few machines. Four of the 16 make nearly all of it. For the other twelve the gap is between 7 points fewer and 5 points more.

To see what to expect, we drew 300 made-up final tests with 12 machines from these results. Conditions 1, 2 and 4 aren't in doubt there. The one against vote passed in about half of them and the one against subtract in about a fifth. All of them passed together in about 1 of 7. This is a rough estimate from machines we know. Subtract is the rule to beat, and with 12 machines we may not be able to tell the two apart.

More machines would help most, but we found no clean source. [DCASE 2021](https://zenodo.org/records/4562016) has more recordings of the same kinds, in numbered sections. Its description says that the same product may appear in several sections and that one section may hold different products. So we can't tell which machines are sisters, and the test stays as planned.

We stop changing the rule here. One of the other five versions may look better on these numbers, but picking it now would only fit the rule to machines we know. We wrote the careful peer check a second time in plain Python, without the project's own functions, and got the same 8.22% and 46.75%. Running the whole choice twice gave the same table.

### Asking a person

Written on 1 January 2027 at 23:22, before any of this ran. Sometimes a sound is strange and the system can't know if the machine is broken. Then it can ask a worker. [Hitachi's way](https://arxiv.org/abs/2408.05493) asks about the strangest sounds and a few random ones, and never looks at other machines. Can the sister machines answer some of these questions first, so that the worker gets fewer?

This is a second question for the paper's test. The first one and its four conditions stay as they are.

The detector, the simulated days, the worker and the way the alarm limit is set are the same for all systems.

| System | Which sound it asks about | What the sisters do |
|---|---|---|
| Nobody is asked | None | Nothing |
| Random | Any sound, by chance | Nothing |
| Hitachi's way | The strangest, and a few random ones | Nothing |
| **Ours** | Strange by itself and compared with its sisters: the smaller of the two counts | If the whole room changed and the machine is no stranger than its sisters, it learns the sound as normal without a question |
| Ours, only choosing | Same as ours | They help to choose, but answer nothing |
| Ours, only answering | None | They answer, and no person is asked |

We also show the careful peer check, which asks nobody.

The worker gets 1, 2 or 4 questions a day for a group of three machines. The main test is 2 a day, one per shift in a factory with two shifts. The worker is simulated, and calls a machine broken once its fault has grown halfway (hour 70). We also report workers who notice after a quarter or three quarters, and one whose answers are wrong 1 time in 10. The alarm limits always come from quiet days with a worker who is right.

After "healthy" the detector adds the sound to its normal ones. After "broken" the fault counts as found: the alarm stays on, nobody asks about this machine again, and its sisters are no longer compared with it.

Where we differ from Hitachi's paper:

- Their budget starts at zero. Our five days are a piece of a longer time, so ours starts as if the questions had been spread evenly.
- They also score how similar a sound is to known faults. We leave that out, because here a machine with a known fault stays in alarm. The paper doesn't say how much this part counts either.
- The asking limit changes by a percentage, so the score must be positive. We use e to the power of our usual score, where 0 is normal and 1 is as strange as the strangest 5%. The limit starts at the 90th percentile of quiet days.
- Their stream has one machine. Ours has three, which share one worker and one limit. Within an hour they come in random order, the same for every system.

The simulated days draw some recordings more than once. If the detector has learned one of them, it would recognise it perfectly, and that helps whoever learns most. So a learned sound is never used to judge an hour with the same machine recording or the same noise recording.

To choose the settings, Hitachi's way and ours get the same four versions. The asking limit moves by 1% per sound (the paper's value) or by 5%, because our days are short. A newly learned sound counts as wide as a typical normal one, or as far as its closest neighbour, like the other normal sounds. We take the version with the highest share of faults found in noise minus false alarms in noise, with 2 questions a day, on the first half of the old clips and in groups of three. The second setting is chosen for Hitachi's way and then used by every system, so the choice can't favour ours. Then one rehearsal follows on the second half.

Ours counts as a success if all four of these are true. Averages and ranges work as in the rules above.

1. With 2 questions a day, it is better than Hitachi's way and better than random: on false alarms in noise or on faults found during noise, by more than chance, and at most 5 points worse on the other. This only counts if it asked at most 5% more questions.
2. With 1 question a day, it is at most 5 points worse than Hitachi's way with 2, on false alarms in noise, faults found during noise and slow faults still alarming.
3. With 2 questions a day, the share of slow faults still alarming is at most 5 points below Hitachi's way.
4. With 2 questions a day, it is better than the careful peer check, in the sense of condition 1. Otherwise asking isn't worth the worker's time.

#### What we chose

Written on 1 January 2027 at 23:47, before the rehearsal. `python -m scripts.choose_asking` makes the full [table](../results/tables/asking_choice.csv). First half of the old clips, groups of three, 200 runs, 2 questions a day:

| | False alarms in noise | Faults found during noise | Fault confirmed by the worker | Slow faults still alarming |
|---|---|---|---|---|
| Hitachi's way, limit moves by 5% | 54.0% | 20.8% | 83.2% | 97.5% |
| **Ours**, limit moves by 1% | 29.3% | 74.8% | 93.8% | 99.2% |

In both, a learned sound counts as far as its closest neighbour. That was the better setting for Hitachi's way, and it helps ours much more: with the other one ours finds only 32.5% of the faults. The chosen setting is also how our detector treats its other normal sounds.

Two things to keep in mind when reading this table:

- "Found" means that the broken machine is the only one in alarm. With Hitachi's way the worker confirms most of the faults too, but the healthy machines around it are often still in alarm because of the noise.
- Every way of asking gives far more false alarms in noise than the careful peer check, which asks nobody and had 7.9% on the same days.

In the rehearsal ours should beat Hitachi's way. We don't know about random, because it hasn't run yet. We expect condition 4 to fail: ours finds more faults than the careful peer check, but has over 20 points more false alarms in noise, and only 5 are allowed. We leave the plan as it is and run it anyway.

#### The rehearsal

Run once on 1 January 2027 and repeated after a correction on 2 January ([why](#before-the-final-test)). Second half of the old clips, the other 50 noise clips, groups of three, 200 runs, 2 questions a day ([table](../results/tables/asking_rehearsal.csv) with 1 and 4 questions and the other workers):

| | Questions asked a day | False alarms in noise | Faults found during noise | Fault confirmed by the worker | Slow faults still alarming |
|---|---|---|---|---|---|
| Nobody is asked | 0 | 58.3% | 14.8% | 0% | 86.5% |
| Random | 1.91 | 55.0% | 19.0% | 75.8% | 95.8% |
| Hitachi's way | 2.19 | 54.6% | 18.2% | 82.0% | 97.2% |
| **Ours** | 2.18 | 29.6% | 73.8% | 90.2% | 99.2% |
| Ours, only choosing | 2.20 | 54.1% | 20.0% | 83.8% | 98.0% |
| Ours, only answering | 0 | 31.2% | 31.8% | 0% | 85.8% |
| Careful peer check, nobody is asked | 0 | 8.2% | 46.8% | 0% | 86.2% |

1. Passed against Hitachi's way, not against random. Ours gives 25 points fewer false alarms than Hitachi's way (95% range 20 to 29) and finds 56 points more faults (46 to 65). Against random the gaps are as large, but ours asked 14% more questions, and we allowed 5%. About two thirds of that comes from the budget rule. It asks again as soon as its average falls below the budget, so it ends about 9% above it: 2.2 questions a day instead of 2, even in a quiet room. The rest comes from random, which doesn't use the questions that are free once a machine is known to be broken. (Corrected on 2 January 2027. We first gave only the second reason.)
2. Passed. With 1 question a day, ours gives 30.2% false alarms and finds 69.5% of the faults. Hitachi's way with 2 gives 54.6% and finds 18.2%.
3. Passed. 99.2% of the slow faults still alarm at the end, and 97.2% with Hitachi's way.
4. Not passed. Ours finds 27 points more faults than the careful peer check (10 to 44). But it gives 21 points more false alarms in noise (18 to 25), and only 5 were allowed.

So asking doesn't meet all our conditions in the rehearsal. What we learned:

- The sisters are good at answering, not at choosing. When they only choose the question, the result is about the same as Hitachi's way. The gain comes from the sounds they let the detector learn without a question.
- The sisters and the worker need each other. Alone, the sisters' answers find 32% of the faults, and a worker's 2 answers a day about 20%. Together it is 74%: the sisters calm most of the healthy machines, and the worker confirms the broken one.
- Most of the gap to Hitachi's way is about healthy machines. With their way the worker confirms 82% of the faults, and with ours 90%. But "found" also means that no healthy machine is in alarm, and with their way the noise keeps them in alarm. Their paper tested one machine at a time with its sounds in mixed order, not days in which a whole room gets louder.
- Learning single sounds isn't enough in a noisy room. When no machine is broken, the sisters answer in about 70% of the noisy hours, and still 30% false alarms are left. (Corrected on 2 January 2027. We first wrote 83%, which is for days with a broken machine in the room.) Taking the sisters' level away, as the careful peer check does, works better.
- The sisters are often wrong about a broken machine. In a noisy room a broken machine is often no stranger than its sisters. From hour 70 on, the rule would learn its sound as normal in 14% of the hours for valves and up to 61% for pumps. For pumps the worker confirms 75% of the faults with ours and 85% with Hitachi's way.
- More questions hardly help ours. With 1, 2 and 4 a day it finds 69.5%, 73.8% and 76.8%.
- A wrong answer is expensive. If 1 answer in 10 is wrong, false alarms in a quiet room rise from 1% to between 22 and 26% with every way of asking, because a healthy machine called broken stays in alarm until the end. In a factory someone should look twice before a machine counts as broken.
- When the worker notices faults earlier or later, ours changes little (71.8% and 72.0% found).

The gain over Hitachi's way is there for all 16 machines, from 21 to 80 points more faults found. That makes it more solid than the gap to subtract in the first rehearsal, which came from four machines.

To decide before the final test: how random gets as many questions as the others, and if the worker and the sisters' answers should be combined with the careful peer check instead of a fixed limit. Any change will be written here first, with the note that we made it after seeing these results.

As a check, we wrote Hitachi's way and ours a second time in simple separate code. It gave the same numbers for the choice and for the rehearsal. Without questions, the system gives exactly the results of the fixed limit in the rehearsal of the alarm rules. Running the whole choice twice gave the same table.

### Joining the alarm and the worker

Written on 2 January 2027 at 01:55, before any of this ran, but after we saw the rehearsal above. Ours failed two conditions there. It asked more questions than random, and it gave 21 points more false alarms in noise than the careful peer check. The careful peer check has the opposite problem. On the first half of the clips it finds the broken machine in 50% of the runs. In another 48% every machine is silent, so a worker could still find the fault. Only in 3% is a healthy machine in alarm.

So we join them: the careful peer check raises the alarm, and the worker confirms which machine is broken.

The careful peer check and its settings stay as chosen. The sisters help to choose the question as before. If the room changed and a machine is no stranger than its sisters, the worker isn't asked about it. After "broken" the alarm stays on, and the machine no longer counts as a sister. After "healthy" nothing changes. The detector learns no new sounds, because it could learn a fault that way.

| System | What raises the alarm | Who chooses the question |
|---|---|---|
| Careful peer check | Careful peer check | Nobody is asked |
| Hitachi's way | Fixed limit, the detector learns | Hitachi's way |
| Random | Fixed limit, the detector learns | Chance, now with the budget rule of the others |
| Joined, random | Careful peer check | Chance, same budget rule |
| Joined, Hitachi's | Careful peer check | Hitachi's way |
| **Joined, ours** | Careful peer check | The sisters help |

The three joined systems differ only in who chooses. Ours and random from the first rehearsal stay in the table under their old names, and the old random is now called "random, fixed chance".

Random gets a fair budget too. It uses the same algorithm 2, with a random number from 0 to 1 in place of the strangeness. Its limit starts at 0.9 and moves by 1%.

One setting is left to choose: one or two answers. With two answers, the worker is asked again in the next hour, whatever the budget says. Only a second "broken" counts, and a "healthy" cancels the first answer. Both questions are paid from the budget. We take the version of "joined, ours" with the highest share of faults found in noise minus false alarms in noise, as before. This time the worker is wrong 1 time in 10, because with a perfect worker a second answer can't help. If both are equal we take one answer. All joined systems then use the same version. Everything else stays as it was.

For the joined system to count as a success, conditions 1 to 4 stay as they are, now for "joined, ours" and the fair random. There is one more:

5. With 2 questions a day and a worker who is wrong 1 time in 10, it is still better than the careful peer check, in the sense of condition 1. It also gives at most 5 points more false alarms in a quiet room.

Condition 4 has become easy. While nothing is broken and the worker is always right, the joined system gives exactly the same alarms as the careful peer check. That is why we need condition 5.

Who chooses best? We also compare "joined, ours" with the other two joined systems, in the sense of condition 1. If it isn't better by more than chance, the paper will say that the sisters help the alarm and not the choice of the question. We expect that result, because choosing helped little in the first rehearsal, and a gap has to be about 15 points before we can call it more than chance.

This is the last change before the final test. If the joined system fails, we don't build a third one. We have seen both halves of the old clips by now, so this rehearsal can't prove anything. In the final test "joined, ours" takes the place of ours in the second question, and ours from the first rehearsal is reported next to it.

#### What we chose

Written on 2 January 2027 at 02:03, before the rehearsal. `python -m scripts.choose_asking join` makes the [table](../results/tables/joined_choice.csv). First half of the old clips, groups of three, 200 runs, 2 questions a day:

| | Worker | False alarms in a quiet room | False alarms in noise | Faults found during noise | Slow faults still alarming |
|---|---|---|---|---|---|
| Joined, ours, one answer | Wrong 1 in 10 | 25.3% | 29.9% | 42.8% | 99.2% |
| **Joined, ours, two answers** | Wrong 1 in 10 | 3.0% | 9.5% | 75.8% | 95.5% |
| Joined, ours, one answer | Always right | 0.9% | 7.9% | 82.5% | 99.2% |
| Joined, ours, two answers | Always right | 0.9% | 7.9% | 82.5% | 99.2% |
| Careful peer check | Nobody is asked | 0.9% | 7.9% | 49.5% | 84.0% |

We take two answers. With a worker who makes mistakes they are far better, and with a perfect one they cost nothing here.

In the rehearsal all five conditions should pass. We don't expect a clear winner between the three ways of choosing. While checking these numbers with separate code we also saw the other two joined systems on this half, with a worker who is always right: random found 78.2% of the faults, Hitachi's way 81.2% and ours 82.5%.

#### The rehearsal

Run once on 2 January 2027. Second half of the old clips, groups of three, 200 runs, 2 questions a day and two answers in the joined systems ([table](../results/tables/joined_rehearsal.csv) with 1 and 4 questions and the other workers):

| | Questions asked a day | False alarms in noise | Faults found during noise | Fault confirmed by the worker | Slow faults still alarming |
|---|---|---|---|---|---|
| Careful peer check, nobody is asked | 0 | 8.2% | 46.8% | 0% | 86.2% |
| Random | 2.18 | 55.0% | 19.0% | 81.8% | 96.5% |
| Hitachi's way | 2.19 | 54.6% | 18.2% | 82.0% | 97.2% |
| Ours from the first rehearsal | 2.18 | 29.6% | 73.8% | 90.2% | 99.2% |
| Joined, random | 2.21 | 8.2% | 78.5% | 81.8% | 97.0% |
| Joined, Hitachi's | 2.21 | 8.2% | 78.0% | 82.0% | 98.0% |
| **Joined, ours** | 2.20 | 8.2% | 77.8% | 89.2% | 99.2% |

1. Passed. It gives 46 points fewer false alarms than Hitachi's way (95% range 39 to 54) and finds 60 points more faults (48 to 70). Against random it is about the same. It asked 1% more questions than either.
2. Passed. With 1 question a day it gives 8.2% false alarms, finds 74.2% of the faults, and 95.0% of the slow faults still alarm.
3. Passed. 99.2% of the slow faults still alarm at the end, and 97.2% with Hitachi's way.
4. Passed. It finds 31 points more faults than the careful peer check (16 to 45), with the same false alarms.
5. Passed. With a worker who is wrong 1 time in 10 it finds 69.2% of the faults, 22 points more than the careful peer check (10 to 36). It gives 2.8 points more false alarms in noise and 3.1 more in a quiet room, 4.1% against 1.0%.

Who chooses best? It makes no clear difference. With the same alarm, ours finds 0.8 points fewer faults than random (from 7.4 fewer to 5.8 more) and 0.2 points fewer than Hitachi's way (8.6 fewer to 7.2 more). So the gain comes from the alarm and from having a worker at all, and the paper has to say that.

What else we learned:

- Two answers repair most of the damage of a wrong one. With one answer in ten wrong, a quiet room has 22 to 26% false alarms in the systems with one answer, and about 3 to 4% in the joined ones.
- The sisters do help the worker to confirm more faults, 89% against 82%, and about 10 hours earlier (the middle run is confirmed at hour 80, not 90). We didn't plan this comparison, so it is only a hint.
- But that gain is lost again, because the group is small. After a machine is confirmed it no longer counts as a sister, and each of the other two has only one sister left. Then a healthy machine is in alarm at the end of 11.5% of the runs. Without a worker it is 2.8%.
- Three of the 16 machines do worse than with the careful peer check alone, all of them valves, by 7 to 23 points. One stays the same and the other twelve gain 16 to 73 points.
- For pumps our way confirms fewer faults than random, 74% against 87%. Broken pumps often sound no stranger than their sisters in a noisy room, and then our way doesn't ask.

There is one change we don't make. If a confirmed machine stayed a sister, "joined, ours" would find 86.5% in this rehearsal. We saw that only afterwards and on these clips, and we had written that the joined system is the last change. So the system goes into the final test as it is, and the paper can name this as a next step.

These numbers need some caution. We know these machines, and we built the joined system after seeing where the first one failed on the same clips. The worker is simulated, and their mistakes are independent of each other. A real worker who misjudges a sound may do it twice. Only the test on the 12 new machines counts.

After the change the code still makes the two tables of the first rehearsal and its choice, number for number. Without a fault and with a worker who is right, the joined systems give exactly the false alarms of the careful peer check. A second version in simple separate code gave the same numbers for the choice and for the main rehearsal, also with the worker who is wrong 1 time in 10. Running the choice twice gave the same table.

### One repair after all

Written on 2 January 2027 at 02:43, before any of this ran. Above we wrote that the joined system was the last change before the final test. We changed our mind, because it still has two weaknesses that look repairable. This doesn't make the final test unfair: the 12 new machines are still closed. But it does make the rehearsal weaker. We have already seen its results, so its numbers will look better than they should.

We looked at the false alarms of the joined system on the first half of the clips, where noise starts and nothing is broken:

- They don't stop after a while. The share is 9% in the first five hours of noise and 8% two days later.
- Many come from a few cases. In 7% of the cases, a case being one machine in one run, the machine is in alarm for more than 30% of the time. These cases give 43% of all false alarms.
- In 82% of these hours the machine is clearly stranger than its sisters, so they can't calm it. Maybe it hears the noise louder. We didn't check that.

The worker can. But after the answer "healthy" our system changes nothing, and the alarm goes on. The second weakness is the one from the last rehearsal: when a machine is confirmed as broken, the other two lose a sister.

The repair has two parts, and each can be on or off:

- "Healthy" counts. The machine's averaged score in that hour becomes its approved level. From then on it is in alarm only if its score is also above the approved level by more than the alarm limit. The newest "healthy" replaces the one before. A fault that keeps growing still rises above the approved level. This can only remove alarms, and it does nothing to the detector.
- A broken machine stays a sister. The other two are still compared with it. We saw after the last rehearsal that this would have helped there, so that half of the clips can't judge it fairly.

That makes four versions, and one of them is the joined system as it is. We take the one with the highest share of faults found in noise minus false alarms in noise, on the first half of the clips, with a worker who is wrong 1 time in 10. A version only counts if its slow faults are at most 5 points below the joined system as it is. All three ways of choosing the question then use the same version. We call them "repaired".

For the repair to count as a success, the five conditions stay, now for "repaired, ours", and there is one more:

6. With 2 questions a day, it is better than the joined system before the repair, in the sense of condition 1. This must hold with a worker who is always right, and also with one who is wrong 1 time in 10.

If it fails, the final test uses the joined system without the repair. If it passes, the final test uses the repaired one and reports the other next to it. Whatever comes out, we change nothing more after this.

No setting gives zero false alarms and finds every fault. The alarm limit itself allows alarms in 1% of the quiet hours, and the worker only has time for two questions a day.

#### What we chose

Written on 2 January 2027 at 02:50, before the rehearsal. `python -m scripts.choose_asking repair` makes the [table](../results/tables/repaired_choice.csv). First half of the old clips, groups of three, 200 runs, 2 questions a day, and a worker who is wrong 1 time in 10:

| "Healthy" counts | A broken machine stays a sister | False alarms in noise | Faults found during noise | Slow faults still alarming |
|---|---|---|---|---|
| No | No (the joined system as it is) | 9.5% | 75.8% | 95.5% |
| **No** | **Yes** | 9.2% | 83.0% | 95.5% |
| Yes | No | 4.7% | 80.0% | 87.5% |
| Yes | Yes | 4.7% | 80.2% | 87.5% |

Letting "healthy" count would halve the false alarms, and we still don't take it. With a worker who is always right they fall from 7.9% to 2.9%. But the slow faults pay for it: 8 points fewer still alarm, and we allow 5. In a quiet room the worker says "healthy" while a fault is still small, or by mistake, and then the alarm gets used to that level. It also takes 31 hours to notice a slow fault, and not 23.

So the rule leaves only the second part: a broken machine stays a sister. It has a price too. When two machines break in a quiet room, 89.5% of them still alarm at the end, and before it was 99.1%. A broken sister makes the other one look less strange.

We already know most of what the rehearsal will show. After the last rehearsal we saw that this change would find about 86% of the faults there. The false alarms in noise will stay at about 8%, because this part does nothing while no machine is broken.

#### The rehearsal

Run once on 2 January 2027. Second half of the old clips, groups of three, 200 runs, 2 questions a day ([table](../results/tables/repaired_rehearsal.csv) with 1 and 4 questions and the other workers):

| | Questions asked a day | False alarms in noise | Faults found during noise | Fault confirmed by the worker | Slow faults still alarming |
|---|---|---|---|---|---|
| Careful peer check, nobody is asked | 0 | 8.2% | 46.8% | 0% | 86.2% |
| Random | 2.18 | 55.0% | 19.0% | 81.8% | 96.5% |
| Hitachi's way | 2.19 | 54.6% | 18.2% | 82.0% | 97.2% |
| Joined, ours, before the repair | 2.20 | 8.2% | 77.8% | 89.2% | 99.2% |
| Repaired, random | 2.21 | 8.2% | 84.2% | 81.8% | 97.0% |
| Repaired, Hitachi's | 2.21 | 8.2% | 85.5% | 82.0% | 98.0% |
| **Repaired, ours** | 2.10 | 8.2% | 86.5% | 89.2% | 99.2% |

1. Passed. It gives 46 points fewer false alarms than Hitachi's way (95% range 39 to 54) and finds 68 points more faults (58 to 78). Against random it is about the same. It asks fewer questions than both.
2. Passed. With 1 question a day it gives 8.2% false alarms, finds 81.5% of the faults, and 95.0% of the slow faults still alarm.
3. Passed. 99.2% of the slow faults still alarm at the end, and 97.2% with Hitachi's way.
4. Passed. It finds 40 points more faults than the careful peer check (26 to 53), with the same false alarms.
5. Passed. With a worker who is wrong 1 time in 10 it finds 77.0% of the faults, 30 points more than the careful peer check (18 to 43). It gives 2.5 points more false alarms in noise and 3.2 more in a quiet room.
6. Passed. It finds 9 points more faults than before the repair (5 to 14), and 8 points more when the worker is wrong 1 time in 10 (4 to 12). We had already seen this result on these clips, so it proves little. The practice half says the same, 83.0% against 75.8%.

So the final test uses "repaired, ours", and reports "joined, ours" next to it.

What we learned:

- The repair finds more faults. It does not reduce the false alarms in noise. They stay at 8.2%. The only change we found that reduces them costs too many slow faults.
- A healthy machine is blamed less often. At the end of 2.8% of the runs with a fault and noise, a healthy machine is in alarm. Before the repair it was 11.5%.
- No machine does worse than with the careful peer check alone. Before the repair three valves did. Now three machines stay the same and the other 13 gain 4 to 86 points.
- Two faults at the same time are the price. When two of the three machines break in a quiet room, 88.5% of them still alarm at the end, and before the repair it was 99.0%. With a worker who notices late it falls from 95.0% to 73.5%, and with 1 question a day from 90.1% to 67.1%. Without a worker it is 49.6%.
- It still makes no clear difference who chooses the question. Ours finds 2 points more faults than random (from 5 fewer to 10 more) and 1 point more than Hitachi's way (9 fewer to 9 more). With 4 questions a day both find more than ours, 93.8% and 94.8% against 90.2%.
- In 10.8% of the runs the broken machine is silent at the end, and nothing else is in alarm. For pumps it is 23%.

The systems that are in this table and in the one before still give the same numbers after the change. Both earlier choices and the first rehearsal also come out the same. A second version in simple separate code gave the same numbers for all four versions of the repair on the first half, and for the chosen one in the rehearsal. Running the choice twice gave the same table.

### Before the final test

Written on 2 January 2027 at 03:29. Nobody here has seen the list of faulty clips, and no clip of the 12 new machines has been scored. `python -m scripts.final_test` runs the whole test. The questions, the rules and all conditions stay as written above. While writing the program we found points that were still open, and this is how we settle them:

- We test the nine alarm rules, with the two second versions. For asking a person: "repaired, ours" is judged by its six conditions. Next to it we show "joined, ours", our first version, Hitachi's way and random, and both the joined and the repaired systems with random and with Hitachi's questions. Three versions are left out: the two halves of our first version (only choosing and only answering), and the one in which "healthy" counts, because our own rule refused it.
- There are exactly three new machines of each kind, so no machine has to be left out.
- The normal test clips of the new machines stay unused, because the simulated days take their normal sounds from the training clips.
- Noise only in the day shift means from 6:00 to 18:00. The five days start at midnight, so the noise begins at 16:00 on the second day and is heard in 38 of the last 80 hours. False alarms are counted in all 80.
- Noise near one machine means that one of the three, drawn by chance, hears the noise and the others hear nothing. It can be the machine that breaks.
- The extra tests at -5 dB use the same machines, clips and faults as the main test in every run, and only the noise or the detector changes. The tests at 0 and -10 dB draw their own days, as in step 5.
- We planned the extra tests only for the alarm rules. We add the systems with 2 questions a day, except with BEATs, where only the alarm rules run.
- The worker's other habits (early, late, wrong 1 time in 10) and 1 or 4 questions a day are tested in the main test only.

None of the extra tests counts for a condition.

We found a mistake while preparing. Our rule says that a learned sound is never used to judge an hour with the same machine recording. The code did this for the normal recordings and forgot the faulty ones. So a detector that had learned a fault by mistake recognised the same recording later and called it normal. This hurts every system that learns: Hitachi's way, random and our first version. The joined and repaired systems learn nothing, so their numbers stay the same.

We corrected the code and ran both choices and all rehearsals again. All choices and all conditions come out as before. Our first version finds 73.8% of the faults and not 73.0%, and the sisters' answers alone find 31.8% and not 29.2%. If two machines fail at once and only the sisters answer, 47.5% still alarm and not 41.9%. All other numbers in the tables change by less than 1 point. We replaced them in the tables and in the text above. A separate program for checking found the mistake, because it stopped where ours went on without a word.

For practice, `python -m scripts.final_test practice` runs the same program on 12 of the old machines (three of each kind) with the slide rail noise. This only shows that the program works. Our separate code gives the same numbers for five alarm rules and for the systems with 2 questions a day, with a worker who is right and with one who is wrong 1 time in 10. We also checked that the simulated days use only the clips they should. Changing the program for the new machines didn't change a single number in the older tables.

| Practice, 12 old machines | False alarms in noise | Faults found during noise |
|---|---|---|
| Vote | 9.8% | 55.5% |
| Subtract | 6.2% | 46.5% |
| Careful peer check | 9.1% | 51.0% |
| Hitachi's way | 47.7% | 28.5% |
| **Repaired, ours** | 9.1% | 93.5% |

What we expect, written on 2 January 2027 at 04:35: for the alarm rules, conditions 1, 2 and 4 should pass. Condition 3 will probably fail against vote, against subtract or against both, as in the practice. Then the careful peer check has not met its conditions, and the paper has to say so. For asking a person, we expect all six conditions to pass. The new machines will probably give lower numbers than these, because we made our choices on the old ones.

Frozen on 2 January 2027 at 13:03. The final test runs with commit `09028e7`. Only this note comes after it. The list of faulty clips gets downloaded after both are on GitHub.

### The final test

Run once on 2 January 2027, from 13:03 to 14:14, on the 12 new machines. 200 runs, groups of three, noise at -5 dB, 2 questions a day. Nothing was changed after we saw the numbers. The tables: [alarm rules](../results/tables/final_rules.csv), [asking](../results/tables/final_asking.csv), [differences with their ranges](../results/tables/final_differences.csv), [conditions](../results/tables/final_conditions.csv).

| System | Asks a worker | False alarms in noise | Faults found during noise | Slow faults, quiet room |
|---|---|---|---|---|
| Fixed limit | No | 57.1% | 17.5% | 86.0% |
| Peer check | No | 6.8% | 32.5% | 83.0% |
| Subtract | No | 7.5% | 44.5% | 73.0% |
| Vote | No | 11.2% | 50.5% | 79.0% |
| Careful peer check | No | 10.4% | 49.0% | 84.0% |
| Random | Yes | 46.3% | 31.0% | 98.0% |
| Hitachi's way | Yes | 46.3% | 30.5% | 97.0% |
| Ours, first version | Yes | 16.9% | 79.0% | 99.0% |
| Joined, ours | Yes | 10.4% | 73.0% | 98.0% |
| **Repaired, ours** | Yes | 10.4% | 82.0% | 98.0% |

**Question 1, the alarm rules: not passed.** The careful peer check passes conditions 1, 2 and 4. It gives a fifth of the fixed limit's false alarms, and finds 16.5 points more faults than the old peer check (95% range 6 to 29). But condition 3 fails twice. Against vote there is no clear difference in false alarms or in faults found. Subtract gives 3 points fewer false alarms than ours, and the 4.5 points more faults that ours finds could be chance (-2 to 12). So we can't say that our alarm rule is better than these two simple ones.

**Question 2, asking a worker: all six conditions passed.**

1. With as many questions as Hitachi's way, ours gives 36 points fewer false alarms (27 to 44) and finds 52 points more faults (38 to 64). Against random the gaps are the same size.
2. With 1 question a day, ours finds 76.5% of the faults. Hitachi's way finds 30.5% with 2.
3. In a quiet room it still raises the alarm for 98.0% of the slow faults, and Hitachi's way for 97.0%.
4. It finds 33 points more faults than the careful peer check alone (17 to 49), with the same false alarms.
5. If the worker is wrong 1 time in 10, it finds 73.0%, still 24 points more than the careful peer check (10 to 39). False alarms in a quiet room go up from 1.7% to 3.4%.
6. The repair adds 9 points (3 to 18), and 7 points if the worker is sometimes wrong (2 to 15).

Our first version looks almost as good in the table, but only with a worker who is always right. If the worker is wrong 1 time in 10, it finds 38.0% of the faults and gives 39.4% false alarms.

The verdicts are the ones we expected before the test. On the new machines ours does a little worse than in the rehearsal on the old ones: 82.0% found and not 86.5%, and 10.4% false alarms and not 8.2%.

What didn't work:

- The sisters don't choose better questions. With the same alarm, chance finds 87.5% of the faults and ours 82.0%. That gap can be luck (-18 to 4). At 0 dB, the loudest noise, ours is clearly behind: 57.5% against 72.5% for chance (gap -29 to -2) and 75.0% for Hitachi's way. We looked at this gap only after seeing the numbers, so it's a hint and no proof. More questions don't help ours either: with 4 a day it confirms 85.5% of the faults, and chance 97.5%. Probably ours never asks about a broken machine that sounds no stranger than its sisters. We didn't check that.
- With noise near one machine, ours gives 19.8% false alarms and Hitachi's way 16.5%. The sisters don't hear this noise, so they can't explain it. Ours still finds more faults, 84.0% against 72.0%.
- The repair has a price when two machines break at once: 84.5% still alarm, and 98.2% before it. A broken machine that stays a sister makes the other one look normal.
- We set every limit for 1% false alarms, and on the new machines most systems give about 1.7%.
- BEATs doesn't change the picture. With it the careful peer check finds 48.5% at 11.2% false alarms, and vote 40.0% at 9.7%.

Ours finds more than Hitachi's way for all four kinds: 88% against 22% for fans, 74% against 16% for pumps, 80% against 34% for slide rails and 86% against 50% for valves. The weakest single machine is valve 05 with 46%, where chance finds all of its faults.

The paper can say this much: joining an alarm that compares the machines with a worker who confirms is much better than either one alone, and better than Hitachi's way in this test. The gain doesn't come from clever questions, and our alarm rule isn't better than vote. We never tested vote together with a worker, and a reviewer will probably ask about it. The days, the slow faults and the worker are simulated. The groups have only three machines, and all recordings come from one collection.

We checked these results with the separate code. It gives the same numbers for five alarm rules and for the systems with 2 questions a day, with both kinds of worker. It also comes to the same verdict for every condition it covers, with other random draws for the ranges. It doesn't cover 1 question a day (condition 2) or the extra tests. For each of the 12 machines we checked that the days use only the clips they should, and that the extra tests at -5 dB use the same days as the main test.

### After the final test: the simple rules with a worker

Written on 2 January 2027 at 16:08, before any of this was built or run. The final test left one question open. It said that an alarm together with a worker is much better than either one alone, and that our alarm rule alone isn't better than vote or subtract. So what happens if vote and subtract get the worker?

This is no second final test. We have seen the results on the 12 new machines, and we ask this question because of them. The paper has to say that too. What still keeps it fair is that nothing gets chosen on the new machines, and that the rules below come first.

Only the alarm changes. Vote or subtract raises it in place of the careful peer check. The days, the worker, the two questions a day and the way the alarm limit is set stay the same. Every system gets its questions in the three ways we already have: by chance, Hitachi's way and ours. Vote with questions by chance is the simplest system of all, because it needs none of our own ideas.

Two settings were chosen for our alarm: how often the worker must say "broken", and which version of the repair to use. The best settings for vote could be different, and then the comparison would favour us. So vote and subtract each choose their own, with the rules we used for ours: first half of the old clips, our way of asking, a worker who is wrong 1 time in 10, first the number of answers and then the repair.

Then everything runs once on the 12 new machines. We compare "repaired, ours" with four systems: vote and subtract, each with our questions and with questions by chance. Each comparison is made with a worker who is always right and with one who is wrong 1 time in 10. "Better" means the same as in condition 1: clearly better on false alarms in noise or on faults found during noise, and at most 5 points worse on the other.

What the paper will say depends on the result, and we decide that now:

- If ours is better than both vote and subtract when all ask our questions, with both kinds of worker, the paper says that our alarm rule helps.
- If it isn't, the paper says that the gain comes from adding a worker to an alarm that compares the machines, and that a simple rule is enough. It then recommends the simplest system that isn't clearly worse than ours.

Next to this we show the same systems on the second half of the old clips and in the four extra tests of the noise. They don't count for the decision.

We expect no clear difference. Without a worker the three rules found 44.5% to 50.5% of the faults, and most of the gain came from the worker. Vote may blame a healthy machine a little more often than ours, because it had more false alarms.

#### What vote and subtract chose

Written on 2 January 2027 at 16:10, before the comparison. `python -m scripts.compare_alarms` makes the [table](../results/tables/simple_alarms_choice.csv). First half of the old clips, our questions, 2 a day, and a worker who is wrong 1 time in 10. The worker must say "broken" twice in all of these rows, because once gives about 25% false alarms in a quiet room:

| "Healthy" counts | A broken machine stays a sister | | False alarms in noise | Faults found during noise | Slow faults still alarming |
|---|---|---|---|---|---|
| No | No | Vote | 11.5% | 71.8% | 95.5% |
| **No** | **Yes** | **Vote** | 11.3% | 79.8% | 95.5% |
| Yes | No | Vote | 3.7% | 79.8% | 87.5% |
| Yes | Yes | Vote | 3.6% | 80.8% | 87.5% |
| No | No | Subtract | 7.4% | 75.8% | 93.2% |
| **No** | **Yes** | **Subtract** | 7.2% | 81.8% | 93.2% |
| Yes | No | Subtract | 3.1% | 79.8% | 86.8% |
| Yes | Yes | Subtract | 3.0% | 80.8% | 86.8% |

Both choose the same settings as our alarm did, so the systems in the comparison differ only in the alarm. On these clips ours gives 9.2% false alarms and finds 83.0%. The three are close here too, and we still expect no clear difference on the new machines.

#### The comparison

Run once on 2 January 2027, from 16:10 to 16:16. Nothing was changed after we saw the numbers. The tables: [all systems](../results/tables/simple_alarms.csv), [differences with their ranges](../results/tables/simple_alarms_differences.csv). The 12 new machines, 200 runs, noise at -5 dB, 2 questions a day, and a worker who is always right:

| Alarm | Who chooses the question | False alarms in noise | Faults found during noise | Slow faults, quiet room |
|---|---|---|---|---|
| Careful peer check | Nobody is asked | 10.4% | 49.0% | 84.0% |
| Vote | Nobody is asked | 11.2% | 50.5% | 79.0% |
| Subtract | Nobody is asked | 7.5% | 44.5% | 73.0% |
| Careful peer check | Ours ("repaired, ours") | 10.4% | 82.0% | 98.0% |
| Careful peer check | Chance | 10.4% | 87.5% | 98.0% |
| Vote | Ours | 11.2% | 79.5% | 98.5% |
| Vote | Chance | 11.2% | 84.5% | 96.5% |
| Subtract | Ours | 7.5% | 81.5% | 98.5% |
| **Subtract** | **Chance** | 7.5% | 83.5% | 95.0% |

Our alarm rule doesn't help. Against vote neither side is better, with both kinds of worker. Subtract is better than ours in all four comparisons. With the same questions it gives 2.9 points fewer false alarms (95% range 1.8 to 4.1), and the difference in faults found is half a point (ours finds 2.4 fewer to 3.9 more). With a worker who is wrong 1 time in 10 it's the same picture: 3.0 points fewer false alarms (1.8 to 4.0), and 72.0% found against 73.0%.

We expected no clear difference. That was right for vote and wrong for subtract.

The reason is probably simple. A worker who is right never changes the false alarms here, because the answer can only add an alarm. So a rule that is quieter alone stays quieter. What subtract lacks alone is that it stays silent for too many faults, and the worker repairs exactly that.

By the rule we wrote down before, the paper recommends the simplest system that isn't clearly worse than ours. Above we called vote with questions by chance the simplest. That was a mistake: vote first does what subtract does and then one step more. So the recommended system is subtract with questions by chance. It takes the sisters' middle score away from the machine's score, asks a worker twice a day at times drawn by chance, and keeps the alarm on once the worker has said "broken" twice in a row.

It has weak points too:

- It is slower. In a quiet room it takes 25 hours to notice a slow fault, and ours takes 23.
- Fewer slow faults still alarm at the end, 95.0% against 98.0%. On the new machines this can be luck (gap -3.5 to 9.7). On the old clips, with a worker who is sometimes wrong, it is clear: 92.8% against 97.2% (gap 0.4 to 10.3).
- When two machines break at once, 81.8% of them still alarm, and with ours 84.5%.
- For pumps it finds 66% of the faults, and ours 74%.

The second half of the old clips says the same about subtract: 2.5 points fewer false alarms than ours (1.2 to 3.9) with the same questions, and no clear difference in faults found. Vote is a little worse than ours there, with 1.7 points more false alarms (0.6 to 2.8). In the four extra tests of the noise, subtract gives 1.9 to 3.6 points fewer false alarms than ours. With the same questions it finds 1.5 points fewer faults at 0 dB, as many at -10 dB, and more in the other two.

So the paper can't be about our alarm rule. It can say that comparing a machine with its sisters and asking a worker to confirm work much better together than either one alone, that this beats Hitachi's way in noise, and that the simplest way of comparing is enough. It also has to say that we looked at subtract with a worker only after the final test.

The separate code gives the same numbers for all six simple systems on the new machines, with both kinds of worker. The systems with our alarm come out exactly as in the tables of the final test and of the rehearsal. The separate code doesn't cover the extra tests or the old clips.

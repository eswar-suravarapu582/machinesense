# Has anyone checked the sister machines before?

Searched on 24 December 2026 with Consensus, a web search in English and one in Japanese, and again on 1 January 2027 with alphaXiv added, longer result lists from Consensus and a first look at patents. The same day we checked every line of the table against its paper and corrected what was wrong.

Comparing a machine with others like it is an old idea, and it has already cut false alarms in district heating. The first search found no paper that lets the others decide when the idea of "normal" may change. The second one did: it was published on 15 December 2026 and watches computer users, not machines. We still know of none that does this with machine sound.

## Closest papers

| Paper | What it does | What it leaves open | Read |
|---|---|---|---|
| [TRANTOR](https://doi.org/10.1016/j.eswa.2022.116864), Farouq and others, 2022 | Compares a heating substation with its own past and with a small group like it, then combines the two answers. Fewer false alarms, but it notices faults a little later | Whether the other units control how the limit adapts. No sound in the abstract | Abstract only |
| [Fleet framework](https://arxiv.org/abs/1912.12941), Hendrickx and others, 2020 | Groups similar motors and flags the one that stands out. Assumes most are healthy and share the same surroundings | Compares machines at one moment, with no limit that adapts. Uses current and vibration | Searched the full text |
| [Bus fleet study](https://doi.org/10.1007/s10618-017-0538-6), Rögnvaldsson and others, 2018 | Finds buses that differ from the rest of the fleet, over almost four years | Not checked in detail | Abstract only |
| [Motors with drift](https://arxiv.org/abs/2406.08030), Tveten and Stakkeland, 2024 | Adapts after a delay, so a fault isn't learned as normal. Tells drift from a fault by its size and how long it lasts | It doesn't say what happens with a fault that grows slowly. We think that could look like drift. It doesn't compare motors | Main method sections |
| [Failures or domain shifts](https://arxiv.org/abs/2603.18032), Wojak-Strzelecka and others, a 2024 workshop paper, on arXiv since 2026 | Detects a change in a steel factory, then a person decides if it is a fault | No comparison with other machines. Gradual changes are a stated limit | Searched the full text |
| [Administrators with new habits](https://doi.org/10.70687/2pav8447), Trinh and others, 2026 | If most people in the same job change together, it corrects what counts as normal. It never learns from suspicious days, so slow misuse isn't learned | Simulated data only, 40 people in the group that changed. No sound, and nothing like noise that hides a fault | Full text |
| [Wind turbines that age](https://doi.org/10.1109/ascc70886.2026.11701823), Dou and others, 2026 | Five years of real temperatures from four turbines. Comparing each with the other three cut false alarms from 27.2% to 2.9%. A limit that adapts cut them to 4.0%, but it got used to slow faults: it found two of the six heat faults, and comparing found four | Of all 90 faults, comparing found only 8 and adapting 21. The other turbines don't decide when to learn. No sound | Full text, free copy |
| [Satellite groups](https://doi.org/10.3390/aerospace13020176), Azadmanesh and others, 2026 | Stops learning whenever the score is too high, so a fault never becomes normal. The group's average then shows whether one satellite or the leader is wrong | It also stops when the whole group changes, so it can't get used to a new normal for everyone. One simulated group of four | Full text |
| [Turbine and farm](https://doi.org/10.1016/j.isatra.2018.11.041), Lebranchu and others, 2019 | Takes each turbine's error and compares it with the rest of the farm. Better than one turbine alone on four years of real data | Whether any limit adapts. No sound in the abstract | Abstract only |
| [Steadier sound alarms](https://doi.org/10.1109/jiot.2026.3711873), Gong and Lin, 2026 | Smooths the scores of machine sounds over time, so alarms don't flicker. Tested on MIMII, the collection we use | No comparison with sister machines in the abstract | Abstract only |
| [Model factory sounds](https://arxiv.org/abs/2612.49166), Tomono and others, 2026 | Real recordings of four devices on a production line. Five weeks later, a detector called 80 to 95% of the sound of one healthy spray unit strange, but not that of the other | Describes the problem and doesn't test alarm rules. Only two of the devices are alike | Full text |
| [Asking a person](https://arxiv.org/abs/2408.05493), Ho and others at Hitachi, 2024 | Asks for labels on the strangest clips and on some random ones, and updates the sound detector with them | No comparison with other machines | Full text |
| [Correcting a detector by hand](https://arxiv.org/abs/2608.17775), Abbas and others, 2026 | An expert corrects a detector for product photos by adding a photo to its normal ones, as we do with sounds. Choosing the photos cleverly was no better than taking any | Photos, and no comparison with other machines. The expert is simulated, as in our test | Abstract only |
| [Labels for a fleet](https://doi.org/10.1080/24725854.2022.2074579), Peng and others, 2022 | Chooses which samples from a large fleet an expert should label, so that few labels are enough | The abstract doesn't say that the other vehicles help to choose, or answer instead of the expert | Abstract only |
| [Asking about the strangest first](https://arxiv.org/abs/2611.03250), Sasli and Coughlin, 2026 | An expert confirms examples of a new class. Confirming the strangest ones taught the system less than confirming random ones, in all three tests | Photos, heart signals and gravitational-wave data, no machines. It is about teaching a system, and we only ask which machine is broken | Full text |
| [Scene-aware limits](https://arxiv.org/abs/2111.10897), Singh and others, 2021 | Picks an alarm limit for machine sound from three noise levels | Doesn't adapt over time or use other machines | Full text |
| [Sound detector on small boards](https://arxiv.org/abs/2611.15465), Zewail and others, 2026 | Keeps learning while it runs, but only from sounds it has judged normal | One machine at a time, with no comparison | Searched the full text |
| [Two machines at once](https://doi.org/10.3390/electronics15225413), Ogbebor and others, 2026 | Plays a second machine over the first, with recordings from MIMII. Detectors get much worse. For some machines a new alarm limit repairs most of it, but for the one with short bursts of sound no limit helps | No limit that adapts over time in the abstract | Abstract only |
| [Patent on gas turbines](https://patents.google.com/patent/JP5940676B2/en), EPRI, filed in 2011 | Compares the pressure waves of each combustor with those of the others. What counts as normal can be the average of a recent time window | The other combustors don't decide when that average moves | Searched the translated text |
| [Patent on machine sound](https://patents.google.com/patent/US12190904B2/en), NTT, filed in 2019 | Learns normal sound from other machines of the same kind, then adjusts to a new machine with a few of its own normal sounds | This happens once, before use. It doesn't compare machines at the same hour | Searched the full text |

Sensor networks have used a similar vote for years: if the neighbours see it too, it is an event, and if only one sensor sees it, that sensor is probably broken ([Krishnamachari and Iyengar](https://ceng.usc.edu/~bkrishna/research/papers/KrishnamachariIyengarBayesianEventDetectionTC03.pdf)).

## What this changes

"We compare sister machines" can't be the new part, and since December 2026 neither can "the group decides when to learn". "Stop learning during an alarm" isn't new either: the satellite paper does it, and so does a paper on machine sound from November 2026. These questions still look open:

1. Does it work for machine sound, with only two or three sister machines instead of 40?
2. Factory noise raises the scores of healthy machines and hides the faults of broken ones at the same time. Which rule copes best with both?
3. Is a rule that learns worth it at all, or is subtracting the sisters' score enough? The wind turbine study points to subtracting, but with only six heat faults.
4. Can the sisters decide when to ask a person, so fewer questions are needed? We searched for this on 1 January 2027 with alphaXiv, Consensus (40 results) and one web search. We found papers on groups of machines and papers on asking an expert, but none that lets the group choose or answer the questions.
5. Does it help if the sister machines decide about the alarm, and a person only confirms which machine is broken? We searched for this on 2 January 2027 with alphaXiv, Consensus (40 results, by title and some abstracts) and one web search. We found no paper that joins the two.

The paper therefore has to be a fair comparison that is useful whichever rule wins. The rules of that test are in the [log](../log.md).

The experiment also needs two simpler rules that already use the sister machines. Without them, a reviewer will ask why ours is needed:

- Vote: alarm only if the machine is unusual compared with its own past and with its sisters. This is close to TRANTOR.
- Subtract: take the sisters' middle score away from the machine's score, and keep the limit fixed. The two wind turbine papers do something similar.

If either rule does as well as ours, the paper has to say so.

We tested all three in step 5, and again with a better valve detector. Ours gives the fewest false alarms, but both of the others find more of the faults that grow while the room is noisy, and subtract gives almost as few false alarms ([log](../log.md)). On 2 January 2027 we also gave vote and subtract a worker who confirms the fault. Subtract then finds as many faults as ours with fewer false alarms, so the answer to question 3 is that subtracting is enough ([numbers](../log.md#the-comparison)).

## Still to check

- Read how TRANTOR combines its two answers and how small its groups are. The article isn't free. The author's [thesis](https://hh.diva-portal.org/smash/get/diva2:1634156/FULLTEXT02.pdf) describes the same system and should be, but the university's site was down for maintenance when we tried.
- Repeat these searches in Google Scholar and IEEE Xplore themselves. So far we have only seen the IEEE papers that other searches list. In Consensus we went through three lists, 140 results in all, by title and read only the closest abstracts. We also know the ten papers that Semantic Scholar lists as citing TRANTOR by title only.
- Search J-PlatPat for Japanese patents. One web search in Japanese found none that lets other machines decide when to change the limit, but that isn't a full patent search.

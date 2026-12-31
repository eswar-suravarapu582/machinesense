# Has anyone checked the sister machines before?

Searched on 24 December 2026 with Consensus, a web search in English and one in Japanese.

Comparing a machine with others like it is an old idea, and it has already cut false alarms in district heating. We found no paper that uses the other machines to decide whether an alarm limit may move, and none that does this with sound.

## Closest papers

| Paper | What it does | What it leaves open | Read |
|---|---|---|---|
| [TRANTOR](https://doi.org/10.1016/j.eswa.2022.116864), Farouq and others, 2022 | Compares a heating substation with its own past and with a small group like it, then combines the two answers. Fewer false alarms, but slower to notice some faults | Whether the other units control how the limit adapts. No sound in the abstract | Abstract only |
| [Fleet framework](https://arxiv.org/abs/1912.12941), Hendrickx and others, 2020 | Groups similar motors and flags the one that stands out. Assumes most are healthy and share the same surroundings | Compares machines at one moment, with no limit that adapts. Uses current and vibration | Searched the full text |
| [Bus fleet study](https://doi.org/10.1007/s10618-017-0538-6), Rögnvaldsson and others, 2018 | Finds buses that differ from the rest of the fleet, over almost four years | Not checked in detail | Abstract only |
| [Motors with drift](https://arxiv.org/abs/2406.08030), Tveten and Stakkeland, 2024 | Adapts after a delay, so a fault isn't learned as normal. Tells drift from a fault by its size and how long it lasts | A fault that grows slowly can look like drift. It doesn't compare motors | Main method sections |
| [Failures or domain shifts](https://arxiv.org/abs/2603.18032), Wojak-Strzelecka and others, 2026 | Detects a change in a steel factory, then a person decides if it is a fault | No comparison with other machines. Gradual changes are a stated limit | Searched the full text |
| [Scene-aware limits](https://arxiv.org/abs/2111.10897), Singh and others, 2021 | Picks an alarm limit for machine sound from three noise levels | Doesn't adapt over time or use other machines | Full text |

Sensor networks have used a similar vote for years: if the neighbours see it too, it is an event, and if only one sensor sees it, that sensor is probably broken ([Krishnamachari and Iyengar](https://ceng.usc.edu/~bkrishna/research/papers/KrishnamachariIyengarBayesianEventDetectionTC03.pdf)).

## What this changes

"We compare sister machines" can't be the new part. These questions still look open:

1. Can the sister machines decide when an alarm limit may move, so that a slow fault isn't learned as normal?
2. Does it work for machine sound, with only three sister machines?
3. Can the same check decide when to ask a person, so fewer questions are needed?

The experiment also needs two simpler rules that already use the sister machines. Without them, a reviewer will ask why ours is needed:

- **Vote:** alarm only if the machine is unusual compared with its own past and with its sisters. This is close to TRANTOR.
- **Subtract:** take the sisters' middle score away from the machine's score, and keep the limit fixed.

If either rule does as well as ours, the paper has to say so.

We tested all three in step 5, and again with a better valve detector. Ours gives the fewest false alarms, but both of the others find more of the faults that grow while the room is noisy, and subtract gives almost as few false alarms ([log](../log.md)).

## Still to check

- Read TRANTOR in full, mainly how it combines the two answers and how small its groups are. The publisher's page needs library access.
- Consensus showed only three papers per search, so repeat these searches in Google Scholar and IEEE Xplore, and look through the papers that cite TRANTOR.
- Search J-PlatPat for Japanese patents.

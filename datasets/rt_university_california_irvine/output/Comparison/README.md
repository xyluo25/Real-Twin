# UC Irvine | One-hour simulation comparison

The three simulators used the [same saved concrete scenario](../ConcreteScenario/README.md) for 08:00–09:00. Each requested **11,512 vehicles** at 71 entries. RealTwin flags 36 of those entries for calibration. The reruns used seed 812 and a 0.1-second step. There was no warm-up or extra time to clear queues.

## What changed?

| Measure | Before | After | Change |
| --- | ---: | ---: | ---: |
| Vissim vehicles removed | 102 | 99 | -3 |
| Removed after waiting 60 seconds | 102 | 97 | -5 |
| Removed after missing a connector | 0 | 2 | +2 |
| Aimsun turns missed | 194 | 32 | -162 |
| SUMO teleports | 33 | 33 | 0 |

A Vissim removal ends a vehicle's trip before it can exit. An Aimsun missed turn means a driver could not make the intended turn and may continue travelling. A SUMO teleport relocates a vehicle. The three events have different meanings. Compare each measure with its own earlier run.

| Simulator | Entered | Exited | Inside at 09:00 | Waiting outside | Speed (km/h) |
| --- | ---: | ---: | ---: | ---: | ---: |
| SUMO | 10,725 → 10,725 | 10,044 → 10,044 | 681 → 681 | 787 → 787 | 31.72 → 31.72 |
| Aimsun | 11,450 → 11,450 | 10,924 → 10,920 | 526 → 530 | 5 → 5 | 45.34 → 45.72 |
| Vissim | 10,613 → 10,633 | 9,638 → 9,583 | 873 → 951 | 899 → 879 | 23.61 → 23.33 |

Numbers read **before → after**. [Local results](summary.csv) include the totals used to calculate speed, which divides distance by travel time for all vehicles including unfinished trips. End-of-hour queues, lane selection, arrival sampling and signal actuation can all affect exits. A higher exit count alone cannot establish accuracy.

## Vissim

The model now gives drivers time to choose a lane before they reach a short, multilane entry. It allows one second to receive the route and three seconds per possible lane change at the saved speed limit. The number of upstream extensions changed from 0 to 2. The original lane connections and the 60-second removal threshold are unchanged.

| Vissim run | Missed connector | Lane timeout | All removals | Exits |
| --- | ---: | ---: | ---: | ---: |
| Before | 0 | 102 | 102 | 9,638 |
| Entry space and lane choices | 0 | 99 | 99 | 9,627 |
| Plus paths to serving lanes | 2 | 97 | 99 | 9,583 |

The middle row is a separate one-hour diagnostic run with the same seed. The last row adds a check on the path through a lane addition. When the shortest path puts a vehicle in a lane that cannot serve the next turn, RealTwin uses an existing parallel path only if it also accepts every upstream lane of the original path. If the previous path reaches a lane with a detector, the new path must reach a detected lane serving the next turn. This helps drivers request a green light. If an earlier connector already limits the arrival lanes, every lane on the new path into the approach must serve the next turn. The external roads, final turn and weights stay unchanged. The [lane path check](lane_paths.csv) lists the corrections for 78 of 830 static routes. This includes routes with zero assigned vehicles. Native lane numbers start at 1 on the right.

Decision 227, route 2 enters `-11223.181` from `-11223`. The original path led to lane 1. The next turn uses lanes 2 and 3. The revised path reaches lane 3 and accepts all original upstream lanes. This route recorded **2 → 0 removals**.

### Where were vehicles removed?

| Decision / route | Incoming → outgoing | Removal link | Reason | Removed before → after |
| --- | ---: | ---: | ---: | ---: |
| 156 / 3 | `-12364.78` → `-11877` | 491 | Lane change timeout | 25 → 22 |
| 78 / 4 | `-12059` → `-11015` | 458 | Lane change timeout | 15 → 16 |
| 94 / 2 | `-11877` → `-11134` | 407 | Lane change timeout | 13 → 16 |
| 183 / 4 | `-11722.90` → `-11775` | 366 | Lane change timeout | 12 → 11 |

Across all routes whose intermediate path changed, removals went from 2 to 0. Traffic on other routes may also change when a queue clears.

On the most affected route, the next connector on native link 491 begins 17.88 m from the start of the link and serves lane 1. Check available gaps, incoming lanes and queues. The warning identifies where the vehicle was removed. It cannot establish why a gap was unavailable.

Of the remaining removals, 85 occurred on routes whose approach has at least one observation or a supplied turn ratio. The other 14 used approaches without those data. The affected link can be upstream of the intended turn. Check the arrival lane and queue on the preceding road when investigating a timeout.

- [The route comparison](vissim_changes.csv) lists every affected decision, route, link and cause. Positive change means more removals. Use the MovementID to find the turn in the saved scenario. A blank LinkID denotes a native internal link or connector. The distance columns give metres to the next connector on that link, measured from the decision when DecisionHere is true or from the link start otherwise. Blank distance fields mean the link is absent from that version of the route or is itself a connector.
- [The current removal log](vissim_removals.csv) groups messages from the run's `_001.err` file by their native IDs. [The model guide](../VISSIM/README.md) explains the network, controllers, input locations and routing files.

### Did more vehicles reach the original road?

10,633 passed the upstream or regular input counters. **10,631** passed counters on the original roads. Those are two views of the same vehicles. For the 71 locations measured at the original road in both runs, the total was **10,613 → 10,631**. Previous counters on extensions are excluded from this comparison.

The largest difference between requested vehicles and original road crossings was on `-11251`, with 1,963 requested and 1,495 crossing. See [entry counts](../VISSIM/entry_counts.csv). A late arrival can still be upstream of its counter at 09:00. The extra space can store vehicles and adds distance to network averages.

From 08:45 to 09:00, 2 → 2 original road links recorded at least 900 vehicle-seconds and zero vehicle distance. A standing queue can persist even if Vissim reports few removals. Check the signal calls and downstream queues on `-11183`, `-11887.141`. The [checks file](input_checks.json) lists the affected roads and vehicle-seconds.

### Which exits can a driver reach?

At **4 unmeasured decisions** the route starts too late for a last-minute lane change. Vissim now shares the weight equally among ordinary exits reachable from the current lane. Parallel paths to the same exit share that weight. Every lane must have a way out. A measured zero or a supplied turn share prevents this change for the entire approach.

The [lane rules](lane_choices.csv) cover 32 movement and interval rows. AllowedNativeLanes uses Vissim numbers starting at 1. The last two columns show total vehicle-metres on the first connector, taken from the link evaluation database. They indicate use of the path. They do not count completed turns. A lane may carry no traffic, so even an exit with a positive default weight may see none.

## Aimsun

RealTwin now uses approach speed and the lanes serving active turns to start mandatory lane changes earlier. It uses one critical distance per road type so the setting also applies upstream. It allows three seconds per lane for up to two urgent changes and caps increases at half the normal look-ahead distance. The [native mapping](../AIMSUN/network_mapping.json) records the change for Primary from 40 to 147.54 m. Turn speeds, allowed lanes and the waiting rule are unchanged.

| Incoming → outgoing | Turn | Road length (m) | Lanes serving turn | Misses before → after |
| --- | ---: | ---: | ---: | ---: |
| `-10545.561` → `-10521` | thru | 52.04 | 3 of 4 | 43 → 25 |
| `-11237.845` → `-11228` | thru | 91.98 | 2 of 4 | 18 → 2 |
| `-11203.106` → `-E3` | left | 42.33 | 1 of 4 | 15 → 1 |

[The movement comparison](aimsun_changes.csv) includes resolved and new cases, plus turn counts, road length and lane ranges. Aimsun lane 0 is on the left. FreeFlowSeconds divides the saved approach length by its speed limit. It is a screening estimate, since actual travel time depends on the queue and speed. Check short sections and merges with only one serving lane against field counts. [The current list](aimsun_missed_turns.csv) also provides native turn IDs. Aimsun recorded 0 lost vehicles inside and 0 lost vehicles outside.

## Input and result checks

- [Entry demand](entry_demand.csv) matched the saved counts in all 284 entry and interval combinations. Each row covers 15 minutes. Multiply counts by four to compare with hourly rates.
- [The turn shares file](turn_shares.csv) compares 3,344 movement and interval combinations. The stored Vissim weights match after summing paths by exit and normalizing. A blank VissimAppliedPercent means lane choice determines the applied weights. The percentages describe planned choices. Actual turning counts can differ.
- [Signal offsets](offsets.csv) matched for all 24 controllers. The table reports seconds. Each Vissim controller file stores tenths of a second. The controllers can respond differently to vehicle detections.
- [Network checks](input_checks.json) cover 524 road links, 836 saved movements and 1,541 source lane pairs across 1,010 road pairs traced in Vissim. Aimsun turn endpoints, lane ranges, speeds, signal permissions and detectors were checked against the previous model.
- [SUMO](../SUMO/README.md) produced the same totals as before, including 0 collisions and 33 emergency braking events. The [log](../SUMO/run.log) contains 4 warnings about missing controlling detectors. Check them before relying on actuated signal results.


### Reproduce the totals

1. For SUMO, use inserted, running and waiting in `run_statistics.xml`. Count trips with nonnegative arrival in `trips.xml` for exits.
2. For [Aimsun](../AIMSUN/README.md), use MISYS for the replication ID with sid and ent equal to zero. Read input_count, vOut, vIn, vWait and missedTurnings. The sum of missedVehicles in MITURN matches the system total. Aimsun samples arrivals from rates, so the number offered can differ from the requested count.
3. For Vissim, use run 1 in the evaluation database. Sum VehArr over four intervals for all classes. Read VehAct and DemandLatent in the last interval. Subtract DemandLatent from requested demand to get admissions. Check that admissions equal exits plus vehicles inside plus removals.

## All six datasets

| Corridor | Vissim removals | Aimsun misses | Vissim exits | Aimsun exits | SUMO exits |
| --- | ---: | ---: | ---: | ---: | ---: |
| Atlanta Northside Dr | 325 → 65 | 5 → 0 | 6,825 → 8,092 | 8,584 → 8,651 | 8,821 |
| Chattanooga MLK | 14 → 14 | 0 → 0 | 3,934 → 3,933 | 4,014 → 4,016 | 3,960 |
| Chicago Roosevelt | 80 → 0 | 42 → 24 | 3,486 → 3,558 | 3,556 → 3,549 | 3,597 |
| Nashville Murfreesboro Pike | 110 → 94 | 43 → 2 | 5,708 → 5,755 | 6,030 → 6,021 | 6,019 |
| Phoenix | 49 → 16 | 2 → 0 | 9,186 → 9,318 | 9,710 → 9,718 | 9,169 |
| UC Irvine | 102 → 99 | 194 → 32 | 9,638 → 9,583 | 10,924 → 10,920 | 10,044 |
| **Total** | 680 → 288 | 286 → 58 | 38,777 → 40,239 | 42,818 → 42,875 | 41,610 |

Use [before and after totals](before_after.csv) for a summary and [all 36 result rows](all_corridors.csv) for individual runs. The [baseline snapshot](BeforeLaneChanges/README.md) preserves the prior models, logs and comparison tables. The prior one-hour run is labelled `final` in the archived comparison. The earlier `Before/` archive concerns an older change.

These runs test the adapters with one random seed. Field turning counts, travel times and more seeds are needed for calibration.

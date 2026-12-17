# Nashville Murfreesboro Pike | One-hour simulation comparison

The three simulators used the [same saved concrete scenario](../ConcreteScenario/README.md) for 08:00–09:00. Each requested **6,296 vehicles** at 33 entries. RealTwin flags 7 of those entries for calibration. The reruns used seed 812 and a 0.1-second step. There was no warm-up or extra time to clear queues.

## What changed?

| Measure | Before | After | Change |
| --- | ---: | ---: | ---: |
| Vissim vehicles removed | 110 | 94 | -16 |
| Removed after waiting 60 seconds | 110 | 94 | -16 |
| Removed after missing a connector | 0 | 0 | 0 |
| Aimsun turns missed | 43 | 2 | -41 |
| SUMO teleports | 0 | 0 | 0 |

A Vissim removal ends a vehicle's trip before it can exit. An Aimsun missed turn means a driver could not make the intended turn and may continue travelling. A SUMO teleport relocates a vehicle. The three events have different meanings. Compare each measure with its own earlier run.

| Simulator | Entered | Exited | Inside at 09:00 | Waiting outside | Speed (km/h) |
| --- | ---: | ---: | ---: | ---: | ---: |
| SUMO | 6,296 → 6,296 | 6,019 → 6,019 | 277 → 277 | 0 → 0 | 39.17 → 39.17 |
| Aimsun | 6,242 → 6,242 | 6,030 → 6,021 | 212 → 221 | 0 → 0 | 41.28 → 40.98 |
| Vissim | 6,190 → 6,245 | 5,708 → 5,755 | 372 → 396 | 106 → 51 | 24.10 → 23.80 |

Numbers read **before → after**. [Local results](summary.csv) include the totals used to calculate speed, which divides distance by travel time for all vehicles including unfinished trips. End-of-hour queues, lane selection, arrival sampling and signal actuation can all affect exits. A higher exit count alone cannot establish accuracy.

## Vissim

The model now gives drivers time to choose a lane before they reach a short, multilane entry. It allows one second to receive the route and three seconds per possible lane change at the saved speed limit. The number of upstream extensions changed from 0 to 4. The original lane connections and the 60-second removal threshold are unchanged.

| Vissim run | Missed connector | Lane timeout | All removals | Exits |
| --- | ---: | ---: | ---: | ---: |
| Before | 0 | 110 | 110 | 5,708 |
| Entry space and lane choices | 0 | 100 | 100 | 5,756 |
| Plus paths to serving lanes | 0 | 94 | 94 | 5,755 |

The middle row is a separate one-hour diagnostic run with the same seed. The last row adds a check on the path through a lane addition. When the shortest path puts a vehicle in a lane that cannot serve the next turn, RealTwin uses an existing parallel path only if it also accepts every upstream lane of the original path. If the previous path reaches a lane with a detector, the new path must reach a detected lane serving the next turn. This helps drivers request a green light. If an earlier connector already limits the arrival lanes, every lane on the new path into the approach must serve the next turn. The external roads, final turn and weights stay unchanged. The [lane path check](lane_paths.csv) lists the corrections for 2 of 251 static routes. This includes routes with zero assigned vehicles. Native lane numbers start at 1 on the right.

Decision 17, route 3 enters `-117064.516` from `-117064.479`. The original path led to lane 1. The next turn uses lanes 3 and 4. The revised path reaches lanes 2 and 3 and accepts all original upstream lanes. This route recorded **8 → 0 removals**.

### Where were vehicles removed?

| Decision / route | Incoming → outgoing | Removal link | Reason | Removed before → after |
| --- | ---: | ---: | ---: | ---: |
| 61 / 4 | `-124517.50` → `-117135` | 88 | Lane change timeout | 32 → 34 |
| 38 / 1 | `-121606` → `-119896` | 81 | Lane change timeout | 29 → 33 |
| 52 / 2 | `-112788.312` → `-118821` | 16 | Lane change timeout | 9 → 7 |
| 30 / 4 | `-121333` → `-119884` | 79 | Lane change timeout | 7 → 7 |

Across all routes whose intermediate path changed, removals went from 8 to 0. Traffic on other routes may also change when a queue clears.

On the most affected route, the next connector on native link 88 begins 30.03 m from the start of the link and serves lane 1. Check available gaps, incoming lanes and queues. The warning identifies where the vehicle was removed. It cannot establish why a gap was unavailable.

Of the remaining removals, 94 occurred on routes whose approach has at least one observation or a supplied turn ratio. The other 0 used approaches without those data. The affected link can be upstream of the intended turn. Check the arrival lane and queue on the preceding road when investigating a timeout.

- [The route comparison](vissim_changes.csv) lists every affected decision, route, link and cause. Positive change means more removals. Use the MovementID to find the turn in the saved scenario. A blank LinkID denotes a native internal link or connector. The distance columns give metres to the next connector on that link, measured from the decision when DecisionHere is true or from the link start otherwise. Blank distance fields mean the link is absent from that version of the route or is itself a connector.
- [The current removal log](vissim_removals.csv) groups messages from the run's `_001.err` file by their native IDs. [The model guide](../VISSIM/README.md) explains the network, controllers, input locations and routing files.

### Did more vehicles reach the original road?

6,243 passed the upstream or regular input counters. **6,212** passed counters on the original roads. Those are two views of the same vehicles. For the 33 locations measured at the original road in both runs, the total was **6,189 → 6,212**. Previous counters on extensions are excluded from this comparison.

The largest difference between requested vehicles and original road crossings was on `-121606`, with 395 requested and 319 crossing. See [entry counts](../VISSIM/entry_counts.csv). A late arrival can still be upstream of its counter at 09:00. The extra space can store vehicles and adds distance to network averages.

From 08:45 to 09:00, 0 → 0 original road links recorded at least 900 vehicle-seconds and zero vehicle distance. A standing queue can persist even if Vissim reports few removals.

### Which exits can a driver reach?

All 996 Vissim turn and interval combinations still use the saved static weights.

## Aimsun

RealTwin now uses approach speed and the lanes serving active turns to start mandatory lane changes earlier. It uses one critical distance per road type so the setting also applies upstream. It allows three seconds per lane for up to two urgent changes and caps increases at half the normal look-ahead distance. The [native mapping](../AIMSUN/network_mapping.json) records the change for Primary from 40 to 134.10 m. Turn speeds, allowed lanes and the waiting rule are unchanged.

| Incoming → outgoing | Turn | Road length (m) | Lanes serving turn | Misses before → after |
| --- | ---: | ---: | ---: | ---: |
| `-B29.202` → `-118654` | thru | 63.29 | 2 of 4 | 3 → 1 |
| `-125221.102` → `-119883` | left | 240.02 | 1 of 4 | 0 → 1 |

[The movement comparison](aimsun_changes.csv) includes resolved and new cases, plus turn counts, road length and lane ranges. Aimsun lane 0 is on the left. FreeFlowSeconds divides the saved approach length by its speed limit. It is a screening estimate, since actual travel time depends on the queue and speed. Check short sections and merges with only one serving lane against field counts. [The current list](aimsun_missed_turns.csv) also provides native turn IDs. Aimsun recorded 0 lost vehicles inside and 0 lost vehicles outside.

## Input and result checks

- [Entry demand](entry_demand.csv) matched the saved counts in all 132 entry and interval combinations. Each row covers 15 minutes. Multiply counts by four to compare with hourly rates.
- [The turn shares file](turn_shares.csv) compares 996 movement and interval combinations. The stored Vissim weights match after summing paths by exit and normalizing. A blank VissimAppliedPercent means lane choice determines the applied weights. The percentages describe planned choices. Actual turning counts can differ.
- [Signal offsets](offsets.csv) matched for all 12 controllers. The table reports seconds. Each Vissim controller file stores tenths of a second. The controllers can respond differently to vehicle detections.
- [Network checks](input_checks.json) cover 156 road links, 249 saved movements and 454 source lane pairs across 299 road pairs traced in Vissim. Aimsun turn endpoints, lane ranges, speeds, signal permissions and detectors were checked against the previous model.
- [SUMO](../SUMO/README.md) produced the same totals as before, including 0 collisions and 6 emergency braking events. The [log](../SUMO/run.log) contains 0 warnings about missing controlling detectors. Check them before relying on actuated signal results.
- Aimsun uses one continuous destination lane range for `D4405/-117064.516/-117061`. Check the gap against the original lane pairs.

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

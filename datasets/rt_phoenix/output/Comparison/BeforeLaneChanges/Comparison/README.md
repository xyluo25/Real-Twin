# Phoenix vehicle counts, 08:00–09:00

All three simulators completed 3,600 seconds using the [same saved roads, counts and signals](../ConcreteScenario/README.md). Each model requested **9,843 vehicles** across 67 entries. 52 entries are flagged for calibration. These are single runs with seed 812, a 0.1 s simulation step and no warm-up or clearance period. The hour ends at 09:00 even if vehicles are still travelling.

## How many vehicles made it through?

| Simulator | Entered | Exited | Still inside | Waiting outside | Speed (km/h) |
| --- | ---: | ---: | ---: | ---: | ---: |
| SUMO | 9,431 | 9,169 | 262 | 412 | 28.20 |
| Aimsun | 9,904 | 9,710 | 194 | 0 | 34.34 |
| Vissim | 9,499 | 9,186 | 264 | 344 | 26.18 |

Compared with SUMO, Aimsun recorded **541 more exits** and Vissim recorded **17 more exits**. Vissim also removed **49** vehicles during the run. They are included in entries and excluded from exits and vehicles still inside.

The speed column divides total vehicle-kilometres by total vehicle-hours, including travel within the hour by vehicles still inside. The engines model intersection geometry, entry queues, signal actuation and lane changes differently. A higher exit count alone cannot tell which model best describes the real corridor.

## What changed in RealTwin?

| Measure | Before | Final |
| --- | ---: | ---: |
| SUMO entries | 9,372 | 9,431 |
| SUMO exits | 9,100 | 9,169 |
| SUMO teleports | 18 | 2 |
| SUMO simulated collisions | 9 | 0 |

SUMO now chooses an entry lane that serves the route. Vehicle IDs, planned departure times and route edges match the original run.
The saved network lacked paths inside intersections. Changing only the entry lane left 9 simulated collisions. Rebuilding the missing paths in the SUMO export allows vehicles turning after stopping on red to yield inside the junction. RealTwin verified the original road IDs, lane connections and signal indices.

RealTwin now uses the saved lane ranges for 37 connections outside the measured turns in Aimsun. The original native model already had those lane ranges. Its completed run is used for the final result.

Vissim used the same native network and routing logic throughout this comparison. Network and link evaluation were enabled for the hour. All native paths between mapped roads were checked against the source lane connections. The [before folder](../../Before/) preserves the original SUMO setup and statistics and, where a model changed, the original Aimsun model and results.

## Where to investigate

- **SUMO** recorded 2 teleports, 0 simulated collisions and 8 emergency braking events. A teleport is a simulated vehicle relocation. [The log](../SUMO/run.log) contains 13 warnings about missing controlling detectors. Check the indicated lanes and phases before using actuated timing results.
- **Aimsun** counted 2 missed turns and 0 lost vehicles. A driver can miss a turn and continue. The largest count was 1 at `347/-9984.134/-9811`. See [missed turns by movement](aimsun_missed_turns.csv).
- **Vissim** removed 48 vehicles after waiting 60 seconds for a lane change and 1 that did not reach the next connector. The most frequent affected route was decision 226, route 2, on native link 6 (41 vehicles). See [removals by route](vissim_removals.csv). A blank LinkID means the native link is internal to the model.
- **Entry queues** are measured at the boundary. Vissim recorded 344 waiting outside at 09:00. Its [temporary counters](../VISSIM/entry_counts.csv) recorded 9,499 vehicles passing within 2 metres of entry. The largest difference from demand was 344 on link `-10033` (Vissim input link 6). The counters can miss vehicles admitted just before the cutoff.
- Phoenix junction 4 has conflicting source signal indications. Verify the timing and permitted turns in the source before interpreting this junction.

## Check the input agreement

- [Entry demand](entry_demand.csv) agrees for all 268 entry and 15-minute interval combinations. Counts are vehicles per interval. Divide hourly rates by four to reproduce them.
- [Turn shares](turn_shares.csv) agree across 3,056 movement and interval combinations. For Vissim, sum parallel route weights to the same destination and divide by the approach total. Shares include assumptions for unmeasured turns.
- [Offsets](offsets.csv) agree for 13 exported controllers. The comparison uses seconds at the export reference point. Each Vissim controller file was checked in tenths of a second. Actual green times can still vary with detector calls.

## How to reproduce the counts

- [SUMO](../SUMO/README.md) reports inserted, running and waiting vehicles in `run_statistics.xml`. Count trips with a nonnegative arrival in `trips.xml` for exits. Unfinished trips are included in distance and duration.
- [Aimsun](../AIMSUN/README.md) stores results in SQLite. Use MISYS for the replication ID with sid = 0 and ent = 0. Read input_count, vOut, vIn and vWait for the four counts in the first table. Aimsun samples arrivals from rates, so entries plus the outside queue can differ from requested demand. MITURN records missed turns.
- [Vissim](../VISSIM/README.md) stores four 900-second intervals in `.results/1.db`. For all vehicle classes combined, sum VehArr and use the last VehAct and DemandLatent. Subtract DemandLatent from requested vehicles for admissions. This equals exits plus vehicles still inside plus the removals recorded in `_001.err`.

See [the local results](summary.csv) and [all six corridors](all_corridors.csv) for the numeric values. Empty cells indicate measures that belong to a different engine. The before rows cover rerun models only. All runs require field validation and multiple seeds before drawing performance conclusions.

## All six corridors

| Corridor | Requested | SUMO exits | Aimsun exits | Vissim exits |
| --- | ---: | ---: | ---: | ---: |
| Atlanta Northside Dr | 9,109 | 8,821 | 8,584 | 6,825 |
| Chattanooga MLK | 4,020 | 3,960 | 4,014 | 3,934 |
| Chicago Roosevelt | 3,639 | 3,597 | 3,556 | 3,486 |
| Nashville Murfreesboro Pike | 6,296 | 6,019 | 6,030 | 5,708 |
| Phoenix | 9,843 | 9,169 | 9,710 | 9,186 |
| UC Irvine | 11,512 | 10,044 | 10,924 | 9,638 |
| Total | 44,419 | 41,610 | 42,818 | 38,777 |

<!-- RealTwin scenario files -->
# Vissim scenario

Open `nashville_murfreesboro_pike_demand_signals.inpx` in PTV Vissim to run this scenario.

The simulation runs from 28800 to 32400 seconds after midnight. Requested demand is **6,296 vehicles** across 33 entries. RealTwin flags 7 entries for calibration. Check `Demand/inflow.csv` in the saved concrete scenario before interpreting zero counts.

## Scenario files

| File | Purpose |
| --- | --- |
| `nashville_murfreesboro_pike.inpx` | Imported network before adding traffic. |
| `nashville_murfreesboro_pike_demand.inpx` | Network with vehicle inputs and time-dependent static routes. |
| `nashville_murfreesboro_pike_demand_signals.inpx` | Complete model with traffic, signal heads, detectors and controllers. |
| `rbc_timings_1.prbc` | Ring-barrier timings for Synchro intersection `D4405`. |
| `rbc_timings_2.prbc` | Ring-barrier timings for Synchro intersection `D4414`. |
| `rbc_timings_3.prbc` | Ring-barrier timings for Synchro intersection `D4422`. |
| `rbc_timings_4.prbc` | Ring-barrier timings for Synchro intersection `D4425`. |
| `rbc_timings_5.prbc` | Ring-barrier timings for Synchro intersection `D4446`. |
| `rbc_timings_6.prbc` | Ring-barrier timings for Synchro intersection `D4448`. |
| `rbc_timings_7.prbc` | Ring-barrier timings for Synchro intersection `D4454`. |
| `rbc_timings_8.prbc` | Ring-barrier timings for Synchro intersection `D4457`. |
| `rbc_timings_9.prbc` | Ring-barrier timings for Synchro intersection `D4463`. |
| `rbc_timings_10.prbc` | Ring-barrier timings for Synchro intersection `D4464`. |
| `rbc_timings_11.prbc` | Ring-barrier timings for Synchro intersection `D4466`. |
| `rbc_timings_12.prbc` | Ring-barrier timings for Synchro intersection `D4477`. |
| `links.csv` | Matches saved link IDs to native link numbers. |
| `network_mapping.csv` | Connects each saved movement to its approach, internal path and exit. |
| `scenario.json` | Records input rates, relative route weights, controller IDs, entry links and warnings. |
| `nashville_murfreesboro_pike.xodr` | OpenDRIVE network with numeric road IDs for native import. |
| `road_mapping.csv` | Crosswalk from the original saved link IDs to the numeric road IDs. |

## Using these files

- Keep the listed .prbc files beside the model. Their timing values are in tenths of a second.
- Vissim saves display settings in .layx files, warnings in .err files and evaluation output in .results folders.
- Sum parallel route weights by exit before normalizing by approach. Check meta.entry_links for extra lane selection space before short entries. Use the original road boundaries for counts and travel times. The paths in meta.lane_aligned_routes use existing connectors to reach the lane for the next turn. Each path lists the native link and connector numbers in travel order. For decisions in meta.lane_choice_formulas, vehicles choose among exits reachable from their current lane. These unmeasured decisions use formulas instead of RelFlow.
- See `meta.notes` in `scenario.json` for short routing distances. For a missed connection in the run's .err file, look up the native link number in `links.csv` and check the approach lanes before the next turn. A vehicle removed after waiting for a lane change does not count as an arrival. Check both the .err file and the network performance results.
- Where an approach has no measured split, ordinary exits normally share demand equally. U-turns receive zero when another exit exists.
<!-- End RealTwin scenario files -->

## One-hour validation run

The complete model collects link and network performance every 15 minutes. Open the `.results/1.db` SQLite file for run 1. The `_001.err` file records vehicles removed while trying to change lanes and vehicles that could not reach their next connector.

The separate file `entry_counts.csv` records vehicles crossing temporary counters within 2 metres of the beginning of each entry lane. The counters were added through COM for this check. A vehicle may enter just before the hour ends and still be upstream of its counter. Use the network totals in the comparison for the number admitted. A different InputLinkNo marks an upstream extension.

In [entry_counts.csv](entry_counts.csv), CrossedMarker counts vehicles passing the input counter. CrossedOriginal counts vehicles passing the start of the original road. These are two views of the same traffic. Never add them together. PreviousCrossedMarker is comparable with CrossedOriginal only where PreviousInputLinkNo equals LinkNo_Vissim. The counters are temporary and are absent from the saved model.

See [the comparison](../Comparison/README.md) for counts and limitations. Copy the model to a separate folder before rerunning if you want to keep these results.

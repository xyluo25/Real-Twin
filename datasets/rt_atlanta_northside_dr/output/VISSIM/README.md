<!-- RealTwin scenario files -->
# Vissim scenario

Open `atlanta_northside_dr_demand_signals.inpx` in PTV Vissim to run this scenario.

The simulation runs from 28800 to 32400 seconds after midnight. Requested demand is **9,109 vehicles** across 55 entries. RealTwin flags 17 entries for calibration. Check `Demand/inflow.csv` in the saved concrete scenario before interpreting zero counts.

## Scenario files

| File | Purpose |
| --- | --- |
| `atlanta_northside_dr.inpx` | Imported network before adding traffic. |
| `atlanta_northside_dr_demand.inpx` | Network with vehicle inputs and time-dependent static routes. |
| `atlanta_northside_dr_demand_signals.inpx` | Complete model with traffic, signal heads, detectors and controllers. |
| `rbc_timings_128.prbc` | Ring-barrier timings for Synchro intersection `128`. |
| `rbc_timings_133.prbc` | Ring-barrier timings for Synchro intersection `133`. |
| `rbc_timings_241.prbc` | Ring-barrier timings for Synchro intersection `241`. |
| `rbc_timings_273.prbc` | Ring-barrier timings for Synchro intersection `273`. |
| `rbc_timings_282.prbc` | Ring-barrier timings for Synchro intersection `282`. |
| `rbc_timings_310.prbc` | Ring-barrier timings for Synchro intersection `310`. |
| `rbc_timings_334.prbc` | Ring-barrier timings for Synchro intersection `334`. |
| `rbc_timings_386.prbc` | Ring-barrier timings for Synchro intersection `386`. |
| `rbc_timings_399.prbc` | Ring-barrier timings for Synchro intersection `399`. |
| `rbc_timings_40.prbc` | Ring-barrier timings for Synchro intersection `40`. |
| `rbc_timings_418.prbc` | Ring-barrier timings for Synchro intersection `418`. |
| `rbc_timings_85.prbc` | Ring-barrier timings for Synchro intersection `85`. |
| `rbc_timings_1.prbc` | Ring-barrier timings for Synchro intersection `M22`. |
| `rbc_timings_2.prbc` | Ring-barrier timings for Synchro intersection `cluster105_262_cluster_107_364_365_366`. |
| `rbc_timings_3.prbc` | Ring-barrier timings for Synchro intersection `cluster138_70`. |
| `rbc_timings_4.prbc` | Ring-barrier timings for Synchro intersection `cluster141_cluster_140_25`. |
| `rbc_timings_5.prbc` | Ring-barrier timings for Synchro intersection `cluster153_394`. |
| `rbc_timings_6.prbc` | Ring-barrier timings for Synchro intersection `cluster234_347`. |
| `rbc_timings_7.prbc` | Ring-barrier timings for Synchro intersection `cluster_123_124_125`. |
| `rbc_timings_8.prbc` | Ring-barrier timings for Synchro intersection `cluster_61_62_71_76`. |
| `rbc_timings_9.prbc` | Ring-barrier timings for Synchro intersection `cluster_78_79`. |
| `rbc_timings_10.prbc` | Ring-barrier timings for Synchro intersection `cluster_87_90`. |
| `links.csv` | Matches saved link IDs to native link numbers. |
| `network_mapping.csv` | Connects each saved movement to its approach, internal path and exit. |
| `scenario.json` | Records input rates, relative route weights, controller IDs, entry links and warnings. |
| `atlanta_northside_dr.xodr` | OpenDRIVE network with numeric road IDs for native import. |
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

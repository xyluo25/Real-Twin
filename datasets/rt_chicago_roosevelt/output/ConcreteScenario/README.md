<!-- RealTwin scenario files -->
# Concrete scenario for `chicago_roosevelt`

This folder holds the roads, traffic counts and signal timings that RealTwin matched. Keep the whole folder together. You can copy it to another project and prepare simulator files without reopening the matching workbook, Traffic or Control folders.

## Start here

- The network has **119 directed links** and **162 movements**. A movement is one possible turn or crossing.
- **104 movements** have observations. **58** have no GridSmart turn code.
- The boundary requests **3,639 vehicles**. **18 entry links** need calibration. Their initial zero values are placeholders until better estimates are supplied.
- **7 signal plans** are saved. Use SignalID and PhaseID together because different controllers reuse phase numbers.
- The survey spans **08:00:00 to 09:00:00**. Times are seconds after midnight. An interval includes the start and excludes the end.

## How RealTwin made these files

1. During input preparation RealTwin builds `MatchupTable.xlsx` from network connections. Review the road pairs and survey and signal assignments in `MatchupTable_updated.xlsx`.
2. During matching RealTwin reads the reviewed rows and their referenced counts and control records. The concrete scenario links those records to roads, lanes and movements.
3. RealTwin sums the matched counts, calculates entry rates and turn shares, and links signal phases and detectors to movements. It checks the tables before saving.
4. The simulator exporters read this folder. Simulation results and calibration belong outside it. Changing the original workbook does not update a previously saved scenario.

## File guide

A ✓ means RealTwin uses data from that file to prepare the simulator model. A blank means the file supplies no model data for that simulator. Keep the whole folder together because RealTwin also checks files such as `Network/node.csv` when loading.

| file name | SUMO | VISSIM | AIMSUN | Synchro |
| --- | :---: | :---: | :---: | :---: |
| [scenario.json](scenario.json) | ✓ | ✓ | ✓ |  |
| [validation_report.json](validation_report.json) |  |  |  |  |
| [Network/source.net.xml](Network/source.net.xml) | ✓ |  | ✓ |  |
| [Network/source.xodr](Network/source.xodr) |  | ✓ | ✓ |  |
| [Network/node.csv](Network/node.csv) |  |  |  |  |
| [Network/link.csv](Network/link.csv) |  | ✓ | ✓ |  |
| [Network/lane.csv](Network/lane.csv) | ✓ | ✓ | ✓ |  |
| [Network/movement.csv](Network/movement.csv) | ✓ | ✓ | ✓ |  |
| [Network/lane_connection.csv](Network/lane_connection.csv) | ✓ | ✓ | ✓ |  |
| [Demand/observation.csv](Demand/observation.csv) | ✓ | ✓ | ✓ |  |
| [Demand/approach_volume.csv](Demand/approach_volume.csv) |  | ✓ |  |  |
| [Demand/inflow.csv](Demand/inflow.csv) | ✓ | ✓ | ✓ |  |
| [Demand/turning_ratio.csv](Demand/turning_ratio.csv) | ✓ | ✓ | ✓ |  |
| [Signal/signal_plan.csv](Signal/signal_plan.csv) | ✓ | ✓ | ✓ |  |
| [Signal/phase.csv](Signal/phase.csv) | ✓ | ✓ | ✓ |  |
| [Signal/movement_control.csv](Signal/movement_control.csv) | ✓ | ✓ | ✓ |  |
| [Signal/detector.csv](Signal/detector.csv) | ✓ | ✓ | ✓ |  |

RealTwin reads signal timings from Synchro during matching. The Synchro column is blank because RealTwin does not export a model to Synchro.

- [scenario.json](scenario.json) lists the network name, survey window, units, table paths and checksums. A checksum lets RealTwin detect a changed network file.
- [validation_report.json](validation_report.json) records row counts and missing survey mappings. Passing validation confirms structural checks. Field calibration is still needed.
- [Network/source.net.xml](Network/source.net.xml) — The network used for matching. RealTwin verifies this copy when loading.
- [Network/source.xodr](Network/source.xodr) — The OpenDRIVE road geometry saved during network preparation.

Import identifiers as text in spreadsheets. Keep minus signs, leading zeros and punctuation. Distances are metres, speed limits are metres per second, durations are seconds and bearings are degrees clockwise from north. Multiply speed by 3.6 for km/h.

### Fields in `scenario.json`

| Field | What it means |
| --- | --- |
| `schema_version` | Version of the saved file layout. Version 2 separates protected and permitted phases. |
| `network_name` | Name used to label the network and the simulator files. |
| `location` | Map settings from the network. `projParameter` describes the projection and `netOffset` shifts the coordinates. `origBoundary` and `convBoundary` give the original and local bounds. |
| `time_window` | First `start` and last `end` in seconds after midnight. Null if there are no counts. |
| `units` | Units for distance, speed, time of day, duration, bearing and traffic flow. Use these when comparing simulator results. |
| `is_control_data` | True when the project uses the external traffic light data. |
| `tables` | Matches each RealTwin table name to a CSV path relative to this folder. |
| `assets` | Network file paths and their checksums. A changed file will fail the check when loaded. |

### Fields in `validation_report.json`

| Field | What it means |
| --- | --- |
| `valid` | True means the saved data passed structural checks. Accuracy still needs a field check. |
| `rows` | Number of data rows in each CSV, excluding the line of field names. |
| `unmeasured_movements` | Number of movements without a GridSmart turn code in the matched network. |

### Network

#### [Network/node.csv](Network/node.csv) · 86 rows

A junction or road endpoint from the network. X and Y are local map coordinates. Z is elevation when available. Check the projection and offset in `scenario.json` before comparing these values with longitude and latitude.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `NodeID` | ID | Identifies a junction or road endpoint. Look for this ID at the ends of links. |
| `X` | metres | Horizontal position in the local map. This is the first coordinate of a point. |
| `Y` | metres | Vertical position on the map. This is the second coordinate of a point. |
| `Z` | metres | Elevation from the source map. A blank means the map gave no elevation. |
| `NodeType` | code | How the network treats this point, such as a traffic light or a dead end. |

#### [Network/link.csv](Network/link.csv) · 119 rows

A road segment in one direction, from one node to the next. The first lane supplies the length and speed limit. Geometry lists the points along the road.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `LinkID` | ID | Identifies a road segment in one direction. Keep any leading minus sign. |
| `FromNodeID` | ID | Where the link starts. Match this value to `NodeID` in `node.csv`. |
| `ToNodeID` | ID | Where the link ends. Match this value to `NodeID` in `node.csv`. |
| `Length` | metres | Distance along the road in the direction of travel. |
| `SpeedLimit` | m/s | Maximum speed in metres per second. Multiply by 3.6 to get km/h. |
| `NumberOfLanes` | lanes | Number of lanes on this link. Look up the same `LinkID` in `lane.csv`. |
| `Geometry` | map points | Points in travel order, separated by spaces. Each point is `x,y` or `x,y,z` in local metres. |

#### [Network/lane.csv](Network/lane.csv) · 245 rows

One lane of a link. Index 0 is the rightmost lane in the direction of travel. Look here for lane widths, speed limits, shapes and vehicle restrictions. A blank width means the source omitted it.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `LaneID` | ID | Identifies an individual lane. Use it to follow connections through a junction. |
| `LinkID` | ID | Identifies a road segment in one direction. Keep any leading minus sign. |
| `LaneIndex` | 0, 1, … | Lane order on this link. Lane 0 is on the right as you face forward. |
| `Length` | metres | Distance along the road in the direction of travel. |
| `SpeedLimit` | m/s | Maximum speed in metres per second. Multiply by 3.6 to get km/h. |
| `Width` | metres | Width of this lane. A blank means the map did not specify a width. |
| `AllowedVehicles` | vehicle classes | Vehicle types the map explicitly allows on this lane. |
| `DisallowedVehicles` | vehicle classes | Vehicle types the map explicitly excludes from this lane. |
| `Geometry` | map points | Points in travel order, separated by spaces. Each point is `x,y` or `x,y,z` in local metres. |

#### [Network/movement.csv](Network/movement.csv) · 162 rows

One way through a junction, from the incoming link to the outgoing link. RealTwin resolves each reviewed road pair against the network. The GridSmart fields identify the count source. The Synchro fields identify the controller and turn. The two sources can use different direction codes for the same movement.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `MovementID` | ID | Connects the same turn across files. It combines the junction, incoming link and outgoing link. |
| `JunctionID` | ID | Intersection where the movement or signal is located. See `NodeID` in `node.csv`. |
| `FromLinkID` | ID | Road drivers use to enter the intersection. See `LinkID` in `link.csv`. |
| `ToLinkID` | ID | Road drivers take when they leave the intersection. See `LinkID` in `link.csv`. |
| `Bearing` | degrees | Direction of travel approaching the intersection, clockwise from north. |
| `Numbering` | direction code | Approach bearing divided by 10 and rounded. For example, 90° gives 9. |
| `Turn` | direction | How a vehicle crosses the junction, such as left, right, straight or a U-turn. |
| `NeedCalibration` | Y or N | Y marks a movement to review or adjust. N means it has no such flag. |
| `FromRoadID_OpenDrive` | ID | Incoming road number recorded in the matching workbook. |
| `ToRoadID_OpenDrive` | ID | Outgoing road number recorded in the matching workbook. |
| `File_GridSmart` | file name | Traffic count workbook selected for this movement. |
| `Date_GridSmart` | date text | Survey date recorded in the matching workbook. Keep the source format. |
| `IntersectionName_GridSmart` | text | Intersection name used to find the correct traffic counts. |
| `Turn_GridSmart` | turn code | Counted direction and turn. For example, NBR means northbound right. |
| `File_Synchro` | file name | Signal timing file selected in the matching workbook. |
| `IntersectionID_Synchro` | ID | Intersection number within the selected Synchro signal file. |
| `Turn_Synchro` | turn code | Lane group used to find signal phases and detectors for this movement. |

#### [Network/lane_connection.csv](Network/lane_connection.csv) · 218 rows

One allowed lane pair for a movement, read from the network. Several pairs may serve the same turn. TLSID and LinkIndex identify the traffic light and its position in a SUMO signal state when present. Do not count the same survey once per lane.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `MovementID` | ID | Connects the same turn across files. It combines the junction, incoming link and outgoing link. |
| `FromLaneID` | ID | Lane used before crossing the junction. See `LaneID` in `lane.csv`. |
| `ToLaneID` | ID | Lane reached after crossing the junction. See `LaneID` in `lane.csv`. |
| `TLSID` | ID | Traffic light ID in the source SUMO map. Blank if the connection has no light ID. |
| `LinkIndex` | 0, 1, … | Position of this connection in the source light state. Count from zero. Blank if unassigned. |


### Demand

#### [Demand/observation.csv](Demand/observation.csv) · 416 rows

A vehicle count for one movement during one interval. RealTwin matches the survey intersection and turn code to the reviewed movement. A measured zero means no vehicles were recorded. A missing row gives no count.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `MovementID` | ID | Connects the same turn across files. It combines the junction, incoming link and outgoing link. |
| `IntersectionName` | text | Name of the intersection in the traffic survey. |
| `TurnCode` | turn code | Survey direction matched to `Turn_GridSmart` in `movement.csv`. |
| `Date` | date text | Survey date carried over from the matched movement. |
| `IntervalStart` | seconds | Start of the count period, measured from midnight. 28,800 means 8 a.m. |
| `IntervalEnd` | seconds | End of the period, measured from midnight. This instant starts the next period. |
| `Count` | vehicles | Vehicles observed making this movement in the period. A recorded zero is a count. |

#### [Demand/approach_volume.csv](Demand/approach_volume.csv) · 108 rows

The sum of the matched turn counts on one incoming link during the interval. If some turns were not surveyed, this total covers only the matched turns.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `JunctionID` | ID | Intersection where the movement or signal is located. See `NodeID` in `node.csv`. |
| `FromLinkID` | ID | Road drivers use to enter the intersection. See `LinkID` in `link.csv`. |
| `IntervalStart` | seconds | Start of the count period, measured from midnight. 28,800 means 8 a.m. |
| `IntervalEnd` | seconds | End of the period, measured from midnight. This instant starts the next period. |
| `ApproachCount` | vehicles | Total counted across matched turns from this incoming road in the period. |

#### [Demand/inflow.csv](Demand/inflow.csv) · 108 rows

Vehicles requested at a network entrance. RealTwin follows the roads to the first measured approach on each branch for the interval. It adds independent branches and avoids counting a second observation farther along the same path. EntryCount is the interval total. FlowRate = EntryCount × 3,600 ÷ interval seconds.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `EntryLinkID` | ID | Road where vehicles enter the map. Look for `LinkID` in `link.csv`. |
| `IntervalStart` | seconds | Start of the count period, measured from midnight. 28,800 means 8 a.m. |
| `IntervalEnd` | seconds | End of the period, measured from midnight. This instant starts the next period. |
| `EntryCount` | vehicles | Vehicles requested at this entrance during the period. |
| `FlowRate` | vehicles/hour | EntryCount × 3,600 ÷ period length in seconds. Use this to compare rates. |
| `NeedCalibration` | Y or N | Y marks an entrance without a reliable count. Its initial zero is a starting estimate. |
| `IntersectionName` | text | Label of the count location or the entrance that needs an estimate. |

#### [Demand/turning_ratio.csv](Demand/turning_ratio.csv) · 416 rows

The share choosing one exit. Divide the turn count by its approach total for the same interval. A value of 0.25 means 25%. A zero approach total leaves the share blank. The defined shares on an approach must add up to one.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `MovementID` | ID | Connects the same turn across files. It combines the junction, incoming link and outgoing link. |
| `IntervalStart` | seconds | Start of the count period, measured from midnight. 28,800 means 8 a.m. |
| `IntervalEnd` | seconds | End of the period, measured from midnight. This instant starts the next period. |
| `TurnRatio` | 0 to 1 | Share taking this turn from the incoming road. 0.25 means 25%. A zero total leaves it blank. |
| `NeedCalibration` | Y or N | Y marks a movement to review or adjust. N means it has no such flag. |


### Signal

#### [Signal/signal_plan.csv](Signal/signal_plan.csv) · 7 rows

One controller matched to a junction. CycleLength is the time for a complete sequence. Offset places it relative to a common clock. Read ReferencePhase and ReferencedTo together with Offset. A coordinated red-start offset may be converted to green start during export. The saved source value stays here.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `SignalID` | ID | Identifies the traffic light controller. Match it to `SignalID` in `signal_plan.csv`. |
| `JunctionID` | ID | Intersection where the movement or signal is located. See `NodeID` in `node.csv`. |
| `IntersectionID_Synchro` | ID | Intersection number within the selected Synchro signal file. |
| `ControlType` | code | Synchro control method. For example, 0 uses fixed times and 3 coordinates lights. |
| `CycleLength` | seconds | Time for one full sequence of the traffic lights. |
| `Offset` | seconds | Time shift from a common clock. Read it with `ReferencePhase` and `ReferencedTo`. |
| `ReferencePhase` | phase code | Phase or pair of phases used to measure the offset. 206 means 2 and 6. |
| `ReferencedTo` | code | Event used for the offset. For example, 2 uses the start of red. |

#### [Signal/phase.csv](Signal/phase.csv) · 52 rows

One signal phase, a period that serves a group of movements. Ring identifies a sequence of phases, Position gives the order, and Barrier marks where parallel sequences must synchronize. MinGreen and MaxGreen bound green time. Yellow and AllRed provide clearance. VehExt and the gap settings describe how detection can extend green.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `SignalID` | ID | Identifies the traffic light controller. Match it to `SignalID` in `signal_plan.csv`. |
| `PhaseID` | phase number | Identifies a phase within this signal. Always use it together with `SignalID`. |
| `Barrier` | group number | Groups phases that must finish before the next group can start. |
| `Ring` | sequence number | Identifies a sequence of phases. Different rings can run at the same time. |
| `Position` | order | Place of this phase within its ring and barrier group. |
| `MinGreen` | seconds | Shortest green time for this phase. |
| `MaxGreen` | seconds | Upper limit on green time for this phase. |
| `Yellow` | seconds | Time the yellow light stays on after green. |
| `AllRed` | seconds | Red clearance time before conflicting traffic can start. |
| `VehExt` | seconds | Time a vehicle detection can add to the green before it ends. |
| `Recall` | code | Whether the controller requests this phase automatically. 0 means no recall. |
| `InhibitMax` | 0 or 1 | 1 tells the controller to suppress the normal maximum green timer. |
| `MinGap` | seconds | Smallest gap between detections used to decide when to end green. |
| `TimeBeforeReduce` | seconds | How long the controller waits before it starts shortening that gap. |
| `TimeToReduce` | seconds | How long it takes to reduce the gap to `MinGap`. |

#### [Signal/movement_control.csv](Signal/movement_control.csv) · 104 rows

Find the movement and read both phase columns on the same row. With both columns blank, a 1 in `rtor_allowed` marks a stop-only right turn on red. If a movement has more than one phase of the same kind, additional rows keep each phase number separate.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `SignalID` | ID | Identifies the traffic light controller. Match it to `SignalID` in `signal_plan.csv`. |
| `MovementID` | ID | Connects the same turn across files. It combines the junction, incoming link and outgoing link. |
| `phase_no_protected` | phase number | Phase when the movement has priority. Blank if this row has no protected phase. |
| `phase_no_permitted` | phase number | Phase when the driver must yield to conflicting traffic. Blank if this row has no permitted phase. |
| `rtor_allowed` | 0 or 1 | 1 allows a right turn on red after stopping and yielding. 0 means the model does not allow it. |

#### [Signal/detector.csv](Signal/detector.csv) · 53 rows

A sensor associated with a movement. Its phase identifies which green it can request or extend. RealTwin converts Synchro detector lengths and positions from feet to metres. An empty PhaseID means no calling phase was identified.

| Field | Unit or values | What it means |
| --- | --- | --- |
| `DetectorID` | ID | Identifies one sensor. A movement can have several sensors. |
| `SignalID` | ID | Identifies the traffic light controller. Match it to `SignalID` in `signal_plan.csv`. |
| `MovementID` | ID | Connects the same turn across files. It combines the junction, incoming link and outgoing link. |
| `PhaseID` | phase number | Phase this detector requests or extends. Blank if RealTwin could not identify a single phase. |
| `Length` | metres | Length of the detection area along the road. |
| `Position` | metres | Distance back from the stop line to the nearest end of the detection area. |

## Follow one movement through the files

Use `MovementID` to connect the road pair to its lanes, observations, ratios and signal rules. Keep the entire ID, including escapes such as `%23`. Match the two interval columns as well when looking up counts.

Find `cluster_1655457006_1655457009_5906917264_5913542432_%234more/-e25/-e27` in `movement.csv`. At junction `cluster_1655457006_1655457009_5906917264_5913542432_#4more`, vehicles travel from `-e25` to `-e27`. From 08:00:00 to 08:15:00, `observation.csv` records **26 vehicles** for this movement.
Look up `-e25` in `approach_volume.csv` for that interval. The observed share is 26 ÷ 274 = **9.5%**. Compare this with the fraction in `turning_ratio.csv`. Calibration can change it.
In `movement_control.csv`, signal `cluster_1655457006_1655457009_5906917264_5913542432_#4more` gives this movement protected phase **none**, permitted phase **2** and `rtor_allowed = 1`.

To check a signal, find the `MovementID` in `movement_control.csv`. For each number in `phase_no_protected` or `phase_no_permitted`, find the same `SignalID` and matching `PhaseID` in `phase.csv`. Look up `SignalID` in `signal_plan.csv` for the cycle. Read `rtor_allowed` separately, even when both phase columns contain numbers.

## What to check before simulation

- `NeedCalibration = Y` flags an item to review. Check source coverage, entry volumes and route shares before using simulation results to make decisions.
- Without a measured split, exporters normally share demand equally among ordinary exits. On very short unmeasured approaches in Vissim, drivers may only be able to reach some exits from their current lane. Check `meta.lane_choice_formulas` in the Vissim job for these exceptions. U-turns receive no share if another exit exists. On a measured approach, an exit without a share gets zero. These are modeling assumptions.
- If a road, turn or signal assignment is wrong, correct the original inputs and repeat matching. Editing one CSV by itself can leave the other tables inconsistent.

## Reuse this scenario

With RealTwin installed, run Python from this folder. The validation step reads only the saved files. The example writes new simulator files under a separate `Replay` folder.

```python
from pathlib import Path
import realtwin as rt

folder = Path.cwd()
scenario = rt.ConcreteScenario.load(folder, output_dir=folder.parent / "Replay")
print(scenario.validate())
prep = rt.SimPrep()
settings = dict(start_time=28800, end_time=32400, seed=812, step_length=0.1)
# Uncomment one line to prepare that simulator's input files.
# prep.create_sumo_sim(scenario, **settings)
# prep.create_aimsun_sim(scenario, **settings)
# prep.create_vissim_sim(scenario, **settings)
```

Choose a continuous range of complete saved intervals. The seed controls random choices within each simulator. Actual arrivals can differ across simulators.

- **SUMO** needs jtrrouter. Open the generated `.sumocfg` file to run the network and routes.
- **Aimsun** needs a licensed Console for the `.ang` model. Run the prepared replication. Use `run_native=False` to create just the import job.
- **Vissim** needs Windows and licensed COM access. Close Vissim before export. Open the generated `.inpx` with demand and signals and keep its `.prbc` controller files beside it.

Read the README inside each simulator folder for its files. Add personal notes below the end marker so they survive the next save.
<!-- End RealTwin scenario files -->

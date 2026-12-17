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

- [scenario.json](../../../ConcreteScenario/scenario.json) lists the network name, survey window, units, table paths and checksums. A checksum lets RealTwin detect a changed network file.
- [validation_report.json](../../../ConcreteScenario/validation_report.json) records row counts and missing survey mappings. Passing validation confirms structural checks. Field calibration is still needed.
- [Network/source.net.xml](../../../ConcreteScenario/Network/source.net.xml) — The network used for matching. RealTwin verifies this copy when loading.
- [Network/source.xodr](../../../ConcreteScenario/Network/source.xodr) — The OpenDRIVE road geometry saved during network preparation.

Import identifiers as text in spreadsheets. Keep minus signs, leading zeros and punctuation. Distances are metres, speed limits are metres per second, durations are seconds and bearings are degrees clockwise from north. Multiply speed by 3.6 for km/h.

### Network

**[Network/node.csv](../../../ConcreteScenario/Network/node.csv)** · 86 rows

A junction or road endpoint from the network. X and Y are local map coordinates. Z is elevation when available. Check the projection and offset in `scenario.json` before comparing these values with longitude and latitude.

Columns in file order — `NodeID`, `X`, `Y`, `Z`, `NodeType`

**[Network/link.csv](../../../ConcreteScenario/Network/link.csv)** · 119 rows

A road segment in one direction, from one node to the next. The first lane supplies the length and speed limit. Geometry lists the points along the road.

Columns in file order — `LinkID`, `FromNodeID`, `ToNodeID`, `Length`, `SpeedLimit`, `NumberOfLanes`, `Geometry`

**[Network/lane.csv](../../../ConcreteScenario/Network/lane.csv)** · 245 rows

One lane of a link. Index 0 is the rightmost lane in the direction of travel. Look here for lane widths, speed limits, shapes and vehicle restrictions. A blank width means the source omitted it.

Columns in file order — `LaneID`, `LinkID`, `LaneIndex`, `Length`, `SpeedLimit`, `Width`, `AllowedVehicles`, `DisallowedVehicles`, `Geometry`

**[Network/movement.csv](../../../ConcreteScenario/Network/movement.csv)** · 162 rows

One way through a junction, from the incoming link to the outgoing link. RealTwin resolves each reviewed road pair against the network. The GridSmart fields identify the count source. The Synchro fields identify the controller and turn. The two sources can use different direction codes for the same movement.

Columns in file order — `MovementID`, `JunctionID`, `FromLinkID`, `ToLinkID`, `Bearing`, `Numbering`, `Turn`, `NeedCalibration`, `FromRoadID_OpenDrive`, `ToRoadID_OpenDrive`, `File_GridSmart`, `Date_GridSmart`, `IntersectionName_GridSmart`, `Turn_GridSmart`, `File_Synchro`, `IntersectionID_Synchro`, `Turn_Synchro`

**[Network/lane_connection.csv](../../../ConcreteScenario/Network/lane_connection.csv)** · 218 rows

One allowed lane pair for a movement, read from the network. Several pairs may serve the same turn. TLSID and LinkIndex identify the traffic light and its position in a SUMO signal state when present. Do not count the same survey once per lane.

Columns in file order — `MovementID`, `FromLaneID`, `ToLaneID`, `TLSID`, `LinkIndex`


### Demand

**[Demand/observation.csv](../../../ConcreteScenario/Demand/observation.csv)** · 416 rows

A vehicle count for one movement during one interval. RealTwin matches the survey intersection and turn code to the reviewed movement. A measured zero means no vehicles were recorded. A missing row gives no count.

Columns in file order — `MovementID`, `IntersectionName`, `TurnCode`, `Date`, `IntervalStart`, `IntervalEnd`, `Count`

**[Demand/approach_volume.csv](../../../ConcreteScenario/Demand/approach_volume.csv)** · 108 rows

The sum of the matched turn counts on one incoming link during the interval. If some turns were not surveyed, this total covers only the matched turns.

Columns in file order — `JunctionID`, `FromLinkID`, `IntervalStart`, `IntervalEnd`, `ApproachCount`

**[Demand/inflow.csv](../../../ConcreteScenario/Demand/inflow.csv)** · 108 rows

Vehicles requested at a network entrance. RealTwin follows the roads to the first measured approach on each branch for the interval. It adds independent branches and avoids counting a second observation farther along the same path. EntryCount is the interval total. FlowRate = EntryCount × 3,600 ÷ interval seconds.

Columns in file order — `EntryLinkID`, `IntervalStart`, `IntervalEnd`, `EntryCount`, `FlowRate`, `NeedCalibration`, `IntersectionName`

**[Demand/turning_ratio.csv](../../../ConcreteScenario/Demand/turning_ratio.csv)** · 416 rows

The share choosing one exit. Divide the turn count by its approach total for the same interval. A value of 0.25 means 25%. A zero approach total leaves the share blank. The defined shares on an approach must add up to one.

Columns in file order — `MovementID`, `IntervalStart`, `IntervalEnd`, `TurnRatio`, `NeedCalibration`


### Signal

**[Signal/signal_plan.csv](../../../ConcreteScenario/Signal/signal_plan.csv)** · 7 rows

One controller matched to a junction. CycleLength is the time for a complete sequence. Offset places it relative to a common clock. Read ReferencePhase and ReferencedTo together with Offset. A coordinated red-start offset may be converted to green start during export. The saved source value stays here.

Columns in file order — `SignalID`, `JunctionID`, `IntersectionID_Synchro`, `ControlType`, `CycleLength`, `Offset`, `ReferencePhase`, `ReferencedTo`

**[Signal/phase.csv](../../../ConcreteScenario/Signal/phase.csv)** · 52 rows

One signal phase, a period that serves a group of movements. Ring identifies a sequence of phases, Position gives the order, and Barrier marks where parallel sequences must synchronize. MinGreen and MaxGreen bound green time. Yellow and AllRed provide clearance. VehExt and the gap settings describe how detection can extend green.

Columns in file order — `SignalID`, `PhaseID`, `Barrier`, `Ring`, `Position`, `MinGreen`, `MaxGreen`, `Yellow`, `AllRed`, `VehExt`, `Recall`, `InhibitMax`, `MinGap`, `TimeBeforeReduce`, `TimeToReduce`

**[Signal/movement_control.csv](../../../ConcreteScenario/Signal/movement_control.csv)** · 154 rows

One rule connecting a movement to a phase. Protected means the movement has priority. Permitted means drivers must yield. AllowRTOR of 1 permits a right turn after stopping on red where safe. A stop-only rule can have a blank PhaseID. A movement can have several rules.

Columns in file order — `SignalID`, `MovementID`, `PhaseID`, `ControlMode`, `Shared`, `AllowRTOR`

**[Signal/detector.csv](../../../ConcreteScenario/Signal/detector.csv)** · 53 rows

A sensor associated with a movement. Its phase identifies which green it can request or extend. RealTwin converts Synchro detector lengths and positions from feet to metres. An empty PhaseID means no calling phase was identified.

Columns in file order — `DetectorID`, `SignalID`, `MovementID`, `PhaseID`, `Length`, `Position`

## Follow one movement through the files

Use `MovementID` to connect the road pair to its lanes, observations, ratios and signal rules. Keep the entire ID, including escapes such as `%23`. Match the two interval columns as well when looking up counts.

Find `cluster_1655457006_1655457009_5906917264_5913542432_%234more/-e25/-e27` in `movement.csv`. At junction `cluster_1655457006_1655457009_5906917264_5913542432_#4more`, vehicles travel from `-e25` to `-e27`. From 08:00:00 to 08:15:00, `observation.csv` records **26 vehicles** for this movement.
Look up `-e25` in `approach_volume.csv` for that interval. The observed share is 26 ÷ 274 = **9.5%**. Compare this with the fraction in `turning_ratio.csv`. Calibration can change it.

To check signals, find that movement in `movement_control.csv`. Use its SignalID and PhaseID to find the timing in `phase.csv`. Look up SignalID in `signal_plan.csv` for the cycle. A blank survey or signal code means the source was not assigned to that movement.

## What to check before simulation

- `NeedCalibration = Y` flags an item to review. Check source coverage, entry volumes and route shares before using simulation results to make decisions.
- When an approach has no measured split, exporters share demand equally among ordinary exits. U-turns receive no share if another exit exists. On a measured approach, an exit without a share gets zero. These are modeling assumptions.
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

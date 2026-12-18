"""Explain the contents of a saved scenario using its own schema and measurements."""

from pathlib import Path
from typing import TYPE_CHECKING

from ._schema import TABLES

if TYPE_CHECKING:
    from ._concreteScenario import ConcreteScenario

_BEGIN = "<!-- RealTwin scenario files -->"
_END = "<!-- End RealTwin scenario files -->"


def write_readme(folder: Path, lines: list[str]) -> None:
    """Refresh the generated section while keeping the user's notes above and below it."""
    path = folder / "README.md"
    previous = path.read_text(encoding="utf-8") if path.exists() else ""
    before, _, existing = previous.partition(_BEGIN)
    _, marker, after = existing.partition(_END)
    if not marker:
        before = previous + ("\n\n" if previous else "")
        after = "\n"
    block = "\n".join([_BEGIN, *lines, _END])
    path.write_text(before + block + after, encoding="utf-8")


# The schema supplies the filenames and columns. Explain the meaning of one row here.
_PURPOSE = {
    "Supply.Node": (
        "A junction or road endpoint from the network. X and Y are local map coordinates. "
        "Z is elevation when available. Check the projection and offset in `scenario.json` "
        "before comparing these values with longitude and latitude."
    ),
    "Supply.Link": (
        "A road segment in one direction, from one node to the next. The first lane supplies "
        "the length and speed limit. Geometry lists the points along the road."
    ),
    "Supply.Lane": (
        "One lane of a link. Index 0 is the rightmost lane in the direction of travel. "
        "Look here for lane widths, speed limits, shapes and vehicle restrictions. "
        "A blank width means the source omitted it."
    ),
    "Supply.Movement": (
        "One way through a junction, from the incoming link to the outgoing link. "
        "RealTwin resolves each reviewed road pair against the network. The GridSmart fields "
        "identify the count source. The Synchro fields identify the controller and turn. "
        "The two sources can use different direction codes for the same movement."
    ),
    "Supply.LaneConnection": (
        "One allowed lane pair for a movement, read from the network. Several pairs may serve "
        "the same turn. TLSID and LinkIndex identify the traffic light and its position in a "
        "SUMO signal state when present. Do not count the same survey once per lane."
    ),
    "Demand.Observation": (
        "A vehicle count for one movement during one interval. RealTwin matches the survey "
        "intersection and turn code to the reviewed movement. A measured zero means no vehicles "
        "were recorded. A missing row gives no count."
    ),
    "Demand.ApproachVolume": (
        "The sum of the matched turn counts on one incoming link during the interval. "
        "If some turns were not surveyed, this total covers only the matched turns."
    ),
    "Demand.Inflow": (
        "Vehicles requested at a network entrance. RealTwin follows the roads to the first "
        "measured approach on each branch for the interval. It adds independent branches "
        "and avoids counting a second observation farther along the same path. "
        "EntryCount is the interval total. FlowRate = EntryCount × 3,600 ÷ interval seconds."
    ),
    "Route.TurningRatio": (
        "The share choosing one exit. Divide the turn count by its approach total for the same "
        "interval. A value of 0.25 means 25%. A zero approach total leaves the share blank. "
        "The defined shares on an approach must add up to one."
    ),
    "TrafficControl.SignalPlan": (
        "One controller matched to a junction. CycleLength is the time for a complete sequence. "
        "Offset places it relative to a common clock. Read ReferencePhase and ReferencedTo "
        "together with Offset. A coordinated red-start offset may be converted to green start "
        "during export. The saved source value stays here."
    ),
    "TrafficControl.Phase": (
        "One signal phase, a period that serves a group of movements. Ring identifies a sequence "
        "of phases, Position gives the order, and Barrier marks where parallel sequences must "
        "synchronize. MinGreen and MaxGreen bound green time. Yellow and AllRed provide clearance. "
        "VehExt and the gap settings describe how detection can extend green."
    ),
    "TrafficControl.MovementControl": (
        "Find the movement and read both phase columns on the same row. With both columns blank, "
        "a 1 in `rtor_allowed` marks a stop-only right turn on red. If a movement has more than "
        "one phase of the same kind, additional rows keep each phase number separate."
    ),
    "TrafficControl.Detector": (
        "A sensor associated with a movement. Its phase identifies which green it can request "
        "or extend. RealTwin converts Synchro detector lengths and positions from feet to metres. "
        "An empty PhaseID means no calling phase was identified."
    ),
}

# Common column names share one definition. Qualify a key when the meaning depends on the table.
_FIELDS = {
    "NodeID": ("ID", "Identifies a junction or road endpoint. Look for this ID at the ends of links."),
    "X": ("metres", "Horizontal position in the local map. This is the first coordinate of a point."),
    "Y": ("metres", "Vertical position on the map. This is the second coordinate of a point."),
    "Z": ("metres", "Elevation from the source map. A blank means the map gave no elevation."),
    "NodeType": ("code", "How the network treats this point, such as a traffic light or a dead end."),
    "LinkID": ("ID", "Identifies a road segment in one direction. Keep any leading minus sign."),
    "FromNodeID": ("ID", "Where the link starts. Match this value to `NodeID` in `node.csv`."),
    "ToNodeID": ("ID", "Where the link ends. Match this value to `NodeID` in `node.csv`."),
    "Length": ("metres", "Distance along the road in the direction of travel."),
    "SpeedLimit": ("m/s", "Maximum speed in metres per second. Multiply by 3.6 to get km/h."),
    "NumberOfLanes": ("lanes", "Number of lanes on this link. Look up the same `LinkID` in `lane.csv`."),
    "Geometry": (
        "map points",
        "Points in travel order, separated by spaces. Each point is `x,y` or `x,y,z` in local metres.",
    ),
    "LaneID": ("ID", "Identifies an individual lane. Use it to follow connections through a junction."),
    "LaneIndex": ("0, 1, …", "Lane order on this link. Lane 0 is on the right as you face forward."),
    "Width": ("metres", "Width of this lane. A blank means the map did not specify a width."),
    "AllowedVehicles": ("vehicle classes", "Vehicle types the map explicitly allows on this lane."),
    "DisallowedVehicles": ("vehicle classes", "Vehicle types the map explicitly excludes from this lane."),
    "MovementID": (
        "ID",
        "Connects the same turn across files. It combines the junction, incoming link and outgoing link.",
    ),
    "JunctionID": ("ID", "Intersection where the movement or signal is located. See `NodeID` in `node.csv`."),
    "FromLinkID": ("ID", "Road drivers use to enter the intersection. See `LinkID` in `link.csv`."),
    "ToLinkID": ("ID", "Road drivers take when they leave the intersection. See `LinkID` in `link.csv`."),
    "Bearing": ("degrees", "Direction of travel approaching the intersection, clockwise from north."),
    "Numbering": ("direction code", "Approach bearing divided by 10 and rounded. For example, 90° gives 9."),
    "Turn": ("direction", "How a vehicle crosses the junction, such as left, right, straight or a U-turn."),
    "NeedCalibration": ("Y or N", "Y marks a movement to review or adjust. N means it has no such flag."),
    "FromRoadID_OpenDrive": ("ID", "Incoming road number recorded in the matching workbook."),
    "ToRoadID_OpenDrive": ("ID", "Outgoing road number recorded in the matching workbook."),
    "File_GridSmart": ("file name", "Traffic count workbook selected for this movement."),
    "Date_GridSmart": ("date text", "Survey date recorded in the matching workbook. Keep the source format."),
    "IntersectionName_GridSmart": ("text", "Intersection name used to find the correct traffic counts."),
    "Turn_GridSmart": ("turn code", "Counted direction and turn. For example, NBR means northbound right."),
    "File_Synchro": ("file name", "Signal timing file selected in the matching workbook."),
    "IntersectionID_Synchro": ("ID", "Intersection number within the selected Synchro signal file."),
    "Turn_Synchro": ("turn code", "Lane group used to find signal phases and detectors for this movement."),
    "FromLaneID": ("ID", "Lane used before crossing the junction. See `LaneID` in `lane.csv`."),
    "ToLaneID": ("ID", "Lane reached after crossing the junction. See `LaneID` in `lane.csv`."),
    "TLSID": ("ID", "Traffic light ID in the source SUMO map. Blank if the connection has no light ID."),
    "LinkIndex": (
        "0, 1, …",
        "Position of this connection in the source light state. Count from zero. Blank if unassigned.",
    ),
    "IntersectionName": ("text", "Name of the intersection in the traffic survey."),
    "TurnCode": ("turn code", "Survey direction matched to `Turn_GridSmart` in `movement.csv`."),
    "Date": ("date text", "Survey date carried over from the matched movement."),
    "IntervalStart": ("seconds", "Start of the count period, measured from midnight. 28,800 means 8 a.m."),
    "IntervalEnd": (
        "seconds",
        "End of the period, measured from midnight. This instant starts the next period.",
    ),
    "Count": (
        "vehicles",
        "Vehicles observed making this movement in the period. A recorded zero is a count.",
    ),
    "ApproachCount": (
        "vehicles",
        "Total counted across matched turns from this incoming road in the period.",
    ),
    "EntryLinkID": ("ID", "Road where vehicles enter the map. Look for `LinkID` in `link.csv`."),
    "EntryCount": ("vehicles", "Vehicles requested at this entrance during the period."),
    "FlowRate": (
        "vehicles/hour",
        "EntryCount × 3,600 ÷ period length in seconds. Use this to compare rates.",
    ),
    "Demand.Inflow.NeedCalibration": (
        "Y or N",
        "Y marks an entrance without a reliable count. Its initial zero is a starting estimate.",
    ),
    "Demand.Inflow.IntersectionName": (
        "text",
        "Label of the count location or the entrance that needs an estimate.",
    ),
    "TurnRatio": (
        "0 to 1",
        "Share taking this turn from the incoming road. 0.25 means 25%. A zero total leaves it blank.",
    ),
    "SignalID": (
        "ID",
        "Identifies the traffic light controller. Match it to `SignalID` in `signal_plan.csv`.",
    ),
    "ControlType": (
        "code",
        "Synchro control method. For example, 0 uses fixed times and 3 coordinates lights.",
    ),
    "CycleLength": ("seconds", "Time for one full sequence of the traffic lights."),
    "Offset": (
        "seconds",
        "Time shift from a common clock. Read it with `ReferencePhase` and `ReferencedTo`.",
    ),
    "ReferencePhase": (
        "phase code",
        "Phase or pair of phases used to measure the offset. 206 means 2 and 6.",
    ),
    "ReferencedTo": ("code", "Event used for the offset. For example, 2 uses the start of red."),
    "PhaseID": (
        "phase number",
        "Identifies a phase within this signal. Always use it together with `SignalID`.",
    ),
    "Barrier": ("group number", "Groups phases that must finish before the next group can start."),
    "Ring": ("sequence number", "Identifies a sequence of phases. Different rings can run at the same time."),
    "Position": ("order", "Place of this phase within its ring and barrier group."),
    "MinGreen": ("seconds", "Shortest green time for this phase."),
    "MaxGreen": ("seconds", "Upper limit on green time for this phase."),
    "Yellow": ("seconds", "Time the yellow light stays on after green."),
    "AllRed": ("seconds", "Red clearance time before conflicting traffic can start."),
    "VehExt": ("seconds", "Time a vehicle detection can add to the green before it ends."),
    "Recall": ("code", "Whether the controller requests this phase automatically. 0 means no recall."),
    "InhibitMax": ("0 or 1", "1 tells the controller to suppress the normal maximum green timer."),
    "MinGap": ("seconds", "Smallest gap between detections used to decide when to end green."),
    "TimeBeforeReduce": ("seconds", "How long the controller waits before it starts shortening that gap."),
    "TimeToReduce": ("seconds", "How long it takes to reduce the gap to `MinGap`."),
    "phase_no_protected": (
        "phase number",
        "Phase when the movement has priority. Blank if this row has no protected phase.",
    ),
    "phase_no_permitted": (
        "phase number",
        "Phase when the driver must yield to conflicting traffic. Blank if this row has no permitted phase.",
    ),
    "rtor_allowed": (
        "0 or 1",
        "1 allows a right turn on red after stopping and yielding. 0 means the model does not allow it.",
    ),
    "DetectorID": ("ID", "Identifies one sensor. A movement can have several sensors."),
    "TrafficControl.Detector.PhaseID": (
        "phase number",
        "Phase this detector requests or extends. Blank if RealTwin could not identify a single phase.",
    ),
    "TrafficControl.Detector.Length": ("metres", "Length of the detection area along the road."),
    "TrafficControl.Detector.Position": (
        "metres",
        "Distance back from the stop line to the nearest end of the detection area.",
    ),
}

_JSON_FIELDS = {
    "scenario.json": {
        "schema_version": "Version of the saved file layout. Version 2 separates protected and permitted phases.",
        "network_name": "Name used to label the network and the simulator files.",
        "location": (
            "Map settings from the network. `projParameter` describes the projection and `netOffset` "
            "shifts the coordinates. `origBoundary` and `convBoundary` give the original and local bounds."
        ),
        "time_window": "First `start` and last `end` in seconds after midnight. Null if there are no counts.",
        "units": (
            "Units for distance, speed, time of day, duration, bearing and traffic flow. "
            "Use these when comparing simulator results."
        ),
        "is_control_data": "True when the project uses the external traffic light data.",
        "tables": "Matches each RealTwin table name to a CSV path relative to this folder.",
        "assets": "Network file paths and their checksums. A changed file will fail the check when loaded.",
    },
    "validation_report.json": {
        "valid": "True means the saved data passed structural checks. Accuracy still needs a field check.",
        "rows": "Number of data rows in each CSV, excluding the line of field names.",
        "unmeasured_movements": "Number of movements without a GridSmart turn code in the matched network.",
    },
}

_ASSET_PURPOSE = {
    "Network/source.net.xml": "The network used for matching. RealTwin verifies this copy when loading.",
    "Network/source.xodr": "The OpenDRIVE road geometry saved during network preparation.",
    "Network/elevation.xodr": "The optional OpenDRIVE copy with elevation information.",
}


def _simulator_table(metadata: dict, rows: dict[str, int]) -> list[str]:
    """Show which exports use the saved data beyond loading and validating the folder."""
    opendrive = ("VISSIM", "AIMSUN")
    shared = ("SUMO", *opendrive)
    simulators = (*shared, "Synchro")
    # SUMO uses lane details when building signal programs. Aimsun also reads
    # the SUMO network to preserve lane connections outside matched junctions.
    sumo_signals = metadata["is_control_data"] and rows["TrafficControl.SignalPlan"] > 0
    signals = shared if sumo_signals else opendrive
    consumers = {
        "scenario.json": shared,
        "validation_report.json": (),
        "Network/source.net.xml": ("SUMO", "AIMSUN"),
        "Network/source.xodr": opendrive,
        "Network/elevation.xodr": (),
        "Supply.Node": (),
        "Supply.Link": opendrive,
        "Supply.Lane": signals,
        "Supply.Movement": shared,
        "Supply.LaneConnection": shared,
        "Demand.Observation": shared,
        "Demand.ApproachVolume": ("VISSIM",),
        "Demand.Inflow": shared,
        "Route.TurningRatio": shared,
        "TrafficControl.SignalPlan": signals,
        "TrafficControl.Phase": signals,
        "TrafficControl.MovementControl": signals,
        "TrafficControl.Detector": signals,
    }
    files = {path: path for path in (*_JSON_FIELDS, *metadata["assets"])}
    files.update(metadata["tables"])
    lines = [
        "| file name | " + " | ".join(simulators) + " |",
        "| --- | :---: | :---: | :---: | :---: |",
    ]
    has_opendrive = "Network/source.xodr" in metadata["assets"]
    for name, path in files.items():
        targets = consumers[name] if rows.get(name) != 0 else ()
        if not has_opendrive:
            targets = tuple(simulator for simulator in targets if simulator not in opendrive)
        marks = ["✓" if simulator in targets else "" for simulator in simulators]
        lines.append(f"| [{path}]({path}) | " + " | ".join(marks) + " |")
    if not has_opendrive:
        lines += [
            "",
            "VISSIM and AIMSUN need an OpenDRIVE road network. This folder has no base OpenDRIVE file.",
        ]
    return lines


def _clock(seconds: int) -> str:
    hours, remainder = divmod(seconds, 3600)
    return f"{hours:02}:{remainder // 60:02}:{remainder % 60:02}"


def write_concrete_readme(folder: Path, scenario: "ConcreteScenario", metadata: dict, report: dict) -> None:
    """Describe only the files in this save and give a worked example when counts exist."""
    window = metadata["time_window"]
    rows = report["rows"]
    observations = scenario.Demand.Observation
    inflow = scenario.Demand.Inflow
    missing_entries = inflow.loc[inflow.NeedCalibration == "Y", "EntryLinkID"].nunique()
    lines = [
        f"# Concrete scenario for `{metadata['network_name']}`",
        "",
        "This folder holds the roads, traffic counts and signal timings that RealTwin matched. "
        "Keep the whole folder together. You can copy it to another project and prepare simulator "
        "files without reopening the matching workbook, Traffic or Control folders.",
        "",
        "## Start here",
        "",
        f"- The network has **{rows['Supply.Link']:,} directed links** and "
        f"**{rows['Supply.Movement']:,} movements**. A movement is one possible turn or crossing.",
        f"- **{observations.MovementID.nunique():,} movements** have observations. "
        f"**{report['unmeasured_movements']:,}** have no GridSmart turn code.",
        f"- The boundary requests **{int(inflow.EntryCount.sum()):,} vehicles**. "
        f"**{missing_entries:,} entry links** need calibration. Their initial zero values "
        "are placeholders until better estimates are supplied.",
        f"- **{rows['TrafficControl.SignalPlan']:,} signal plans** are saved. "
        + (
            "An empty signal table contains its column headings only."
            if not rows["TrafficControl.SignalPlan"]
            else "Use SignalID and PhaseID together because different controllers reuse phase numbers."
        ),
    ]
    if window:
        lines.append(
            f"- The survey spans **{_clock(window['start'])} to {_clock(window['end'])}**. "
            "Times are seconds after midnight. An interval includes the start and excludes the end."
        )
    else:
        lines.append("- No traffic observations are saved. Add matched counts before exporting traffic.")
    lines += [
        "",
        "## How RealTwin made these files",
        "",
        "1. During input preparation RealTwin builds `MatchupTable.xlsx` from network connections. "
        "Review the road pairs and survey and signal assignments in `MatchupTable_updated.xlsx`.",
        "2. During matching RealTwin reads the reviewed rows and their referenced counts and control "
        "records. The concrete scenario links those records to roads, lanes and movements.",
        "3. RealTwin sums the matched counts, calculates entry rates and turn shares, and links "
        "signal phases and detectors to movements. It checks the tables before saving.",
        "4. The simulator exporters read this folder. Simulation results and calibration belong "
        "outside it. Changing the original workbook does not update a previously saved scenario.",
        "",
        "## File guide",
        "",
        "A ✓ means RealTwin uses data from that file to prepare the simulator model. "
        "A blank means the file supplies no model data for that simulator. Keep the whole folder "
        "together because RealTwin also checks files such as `Network/node.csv` when loading.",
        "",
        *_simulator_table(metadata, rows),
        "",
        "RealTwin reads signal timings from Synchro during matching. The Synchro column is blank "
        "because RealTwin does not export a model to Synchro.",
        "",
        "- [scenario.json](scenario.json) lists the network name, survey window, units, table paths "
        "and checksums. A checksum lets RealTwin detect a changed network file.",
        "- [validation_report.json](validation_report.json) records row counts and missing survey "
        "mappings. Passing validation confirms structural checks. Field calibration is still needed.",
    ]
    for filename in metadata["assets"]:
        lines.append(f"- [{filename}]({filename}) — {_ASSET_PURPOSE[filename]}")
    lines += [
        "",
        "Import identifiers as text in spreadsheets. Keep minus signs, leading zeros and punctuation. "
        "Distances are metres, speed limits are metres per second, durations are seconds and bearings "
        "are degrees clockwise from north. Multiply speed by 3.6 for km/h.",
    ]
    for filename, fields in _JSON_FIELDS.items():
        lines += ["", f"### Fields in `{filename}`", "", "| Field | What it means |", "| --- | --- |"]
        for field, description in fields.items():
            lines.append(f"| `{field}` | {description} |")
    previous = None
    for name, filename in metadata["tables"].items():
        group = filename.split("/")[0]
        if group != previous:
            lines += ["", f"### {group}", ""]
            previous = group
        lines += [
            f"#### [{filename}]({filename}) · {rows[name]:,} rows",
            "",
            _PURPOSE[name],
            "",
            "| Field | Unit or values | What it means |",
            "| --- | --- | --- |",
        ]
        for field in TABLES[name][1].split():
            qualified = f"{name}.{field}"
            unit, description = _FIELDS[qualified] if qualified in _FIELDS else _FIELDS[field]
            lines.append(f"| `{field}` | {unit} | {description} |")
        lines.append("")
    lines += [
        "## Follow one movement through the files",
        "",
        "Use `MovementID` to connect the road pair to its lanes, observations, ratios and signal "
        "rules. Keep the entire ID, including escapes such as `%23`. Match the two interval columns "
        "as well when looking up counts.",
        "",
    ]
    positive = observations.loc[observations.Count > 0]
    if not positive.empty:
        row = positive.iloc[0]
        moves = scenario.Supply.Movement
        move = moves.loc[moves.MovementID == row.MovementID].iloc[0]
        totals = scenario.Demand.ApproachVolume
        total = totals.loc[
            (totals.FromLinkID == move.FromLinkID)
            & (totals.IntervalStart == row.IntervalStart)
            & (totals.IntervalEnd == row.IntervalEnd),
            "ApproachCount",
        ]
        lines.append(
            f"Find `{row.MovementID}` in `movement.csv`. At junction `{move.JunctionID}`, "
            f"vehicles travel from `{move.FromLinkID}` to `{move.ToLinkID}`. "
            f"From {_clock(int(row.IntervalStart))} to {_clock(int(row.IntervalEnd))}, "
            f"`observation.csv` records **{int(row.Count):,} vehicles** for this movement."
        )
        if len(total) == 1 and total.iloc[0] > 0:
            count = int(total.iloc[0])
            lines.append(
                f"Look up `{move.FromLinkID}` in `approach_volume.csv` for that interval. "
                f"The observed share is {int(row.Count)} ÷ {count} = **{row.Count / count:.1%}**. "
                "Compare this with the fraction in `turning_ratio.csv`. Calibration can change it."
            )
        rules = scenario.TrafficControl.MovementControl
        for rule in rules.loc[rules.MovementID == row.MovementID].itertuples():
            lines.append(
                f"In `movement_control.csv`, signal `{rule.SignalID}` gives this movement "
                f"protected phase **{rule.phase_no_protected or 'none'}**, "
                f"permitted phase **{rule.phase_no_permitted or 'none'}** and "
                f"`rtor_allowed = {rule.rtor_allowed}`."
            )
        lines.append("")
    lines += [
        "To check a signal, find the `MovementID` in `movement_control.csv`. For each number in "
        "`phase_no_protected` or `phase_no_permitted`, find the same `SignalID` and matching `PhaseID` "
        "in `phase.csv`. Look up `SignalID` in `signal_plan.csv` for the cycle. "
        "Read `rtor_allowed` separately, even when both phase columns contain numbers.",
        "",
        "## What to check before simulation",
        "",
        "- `NeedCalibration = Y` flags an item to review. Check source coverage, entry volumes and "
        "route shares before using simulation results to make decisions.",
        "- Without a measured split, exporters normally share demand equally among ordinary exits. "
        "On very short unmeasured approaches in Vissim, drivers may only be able to reach some "
        "exits from their current lane. Check `meta.lane_choice_formulas` in the Vissim job for "
        "these exceptions. U-turns receive no share if another exit exists. On a measured approach, an exit "
        "without a share gets zero. These are modeling assumptions.",
        "- If a road, turn or signal assignment is wrong, correct the original inputs and repeat "
        "matching. Editing one CSV by itself can leave the other tables inconsistent.",
        "",
        "## Reuse this scenario",
        "",
        "With RealTwin installed, run Python from this folder. The validation step reads only the "
        "saved files. The example writes new simulator files under a separate `Replay` folder.",
        "",
        "```python",
        "from pathlib import Path",
        "import realtwin as rt",
        "",
        "folder = Path.cwd()",
        'scenario = rt.ConcreteScenario.load(folder, output_dir=folder.parent / "Replay")',
        "print(scenario.validate())",
    ]
    if window:
        lines += [
            "prep = rt.SimPrep()",
            f"settings = dict(start_time={window['start']}, end_time={window['end']}, seed=812, step_length=0.1)",
            "# Uncomment one line to prepare that simulator's input files.",
            "# prep.create_sumo_sim(scenario, **settings)",
            "# prep.create_aimsun_sim(scenario, **settings)",
            "# prep.create_vissim_sim(scenario, **settings)",
        ]
    lines += [
        "```",
        "",
        "Choose a continuous range of complete saved intervals. The seed controls random choices "
        "within each simulator. Actual arrivals can differ across simulators.",
        "",
        "- **SUMO** needs jtrrouter. Open the generated `.sumocfg` file to run the network and routes.",
        "- **Aimsun** needs a licensed Console for the `.ang` model. Run the prepared replication. "
        "Use `run_native=False` to create just the import job.",
        "- **Vissim** needs Windows and licensed COM access. Close Vissim before export. Open the "
        "generated `.inpx` with demand and signals and keep its `.prbc` controller files beside it.",
        "",
        "Read the README inside each simulator folder for its files. Add personal notes below the "
        "end marker so they survive the next save.",
    ]
    write_readme(folder, lines)

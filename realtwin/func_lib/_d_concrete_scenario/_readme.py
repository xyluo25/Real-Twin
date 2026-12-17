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
        "One rule connecting a movement to a phase. Protected means the movement has priority. "
        "Permitted means drivers must yield. AllowRTOR of 1 permits a right turn after stopping "
        "on red where safe. A stop-only rule can have a blank PhaseID. A movement can have "
        "several rules."
    ),
    "TrafficControl.Detector": (
        "A sensor associated with a movement. Its phase identifies which green it can request "
        "or extend. RealTwin converts Synchro detector lengths and positions from feet to metres. "
        "An empty PhaseID means no calling phase was identified."
    ),
}

_ASSET_PURPOSE = {
    "Network/source.net.xml": "The network used for matching. RealTwin verifies this copy when loading.",
    "Network/source.xodr": "The OpenDRIVE road geometry saved during network preparation.",
    "Network/elevation.xodr": "The optional OpenDRIVE copy with elevation information.",
}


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
    previous = None
    for name, filename in metadata["tables"].items():
        group = filename.split("/")[0]
        if group != previous:
            lines += ["", f"### {group}", ""]
            previous = group
        fields = ", ".join(f"`{field}`" for field in TABLES[name][1].split())
        lines += [
            f"**[{filename}]({filename})** · {rows[name]:,} rows",
            "",
            _PURPOSE[name],
            "",
            f"Columns in file order — {fields}",
            "",
        ]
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
        lines.append("")
    lines += [
        "To check signals, find that movement in `movement_control.csv`. Use its SignalID and PhaseID "
        "to find the timing in `phase.csv`. Look up SignalID in `signal_plan.csv` for the cycle. "
        "A blank survey or signal code means the source was not assigned to that movement.",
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

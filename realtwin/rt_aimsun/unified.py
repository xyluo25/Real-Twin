##############################################################################
# Copyright (c) 2024-, Oak Ridge National Laboratory                          #
# All rights reserved.                                                       #
#                                                                            #
# This file is part of RealTwin and is distributed under a GPL               #
# license. For the licensing terms see the LICENSE file in the top-level     #
# directory.                                                                 #
#                                                                            #
# Contributors: ORNL Real-Twin Team                                          #
# Contact: realtwin@ornl.gov                                                 #
##############################################################################
"""Export a portable Aimsun import job from a saved concrete scenario."""

import json
import logging
import math
import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import pandas as pd

from realtwin.func_lib._d_concrete_scenario import ConcreteScenario
from realtwin.func_lib._e_simulation._native import (
    export_opendrive,
    export_window,
    green_start_offset,
    turning_fractions,
)
from realtwin.func_lib._e_simulation._scenario_readme import write_scenario_readme
from ._console import run_aconsole


def _lane_ranges(scenario: ConcreteScenario) -> dict[str, list[int]]:
    """Convert right-based lane indices to Aimsun's left-based, inclusive ranges."""
    supply = scenario.Supply
    counts = supply.Link.set_index("LinkID").NumberOfLanes
    lanes = supply.Lane.set_index("LaneID")
    indices = lanes.LinkID.map(counts) - 1 - lanes.LaneIndex
    ranges = {}
    for key, group in supply.LaneConnection.groupby("MovementID"):
        limits = []
        for side in ("FromLaneID", "ToLaneID"):
            positions = group[side].map(indices)
            first, last = int(positions.min()), int(positions.max())
            if positions.nunique() != last - first + 1:
                if side == "FromLaneID":
                    raise ValueError(f"Noncontiguous Aimsun lanes for {key} ({side}).")
                # Next 23 accepts one turning per section pair. A destination
                # range can span gaps, but never enable an extra origin lane.
                logging.getLogger(__name__).warning(
                    "Aimsun turning %s uses destination lanes %s to %s including gaps. "
                    "Saved lane positions from the left are %s.",
                    key,
                    first,
                    last,
                    sorted(set(positions.astype(int))),
                )
            limits.extend([first, last])
        ranges[key] = limits
    return ranges


def _continuation_lanes(scenario: ConcreteScenario) -> list[dict]:
    """Retain lane ranges at merges and lane additions outside the reviewed movements."""
    supply = scenario.Supply
    counts = supply.Link.set_index("LinkID").NumberOfLanes.to_dict()
    reviewed = set(zip(supply.Movement.FromLinkID, supply.Movement.ToLinkID))
    pairs = {}
    for connection in ET.parse(supply.SumoNetwork).findall("connection"):
        origin, destination = connection.get("from"), connection.get("to")
        if origin not in counts or destination not in counts or (origin, destination) in reviewed:
            continue
        incoming, outgoing = pairs.setdefault((origin, destination), (set(), set()))
        incoming.add(int(counts[origin]) - 1 - int(connection.attrib["fromLane"]))
        outgoing.add(int(counts[destination]) - 1 - int(connection.attrib["toLane"]))

    continuations = []
    for (origin, destination), sides in pairs.items():
        if any(len(lanes) != max(lanes) - min(lanes) + 1 for lanes in sides):
            logging.getLogger(__name__).warning(
                "Keeping native Aimsun lanes for %s to %s because the saved lanes have gaps.",
                origin,
                destination,
            )
            continue
        continuations.append(
            {
                "FromLinkID": origin,
                "ToLinkID": destination,
                "lanes": [limit for lanes in sides for limit in (min(lanes), max(lanes))],
            }
        )
    return continuations


def traffic_states(scenario: ConcreteScenario, start: int, end: int) -> list[dict]:
    """Map vehicles/hour and fractional turning splits to GKTrafficState units."""
    ratios = turning_fractions(scenario)
    inflow = scenario.Demand.Inflow
    states = []
    for (begin, finish), group in ratios.groupby(["IntervalStart", "IntervalEnd"]):
        if begin < start or finish > end:
            continue
        entries = inflow[(inflow.IntervalStart == begin) & (inflow.IntervalEnd == finish)]
        states.append(
            {
                "start": int(begin),
                "duration": int(finish - begin),
                "entry_vph": dict(zip(entries.EntryLinkID, entries.FlowRate)),
                "turn_percent": dict(zip(group.MovementID, group.TurnRatio * 100)),
                "unmeasured_approaches": group.loc[group.Unmeasured, "FromLinkID"].unique().tolist(),
            }
        )
    if not states or sum(state["duration"] for state in states) != end - start:
        raise ValueError("Incomplete Aimsun traffic state schedule.")
    return states


def phase_schedule(phases: pd.DataFrame) -> list[dict]:
    """Align barriers across rings and mirror a shared barrier onto the missing ring."""
    missing = phases[["MaxGreen", "Yellow", "AllRed"]].isna().any(axis=1)
    if missing.any():
        phase = phases.loc[missing].iloc[0]
        raise ValueError(f"Incomplete Aimsun phase timing at {phase.SignalID}/{phase.PhaseID}.")
    rows = []
    clock = 0.0
    rings = sorted(phases.Ring.unique())
    for barrier, group in phases.groupby("Barrier"):
        finish = clock
        for ring in rings:
            assigned = group[group.Ring == ring]
            if assigned.empty:
                assigned = group
            cursor = clock
            default_phase = assigned.loc[assigned.MaxGreen.idxmax(), "PhaseID"]
            for phase in assigned.sort_values("Position").itertuples():
                duration = phase.MaxGreen + phase.Yellow
                rows.append(
                    {
                        "phase": phase.PhaseID,
                        "barrier": int(barrier),
                        "ring": int(ring),
                        "default": phase.PhaseID == default_phase,
                        "start": round(cursor, 6),
                        "duration": round(duration, 6),
                        "all_red": phase.AllRed,
                    }
                )
                cursor += duration + phase.AllRed
            finish = max(finish, cursor)
        clock = finish
    return rows


def _console_path(executable: str | Path | None) -> Path:
    """Locate the configured console, PATH installation or Windows Aimsun Next install."""
    if executable:
        return Path(executable).resolve()
    on_path = shutil.which("aconsole")
    if on_path:
        return Path(on_path)
    home = Path(os.environ.get("ProgramFiles", "")) / "Aimsun"
    matches = sorted(home.glob("Aimsun Next */aconsole.exe"))
    if not matches:
        raise FileNotFoundError("Set aconsole to the Aimsun Console executable or use run_native=False.")
    return matches[-1]


def export_aimsun(
    scenario: ConcreteScenario,
    start_time: float,
    end_time: float,
    seed: int | list,
    step_length: float = 0.1,
    *,
    run_native: bool = True,
    aconsole: str | Path | None = None,
    template: str | Path | None = None,
) -> Path:
    """Prepare an offline job and optionally run it with a licensed Aimsun Console."""
    start, end, seed = export_window(scenario, start_time, end_time, seed)
    if not math.isfinite(step_length) or step_length <= 0:
        raise ValueError("Aimsun simulation step must be a positive number of seconds.")
    folder = Path(scenario.input_config["output_dir"]).resolve() / "AIMSUN"
    name = scenario.Supply.NetworkName
    network = folder / f"{name}.xodr"
    roads = export_opendrive(scenario, network)
    control = scenario.TrafficControl
    signals = []
    permissions = control.phase_permissions()
    for plan in control.SignalPlan.itertuples(index=False):
        row = plan._asdict()
        if plan.ControlType == "3" and plan.ReferencedTo == "2":
            row["Offset"] = green_start_offset(plan, control.Phase)
            row["ReferencedTo"] = "3"
        key = plan.SignalID
        phases = control.Phase[control.Phase.SignalID == key]
        rules = permissions[permissions.SignalID == key]
        detectors = control.Detector[control.Detector.SignalID == key]
        signals.append(
            {
                "plan": row,
                "schedule": phase_schedule(phases),
                "phases": phases.fillna(0).to_dict("records"),
                "permissions": rules.to_dict("records"),
                "detectors": detectors.to_dict("records"),
            }
        )
    columns = ["MovementID", "JunctionID", "FromLinkID", "ToLinkID", "Turn", "Turn_Synchro"]
    payload = {
        "network": network.name,
        "roads": roads,
        "lane_ranges": _lane_ranges(scenario),
        "continuation_lanes": _continuation_lanes(scenario),
        "movements": scenario.Supply.Movement[columns].to_dict("records"),
        "start": start,
        "end": end,
        "seed": seed,
        "step_length": step_length,
        "states": traffic_states(scenario, start, end),
        "signals": signals,
    }
    job = folder / "scenario.json"
    job.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    script = Path(__file__).with_name("import_scenario.py")
    shutil.copyfile(script, folder / script.name)
    write_scenario_readme("Aimsun", job, scenario, start, end)
    if not run_native:
        return job

    executable = _console_path(aconsole)
    source = Path(template) if template else executable.parent / "templates" / "Aimsun Template.ang"
    if not source.is_file():
        raise FileNotFoundError(f"Provide an empty Aimsun template. Missing {source}")
    model = folder / f"{name}.ang"
    if source.resolve() == model:
        raise ValueError("The Aimsun template must be separate from the output model.")
    code, log = run_aconsole(
        [str(executable), "-script", str(script), str(job), str(source.resolve()), str(model)]
    )
    (folder / "console.log").write_text(log, encoding="utf-8")
    if code != 0 or "RealTwin model saved" not in log or not model.is_file():
        raise RuntimeError(
            f"Aimsun Console failed (exit {code}). See {folder / 'console.log'}. "
            f"The portable job remains at {job}."
        )
    write_scenario_readme("Aimsun", model, scenario, start, end)
    return model

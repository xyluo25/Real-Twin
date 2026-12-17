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
"""Shared turning fractions, time windows and OpenDRIVE export conventions."""

import math
from pathlib import Path
import xml.etree.ElementTree as ET

import pandas as pd

from realtwin.func_lib._d_concrete_scenario import ConcreteScenario


def green_start_offset(plan, phases: pd.DataFrame) -> float:
    """Translate a coordinated UTDF first-red offset to the leading scheduled green.

    Reference phase 206 denotes phases 2 and 6. When both turn red together,
    the longer green starts first. Yellow precedes red and all-red follows it.
    Leave other reference conventions unchanged.
    """
    if plan.ControlType != "3" or plan.ReferencedTo != "2":
        return plan.Offset
    if not plan.ReferencePhase.isdecimal() or not int(plan.ReferencePhase):
        raise ValueError(f"Missing coordinated reference phase at {plan.SignalID}.")
    numbers = {str(n) for n in divmod(int(plan.ReferencePhase), 100) if n}
    local = phases[phases.SignalID == plan.SignalID]
    reference = local[local.PhaseID.isin(numbers)]
    if set(reference.PhaseID) != numbers or reference[["MaxGreen", "Yellow", "AllRed"]].isna().any().any():
        raise ValueError(f"Incomplete reference phase timing at {plan.SignalID}.")
    if len(reference) > 1:
        red_starts = []
        for row in reference.itertuples():
            prior = local[
                (local.Barrier == row.Barrier) & (local.Ring == row.Ring) & (local.Position < row.Position)
            ]
            elapsed = (prior.MaxGreen + prior.Yellow + prior.AllRed).sum()
            red_starts.append(elapsed + row.MaxGreen + row.Yellow)
        if reference.Barrier.nunique() != 1 or not math.isclose(*red_starts, abs_tol=1e-6):
            raise ValueError(f"Coordinated phases do not share a red start at {plan.SignalID}.")
    return float((plan.Offset - (reference.MaxGreen + reference.Yellow).max()) % plan.CycleLength)


def turning_fractions(scenario: ConcreteScenario) -> pd.DataFrame:
    """Complete each interval without replacing measured fractions or editing the saved tables."""
    moves = scenario.Supply.Movement[["MovementID", "FromLinkID", "ToLinkID", "Turn"]]
    times = ["IntervalStart", "IntervalEnd"]
    ratios = scenario.Route.TurningRatio
    keys = times + ["MovementID"]
    intervals = ratios[times].drop_duplicates()
    turns = intervals.merge(moves, how="cross").merge(
        ratios[keys + ["TurnRatio"]], on=keys, how="left", validate="one_to_one"
    )
    group = turns.groupby(times + ["FromLinkID"])
    turns["Unmeasured"] = group.TurnRatio.transform("count").eq(0)
    # As in Vissim, share an unmeasured approach equally among ordinary exits.
    # On a measured approach an absent movement gets zero, never an extra share.
    turns["Ordinary"] = turns.Turn.ne("Uturn")
    choices = group.Ordinary.transform("sum")
    fallback = (turns.Ordinary / choices).fillna(1 / group.TurnRatio.transform("size"))
    turns["TurnRatio"] = turns.TurnRatio.fillna(0).where(~turns.Unmeasured, fallback)
    return turns.drop(columns="Ordinary")


def export_window(
    scenario: ConcreteScenario, start: float, end: float, seed: int | list
) -> tuple[int, int, int]:
    """Select complete, contiguous saved intervals without stretching counts outside the survey."""
    scenario.validate()
    if isinstance(seed, list) and seed:
        seed = seed[0]
    if not isinstance(seed, int):
        raise ValueError("Supply an integer seed or a nonempty list of seeds.")
    observed = scenario.Demand.Observation
    intervals = (
        observed.loc[
            (observed.IntervalStart >= start) & (observed.IntervalEnd <= end),
            ["IntervalStart", "IntervalEnd"],
        ]
        .drop_duplicates()
        .sort_values("IntervalStart")
    )
    if intervals.empty:
        raise ValueError(f"No complete saved demand intervals between {start} and {end} seconds.")
    if intervals.IntervalStart.tolist()[1:] != intervals.IntervalEnd.tolist()[:-1]:
        raise ValueError("Demand intervals must be contiguous for native export.")
    expected = set(intervals.itertuples(index=False, name=None))
    for label, table in (
        ("turning ratios", scenario.Route.TurningRatio),
        ("inflows", scenario.Demand.Inflow),
    ):
        selected = table[(table.IntervalStart >= start) & (table.IntervalEnd <= end)]
        if set(zip(selected.IntervalStart, selected.IntervalEnd)) != expected:
            raise ValueError(f"Saved {label} do not cover the same intervals as the observations.")
    # SUMO consumes counts while the other simulators use hourly rates.
    inflow = scenario.Demand.Inflow
    for row in inflow.itertuples():
        if not math.isfinite(row.FlowRate) or row.FlowRate < 0:
            raise ValueError("Saved entry flow rates must be finite, nonnegative vehicles per hour.")
        expected_rate = row.EntryCount * 3600 / (row.IntervalEnd - row.IntervalStart)
        if not math.isclose(row.FlowRate, expected_rate, abs_tol=1e-5):
            raise ValueError(
                f"EntryCount and FlowRate disagree for {row.EntryLinkID} at {row.IntervalStart} s. "
                "FlowRate must be the interval count converted to vehicles per hour."
            )
    return int(intervals.IntervalStart.iloc[0]), int(intervals.IntervalEnd.iloc[-1]), seed


def export_opendrive(scenario: ConcreteScenario, path: Path) -> dict[str, str]:
    """Write a native import copy and a reversible link-to-road crosswalk.

    OpenDRIVE importers can interpret negative or nonnumeric IDs differently.
    Assign numeric IDs to both external roads and internal turning paths. Keep
    the canonical IDs in the bundle and in the network mapping CSV.
    """
    supply = scenario.Supply
    if not supply.Network or not Path(supply.Network).is_file():
        raise ValueError("Aimsun and Vissim require a saved OpenDRIVE network.")
    if path.resolve() == Path(supply.Network).resolve():
        raise ValueError("The native export cannot overwrite the bundled network.")
    tree = ET.parse(supply.Network)
    root = tree.getroot()
    roads = {road.attrib["id"]: str(i) for i, road in enumerate(root.findall("road"), 1)}
    nodes = {node.attrib["id"]: str(i) for i, node in enumerate(root.findall("junction"), 1)}
    links = supply.Link.set_index("LinkID")
    missing = set(links.index) - roads.keys()
    if missing:
        raise ValueError(f"Missing OpenDRIVE roads for links {sorted(missing)}")
    paths = set()
    controlled = set(scenario.TrafficControl.SignalPlan.JunctionID)
    for road in root.findall("road"):
        original = road.attrib["id"]
        junction = road.attrib["junction"]
        road.set("id", roads[original])
        road.set("name", f"RT{roads[original]}")
        if junction != "-1":
            road.set("junction", nodes[junction])
            before = road.find("link/predecessor")
            after = road.find("link/successor")
            if before is not None and after is not None:
                paths.add((junction, before.get("elementId"), after.get("elementId")))
        for ref in road.findall("link/*"):
            kind = ref.get("elementType")
            if kind == "road":
                ref.set("elementId", roads[ref.attrib["elementId"]])
            elif kind == "junction":
                # SUMO can leave virtual junction references at boundary edges.
                # The saved directed endpoints identify the real junction.
                key = ref.attrib["elementId"]
                if original in links.index:
                    key = links.at[original, "FromNodeID" if ref.tag == "predecessor" else "ToNodeID"]
                if key in nodes:
                    ref.set("elementId", nodes[key])
                else:
                    road.find("link").remove(ref)
        if original in links.index and links.at[original, "ToNodeID"] in controlled:
            for signals in road.findall("signals"):
                road.remove(signals)
    for node in root.findall("junction"):
        node.set("id", nodes[node.attrib["id"]])
        for conn in node.findall("connection"):
            for field in ("incomingRoad", "connectingRoad"):
                conn.set(field, roads[conn.attrib[field]])
    for controller in root.findall("controller"):
        if controller.get("id") in controlled:
            root.remove(controller)
    # SUMO-only extensions refer to the original, signed IDs.
    for extra in root.findall("userData"):
        if extra.find(".//sumoTlLogic") is not None:
            root.remove(extra)
    for move in supply.Movement.itertuples():
        if (move.JunctionID, move.FromLinkID, move.ToLinkID) not in paths:
            raise ValueError(f"No OpenDRIVE turning path for {move.MovementID}.")
    path.parent.mkdir(parents=True, exist_ok=True)
    tree.write(path, encoding="utf-8", xml_declaration=True)
    mapping = {link: roads[link] for link in links.index}
    pd.DataFrame(mapping.items(), columns=["LinkID", "RoadID"]).to_csv(
        path.parent / "road_mapping.csv", index=False
    )
    return mapping

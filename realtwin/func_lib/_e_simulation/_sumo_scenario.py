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
"""Translate concrete network and signal keys into native SUMO controller programs."""

from collections import Counter, defaultdict
import logging
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import pandas as pd

from realtwin.func_lib._d_concrete_scenario import ConcreteScenario
from ._native import green_start_offset


def restore_junction_paths(network: Path) -> None:
    """Rebuild missing intersection paths for SUMO stop-and-yield turns on red.

    Without internal lanes SUMO can put a turning vehicle and a through
    vehicle directly on the same exit lane. Keep the supplied roads and the
    newly assigned signal indices, and never change the saved scenario.
    """
    original = ET.parse(network)
    if original.find("edge[@function='internal']") is not None:
        return
    if not any("s" in phase.get("state", "") for phase in original.findall("tlLogic/phase")):
        return

    with TemporaryDirectory(dir=network.parent) as tmp:
        target = Path(tmp) / "junctions.net.xml"
        try:
            subprocess.run(
                [
                    "netconvert",
                    "-s",
                    str(network),
                    "--no-internal-links",
                    "false",
                    "--offset.disable-normalization",
                    "true",
                    "-o",
                    str(target),
                ],
                check=True,
                capture_output=True,
                text=True,
                errors="replace",
            )
        except (FileNotFoundError, subprocess.CalledProcessError) as error:
            logging.getLogger(__name__).warning(
                "Could not rebuild junction paths in %s. Check right turns on red and netconvert: %s",
                network,
                getattr(error, "stderr", None) or error,
            )
            return
        rebuilt = ET.parse(target)

    def connections(tree):
        fields = ("from", "fromLane", "to", "toLane", "tl", "linkIndex", "linkIndex2", "dir")
        return Counter(
            tuple(row.get(field) for field in fields)
            for row in tree.findall("connection")
            if not row.get("from").startswith(":")
        )

    if connections(original) != connections(rebuilt) or rebuilt.find("edge[@function='internal']") is None:
        raise ValueError(
            f"Cannot restore junction paths without changing lane or signal mappings in {network}."
        )

    # netconvert also rounds road lengths and normalizes controller parameters.
    # Only take the junctions, connections and internal roads from its output.
    root = original.getroot()
    for tag in ("edge", "junction"):
        saved = {element.get("id") for element in root.findall(tag)}
        external = {
            element.get("id") for element in rebuilt.findall(tag) if not element.get("id").startswith(":")
        }
        if saved != external:
            raise ValueError(f"Unexpected {tag} changes while restoring junction paths in {network}.")

    parts = {
        "edge": rebuilt.findall("edge[@function='internal']") + root.findall("edge"),
        "junction": rebuilt.findall("junction"),
        "connection": rebuilt.findall("connection"),
    }
    elements = []
    for element in root:
        if element.tag in parts:
            elements.extend(parts[element.tag])
            parts[element.tag] = []
        else:
            elements.append(element)
    root[:] = elements
    original.write(network, encoding="utf-8", xml_declaration=True)


def map_connections(scenario: ConcreteScenario, root: ET.Element) -> pd.DataFrame:
    """Assign SUMO link indices in matched movement order only for replaced controllers."""
    supply = scenario.Supply
    moves = supply.Movement[["MovementID", "JunctionID", "FromLinkID", "ToLinkID"]]
    mapping = supply.LaneConnection.merge(moves, on="MovementID", validate="many_to_one")
    mapping["SUMOLinkIndex"] = mapping.LinkIndex.astype("Int64")
    if not scenario.input_config.get("SUMO", {}).get("is_control_data", True):
        return mapping

    # A controller ID need not equal its junction ID. Retain unaffected programs and indices.
    native = defaultdict(dict)
    for conn in root.findall("connection"):
        if conn.get("tl"):
            key = (f"{conn.get('from')}_{conn.get('fromLane')}", f"{conn.get('to')}_{conn.get('toLane')}")
            native[conn.get("tl")][key] = conn
    for plan in scenario.TrafficControl.SignalPlan.itertuples():
        selected = mapping[(mapping.JunctionID == plan.JunctionID) & mapping.TLSID.ne("")]
        controllers = selected.TLSID.unique()
        if len(controllers) != 1:
            raise ValueError(f"Expected one SUMO controller for junction {plan.JunctionID}.")
        connections = native[controllers[0]]
        if len(connections) != len(selected):
            raise ValueError(f"Incomplete lane mapping for SUMO controller {controllers[0]}.")
        for index, row in enumerate(selected.itertuples()):
            key = row.FromLaneID, row.ToLaneID
            if key not in connections:
                raise ValueError(f"Missing controlled connection for {row.MovementID} at {key}.")
            connections[key].set("linkIndex", str(index))
            mapping.at[row.Index, "SUMOLinkIndex"] = index
    return mapping


def signal_programs(scenario: ConcreteScenario, mapping: pd.DataFrame) -> dict:
    """Translate phase assignments into SUMO state positions without matching UTDF again."""
    control = scenario.TrafficControl
    multi_lane = scenario.Supply.Lane.groupby("LinkID").size().gt(1)
    lane_links = scenario.Supply.Lane.set_index("LaneID").LinkID
    programs = {}
    rules = control.phase_permissions()
    for plan in control.SignalPlan.itertuples():
        lanes = mapping[(mapping.JunctionID == plan.JunctionID) & mapping.TLSID.ne("")]
        tls = lanes.TLSID.iloc[0]
        permissions = rules[rules.SignalID == plan.SignalID]
        assignments = permissions.merge(
            lanes[["MovementID", "FromLaneID", "SUMOLinkIndex"]], on="MovementID", how="left"
        )
        if assignments.empty or assignments.SUMOLinkIndex.isna().any():
            raise ValueError(f"Missing controlled lane for signal {plan.SignalID}.")
        phases = control.Phase[control.Phase.SignalID == plan.SignalID].rename(columns={"PhaseID": "Phase"})
        for mode, column in (("protected", "ProtectedMovement"), ("permitted", "PermittedMovement")):
            subset = assignments[assignments.ControlMode == mode]
            by_phase = subset.SUMOLinkIndex.astype(str).groupby(subset.PhaseID).agg(",".join)
            phases[column] = phases.Phase.map(by_phase).fillna("")
        rtor = assignments.loc[assignments.AllowRTOR == "1", "SUMOLinkIndex"].unique()
        phases["RTORMovement"] = ",".join(map(str, rtor))
        detectors = control.Detector[control.Detector.SignalID == plan.SignalID]
        # SUMO NEMA cannot call a phase from a permissive-only lane on a
        # multi-lane approach. Keep its yield indication and ensure service.
        protected = assignments.loc[assignments.ControlMode == "protected", "FromLaneID"]
        calls = assignments.merge(detectors[["MovementID", "PhaseID"]], on=["MovementID", "PhaseID"])
        needs_recall = calls.loc[
            calls.ControlMode.eq("permitted")
            & calls.AllowRTOR.ne("1")
            & ~calls.FromLaneID.isin(protected)
            & calls.FromLaneID.map(lane_links).map(multi_lane),
            "PhaseID",
        ]
        phases.loc[phases.Phase.isin(needs_recall) & phases.Recall.eq("0"), "Recall"] = "1"
        lengths = detectors.Length.replace(0, 15.24)
        programs[tls] = {
            "Phases": phases,
            "LinkCount": len(lanes),
            "Offset": green_start_offset(plan, control.Phase),
            "CycleLength": plan.CycleLength,
            "ControlType": plan.ControlType,
            "ReferencedTo": plan.ReferencedTo,
            "ReferencePhase": plan.ReferencePhase,
            "DetectorLengths": lengths,
        }
    return programs

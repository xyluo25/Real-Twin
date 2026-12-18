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
"""Versioned, portable tables for a matched concrete scenario."""

import pandas as pd

SCHEMA_VERSION = 2

# Attribute, relative path, columns. Identifiers and source codes always stay
# strings, including signed edge IDs, leading zeroes and literal "NA" values.
TABLES = {
    "Supply.Node": ("Network/node.csv", "NodeID X Y Z NodeType"),
    "Supply.Link": (
        "Network/link.csv",
        "LinkID FromNodeID ToNodeID Length SpeedLimit NumberOfLanes Geometry",
    ),
    "Supply.Lane": (
        "Network/lane.csv",
        "LaneID LinkID LaneIndex Length SpeedLimit Width AllowedVehicles DisallowedVehicles Geometry",
    ),
    "Supply.Movement": (
        "Network/movement.csv",
        "MovementID JunctionID FromLinkID ToLinkID Bearing Numbering Turn NeedCalibration "
        "FromRoadID_OpenDrive ToRoadID_OpenDrive File_GridSmart Date_GridSmart IntersectionName_GridSmart "
        "Turn_GridSmart File_Synchro IntersectionID_Synchro Turn_Synchro",
    ),
    "Supply.LaneConnection": (
        "Network/lane_connection.csv",
        "MovementID FromLaneID ToLaneID TLSID LinkIndex",
    ),
    "Demand.Observation": (
        "Demand/observation.csv",
        "MovementID IntersectionName TurnCode Date IntervalStart IntervalEnd Count",
    ),
    "Demand.ApproachVolume": (
        "Demand/approach_volume.csv",
        "JunctionID FromLinkID IntervalStart IntervalEnd ApproachCount",
    ),
    "Demand.Inflow": (
        "Demand/inflow.csv",
        "EntryLinkID IntervalStart IntervalEnd EntryCount FlowRate NeedCalibration IntersectionName",
    ),
    "Route.TurningRatio": (
        "Demand/turning_ratio.csv",
        "MovementID IntervalStart IntervalEnd TurnRatio NeedCalibration",
    ),
    "TrafficControl.SignalPlan": (
        "Signal/signal_plan.csv",
        "SignalID JunctionID IntersectionID_Synchro ControlType CycleLength Offset ReferencePhase ReferencedTo",
    ),
    "TrafficControl.Phase": (
        "Signal/phase.csv",
        "SignalID PhaseID Barrier Ring Position MinGreen MaxGreen Yellow AllRed VehExt Recall "
        "InhibitMax MinGap TimeBeforeReduce TimeToReduce",
    ),
    "TrafficControl.MovementControl": (
        "Signal/movement_control.csv",
        "SignalID MovementID phase_no_protected phase_no_permitted rtor_allowed",
    ),
    "TrafficControl.Detector": (
        "Signal/detector.csv",
        "DetectorID SignalID MovementID PhaseID Length Position",
    ),
}

NUMERIC = set(
    "X Y Z Length SpeedLimit NumberOfLanes LaneIndex Width Bearing Numbering LinkIndex "
    "IntervalStart IntervalEnd Count ApproachCount EntryCount FlowRate TurnRatio CycleLength Offset "
    "Barrier Ring Position MinGreen MaxGreen Yellow AllRed VehExt MinGap TimeBeforeReduce TimeToReduce".split()
)


def table(name: str, rows: list | pd.DataFrame) -> pd.DataFrame:
    """Apply the same column order and types to newly matched and reloaded rows."""
    columns = TABLES[name][1].split()
    if isinstance(rows, pd.DataFrame):
        missing = set(columns) - set(rows)
        if missing:
            raise ValueError(f"{name} is missing fields {sorted(missing)}")
        frame = rows.loc[:, columns].copy().reset_index(drop=True)
    else:
        frame = pd.DataFrame(rows, columns=columns)
    for column in columns:
        if column in {"TurnRatio", "FlowRate"}:
            # Python float parsing round-trips CSV fractions without truncating the final digits.
            frame[column] = frame[column].replace("", None).astype(float)
        elif column in NUMERIC:
            frame[column] = pd.to_numeric(frame[column].replace("", None))
        else:
            frame[column] = frame[column].fillna("").astype(str)
    return frame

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
"""Convert the matched UTDF tables to simulator-independent signal records."""

from itertools import zip_longest
import logging
import xml.etree.ElementTree as ET

import pandas as pd

from ._schema import table


def _records(signal: dict, section: str, intid: str) -> pd.DataFrame:
    """Select one UTDF intersection, preserving phase and intersection codes as text."""
    if section not in signal:
        raise ValueError(f"Missing UTDF section {section} for intersection {intid}")
    rows = signal[section]
    selected = rows.loc[rows.INTID.astype(str) == intid]
    if selected.empty:
        raise ValueError(f"No UTDF {section} records for intersection {intid}")
    return selected.set_index("RECORDNAME").fillna("")


class TrafficControl:
    """Common signal plans, timing, movement permissions and detector geometry."""

    def __init__(self):
        self.Signal = {}

    def is_empty(self):
        """Check if the TrafficControl object is empty."""
        return not self.Signal

    def generate_control(self, AbsScn, movements: pd.DataFrame | None = None) -> None:
        """Associate active phases with matched physical movements, including shared lanes."""
        if movements is None:
            return
        plans, phases, controls, detectors = [], [], [], []
        enabled = AbsScn.input_config.get("SUMO", {}).get("is_control_data", True)
        matched = movements[movements.IntersectionID_Synchro.ne("") & enabled]
        files = getattr(AbsScn.Control, "SignalFiles", {})
        for junction, group in matched.groupby("JunctionID", sort=False):
            if len(group[["File_Synchro", "IntersectionID_Synchro"]].drop_duplicates()) != 1:
                raise ValueError(f"Multiple UTDF plans for junction {junction}")
            intid = group.IntersectionID_Synchro.iloc[0]
            signal = files.get(group.File_Synchro.iloc[0], AbsScn.Control.Signal)
            plan = _records(signal, "Timeplans", intid).DATA
            timings = _records(signal, "Phases", intid)
            lanes = _records(signal, "Lanes", intid)
            # Use the network junction as the plan key. UTDF INTIDs are local to a file.
            plans.append(
                (
                    junction,
                    junction,
                    intid,
                    plan["Control Type"],
                    plan["Cycle Length"],
                    plan.get("Offset") or "0",
                    plan.get("Reference Phase"),
                    plan.get("Referenced To"),
                )
            )
            active = set()
            for column in timings.columns:
                if not column.startswith("D") or not column[1:].isdigit():
                    continue
                values = timings[column]
                brp = values.get("BRP", "")
                if not brp or (
                    float(values.get("MinGreen") or 0) == 0 and float(values.get("MaxGreen") or 0) == 0
                ):
                    continue
                if len(brp) != 3 or not brp.isdigit():
                    raise ValueError(f"Invalid BRP {brp!r} at UTDF intersection {intid}, {column}")
                phase = column[1:]
                active.add(phase)
                phases.append(
                    (
                        junction,
                        phase,
                        *brp,
                        values.get("MinGreen"),
                        values.get("MaxGreen"),
                        values.get("Yellow"),
                        values.get("AllRed"),
                        values.get("VehExt"),
                        values.get("Recall"),
                        values.get("InhibitMax"),
                        values.get("MinGap"),
                        values.get("TimeBeforeReduce"),
                        values.get("TimeToReduce"),
                    )
                )
            if not active:
                raise ValueError(f"No active phases at UTDF intersection {intid}")

            for move in group.itertuples():
                turn = move.Turn_Synchro
                if not turn:
                    continue
                # Synchro represents U-turns in the corresponding left-turn lane group.
                code = turn[:-1] + "L" if turn.endswith("U") else turn
                if code not in lanes:
                    raise ValueError(f"Unknown UTDF turn {turn} at intersection {intid}")
                lane = lanes[code]
                through = lanes.get(code[:-1] + "T", {})
                shared = through.get("Shared") or "0"
                rtor = "1" if code.endswith("R") and lane.get("Allow RTOR") == "1" else "0"
                protected = {lane.get(f"Phase{i}") for i in range(1, 5)} - {None, "", "0"}
                permitted = {lane.get(f"PermPhase{i}") for i in range(1, 5)} - {None, "", "0"}
                if not protected and not permitted and through.get("Phase1"):
                    if code.endswith("R") and shared in {"2", "3"}:
                        protected.add(through["Phase1"])
                    if code.endswith("L") and shared in {"1", "3"}:
                        permitted.add(through["Phase1"])
                # Keep each phase number in its own cell, even for a multi-phase lane group.
                for protected_phase, permitted_phase in zip_longest(
                    sorted(protected), sorted(permitted - protected), fillvalue=""
                ):
                    controls.append((junction, move.MovementID, protected_phase, permitted_phase, rtor))
                if rtor == "1" and not (protected or permitted):
                    controls.append((junction, move.MovementID, "", "", rtor))

                # A U-turn reuses the left-turn detector. UTDF dimensions are in feet.
                if turn.endswith("U"):
                    continue
                detector_count = int(lane.get("numDetects") or (1 if lane.get("DetectSize1") else 0))
                for index in range(1, detector_count + 1):
                    length = lane.get(f"DetectSize{index}")
                    if not length:
                        continue
                    position = float(lane.get(f"DetectPos{index}") or 0)
                    phase = lane.get(f"DetectPhase{index}") or ""
                    # Some UTDF exports specify the detector size but omit the calling group.
                    candidates = protected or permitted
                    if not phase and len(candidates) == 1:
                        phase = next(iter(candidates))
                    detectors.append(
                        (
                            f"{move.MovementID}/{index}",
                            junction,
                            move.MovementID,
                            "" if phase == "0" else phase,
                            float(length) * 0.3048,
                            position * 0.3048,
                        )
                    )

        self.SignalPlan = table("TrafficControl.SignalPlan", plans)
        self.Phase = table("TrafficControl.Phase", phases)
        self.MovementControl = table("TrafficControl.MovementControl", controls)
        self.Detector = table("TrafficControl.Detector", detectors)

    @staticmethod
    def from_legacy_permissions(frame: pd.DataFrame) -> pd.DataFrame:
        """Combine version 1 phase rows without rereading the original Synchro lane groups."""
        required = {"SignalID", "MovementID", "ControlMode", "PhaseID", "AllowRTOR"}
        missing = required - set(frame)
        if missing:
            raise ValueError(f"Version 1 movement_control.csv is missing fields {sorted(missing)}")
        if not frame.ControlMode.isin(["protected", "permitted", "rtor"]).all():
            raise ValueError("Unknown movement control mode.")
        stop_only = frame.ControlMode.eq("rtor")
        if (stop_only != frame.PhaseID.eq("")).any() or frame.loc[stop_only, "AllowRTOR"].ne("1").any():
            raise ValueError("Invalid version 1 movement phase or right turn on red.")

        rows = []
        for (signal, movement), group in frame.groupby(["SignalID", "MovementID"], sort=False):
            flags = group.AllowRTOR.unique()
            if len(flags) != 1:
                raise ValueError(f"Conflicting right-turn permissions for {movement}.")
            if group.ControlMode.eq("rtor").any():
                if len(group) != 1:
                    raise ValueError(f"Stop-only movement {movement} has additional signal rules.")
                rows.append((signal, movement, "", "", "1"))
                continue
            protected = group.loc[group.ControlMode == "protected", "PhaseID"]
            permitted = group.loc[group.ControlMode == "permitted", "PhaseID"]
            for protected_phase, permitted_phase in zip_longest(protected, permitted, fillvalue=""):
                rows.append((signal, movement, protected_phase, permitted_phase, flags[0]))
        return table("TrafficControl.MovementControl", rows)

    def phase_permissions(self) -> pd.DataFrame:
        """Expand the signal columns into individual rules for SUMO and Aimsun.

        Returns:
            A row per assigned phase with the signal ID, movement ID, phase ID,
            control mode and right-on-red flag. Stop-only turns have a blank phase.
        """
        rows = []
        for row in self.MovementControl.itertuples(index=False):
            if row.phase_no_protected:
                rows.append(
                    (row.SignalID, row.MovementID, row.phase_no_protected, "protected", row.rtor_allowed)
                )
            if row.phase_no_permitted:
                rows.append(
                    (row.SignalID, row.MovementID, row.phase_no_permitted, "permitted", row.rtor_allowed)
                )
            if not row.phase_no_protected and not row.phase_no_permitted:
                rows.append((row.SignalID, row.MovementID, "", "rtor", row.rtor_allowed))
        return pd.DataFrame(rows, columns=["SignalID", "MovementID", "PhaseID", "ControlMode", "AllowRTOR"])

    def complete_timings(self, supply) -> None:
        """Fill missing timings and U-turn indications only from a matching NEMA program."""
        fields = {
            "MinGreen": "minDur",
            "MaxGreen": "maxDur",
            "Yellow": "yellow",
            "AllRed": "red",
            "VehExt": "vehext",
        }
        missing = self.Phase[list(fields)].isna()
        moves = supply.Movement
        unassigned = moves.loc[
            moves.Turn_Synchro.str.endswith("U") & ~moves.MovementID.isin(self.MovementControl.MovementID),
            "MovementID",
        ]
        if self.SignalPlan.empty or (not missing.any().any() and unassigned.empty):
            return

        programs = ET.parse(supply.SumoNetwork).findall("tlLogic")
        lanes = supply.LaneConnection.merge(
            supply.Movement[["MovementID", "JunctionID"]], on="MovementID", validate="many_to_one"
        )
        for plan in self.SignalPlan.itertuples():
            ids = set(lanes.loc[lanes.JunctionID == plan.JunctionID, "TLSID"]) - {""}
            matches = [p for p in programs if p.get("id") in ids and p.get("type") == "NEMA"]
            if len(ids) != 1 or len(matches) != 1:
                continue
            program = matches[0]
            cycle = program.find("param[@key='total-cycle-length']")
            if cycle is None or not cycle.get("value") or float(cycle.get("value")) != plan.CycleLength:
                continue
            phases = self.Phase.loc[self.Phase.SignalID == plan.SignalID]
            source = program.findall("phase")
            by_name = {phase.get("name"): phase for phase in source}
            if len(source) != len(by_name) or set(phases.PhaseID) != by_name.keys():
                continue
            # A three-leg junction may have a U-turn but no UTDF left-turn group.
            # Use only one protected phase confirmed by every controlled lane.
            pending = lanes[(lanes.JunctionID == plan.JunctionID) & lanes.MovementID.isin(unassigned)]
            for movement, group in pending.groupby("MovementID"):
                if group.LinkIndex.isna().any() or not group.TLSID.eq(program.get("id")).all():
                    continue
                indices = set(group.LinkIndex.astype(int))
                states = {key: phase.get("state", "") for key, phase in by_name.items()}
                if min(indices) < 0 or any(max(indices) >= len(state) for state in states.values()):
                    continue
                greens = [key for key, state in states.items() if all(state[i] == "G" for i in indices)]
                if len(greens) == 1 and all(
                    state[i] == "r" for key, state in states.items() if key != greens[0] for i in indices
                ):
                    self.MovementControl.loc[len(self.MovementControl)] = [
                        plan.SignalID,
                        movement,
                        greens[0],
                        "",
                        "0",
                    ]
                    logging.getLogger(__name__).warning(
                        "No UTDF U-turn phase for %s. Using matching NEMA phase %s.", movement, greens[0]
                    )

            for row in phases.itertuples():
                native = by_name[row.PhaseID]
                for field, attribute in fields.items():
                    if missing.at[row.Index, field] and native.get(attribute):
                        self.Phase.at[row.Index, field] = float(native.get(attribute))

    def validate(self, moves: pd.DataFrame) -> None:
        """Ensure each permission and detector refers to its junction and active phase."""
        phase_keys = ["SignalID", "PhaseID"]
        if self.Phase.duplicated(phase_keys).any():
            raise ValueError("Duplicate phase for the same signal.")
        phase_ids = pd.MultiIndex.from_frame(self.Phase[phase_keys])
        rules = self.MovementControl
        if not rules.rtor_allowed.isin(["0", "1"]).all():
            raise ValueError("rtor_allowed must be 0 or 1.")
        on_red = rules.loc[rules.rtor_allowed == "1", "MovementID"]
        right_turns = moves.Turn_Synchro.str.endswith("R") | moves.Turn.eq("right")
        if not on_red.isin(moves.index[right_turns]).all():
            raise ValueError("rtor_allowed = 1 requires a right turn.")
        no_phase = rules.phase_no_protected.eq("") & rules.phase_no_permitted.eq("")
        if (no_phase & rules.rtor_allowed.ne("1")).any():
            raise ValueError("A movement without a phase requires rtor_allowed = 1.")
        if (no_phase & rules.MovementID.duplicated(keep=False)).any():
            raise ValueError("A stop-only movement cannot have additional signal rules.")
        if rules.groupby("MovementID").rtor_allowed.nunique().gt(1).any():
            raise ValueError("Conflicting right-turn permissions for the same movement.")
        permissions = self.phase_permissions()
        if permissions.duplicated(["MovementID", "PhaseID"]).any():
            raise ValueError("Duplicate phase assignment for the same movement.")
        for frame in (permissions, self.Detector):
            assigned = frame.loc[frame.PhaseID.ne(""), phase_keys]
            if not pd.MultiIndex.from_frame(assigned).isin(phase_ids).all():
                raise ValueError("Unknown signal phase in movement control or detector.")
        if (self.SignalPlan.CycleLength.fillna(0) <= 0).any():
            raise ValueError("Signal cycle length must be positive.")
        if not set(self.SignalPlan.SignalID).issubset(self.Phase.SignalID):
            raise ValueError("A signal plan has no phases.")
        junctions = self.SignalPlan.set_index("SignalID").JunctionID
        for frame in (self.MovementControl, self.Detector):
            if not frame.MovementID.map(moves.JunctionID).eq(frame.SignalID.map(junctions)).all():
                raise ValueError("Signal movement and plan must belong to the same junction.")
        if (self.Phase[["MinGreen", "MaxGreen", "Yellow", "AllRed", "VehExt"]] < 0).any().any():
            raise ValueError("Signal timing values cannot be negative.")
        if (self.Phase.MaxGreen < self.Phase.MinGreen).any():
            raise ValueError("Maximum green is shorter than minimum green.")

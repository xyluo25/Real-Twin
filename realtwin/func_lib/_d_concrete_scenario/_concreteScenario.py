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
"""Build, validate and persist a unified concrete scenario after matching."""

import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from ._behavior import Behavior
from ._demand import Demand
from ._readme import write_concrete_readme
from ._route import Route
from ._schema import SCHEMA_VERSION, TABLES, table
from ._supply import Supply
from ._trafficControl import TrafficControl

ASSETS = {
    "SumoNetwork": "Network/source.net.xml",
    "Network": "Network/source.xodr",
    "NetworkWithElevation": "Network/elevation.xodr",
}


def _checksum(path: Path) -> str:
    """Hash large network assets without holding a second copy in memory."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ConcreteScenario:
    """A matched scenario shared between preparation, storage and simulator export."""

    def __init__(self):
        self.Supply = Supply()
        self.Demand = Demand()
        self.Behavior = Behavior()
        self.Route = Route()
        self.TrafficControl = TrafficControl()
        self.is_unified = False

    def is_empty(self):
        """Check whether a network has been assigned."""
        return not self.Supply.NetworkName

    def get_unified_scenario(self, AbsScn):
        """Build one scenario from the reviewed matching results in memory."""
        self.is_unified = False
        self.input_config = AbsScn.input_config
        self.Supply.generate_network(AbsScn)
        if not hasattr(AbsScn, "MatchupTable"):
            # Older clients supply an OpenDRIVE scenario and a volume lookup only.
            self.Demand.generate_traffic(AbsScn)
            self.Route.generate_route(AbsScn)
            return

        path = Path(self.input_config["output_dir"]) / "OpenDrive" / f"{self.Supply.NetworkName}.net.xml"
        self.Supply.match_network(path, AbsScn.MatchupTable)
        window = (self.input_config.get("Calibration") or {}).get("scenario_config") or {}
        self.Route.TurningRatio = self.Demand.match_traffic(self.Supply, AbsScn.Traffic.Volume, window)
        self.TrafficControl.generate_control(AbsScn, self.Supply.Movement)
        self._finish()

    def _finish(self) -> None:
        """Restore the public legacy columns from the canonical keys without a second match."""
        self.TrafficControl.complete_timings(self.Supply)
        self.validate()
        inflow = self.Demand.Inflow
        inflow["OpenDriveFromID"] = inflow.EntryLinkID
        inflow["Count"] = inflow.EntryCount
        moves = self.Supply.Movement.set_index("MovementID")
        turns = self.Route.TurningRatio
        turns["OpenDriveFromID"] = turns.MovementID.map(moves.FromLinkID)
        turns["OpenDriveToID"] = turns.MovementID.map(moves.ToLinkID)
        turns["IntersectionName"] = turns.MovementID.map(moves.IntersectionName_GridSmart)
        turns["Turn"] = turns.MovementID.map(moves.Turn_GridSmart)
        turns["Bound"] = turns.Turn.str[0]
        turns["Direction"] = turns.Turn.str[-1]
        control = self.TrafficControl
        if not control.SignalPlan.empty:
            control.Signal = {
                "SignalPlan": control.SignalPlan,
                "Phase": control.Phase,
                "MovementControl": control.MovementControl,
                "Detector": control.Detector,
            }
        self.is_unified = True

    def _tables(self):
        """Iterate over the schema in its stable export order."""
        for name, (filename, fields) in TABLES.items():
            component, attribute = name.split(".")
            yield name, filename, fields.split(), getattr(getattr(self, component), attribute)

    def validate(self) -> dict:
        """Check primary keys, references, physical ranges and per-approach probabilities."""
        supply, control = self.Supply, self.TrafficControl
        network = supply.NetworkName
        if (
            not isinstance(network, str)
            or not network
            or network in {".", ".."}
            or any(char in network for char in ("/", "\\", ":", "\0"))
        ):
            raise ValueError("NetworkName must be a file name without a directory.")
        for frame, key in (
            (supply.Node, "NodeID"),
            (supply.Link, "LinkID"),
            (supply.Lane, "LaneID"),
            (supply.Movement, "MovementID"),
            (control.SignalPlan, "SignalID"),
            (control.Detector, "DetectorID"),
        ):
            if frame[key].eq("").any() or frame[key].duplicated().any():
                raise ValueError(f"Missing or duplicate {key} in concrete scenario.")
        moves = supply.Movement.set_index("MovementID")
        if not moves.NeedCalibration.isin(["Y", "N"]).all():
            raise ValueError("NeedCalibration must be Y or N.")
        if supply.LaneConnection.duplicated(["FromLaneID", "ToLaneID"]).any():
            raise ValueError("Duplicate lane connection in concrete scenario.")
        control.validate(moves)
        references = {
            "MovementID": moves.index,
            "SignalID": control.SignalPlan.SignalID,
            "FromLinkID": supply.Link.LinkID,
            "ToLinkID": supply.Link.LinkID,
            "EntryLinkID": supply.Link.LinkID,
            "LinkID": supply.Link.LinkID,
            "FromLaneID": supply.Lane.LaneID,
            "ToLaneID": supply.Lane.LaneID,
        }
        if not supply.Node.empty:
            for field in ("FromNodeID", "ToNodeID", "JunctionID"):
                references[field] = supply.Node.NodeID
        sizes = {}
        for name, _, fields, frame in self._tables():
            sizes[name] = len(frame)
            for key in references.keys() & set(fields):
                if not frame[key].isin(references[key]).all():
                    raise ValueError(f"Unknown {key} in {name}.")
            if "IntervalStart" in fields:
                if not ((frame.IntervalStart >= 0) & (frame.IntervalEnd > frame.IntervalStart)).all():
                    raise ValueError(f"Invalid time interval in {name}.")
                interval_key = [fields[0], "IntervalStart", "IntervalEnd"]
                if name == "Demand.ApproachVolume":
                    interval_key.append("FromLinkID")
                if frame.duplicated(interval_key).any():
                    raise ValueError(f"Duplicate time interval in {name}.")
            for key in {"Count", "ApproachCount", "EntryCount"} & set(fields):
                if not ((frame[key] >= 0) & (frame[key] % 1 == 0)).all():
                    raise ValueError(f"Invalid vehicle count in {name}.")
        if not supply.Node.empty:
            links = supply.Link.set_index("LinkID")
            if not (
                moves.FromLinkID.map(links.ToNodeID).eq(moves.JunctionID)
                & moves.ToLinkID.map(links.FromNodeID).eq(moves.JunctionID)
            ).all():
                raise ValueError("Movement links do not meet at the matched junction.")
        connection = supply.LaneConnection
        lanes = supply.Lane.set_index("LaneID")
        for side in ("From", "To"):
            connected = connection[f"{side}LaneID"].map(lanes.LinkID)
            expected = connection.MovementID.map(moves[f"{side}LinkID"])
            if not connected.eq(expected).all():
                raise ValueError(f"{side} lane belongs to the wrong movement link.")
        turns = self.Route.TurningRatio.dropna(subset=["TurnRatio"])
        totals = turns.groupby(
            [turns.MovementID.map(moves.FromLinkID), "IntervalStart", "IntervalEnd"]
        ).TurnRatio.sum()
        if not turns.TurnRatio.between(0, 1).all() or not np.allclose(totals, 1):
            raise ValueError("Turn ratios must be fractions summing to one per approach and interval.")
        return {
            "valid": True,
            "rows": sizes,
            "unmeasured_movements": int(supply.Movement.Turn_GridSmart.eq("").sum()),
        }

    def save(self, directory: str | Path | None = None) -> Path:
        """Save the tables, network assets, validation results and a plain-language README."""
        if not self.is_unified:
            raise ValueError("A matched concrete scenario is required before saving.")
        report = self.validate()
        folder = (
            Path(directory)
            if directory is not None
            else Path(self.input_config["output_dir"]) / "ConcreteScenario"
        )
        folder = folder.resolve()
        observations = self.Demand.Observation
        metadata = {
            "schema_version": SCHEMA_VERSION,
            "network_name": self.Supply.NetworkName,
            "location": self.Supply.Location,
            "time_window": None
            if observations.empty
            else {"start": int(observations.IntervalStart.min()), "end": int(observations.IntervalEnd.max())},
            "units": {
                "distance": "m",
                "speed": "m/s",
                "time": "s after midnight",
                "duration": "s",
                "bearing": "degrees clockwise from north",
                "flow": "vehicles/h",
            },
            "is_control_data": self.input_config.get("SUMO", {}).get("is_control_data", True),
            "tables": {},
            "assets": {},
        }
        for name, filename, fields, frame in self._tables():
            path = folder / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            frame.to_csv(path, columns=fields, index=False, encoding="utf-8")
            metadata["tables"][name] = filename
        for attribute, filename in ASSETS.items():
            source = getattr(self.Supply, attribute)
            if not source or (attribute != "SumoNetwork" and not str(source).lower().endswith(".xodr")):
                continue
            target = folder / filename
            if Path(source).resolve() != target:
                shutil.copyfile(source, target)
            metadata["assets"][filename] = _checksum(target)
        for name, contents in (("validation_report.json", report), ("scenario.json", metadata)):
            (folder / name).write_text(json.dumps(contents, indent=2) + "\n", encoding="utf-8")
        write_concrete_readme(folder, self, metadata, report)
        self.Supply.SumoNetwork = str(folder / ASSETS["SumoNetwork"])
        return folder

    @classmethod
    def load(cls, directory: str | Path, *, output_dir: str | Path | None = None) -> "ConcreteScenario":
        """Load a portable scenario with no access to the original input or configuration files.

        Args:
            directory: Folder containing scenario.json.
            output_dir: Parent of the simulator output directories. Defaults to the scenario's parent.
        """
        folder = Path(directory).resolve()
        meta = json.loads((folder / "scenario.json").read_text(encoding="utf-8"))
        if meta.get("schema_version") not in (1, SCHEMA_VERSION):
            raise ValueError(f"Unsupported scenario schema version {meta.get('schema_version')!r}")
        scenario = cls()
        scenario.input_config = {
            "output_dir": str(Path(output_dir).resolve() if output_dir is not None else folder.parent),
            "Network": {"NetworkName": meta["network_name"]},
            "SUMO": {"is_control_data": meta["is_control_data"]},
        }
        scenario.Supply.NetworkName = meta["network_name"]
        scenario.Supply.Location = meta["location"]
        for attribute, filename in ASSETS.items():
            path = folder / filename
            if filename not in meta["assets"] and attribute != "SumoNetwork":
                setattr(scenario.Supply, attribute, None)
                continue
            if _checksum(path) != meta["assets"].get(filename):
                raise ValueError(f"Network asset checksum mismatch for {filename}.")
            setattr(scenario.Supply, attribute, str(path))
        for name, (filename, _) in TABLES.items():
            if meta["tables"].get(name) != filename:
                raise ValueError(f"Invalid or missing table path for {name}.")
            frame = pd.read_csv(folder / filename, dtype=str, keep_default_na=False)
            if name == "TrafficControl.MovementControl" and meta["schema_version"] == 1:
                scenario.TrafficControl.MovementControl = TrafficControl.from_legacy_permissions(frame)
            else:
                component, attribute = name.split(".")
                setattr(getattr(scenario, component), attribute, table(name, frame))
        scenario._finish()
        return scenario

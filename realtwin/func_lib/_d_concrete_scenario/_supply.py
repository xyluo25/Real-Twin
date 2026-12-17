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
"""Network topology and matched movements in the source network's local coordinates."""

from collections import defaultdict
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as ET

import pandas as pd

from realtwin.util_lib.mapping_SUMO_OpenDrive_ID import resolve_sumo_edge_id
from ._schema import table


class Supply:
    """The supply class to host the supply element of Concrete scenario"""

    def __init__(self):
        self.NetworkName = {}
        self.Network = {}
        self.NetworkWithElevation = {}

    def is_empty(self):
        """Check if the Supply object is empty."""
        return

    def generate_network(self, AbsScn):
        """Generate network data from the abstract scenario."""
        self.NetworkName = AbsScn.Network.NetworkName

        pd_net = AbsScn.Network.OpenDriveNetwork.OpenDrive_network
        if isinstance(pd_net, list) and len(pd_net) == 2:
            self.Network = AbsScn.Network.OpenDriveNetwork.OpenDrive_network[0]
            self.NetworkWithElevation = AbsScn.Network.OpenDriveNetwork.OpenDrive_network[1]

    def match_network(self, path: Path, matches: pd.DataFrame) -> None:
        """Resolve each workbook turn once and retain the native lane connections."""
        self.SumoNetwork = str(path)
        root = ET.parse(path).getroot()
        location = root.find("location")
        self.Location = dict(location.attrib) if location is not None else {}
        self.Node = table(
            "Supply.Node",
            [
                (node.get("id"), node.get("x"), node.get("y"), node.get("z"), node.get("type"))
                for node in root.findall("junction")
                if node.get("type") != "internal"
            ],
        )
        links, lanes = [], []
        lane_ids = {}
        for edge in root.findall("edge"):
            if edge.get("function") == "internal" or edge.get("id").startswith(":"):
                continue
            link = edge.get("id")
            edge_lanes = edge.findall("lane")
            first = edge_lanes[0].attrib if edge_lanes else {}
            links.append(
                (
                    link,
                    edge.get("from"),
                    edge.get("to"),
                    first.get("length"),
                    first.get("speed"),
                    len(edge_lanes),
                    edge.get("shape", first.get("shape")),
                )
            )
            for lane in edge_lanes:
                lane_ids[link, lane.get("index")] = lane.get("id")
                lanes.append(
                    (
                        lane.get("id"),
                        link,
                        lane.get("index"),
                        lane.get("length"),
                        lane.get("speed"),
                        lane.get("width"),
                        lane.get("allow"),
                        lane.get("disallow"),
                        lane.get("shape"),
                    )
                )
        self.Link = table("Supply.Link", links)
        self.Lane = table("Supply.Lane", lanes)
        edge_ids = set(self.Link.LinkID)
        movements = matches.rename(
            columns={"JunctionID_OpenDrive": "JunctionID", "Need calibration?": "NeedCalibration"}
        ).copy()
        for side in ("From", "To"):
            movements[f"{side}LinkID"] = movements[f"{side}RoadID_OpenDrive"].map(
                lambda road: resolve_sumo_edge_id(road, edge_ids)
            )
        # Escape delimiters in native IDs so workbook reordering cannot change identity.
        movements["MovementID"] = [
            "/".join(quote(str(value), safe="") for value in key)
            for key in movements[["JunctionID", "FromLinkID", "ToLinkID"]].itertuples(index=False, name=None)
        ]
        self.Movement = table("Supply.Movement", movements)
        connections = defaultdict(list)
        for conn in root.findall("connection"):
            connections[conn.get("from"), conn.get("to")].append(conn)
        lane_connections = []
        for move in self.Movement.itertuples():
            pair = move.FromLinkID, move.ToLinkID
            if not connections[pair] and lane_ids:
                raise ValueError(f"No network connection for movement {move.MovementID}")
            for conn in connections[pair]:
                lane_connections.append(
                    (
                        move.MovementID,
                        lane_ids[move.FromLinkID, conn.get("fromLane")],
                        lane_ids[move.ToLinkID, conn.get("toLane")],
                        conn.get("tl"),
                        conn.get("linkIndex"),
                    )
                )
        self.LaneConnection = table("Supply.LaneConnection", lane_connections)

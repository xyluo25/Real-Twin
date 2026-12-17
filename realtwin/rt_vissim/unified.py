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
"""Generate a Vissim network from a matched concrete scenario using the native COM writers."""

from collections import Counter, defaultdict
from dataclasses import asdict
from itertools import count
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import pandas as pd

from realtwin.func_lib._d_concrete_scenario import ConcreteScenario
from realtwin.func_lib._e_simulation._native import export_opendrive, export_window, green_start_offset
from realtwin.func_lib._e_simulation._scenario_readme import write_scenario_readme
from . import heads, writer
from .com import VissimSession
from .conflicts import degenerate_uturn_paths, link_turns, major_roads, plan_conflicts
from .ir import Detector, RoutingDecision, ScenarioIR, SignalGroupTiming, SignalPlan, VehicleInput
from .network import VissimLink, build_graph, read_links, read_opendrive_junctions, trace_movements
from .rbc import write_controllers
from .routes import build_integrated_decisions
from .signal import coordinated_phases


def _restore_uturn(session, supply, move, links: dict) -> None:
    """Recreate a U-turn omitted by the importer, using its exact saved lane pairs."""
    origin = links[move.FromLinkNo_Vissim]
    destination = links[move.ToLinkNo_Vissim]
    pairs = supply.LaneConnection.loc[supply.LaneConnection.MovementID == move.MovementID]
    lanes = supply.Lane.set_index("LaneID")
    if pairs.empty or origin.length <= 0:
        raise ValueError(f"Missing Vissim U-turn geometry for {move.MovementID}.")
    native_links = session.net.Links
    approach = native_links.ItemByKey(origin.no)
    exit_link = native_links.ItemByKey(destination.no)
    for pair in pairs.itertuples():
        # SUMO and Vissim number from the right, starting at zero and one respectively.
        start = int(lanes.at[pair.FromLaneID, "LaneIndex"]) + 1
        end = int(lanes.at[pair.ToLaneID, "LaneIndex"]) + 1
        if not (1 <= start <= origin.num_lanes and 1 <= end <= destination.num_lanes):
            raise ValueError(f"Invalid Vissim U-turn lane for {move.MovementID}.")
        connector = native_links.AddConnector(
            0,
            approach.Lanes.ItemByKey(start),
            origin.length,
            exit_link.Lanes.ItemByKey(end),
            0,
            1,
            "LINESTRING EMPTY",
        )
        number = int(connector.AttValue("No"))
        links[number] = VissimLink(
            number,
            is_connector=True,
            length=float(connector.AttValue("Length2D")),
            from_link=origin.no,
            to_link=destination.no,
            from_lanes=[start],
            from_pos=float(connector.AttValue("FromPos")),
        )


def native_movements(
    scenario: ConcreteScenario, roads: dict, links: dict, *, session=None
) -> tuple[pd.DataFrame, dict]:
    """Resolve imported road numbers and verify each matched turn has a connected path."""
    by_road = {}
    internal = set()
    for link in links.values():
        if link.is_connector:
            continue
        if link.is_internal:
            internal.add(link.no)
        elif link.road_id in by_road:
            raise ValueError(f"Ambiguous Vissim import for OpenDRIVE road {link.road_id}.")
        else:
            by_road[link.road_id] = link.no
    missing = set(roads.values()) - by_road.keys()
    if missing:
        raise ValueError(f"Missing Vissim links for OpenDRIVE roads {sorted(missing)}")
    native = {key: by_road[number] for key, number in roads.items()}
    moves = scenario.Supply.Movement.rename(columns={"JunctionID": "JunctionID_OpenDrive"}).copy()
    moves["FromLinkNo_Vissim"] = moves.FromLinkID.map(native)
    moves["ToLinkNo_Vissim"] = moves.ToLinkID.map(native)
    moves["Bound"] = moves.Turn_GridSmart.str[:-1]
    successors, _ = build_graph(links)
    paths = {}
    for origin in moves.FromLinkNo_Vissim.unique():
        for destination, path in trace_movements(links, internal, successors, origin):
            paths[origin, destination] = " ".join(map(str, path))
    # OpenDRIVE imports may omit a very short U-turn road or reduce it to
    # a single connector. Never create a second path for an existing turn.
    for move in moves.loc[moves.Turn == "Uturn"].itertuples():
        pair = move.FromLinkNo_Vissim, move.ToLinkNo_Vissim
        if pair in paths:
            continue
        if any(target == pair[1] for target, _ in successors.get(pair[0], [])):
            paths[pair] = ""
        elif session is not None:
            _restore_uturn(session, scenario.Supply, move, links)
            paths[pair] = ""
    moves["InternalLinks_Vissim"] = [
        paths.get((m.FromLinkNo_Vissim, m.ToLinkNo_Vissim)) for m in moves.itertuples()
    ]
    missing_moves = moves.loc[moves.InternalLinks_Vissim.isna(), "MovementID"]
    if not missing_moves.empty:
        raise ValueError(f"Missing Vissim turning paths for {missing_moves.tolist()}")
    return moves, native


def demand_for_window(
    scenario: ConcreteScenario, moves: pd.DataFrame, native: dict, start: int, end: int
) -> tuple[list[VehicleInput], list[RoutingDecision], list[str]]:
    """Build hourly vehicle inputs and interval route weights from the saved entries and splits."""
    inputs = [
        VehicleInput(
            native[row.EntryLinkID],
            row.IntervalStart,
            row.IntervalEnd,
            row.FlowRate,
            row.EntryCount,
            row.IntersectionName,
        )
        for row in scenario.Demand.Inflow.itertuples()
        if row.IntervalStart >= start and row.IntervalEnd <= end
    ]
    ratios = scenario.Route.TurningRatio
    turns = ratios.loc[(ratios.IntervalStart >= start) & (ratios.IntervalEnd <= end)].merge(
        moves[["MovementID", "JunctionID_OpenDrive", "FromLinkID", "FromLinkNo_Vissim", "ToLinkNo_Vissim"]],
        on="MovementID",
        validate="many_to_one",
    )
    turns = turns.merge(
        scenario.Demand.ApproachVolume,
        on=["FromLinkID", "IntervalStart", "IntervalEnd"],
        how="left",
        validate="many_to_one",
    )
    # The writer uses relative flows. Retain the count scale while honouring
    # edited splits, even when an approach has no measured total.
    weights = turns.ApproachCount.fillna(1).clip(lower=1)
    turns["Count"] = (turns.TurnRatio.fillna(0) * weights).round(9)
    decisions, warnings = build_integrated_decisions(moves, turns)
    return inputs, decisions, warnings


def _parallel_paths(moves: pd.DataFrame, links: dict, decisions: list) -> dict:
    """Retain distinct first internal roads for each routed approach and exit."""
    approaches = {d.from_link_no for d in decisions}
    outgoing = heads._outgoing(links)
    exits = heads._exit_index(links, outgoing)
    paths = {}
    for move in moves.itertuples():
        if move.FromLinkNo_Vissim not in approaches:
            continue
        origin, connectors = heads._connectors_for(move, outgoing, exits)
        via = sorted({c.to_link for c in connectors if links[c.to_link].is_internal})
        if len(via) > 1:
            paths[origin, int(move.ToLinkNo_Vissim)] = via
    return paths


def _prepare_approaches(session, scenario, links, native, inputs, decisions) -> dict[int, int]:
    """Provide lane selection distance without moving the imported junctions."""
    outgoing = heads._outgoing(links)
    sources = {i.link_no for i in inputs if i.volume > 0}
    incoming = {c.to_link for c in links.values() if c.is_connector}
    saved = {number: key for key, number in native.items()}
    speeds = scenario.Supply.Link.set_index("LinkID").SpeedLimit
    entries = {}
    for number in sorted({d.from_link_no for d in decisions}):
        connectors = [c for c in outgoing.get(number, []) if c.from_pos is not None]
        if not connectors:
            continue
        # On long approaches start sorting at entry, before a standing queue.
        for connector in connectors:
            if connector.from_pos > 200:
                obj = session.net.Links.ItemByKey(connector.no)
                if obj.AttValue("LnChgDist") < connector.from_pos:
                    obj.SetAttValue("LnChgDist", connector.from_pos)
                    obj.SetAttValue("LnChgDistIsPerLn", True)

        road = links[number]
        if number not in sources or number in incoming or road.num_lanes < 2:
            continue
        key = saved[number]
        speed = float(speeds[key])
        available = min(c.from_pos for c in connectors)
        # Vissim assigns an input lane before the route. Allow one second
        # to see the decision, then three seconds per possible lane crossing.
        required = speed * (1 + 3 * (road.num_lanes - 1))
        if available >= required:
            continue
        if len(road.points) < 2 or not math.isfinite(speed) or speed <= 0:
            raise ValueError(f"Missing entry geometry or speed for Vissim link {key}.")
        x, y = road.points[0]
        dx, dy = x - road.points[1][0], y - road.points[1][1]
        distance = math.hypot(dx, dy)
        if distance == 0:
            raise ValueError(f"Cannot determine the direction of Vissim entry {key}.")
        # Keep the staging link long enough to hold the decision marker.
        # Leave the surveyed approach, stop line and connector lanes intact.
        length = max(3.0 * speed, required - available)
        lanes = scenario.Supply.Lane
        widths = lanes.loc[lanes.LinkID == key].sort_values("LaneIndex").Width.tolist()
        if len(widths) != road.num_lanes:
            raise ValueError(f"Lane count mismatch at Vissim entry {key}.")
        approach = session.net.Links.ItemByKey(number)
        # SUMO omits lane widths that use its default. Use the imported lane geometry.
        for lane, width in enumerate(widths, 1):
            if pd.isna(width):
                widths[lane - 1] = float(approach.Lanes.ItemByKey(lane).AttValue("Width"))
        if any(not math.isfinite(width) or width <= 0 for width in widths):
            raise ValueError(f"Invalid lane width at Vissim entry {key}.")
        # A 2D entry would create a steep connector on an elevated network.
        elevation = float(approach.LinkPolyPts.GetMultipleAttributes(["ZOffset"])[0][0])
        if not math.isfinite(elevation):
            raise ValueError(f"Invalid entry elevation at Vissim link {key}.")
        points = [f"{x + dx * d / distance} {y + dy * d / distance} {elevation}" for d in (length + 1, 1)]
        entry = session.net.Links.AddLink(0, f"LINESTRING ({', '.join(points)})", widths)
        entry.SetAttValue("Name", f"RealTwin entry for {key}")
        session.net.Links.AddConnector(
            0,
            entry.Lanes.ItemByKey(1),
            entry.AttValue("Length2D"),
            approach.Lanes.ItemByKey(1),
            0,
            road.num_lanes,
            "LINESTRING EMPTY",
        )
        entries[number] = int(entry.AttValue("No"))
    return entries


def signal_plans(scenario: ConcreteScenario) -> list[SignalPlan]:
    """Convert saved phase timings into Vissim ring-barrier controller records."""
    control = scenario.TrafficControl
    through = set(scenario.Supply.Movement.loc[scenario.Supply.Movement.Turn == "thru", "MovementID"])
    # Preserve usable INTIDs. Synchro IDs can also be text or local to one file.
    numbers = {}
    reserved = set()
    for row in control.SignalPlan.sort_values("SignalID").itertuples():
        code = row.IntersectionID_Synchro
        if code.isdecimal() and len(code) <= 10 and 0 < int(code) <= 2**31 - 1 and int(code) not in reserved:
            numbers[row.SignalID] = int(code)
            reserved.add(int(code))
    available = (number for number in count(1) if number not in reserved)
    for key in sorted(set(control.SignalPlan.SignalID) - numbers.keys()):
        numbers[key] = next(available)

    plans = []
    for row in control.SignalPlan.itertuples():
        intid = row.IntersectionID_Synchro
        coordinated = coordinated_phases(row.ReferencePhase) if row.ControlType == "3" else set()
        rules = control.MovementControl
        dual = set(
            rules.loc[
                (rules.SignalID == row.SignalID)
                & rules.MovementID.isin(through)
                & (rules.ControlMode == "protected"),
                "PhaseID",
            ]
        )
        groups = []
        for phase in control.Phase.loc[control.Phase.SignalID == row.SignalID].itertuples():
            number = int(phase.PhaseID)
            if not all(math.isfinite(val) for val in (phase.MaxGreen, phase.Yellow, phase.AllRed)):
                raise ValueError(f"Incomplete signal timing at {row.JunctionID}, phase {number}.")
            groups.append(
                SignalGroupTiming(
                    sg_no=number,
                    phase=phase.PhaseID,
                    ring=int(phase.Ring),
                    barrier=int(phase.Barrier),
                    position=int(phase.Position),
                    min_green=phase.MinGreen,
                    max_green=phase.MaxGreen,
                    yellow=phase.Yellow,
                    all_red=phase.AllRed,
                    veh_ext=phase.VehExt,
                    split=phase.MaxGreen + phase.Yellow + phase.AllRed,
                    coordinated=number in coordinated,
                    start_up=number in coordinated,
                    min_recall=phase.Recall == "1",
                    max_recall=phase.Recall == "3",
                    dual_entry=phase.PhaseID in dual,
                    inhibit_max=phase.InhibitMax == "1",
                )
            )
        plans.append(
            SignalPlan(
                sc_no=numbers[row.SignalID],
                junction_id=row.JunctionID,
                synchro_intid=intid,
                name=f"Junction {row.JunctionID}",
                cycle_time=row.CycleLength,
                offset=green_start_offset(row, control.Phase),
                controller_type="RBC",
                coordinated=bool(coordinated),
                signal_groups=groups,
            )
        )
    return plans


def lane_controls(scenario: ConcreteScenario, moves: pd.DataFrame, links: dict, plans: list):
    """Bind saved movement permissions to every lane serving its native turn."""
    by_node = {p.junction_id: p for p in plans}
    outgoing = heads._outgoing(links)
    exits = heads._exit_index(links, outgoing)
    rules = scenario.TrafficControl.MovementControl
    if rules.duplicated(["MovementID", "ControlMode"]).any():
        raise ValueError("Vissim supports one protected and one permitted group per movement.")
    phases = rules.pivot(index="MovementID", columns="ControlMode", values="PhaseID").fillna("")
    stop_only = set(rules.loc[(rules.ControlMode == "rtor") & (rules.AllowRTOR == "1"), "MovementID"])
    per_lane, allowed = {}, {}
    for move in moves.itertuples():
        if move.MovementID not in phases.index:
            continue
        plan = by_node[move.JunctionID_OpenDrive]
        assignment = phases.loc[move.MovementID]
        protected = int(assignment.get("protected") or 0) or None
        permitted = int(assignment.get("permitted") or 0) or None
        if not (protected or permitted) and not (
            move.MovementID in stop_only and move.Turn_Synchro.endswith("R")
        ):
            raise ValueError(f"Missing Vissim signal group for {move.MovementID}.")
        code = move.Turn_Synchro
        allowed[plan.junction_id, code] = (
            rules.loc[rules.MovementID == move.MovementID, "AllowRTOR"].eq("1").any()
        )
        origin, connectors = heads._connectors_for(move, outgoing, exits)
        if not connectors:
            raise ValueError(f"No Vissim lane connector for {move.MovementID}.")
        for conn in connectors:
            for lane in conn.from_lanes or [1]:
                per_lane.setdefault((origin, lane), []).append(
                    {
                        "code": code,
                        "sg": protected or permitted,
                        "scnd": permitted if protected else None,
                        "perm_sg": permitted,
                        "plan": plan,
                        "connector": conn.no,
                        "turn": move.Turn,
                        "permissive_only": protected is None,
                    }
                )
    # A shared lane may serve through traffic and a separately protected left.
    # Keep its indications separate until each outgoing connector is known.
    controls, warnings = [], []
    for key, entries in sorted(per_lane.items()):
        groups = {}
        for entry in entries:
            groups.setdefault((entry["sg"], entry["scnd"]), []).append(entry)
        for group in groups.values():
            resolved, warnings = heads._resolve_lanes({key: group}, warnings)
            control = resolved[0]
            control.mixed = len(groups) > 1
            controls.append(control)
    return controls, allowed, warnings


def lane_detectors(scenario: ConcreteScenario, controls: list, links: dict) -> list[Detector]:
    """Place saved detector calls on the corresponding approach lanes, using metres."""
    moves = scenario.Supply.Movement.set_index("MovementID")
    specs = {}
    for detector in scenario.TrafficControl.Detector.itertuples():
        move = moves.loc[detector.MovementID]
        specs.setdefault((move.JunctionID, move.Turn_Synchro), []).append(detector)
    devices = []
    for control in controls:
        if control.sg_no is None:
            continue
        candidates = [
            spec
            for code in dict.fromkeys(control.movements)
            for spec in specs.get((control.junction_id, code), [])
        ]
        if not candidates:
            continue
        preferred = [spec for spec in candidates if spec.PhaseID == str(control.sg_no)]
        # Avoid duplicate detectors for movements sharing the same indication.
        # Different indications on one lane still need their own calls.
        chosen = (preferred or candidates)[0].MovementID
        link = links[control.link_no]
        usable = heads.stop_line(control, links, link.length) - heads.HEAD_CLEARANCE
        for spec in candidates:
            if spec.MovementID != chosen:
                continue
            phase = int(spec.PhaseID or control.sg_no)
            length = spec.Length or heads.DEFAULT_DETECTOR_FEET * 0.3048
            pos, size, shortened = heads.detector_placement(usable, spec.Position, length)
            devices.append(
                Detector(
                    sc_no=control.sc_no,
                    sg_no=phase,
                    junction_id=control.junction_id,
                    link_no=control.link_no,
                    lane=control.lane,
                    pos=pos,
                    length=size,
                    port_no=phase,
                    movement=moves.at[spec.MovementID, "Turn_Synchro"],
                    shortened=shortened,
                )
            )
    return devices


def _unmeasured_exits(scenario: ConcreteScenario, moves: pd.DataFrame) -> dict[int, set[int]]:
    """A static formula cannot replace a count or a calibrated share in any interval."""
    known = set(scenario.Demand.Observation.MovementID)
    ratios = scenario.Route.TurningRatio
    known.update(ratios.loc[ratios.TurnRatio.notna(), "MovementID"])
    measured = moves.loc[moves.MovementID.isin(known), "FromLinkNo_Vissim"]
    ordinary = moves.loc[~moves.FromLinkNo_Vissim.isin(measured) & moves.Turn.ne("Uturn")]
    return {
        int(origin): set(group.ToLinkNo_Vissim)
        for origin, group in ordinary.groupby("FromLinkNo_Vissim")
        if group.ToLinkNo_Vissim.nunique() > 1
    }


def _lane_formulas(decision: ET.Element, exits: set[int], lanes: int, connectors: dict) -> dict[int, str]:
    """Split equally among reachable exits if the last lane-change point has passed."""
    origin = decision.get("link")
    position = float(decision.get("pos"))
    paths = {}
    coverage = Counter()
    for route in decision.findall("vehRoutSta/vehicleRouteStatic"):
        number = int(route.get("no"))
        dest = int(route.get("destLink"))
        if dest not in exits:
            paths[number] = (dest, [])  # Unmeasured U-turns keep zero weight.
            continue
        first = route.find("linkSeq/intObjectRef").get("key")
        if first not in connectors:
            return {}
        source, stop, allowed = connectors[first]
        if source != origin or position < stop or not allowed:
            return {}
        paths[number] = (dest, allowed)
        coverage.update((dest, lane) for lane in allowed)

    # Every lane needs a way out. A decision moved upstream of the approach
    # may not describe the same exits, so leave its time-based weights intact.
    if {dest for dest, _ in coverage} != exits or {lane for _, lane in coverage} != set(range(1, lanes + 1)):
        return {}
    if all(len(allowed) == lanes for dest, allowed in paths.values() if dest in exits):
        return {}

    formulas = {}
    for number, (dest, allowed) in paths.items():
        # Multiple internal roads can lead from one lane to the same exit.
        # Together they must have the same weight as a single path.
        terms = [f"([VEHICLE\\LANE\\INDEX]={lane})/{coverage[dest, lane]}" for lane in allowed]
        formulas[number] = "+".join(terms) or "0"
    return formulas


def _check_route_paths(
    path: Path, unmeasured: dict | None = None, *, expected_paths: dict | None = None
) -> dict[int, dict[int, str]]:
    """Check paths saved by COM and identify unmeasured decisions with no room to weave."""
    pending = {
        (decision, route): sequence
        for decision, routes in (expected_paths or {}).items()
        for route, sequence in routes.items()
    }
    formulas = {}
    lanes = {}
    connectors = {}
    for _, element in ET.iterparse(path):
        if element.tag == "link" and unmeasured:
            start = element.find("fromLinkEndPt")
            if start is None:
                lanes[element.get("no")] = len(element.findall("lanes/lane"))
            elif int(start.get("link")) in unmeasured and element.get("emergStopDist") is not None:
                # Vissim measures the emergency stop distance back from the connector.
                stop = float(start.get("pos")) - float(element.get("emergStopDist"))
                allowed = {
                    int(ref.get("key").split()[1])
                    for ref in element.findall("lanes/lane/fromLanes/objectRef")
                }
                connectors[element.get("no")] = (start.get("link"), stop, sorted(allowed))
        if element.tag == "vehicleRoutingDecisionStatic":
            for route in element.findall("vehRoutSta/vehicleRouteStatic"):
                if route.find("linkSeq/intObjectRef") is None:
                    raise ValueError(
                        f"{path.name} has no path for Vissim decision {element.get('no')}, "
                        f"route {route.get('no')} from link {element.get('link')} "
                        f"to {route.get('destLink')}. Check connector and route endpoint positions."
                    )
                if pending:
                    key = int(element.get("no")), int(route.get("no"))
                    expected = pending.pop(key, None)
                    if expected and expected != [
                        int(ref.get("key")) for ref in route.findall("linkSeq/intObjectRef")
                    ]:
                        raise ValueError(
                            f"{path.name} changed the requested lane path for Vissim "
                            f"decision {key[0]}, route {key[1]}. Check the imported connectors."
                        )
            origin = element.get("link")
            if unmeasured and int(origin) in unmeasured and lanes.get(origin, 0) > 1:
                rules = _lane_formulas(element, unmeasured[int(origin)], lanes[origin], connectors)
                if rules:
                    formulas[int(element.get("no"))] = rules
        if element.tag in {"link", "vehicleRoutingDecisionStatic"}:
            element.clear()
    if pending:
        raise ValueError(f"{path.name} is missing Vissim decision and route pairs {sorted(pending)}.")
    return formulas


def _lane_aligned_routes(
    path: Path, roads: set[int], detectors: list[Detector] | None = None
) -> dict[int, dict[int, list[int]]]:
    """Avoid a forced lane change when an upstream route can enter a serving lane directly."""
    # Moving traffic off a detected lane into an undetected turn pocket
    # can prevent the phase from being called and strand the whole approach.
    detected = defaultdict(set)
    for detector in detectors or []:
        detected[detector.link_no].add(detector.lane)

    # An imported lane addition can have several parallel internal roads. Vissim's
    # shortest path may enter a turn pocket when the driver needs to go straight.
    outgoing = defaultdict(list)
    from_lanes = {}
    to_lanes = {}
    changes = defaultdict(dict)
    for _, element in ET.iterparse(path):
        if element.tag == "link":
            start = element.find("fromLinkEndPt")
            end = element.find("toLinkEndPt")
            if start is not None and end is not None:
                number = int(element.get("no"))
                outgoing[int(start.get("link"))].append((number, int(end.get("link"))))
                for side, mapping in (("from", from_lanes), ("to", to_lanes)):
                    mapping[number] = {
                        int(ref.get("key").split()[1])
                        for ref in element.findall(f"lanes/lane/{side}Lanes/objectRef")
                    }
            element.clear()
        elif element.tag == "vehicleRoutingDecisionStatic":
            for route in element.findall("vehRoutSta/vehicleRouteStatic"):
                original = [int(ref.get("key")) for ref in route.findall("linkSeq/intObjectRef")]
                sequence = [int(element.get("link")), *original]
                # Work back from the exit. Keep the same external roads and the
                # selected final turn, including its specific parallel path.
                for i in range(len(sequence) - 2, 3, -2):
                    upstream, entry, internal, arrival, approach, turn = sequence[i - 4 : i + 2]
                    if upstream not in roads or approach not in roads or internal in roads:
                        continue
                    needed = from_lanes.get(turn)
                    current = to_lanes.get(arrival)
                    if not needed or not current or not current.isdisjoint(needed):
                        continue
                    if current & detected[approach]:
                        needed = needed & detected[approach]
                        if not needed:
                            continue
                    choices = []
                    # Never trade the downstream problem for a forced lane change
                    # on the preceding road. Keep every original approach lane usable.
                    incoming = from_lanes.get(entry)
                    if not incoming:
                        continue
                    for first, via in outgoing[upstream]:
                        if via in roads or not incoming.issubset(from_lanes[first]):
                            continue
                        for last, target in outgoing[via]:
                            if target != approach or to_lanes[first].isdisjoint(from_lanes[last]):
                                continue
                            # Farther along a route, the previous connector already
                            # constrains arriving lanes. Partial overlap can funnel
                            # some of those drivers into a different turn pocket.
                            if upstream != sequence[0] and not to_lanes[last].issubset(needed):
                                continue
                            overlap = len(to_lanes[last] & needed)
                            if overlap:
                                choices.append((overlap, first, via, last))
                    if choices:
                        _, first, via, last = max(choices)
                        sequence[i - 3 : i] = [first, via, last]
                if sequence[1:] != original:
                    changes[int(element.get("no"))][int(route.get("no"))] = sequence[1:]
            element.clear()
    return dict(changes)


def _apply_lane_paths(session, paths: dict, roads: set[int]) -> None:
    """Pin intermediate roads as Vissim waypoints without changing endpoints or weights."""
    for number, routes in paths.items():
        decision = session.net.VehicleRoutingDecisionsStatic.ItemByKey(number)
        for route, sequence in routes.items():
            waypoints = []
            for key in sequence[1::2]:
                if key not in roads:
                    link = session.net.Links.ItemByKey(key)
                    waypoints.extend([link, link.AttValue("Length2D") / 2])
            decision.VehRoutSta.ItemByKey(route).UpdateLinkSequence(waypoints)


def _apply_lane_formulas(session, formulas: dict[int, dict[int, str]]) -> None:
    """Evaluate each choice on the approach itself, using the arriving vehicle's lane."""
    for number, rules in formulas.items():
        decision = session.net.VehicleRoutingDecisionsStatic.ItemByKey(number)
        decision.SetAttValue("CombineStaRoutDec", False)
        decision.SetAttValue("RouteChoiceMeth", "FORMULA")
        for route in decision.VehRoutSta.GetAll():
            route.SetAttValue("Formula", rules[int(route.AttValue("No"))])


def export_vissim(
    scenario: ConcreteScenario,
    start_time: float,
    end_time: float,
    seed: int | list,
    step_length: float,
    *,
    progid: str | None = None,
) -> Path:
    """Import the packaged network and write demand, routing and signal objects over COM."""
    start, end, seed = export_window(scenario, start_time, end_time, seed)
    if step_length <= 0 or not math.isclose(round(1 / step_length) * step_length, 1):
        raise ValueError("Vissim requires a whole number of simulation steps per second.")
    resolution = round(1 / step_length)
    folder = Path(scenario.input_config["output_dir"]).resolve() / "VISSIM"
    name = scenario.Supply.NetworkName
    xodr = folder / f"{name}.xodr"
    roads = export_opendrive(scenario, xodr)
    plans = signal_plans(scenario)
    files, notes = write_controllers(plans, folder)
    if len(files) != len(plans):
        raise ValueError(f"Unable to export Vissim controllers: {notes}")

    with VissimSession(progid=progid, visible=False) as session:
        session.new_net()
        if hasattr(session.vissim, "SuspendUpdateGUI"):
            session.vissim.SuspendUpdateGUI()
        session.import_opendrive(xodr)
        links = read_links(session, read_opendrive_junctions(xodr))
        moves, native = native_movements(scenario, roads, links, session=session)
        for key in moves.loc[moves.InternalLinks_Vissim.eq(""), "MovementID"]:
            notes.append(f"Direct Vissim connector for saved U-turn {key}.")
        moves.to_csv(folder / "network_mapping.csv", index=False)
        pd.DataFrame(native.items(), columns=["LinkID", "LinkNo_Vissim"]).to_csv(
            folder / "links.csv", index=False
        )
        session.save_net_as(folder / f"{name}.inpx")
        session.configure_simulation(start_time=start, end_time=end, resolution=resolution, seed=seed)

        inputs, decisions, warnings = demand_for_window(scenario, moves, native, start, end)
        notes.extend(warnings)
        paths = _parallel_paths(moves, links, decisions)
        entries = _prepare_approaches(session, scenario, links, native, inputs, decisions)
        if paths:
            notes.append(f"Distributed {len(paths)} movement weights equally among parallel paths.")
        for number, entry in entries.items():
            notes.append(f"Input and decision for link {number} start on upstream entry link {entry}.")
        created, warnings = writer.write_vehicle_inputs(session, inputs, start, entry_links=entries)
        notes.extend(warnings)
        if created != len({entry.link_no for entry in inputs}):
            raise RuntimeError(f"Vissim input creation failed: {warnings}")
        n_decisions, n_routes, warnings = writer.write_routing_decisions(
            session,
            decisions,
            start,
            links,
            sim_resolution=resolution,
            demand_approaches=set(moves.FromLinkNo_Vissim),
            entry_links=entries,
            lane_paths=paths,
        )
        notes.extend(warnings)
        expected = sum(len(d.routes) for d in decisions if d.interval_start == start)
        expected += sum(len(via) - 1 for via in paths.values())
        if n_decisions != len({d.from_link_no for d in decisions}) or n_routes != expected:
            raise RuntimeError(f"Vissim skipped one or more routing decisions: {warnings}")
        result = session.save_net_as(folder / f"{name}_demand.inpx")
        lane_choices = _check_route_paths(result, _unmeasured_exits(scenario, moves))
        road_numbers = set(native.values())
        signal_heads, detectors = [], []
        if plans:
            controls, allowed, warnings = lane_controls(scenario, moves, links, plans)
            notes.extend(warnings)
            detectors = lane_detectors(scenario, controls, links)
        lane_paths = _lane_aligned_routes(result, road_numbers, detectors)
        if lane_paths:
            _apply_lane_paths(session, lane_paths, road_numbers)
            notes.append(
                f"Aligned {sum(map(len, lane_paths.values()))} routes with their downstream turn lanes."
            )
        if lane_choices:
            _apply_lane_formulas(session, lane_choices)
            notes.append(
                f"Unmeasured decisions {sorted(lane_choices)} occur past the last lane-change point. "
                "Drivers share the exits reachable from their current lane."
            )
        if lane_paths or lane_choices:
            session.save_net_as(result)
            _check_route_paths(result, expected_paths=lane_paths)
        if plans:
            signal_heads, warnings = heads.heads_from_controls(controls, links)
            notes.extend(warnings)
            stop_only = {number for c in controls if c.sg_no is None for number in c.connectors}
            gaps, coverage = heads.check_coverage(links, signal_heads, detectors, stop_only=stop_only)
            if gaps:
                raise ValueError(f"Vissim signal coverage gaps: {gaps}")
            notes.append(coverage)
            for write, items, extra in (
                (writer.write_signal_controllers, plans, [folder]),
                (writer.write_signal_heads, signal_heads, []),
                (writer.write_detectors, detectors, []),
            ):
                made, warnings = write(session, items, *extra)
                notes.extend(warnings)
                if made != len(items) or (write == writer.write_signal_controllers and warnings):
                    raise RuntimeError(f"{write.__name__} created {made}/{len(items)}: {warnings}")
            signalised = {p.junction_id for p in plans}
            conflicts, warnings = plan_conflicts(
                writer.read_conflict_areas(session),
                link_turns(moves, links),
                degenerate_uturn_paths(links, moves),
                major=major_roads(moves, links, signalised=signalised),
                links=links,
                signalised=signalised,
            )
            notes.extend(warnings)
            _, warnings = writer.write_conflict_areas(session, conflicts)
            notes.extend(warnings)
            _, warnings = writer.write_rtor_stop_signs(session, controls, allowed)
            notes.extend(warnings)
            result = session.save_net_as(folder / f"{name}_demand_signals.inpx")

        ScenarioIR(
            network_name=name,
            xodr_path=xodr.name,
            sim_start_time=start,
            sim_end_time=end,
            vehicle_inputs=inputs,
            routing_decisions=decisions,
            signal_plans=plans,
            signal_heads=signal_heads,
            meta={
                "seed": seed,
                "detectors": [asdict(d) for d in detectors],
                "entry_links": entries,
                "lane_choice_formulas": lane_choices,
                "lane_aligned_routes": lane_paths,
                "parallel_paths": [
                    {"from_link": origin, "to_link": dest, "via": via}
                    for (origin, dest), via in paths.items()
                ],
                "notes": notes,
            },
        ).to_json(str(folder / "scenario.json"))
    controllers = {path.name: plan.synchro_intid for path, plan in zip(files, plans)}
    write_scenario_readme("Vissim", result, scenario, start, end, controllers)
    return result

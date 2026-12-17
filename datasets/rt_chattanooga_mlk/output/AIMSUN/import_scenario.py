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
"""Run with aconsole -script import_scenario.py scenario.json template.ang output.ang.

This file is copied beside each job. It needs only the Aimsun Python environment.
"""

from collections import defaultdict
import json
from pathlib import Path
import re
import sys


def map_network(model, job: dict) -> tuple[dict, dict]:
    """Resolve the explicit RT road tags and actual GKTurning endpoint pairs."""
    catalog = model.getCatalog()
    lookup = {str(road): link for link, road in job["roads"].items()}
    sections = {}
    for section in catalog.getObjectsByType(model.getType("GKSection")).values():
        name = section.getName() or ""
        external = str(section.getExternalId())
        tag = re.search(r"RT(\d+)\b", name) or re.search(r"RT(\d+)\b", external)
        # Aimsun Next 23 uses OpenDRIVE_<road>_<station>_<side> and leaves the name empty.
        if not tag:
            tag = re.fullmatch(r"OpenDRIVE_(\d+)_\d+(?:\.\d+)?_(?:right|left)", external)
        road = tag.group(1) if tag else external
        if road not in lookup:
            continue
        link = lookup[road]
        if link in sections:
            raise ValueError(f"Multiple Aimsun sections for link {link}")
        sections[link] = section
    missing = job["roads"].keys() - sections.keys()
    if missing:
        raise ValueError(f"No Aimsun section for saved links {sorted(missing)}")

    pairs = {}
    for node in catalog.getObjectsByType(model.getType("GKNode")).values():
        for turning in node.getTurnings() or []:
            pair = turning.getOrigin().getId(), turning.getDestination().getId()
            pairs.setdefault(pair, []).append((node, turning))
    turns = {}
    # Continuations have no measured turn shares or signal assignment. Correct
    # their geometry without adding them to the movement or demand tables.
    for move in job["movements"] + job.get("continuation_lanes", []):
        key = move.get("MovementID")
        origin = sections[move["FromLinkID"]]
        destination = sections[move["ToLinkID"]]
        pair = origin.getId(), destination.getId()
        lanes = move["lanes"] if key is None else job.get("lane_ranges", {}).get(key)
        if lanes and pair not in pairs and move.get("Turn") == "Uturn":
            # Next 23 can omit short OpenDRIVE U-turn connectors. Only recreate
            # a saved connection between sections that meet at the same node.
            from PyANGKernel import GKTurningNewCmd

            node = origin.getDestination()
            target = destination.getOrigin()
            if node and target and node.getId() == target.getId():
                command = GKTurningNewCmd()
                command.setTurning(origin, lanes[0], lanes[1], destination, lanes[2], lanes[3])
                model.getCommander().addCommand(command)
                turning = node.getTurning(origin, destination)
                if turning:
                    pairs[pair] = [(node, turning)]
        if pair not in pairs:
            label = key or f"{move['FromLinkID']} to {move['ToLinkID']}"
            raise ValueError(f"No native Aimsun turning for {label}")
        if key is not None:
            turns[key] = pairs[pair]
        # Keep separate native turnings for split connectors. For a single
        # turning the imported lane limits can differ from the saved lanes.
        if lanes and len(pairs[pair]) == 1:
            _, turning = pairs[pair][0]
            if (turning.getOriginFromLane(), turning.getOriginToLane()) != tuple(lanes[:2]):
                turning.setOriginLanes(*lanes[:2])
            if (turning.getDestinationFromLane(), turning.getDestinationToLane()) != tuple(lanes[2:]):
                turning.setDestinationLanes(*lanes[2:])
    return sections, turns


def _allow_lane_changes(job: dict, sections: dict, turns: dict) -> dict:
    """Limit entry speed where an active exit needs a mandatory lane change."""
    ranges = job.get("lane_ranges", {})
    arrivals = defaultdict(dict)
    departures = defaultdict(dict)
    active = {key for state in job["states"] for key, value in state["turn_percent"].items() if value > 0}
    for move in job["movements"]:
        key = move["MovementID"]
        if key not in active or key not in ranges:
            continue
        first, last, start, end = ranges[key]
        arrivals[move["ToLinkID"]][key] = set(range(start, end + 1))
        departures[move["FromLinkID"]][key] = set(range(first, last + 1))

    changes = {}
    for link, incoming in arrivals.items():
        for key, arrival in incoming.items():
            # A lane served by another incoming turn may still be unreachable from this turn.
            missing = [lanes for lanes in departures[link].values() if lanes.isdisjoint(arrival)]
            if not missing or len(turns[key]) != 1:
                continue
            length = float(sections[link].length2D())
            if length <= 0:
                raise ValueError(f"Invalid Aimsun weaving section length for {link}")
            shifts = max(min(abs(i - j) for i in arrival for j in target) for target in missing)
            # Allow three seconds per required lane change. Aimsun speeds are km/h.
            limit = 3.6 * length / (3.0 * shifts)
            turning = turns[key][0][1]
            speed = turning.getSpeed()
            if speed > limit:
                turning.setAutoSpeed(False)
                turning.setSpeed(limit)
                changes[key] = {"original_kmh": speed, "limit_kmh": limit, "lane_changes": shifts}
    return changes


def _lane_change_distances(job: dict, sections: dict) -> dict:
    """Allow time for mandatory lane changes before short approaches and lane additions."""
    from PyANGKernel import GKRoadType
    from PyQt5.QtCore import QVariant

    # The same look-ahead must propagate through upstream continuation sections.
    # Keep one critical distance per road type and retain explicit turning overrides.
    road_types = {}
    required = defaultdict(float)
    active = {key for state in job["states"] for key, value in state["turn_percent"].items() if value > 0}
    for move in job["movements"]:
        key = move["MovementID"]
        limits = job.get("lane_ranges", {}).get(key)
        if key not in active or not limits:
            continue
        section = sections[move["FromLinkID"]]
        shifts = max(limits[0], len(section.getLanes()) - 1 - limits[1])
        if shifts <= 0:
            continue
        road = section.getRoadType()
        number = road.getId()
        road_types[number] = road
        # Three seconds per lane, up to two urgent changes. More distant
        # drivers can start earlier in the ordinary look-ahead zone.
        distance = section.getSpeed() / 3.6 * 3.0 * min(shifts, 2)
        required[number] = max(required[number], distance)

    changes = {}
    for number, road in road_types.items():
        current, valid = road.getDataValueByID(GKRoadType.distanceZone2Att)
        normal, available = road.getDataValueByID(GKRoadType.distanceZone1Att)
        if not valid or not available:
            continue
        # Reserve at least half the normal zone for non-urgent lane selection.
        distance = min(required[number], normal / 2)
        if distance > current:
            road.setDataValueByID(GKRoadType.distanceZone2Att, QVariant(distance))
            changes[str(number)] = {
                "road_type": road.getName(),
                "original_m": current,
                "critical_m": distance,
                "lookahead_m": normal,
            }
    return changes


def new_object(model, kind: str, name: str, folder_name: str = ""):
    """Create and optionally file a named model object in Aimsun's catalog."""
    from PyANGKernel import GKSystem

    system = GKSystem.getSystem()
    item = system.newObject(kind, model)
    item.setName(name)
    if folder_name:
        root = model.getCreateRootFolder()
        folder = root.findFolder(folder_name) or system.createFolder(root, folder_name)
        folder.append(item)
    return item


def write_demand(model, job: dict, sections: dict, turns: dict):
    """Create scheduled states with entrance flows in vehicles/hour and turns in percent."""
    from PyANGKernel import GKScheduleDemandItem, GKTimeDuration
    from PyQt5.QtCore import QTime

    vehicle = model.getCatalog().findByName("Car", model.getType("GKVehicle"))
    if vehicle is None:
        raise ValueError("The Aimsun template must contain a vehicle type named 'Car'.")
    demand = new_object(model, "GKTrafficDemand", "RealTwin Traffic Demand", "GKModel::trafficDemand")
    for interval in job["states"]:
        start, duration = interval["start"], interval["duration"]
        state = new_object(model, "GKTrafficState", f"RealTwin {start}", "GKModel::trafficStates")
        state.setVehicle(vehicle)
        state.setFrom(QTime(0, 0).addSecs(start))
        state.setDuration(GKTimeDuration.fromString(QTime(0, 0).addSecs(duration).toString("HH:mm:ss")))
        for link, rate in interval["entry_vph"].items():
            state.setEntranceFlow(sections[link], None, float(rate))
        for movement, percent in interval["turn_percent"].items():
            _, turning = turns[movement][0]
            state.setTurningPercentage(turning.getOrigin(), turning.getDestination(), None, float(percent))
        item = GKScheduleDemandItem()
        item.setTrafficDemandItem(state)
        item.setFrom(start)
        item.setDuration(duration)
        demand.addToSchedule(item)
    return demand


def write_detectors(model, specs: list, turns: dict, phases: dict) -> None:
    """Position each detector on the native lane range and bind it to its calling phases."""
    for spec in specs:
        native = turns[spec["MovementID"]]
        section = native[0][1].getOrigin()
        length = float(section.length2D())
        size = min(length, spec["Length"] or 15.24)
        position = max(0.0, length - size - spec["Position"])
        detector = new_object(model, "GKDetector", f"DET_{spec['DetectorID']}")
        detector.setLanes(
            min(t.getOriginFromLane() for _, t in native), max(t.getOriginToLane() for _, t in native)
        )
        detector.setLength(size)
        detector.setPosition(position)
        section.addTopObject(detector)
        for phase in phases.get(spec["PhaseID"], []):
            assignment = phase.createControlDetector(detector)
            assignment.setPhaseActivation(True)
            assignment.setPhaseExtension(True)
            phase.addControlDetector(assignment)


def write_junction(model, plan, signal: dict, turns: dict, right_turns: set) -> None:
    """Create a control junction with the saved ring, barrier and permission assignments."""
    from PyANGKernel import GKControlJunction, GKControlPhase, GKControlPhaseSignal, GKTurning

    config = signal["plan"]
    movement_ids = sorted({rule["MovementID"] for rule in signal["permissions"]})
    nodes = {n.getId(): n for key in movement_ids for n, _ in turns[key]}
    if len(nodes) != 1:
        raise ValueError(f"Expected one Aimsun node for junction {config['JunctionID']}")
    node = next(iter(nodes.values()))
    groups = {}
    for key in movement_ids:
        group = new_object(model, "GKControlPlanSignal", key)
        group.setNode(node)
        for _, turning in turns[key]:
            group.addTurning(turning)
        node.addSignal(group)
        groups[key] = group
    controller = plan.createControlJunction(node.getId())
    mode = GKControlJunction.eFixedControl if config["ControlType"] == "0" else GKControlJunction.eActuated
    controller.setControlJunctionType(mode)
    controller.setCycle(round(config["CycleLength"]))
    controller.setOffset(round(config["Offset"]))
    controller.setSingleEntry(False)
    controller.setRestInRed(False)
    controller.setMatchesOffsetWithEndOfPhase(config["ReferencedTo"] == "0")
    phases = {p["PhaseID"]: p for p in signal["phases"]}
    reference = int(config["ReferencePhase"] or 0)
    coordinated = {reference // 100, reference % 100} if config["ControlType"] == "3" else set()
    for rule in signal["permissions"]:
        if rule["AllowRTOR"] == "1":
            for _, turn in turns[rule["MovementID"]]:
                turn.setWarningIndicator(GKTurning.eRTOR)
    by_id = defaultdict(list)
    barriers = set()
    for slot in signal["schedule"]:
        if slot["barrier"] not in barriers:
            controller.addBarrier(round(slot["start"]))
            barriers.add(slot["barrier"])
        key = slot["phase"]
        timing = phases[key]
        phase = controller.createPhase()
        phase.setIdRing(slot["ring"])
        phase.setIdBarrier(slot["barrier"])
        phase.setFrom(slot["start"])
        phase.setDuration(slot["duration"])
        phase.setInterphase(False)
        phase.setIsDefault(slot["default"])
        phase.setMinDuration(timing["MinGreen"])
        phase.setMaxDuration(timing["MaxGreen"])
        phase.setPassageTime(timing["VehExt"])
        phase.setYellowTimeDuration(timing["Yellow"])
        phase.setMinimumGap(timing["MinGap"])
        phase.setTimeBeforeReduce(timing["TimeBeforeReduce"])
        phase.setTimeToReduce(timing["TimeToReduce"])
        phase.setUsingGapReduction(timing["TimeToReduce"] > 0)
        if int(key) in coordinated:
            phase.setRecall(GKControlPhase.eCoord)
        elif timing["Recall"] == "3":
            phase.setRecall(GKControlPhase.eMax)
        elif timing["Recall"] in {"1", "2", "4"}:
            phase.setRecall(GKControlPhase.eMin)
        by_id[key].append(phase)
        for rule in signal["permissions"]:
            if rule["PhaseID"] != key:
                continue
            movement = rule["MovementID"]
            if rule["ControlMode"] == "protected" or movement in right_turns:
                phase.addSignal(groups[movement])
            elif rule["ControlMode"] == "permitted":
                phase.addSignal(groups[movement], GKControlPhaseSignal.eFlashingYellow)
                if rule["AllowRTOR"] != "1":
                    for _, turn in turns[movement]:
                        turn.setWarningIndicator(GKTurning.eGiveway)
        if slot["all_red"] > 0:
            clearance = controller.createPhase()
            clearance.setIdRing(slot["ring"])
            clearance.setIdBarrier(slot["barrier"])
            clearance.setFrom(slot["start"] + slot["duration"])
            clearance.setDuration(slot["all_red"])
            clearance.setInterphase(True)
            clearance.setYellowTimeDuration(0.0)
    write_detectors(model, signal["detectors"], turns, by_id)
    if coordinated:
        # Populate force-offs and permissive periods after both rings are complete.
        controller.calcActuatedForceOff()


def write_controls(model, job: dict, turns: dict):
    """Schedule the common plan over the selected simulation period."""
    from PyANGKernel import GKScheduleMasterControlPlanItem

    plan = new_object(model, "GKControlPlan", "RealTwin Control", "GKModel::controlPlans")
    right_turns = {move["MovementID"] for move in job["movements"] if move["Turn_Synchro"].endswith("R")}
    for signal in job["signals"]:
        write_junction(model, plan, signal, turns, right_turns)
    master = new_object(
        model, "GKMasterControlPlan", "RealTwin Master Control", "GKModel::masterControlPlans"
    )
    item = GKScheduleMasterControlPlanItem()
    item.setControlPlan(plan)
    item.setFrom(job["start"])
    item.setDuration(job["end"] - job["start"])
    master.addToSchedule(item)
    return master


def create_model(model, job: dict, network: Path) -> dict:
    """Build a dynamic scenario and return the verified native ID crosswalk."""
    from PyANGKernel import GKBBox, GKExperiment, GKPoint
    from PyQt5.QtCore import QDate, QDateTime, QTime, QVariant

    geo = model.getGeoModel()
    layer = geo.findLayer("Network") or geo.getActiveLayer(True)
    if not model.importFile(str(network), layer, GKPoint(0, 0, 0), GKBBox()):
        raise RuntimeError("Aimsun failed to import the packaged OpenDRIVE network.")
    sections, turns = map_network(model, job)
    speed_limits = _allow_lane_changes(job, sections, turns)
    lookahead = _lane_change_distances(job, sections)
    demand = write_demand(model, job, sections, turns)
    scenario = new_object(model, "GKScenario", "RealTwin Dynamic Scenario", "GKModel::scenarios")
    scenario.setDemand(demand)
    if job["signals"]:
        scenario.setMasterControlPlan(write_controls(model, job, turns))
    experiment = new_object(model, "GKExperiment", "RealTwin Experiment")
    experiment.setSimulatorEngine(GKExperiment.eMicro)
    experiment.setEngineMode(GKExperiment.eOneShot)
    experiment.setDataValueByID(GKExperiment.simStepAtt, QVariant(job["step_length"]))
    scenario.addExperiment(experiment)
    replication = new_object(model, "GKReplication", "RealTwin Replication")
    replication.setRandomSeed(job["seed"])
    midnight = QDateTime(QDate.currentDate(), QTime(0, 0))
    replication.setInitSimulationTime(midnight.addSecs(job["start"]))
    replication.setEndSimulationTime(midnight.addSecs(job["end"]))
    experiment.addReplication(replication)
    return {
        "replication_id": replication.getId(),
        "turn_speed_limits": speed_limits,
        "lane_change_distances": lookahead,
        "sections": {link: section.getId() for link, section in sections.items()},
        "turnings": {key: [t.getId() for _, t in native] for key, native in turns.items()},
        "nodes": {key: native[0][0].getId() for key, native in turns.items()},
    }


def main(job_path: Path, template: Path, output: Path) -> None:
    """Run only inside Aimsun Console, never saving over the supplied template."""
    from PyANGConsole import ANGConsole

    if template.resolve() == output.resolve():
        raise ValueError("Use separate template and output files.")
    job = json.loads(job_path.read_text(encoding="utf-8"))
    network = job_path.parent / job["network"]
    console = ANGConsole()
    if not console.open(str(template)):
        raise RuntimeError(f"Cannot open {template}")
    try:
        mapping = create_model(console.getModel(), job, network)
        if console.save(str(output)) is False or not output.is_file():
            raise RuntimeError(f"Cannot save {output}")
        (job_path.parent / "network_mapping.json").write_text(json.dumps(mapping, indent=2), encoding="utf-8")
        print("RealTwin model saved", output, flush=True)
    finally:
        console.close()


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[1:4]))

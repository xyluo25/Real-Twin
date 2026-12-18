"""Round-trip real survey inputs without depending on previously generated outputs."""

from collections import defaultdict
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

import pandas as pd
import pytest
import yaml

import realtwin as rt
from realtwin.func_lib._c_abstract_scenario import rt_demand_generation as matching
from realtwin.func_lib._e_simulation import _sumo as sumo
from realtwin.func_lib._e_simulation._scenario_readme import write_scenario_readme
from realtwin.rt_aimsun import import_scenario
from realtwin.rt_vissim import unified as vissim
from realtwin.rt_vissim.network import VissimLink, parse_link_name
from realtwin.rt_vissim.rbc import controller_file_ids

EXAMPLE = Path(__file__).resolve().parents[2] / "datasets" / "example1"
ROUTER = pytest.mark.skipif(not shutil.which("jtrrouter"), reason="SUMO jtrrouter is unavailable")


def build_bundle(tmp_path_factory, dataset: Path, network: str, name: str) -> Path:
    """Build once in a temporary project, then remove that entire project before export."""
    if not shutil.which("netconvert"):
        pytest.skip("SUMO netconvert is unavailable")
    bundle = tmp_path_factory.mktemp("relocated") / "ConcreteScenario"
    with TemporaryDirectory() as source:
        project = Path(source)
        for folder in ("Traffic", "Control"):
            shutil.copytree(dataset / folder, project / folder)
        shutil.copy(dataset / "MatchupTable_updated.xlsx", project)
        config = {
            "demo_data": None,
            "input_dir": source,
            "Network": {"NetworkName": name},
            "Traffic": "GridSmart",
            "Control": "Synchro_signal.csv",
            "SUMO": {"is_control_data": True},
            "Calibration": {"scenario_config": {"sim_start_time": 28800, "sim_end_time": 32400}},
        }
        path = project / "config.yaml"
        path.write_text(yaml.safe_dump(config), encoding="utf-8")
        twin = rt.RealTwinSUMO(str(path), input_confirm=False)
        twin.generate_inputs(incl_sumo_net=str(dataset / network))
        with (
            patch.object(pd, "read_excel", wraps=pd.read_excel) as excel,
            patch.object(
                matching, "process_signal_from_utdf", wraps=matching.process_signal_from_utdf
            ) as utdf,
        ):
            twin.generate_abstract_scenario()
            twin.generate_concrete_scenario()
            reads = [Path(call.args[0]).name for call in excel.call_args_list]
            assert reads[0] == "MatchupTable_updated.xlsx"
            # A survey directory may include workbooks from outside this corridor.
            references = twin.abstract_scenario.MatchupTable.File_GridSmart.dropna().unique()
            expected = [name if Path(name).suffix else f"{name}.xls" for name in references]
            assert sorted(reads[1:]) == sorted(expected)
            utdf.assert_called_once()
        automatic = project / "output" / "ConcreteScenario"
        assert (automatic / "scenario.json").is_file()
        assert (automatic / "README.md").is_file()
        assert twin.save_concrete_scenario(bundle) == bundle
        assert source not in (bundle / "scenario.json").read_text(encoding="utf-8")
    assert not project.exists()
    return bundle


@pytest.fixture(scope="module")
def saved_example(tmp_path_factory) -> Path:
    return build_bundle(tmp_path_factory, EXAMPLE, "updated.net.xml", "sample")


def test_concrete_file_guide_shows_simulator_inputs(saved_example):
    """Check the table against all files saved by example1, including validation-only files."""
    text = (saved_example / "README.md").read_text(encoding="utf-8")
    guide = text.split("## File guide\n", 1)[1].split("\n### ", 1)[0]
    header, _, *rows = [line for line in guide.splitlines() if line.startswith("|")]
    assert header == "| file name | SUMO | VISSIM | AIMSUN | Synchro |"
    metadata = json.loads((saved_example / "scenario.json").read_text(encoding="utf-8"))
    paths = ["scenario.json", "validation_report.json", *metadata["assets"], *metadata["tables"].values()]
    assert len(rows) == len(paths)
    for path, row in zip(paths, rows):
        link, sumo, vissim, aimsun, synchro = [cell.strip() for cell in row.strip("|").split("|")]
        assert link == f"[{path}]({path})"
        assert synchro == ""
        if path in {"validation_report.json", "Network/node.csv"}:
            assert (sumo, vissim, aimsun) == ("", "", "")
        elif path == "Network/source.net.xml":
            assert (sumo, vissim, aimsun) == ("✓", "", "✓")
        elif path in {"Network/source.xodr", "Network/link.csv"}:
            assert (sumo, vissim, aimsun) == ("", "✓", "✓")
        elif path == "Demand/approach_volume.csv":
            assert (sumo, vissim, aimsun) == ("", "✓", "")
        else:
            assert (sumo, vissim, aimsun) == ("✓", "✓", "✓"), path


def test_concrete_file_guide_without_opendrive(saved_example, tmp_path):
    """An optional elevation file cannot replace the network used by Vissim and Aimsun."""
    scenario = rt.ConcreteScenario.load(saved_example)
    scenario.Supply.NetworkWithElevation = scenario.Supply.Network
    scenario.Supply.Network = None
    scenario.save(tmp_path)
    text = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "| [Network/source.xodr]" not in text
    assert "| [Network/elevation.xodr](Network/elevation.xodr) |  |  |  |  |" in text
    assert "| [Network/source.net.xml](Network/source.net.xml) | ✓ |  |  |  |" in text
    assert "| [Demand/inflow.csv](Demand/inflow.csv) | ✓ |  |  |  |" in text


def test_concrete_readme_explains_saved_files_and_preserves_notes(saved_example, tmp_path):
    scenario = rt.ConcreteScenario.load(saved_example)
    guide = tmp_path / "README.md"
    guide.write_text("Notes before", encoding="utf-8")
    scenario.save(tmp_path)
    text = guide.read_text(encoding="utf-8")
    metadata = json.loads((tmp_path / "scenario.json").read_text(encoding="utf-8"))
    for filename in metadata["tables"].values():
        with (tmp_path / filename).open(encoding="utf-8") as stream:
            columns = next(csv.reader(stream))
        section = (
            text.split(f"#### [{filename}]({filename})", 1)[1].split("\n#### ", 1)[0].split("\n## ", 1)[0]
        )
        documented = [line.split("`")[1] for line in section.splitlines() if line.startswith("| `")]
        assert documented == columns, filename
    for filename in ("scenario.json", "validation_report.json"):
        for field in json.loads((tmp_path / filename).read_text(encoding="utf-8")):
            assert f"| `{field}` |" in text
    assert "protected phase **1**, permitted phase **8** and `rtor_allowed = 1`" in text
    assert "08:00:00 to 09:00:00" in text
    assert "4,061 vehicles" in text and "4 entry links" in text
    assert "12/-309/-293" in text and "55.6%" in text
    assert "3,600" in text and "NeedCalibration" in text and "MovementID" in text
    assert "Network/elevation.xodr" not in text
    assert str(tmp_path) not in text
    guide.write_text(text + "Notes after", encoding="utf-8")
    scenario.Supply.NetworkName = "revised"
    scenario.save(tmp_path)
    updated = guide.read_text(encoding="utf-8")
    assert updated.startswith("Notes before") and updated.endswith("Notes after")
    assert updated.count("# Concrete scenario for") == 1
    assert "# Concrete scenario for `revised`" in updated
    assert rt.ConcreteScenario.load(tmp_path).Supply.NetworkName == "revised"


def test_movement_control_combines_both_phases_and_loads_legacy_files(saved_example, tmp_path):
    """The same right turn uses protected phase 1 and permitted phase 8 in example1."""
    path = "Signal/movement_control.csv"
    rules = pd.read_csv(saved_example / path, dtype=str, keep_default_na=False)
    assert list(rules) == [
        "SignalID",
        "MovementID",
        "phase_no_protected",
        "phase_no_permitted",
        "rtor_allowed",
    ]
    assert rules.MovementID.is_unique
    turn = rules.set_index("MovementID").loc["12/-309/-293"]
    assert (turn.SignalID, turn.phase_no_protected, turn.phase_no_permitted) == ("12", "1", "8")
    assert set(rules.rtor_allowed) <= {"0", "1"}
    assert turn.rtor_allowed == "1"
    assert len(rules) == 80
    assert len(rules.loc[rules.phase_no_protected.ne("") & rules.phase_no_permitted.ne("")]) == 20

    # Version 1 stored separate rows and a lane-sharing code. Loading must not rewrite the folder.
    legacy = shutil.copytree(saved_example, tmp_path / "legacy")
    metadata = json.loads((legacy / "scenario.json").read_text(encoding="utf-8"))
    assert metadata["schema_version"] == 2
    metadata["schema_version"] = 1
    (legacy / "scenario.json").write_text(json.dumps(metadata), encoding="utf-8")
    permissions = rt.ConcreteScenario.load(saved_example).TrafficControl.phase_permissions()
    permissions.insert(4, "Shared", "0")
    permissions.to_csv(legacy / path, index=False)
    previous = (legacy / path).read_bytes()
    upgraded = rt.ConcreteScenario.load(legacy)
    assert (legacy / path).read_bytes() == previous
    pd.testing.assert_frame_equal(upgraded.TrafficControl.MovementControl, rules)
    saved = upgraded.save(tmp_path / "upgraded")
    assert (saved / path).read_bytes() == (saved_example / path).read_bytes()
    assert json.loads((saved / "scenario.json").read_text(encoding="utf-8"))["schema_version"] == 2


def test_multiple_assignments_and_stop_only_right_turn(replay, tmp_path):
    """Keep every phase on a multi-phase approach and allow a right turn on red with no green."""
    control = replay.TrafficControl
    turn = "12/-309/-293"
    legacy = pd.DataFrame(
        [
            ("12", turn, "1", "protected", "0", "1"),
            ("12", turn, "8", "permitted", "0", "1"),
            ("12", turn, "8", "protected", "0", "1"),
        ],
        columns=["SignalID", "MovementID", "PhaseID", "ControlMode", "Shared", "AllowRTOR"],
    )
    control.MovementControl = control.from_legacy_permissions(legacy)
    with pytest.raises(ValueError, match="Duplicate phase assignment"):
        replay.validate()
    legacy.loc[2, "AllowRTOR"] = "0"
    with pytest.raises(ValueError, match="Conflicting"):
        control.from_legacy_permissions(legacy)

    control.MovementControl = control.from_legacy_permissions(legacy.iloc[[0, 2]].assign(AllowRTOR="1"))
    assert control.phase_permissions().PhaseID.tolist() == ["1", "8"]
    assert control.MovementControl.phase_no_permitted.eq("").all()
    replay.save(tmp_path)
    restored = rt.ConcreteScenario.load(tmp_path).TrafficControl.phase_permissions()
    assert restored.loc[restored.MovementID == turn, "PhaseID"].tolist() == ["1", "8"]

    stop = legacy.iloc[[0]].assign(PhaseID="", ControlMode="rtor")
    control.MovementControl = control.from_legacy_permissions(stop)
    replay.save(tmp_path)
    restored = rt.ConcreteScenario.load(tmp_path).TrafficControl
    rule = restored.MovementControl.iloc[0]
    assert (rule.phase_no_protected, rule.phase_no_permitted, rule.rtor_allowed) == ("", "", "1")
    permissions = restored.phase_permissions()
    assert permissions.loc[permissions.MovementID == turn, "ControlMode"].tolist() == ["rtor"]
    control.MovementControl.loc[0, "rtor_allowed"] = "0"
    with pytest.raises(ValueError, match="without a phase"):
        replay.validate()
    control.MovementControl.loc[0, ["MovementID", "rtor_allowed"]] = ["12/-309/-296", "1"]
    with pytest.raises(ValueError, match="requires a right turn"):
        replay.validate()


def test_example1_matched_tables(saved_example):
    scenario = rt.ConcreteScenario.load(saved_example)
    report = scenario.validate()
    assert report == json.loads((saved_example / "validation_report.json").read_text(encoding="utf-8"))
    assert report["unmeasured_movements"] == 24
    supply = scenario.Supply
    assert Path(supply.Network).is_file()
    assert len(supply.Movement) == 104
    assert len(supply.LaneConnection) == 148
    move = supply.Movement.loc[supply.Movement.Turn_GridSmart == "NBR"].iloc[0]
    assert (move.JunctionID, move.FromLinkID, move.ToLinkID) == ("2", "-308", "-304")
    assert (move.IntersectionID_Synchro, move.Turn_Synchro) == ("16", "NBR")
    assert (
        supply.Movement.loc[supply.Movement.JunctionID.isin(["4", "7", "11", "18"]), "File_GridSmart"]
        .eq("")
        .all()
    )
    demand = scenario.Demand
    assert len(demand.Observation) == len(scenario.Route.TurningRatio) == 320
    assert len(demand.ApproachVolume) == 88
    assert len(demand.Inflow) == 64
    assert set(demand.Inflow.loc[demand.Inflow.NeedCalibration == "Y", "EntryLinkID"]) == {
        "-316",
        "-320",
        "-330",
        "-331",
    }
    assert demand.Inflow.EntryCount.sum() == 4061
    assert demand.Inflow.FlowRate.eq(demand.Inflow.EntryCount * 4).all()
    assert demand.Inflow.Count.equals(demand.Inflow.EntryCount)
    assert scenario.Route.TurningRatio.iloc[0].TurnRatio == 5 / 9
    assert len(scenario.TrafficControl.Phase) == 32
    assert scenario.TrafficControl.SignalPlan.iloc[0].CycleLength == 100
    assert scenario.TrafficControl.Detector.Length.max() == pytest.approx(15.24)


@ROUTER
@pytest.mark.skipif(not shutil.which("sumo"), reason="SUMO is unavailable")
def test_saved_scenario_runs_sumo_without_raw_inputs(saved_example, tmp_path, monkeypatch):
    def unexpected_read(*args, **kwargs):
        pytest.fail("The saved scenario exporter tried to read or match source data")

    monkeypatch.setattr(pd, "read_excel", unexpected_read)
    for name in (
        "read_MatchupTable",
        "generate_turn_demand_cali",
        "generate_inflow",
        "generate_turn_summary",
        "sumo_signal_import",
        "update_net_before_signal",
    ):
        monkeypatch.setattr(sumo, name, unexpected_read)
    scenario = rt.ConcreteScenario.load(saved_example, output_dir=tmp_path)
    assert "input_dir" not in scenario.input_config
    original = Path(scenario.Supply.SumoNetwork).read_bytes()
    rt.SimPrep().create_sumo_sim(scenario, end_time=32400, seed=812)
    assert Path(scenario.Supply.SumoNetwork).read_bytes() == original
    output = tmp_path / "SUMO"
    flows = ET.parse(output / "sample.flow.xml")
    guide = (output / "README.md").read_text(encoding="utf-8")
    assert all(file.name in guide for file in output.iterdir() if file.suffix in {".xml", ".csv", ".sumocfg"})
    assert "4,061 vehicles" in guide
    assert len(flows.findall("flow")) == 64
    assert all(flow.get("departLane") == "best" for flow in flows.findall("flow"))
    assert flows.find("flow[@from='-309']").get("number") == "9"
    turns = ET.parse(output / "sample.turn.xml")
    assert len(turns.findall(".//edgeRelation")) == 416
    assert len(scenario.Route.TurningRatio) == 320
    for interval in turns.findall("interval"):
        splits = {
            r.get("to"): float(r.get("probability")) for r in interval.findall("edgeRelation[@from='-290']")
        }
        assert splits == {"-297": 0.0, "-298": 0.5, "-299": 0.5}
    right = turns.find(".//edgeRelation[@from='-309'][@to='-293']")
    assert float(right.get("probability")) == 5 / 9
    vehicles = ET.parse(output / "sample.rou.xml").findall("vehicle")
    assert len(vehicles) == 4061
    assert all(vehicle.get("departLane") == "best" for vehicle in vehicles)
    net = ET.parse(output / "sample.net.xml")
    assert len(net.findall("tlLogic[@type='NEMA']")) == 6
    signal = net.find("tlLogic[@id='2'][@type='NEMA']")
    assert "".join(row.get("state")[0] for row in signal.findall("phase")) == "ssGsss"
    assert signal.find("phase[@name='3']").get("maxDur") == "30.4"
    controller = net.find("tlLogic[@id='12'][@type='NEMA']")
    assert controller.find("param[@key='minRecall']").get("value") == "4"
    assert controller.find("phase[@name='4']").get("state")[12] == "g"
    assert all(
        float(p.get("value")) > 0 for p in net.findall(".//param[@key='detector-length-leftTurnLane']")
    )
    mapping = pd.read_csv(output / "network_mapping.csv", dtype=str)
    assert mapping.loc[mapping.MovementID == "2/-308/-304", "SUMOLinkIndex"].item() == "0"
    subprocess.run(["sumo", "-c", "sample.sumocfg"], cwd=output, check=True, timeout=60)


@ROUTER
def test_project_api_uses_saved_tables_and_preserves_other_files(saved_example, tmp_path):
    """Changes to the portable scenario drive repeated exports without changing the source."""
    project = tmp_path / "config.yaml"
    project.write_text(yaml.safe_dump({"input_dir": str(tmp_path)}), encoding="utf-8")
    twin = rt.RealTwinSUMO(str(project), input_confirm=False)
    scenario = twin.load_concrete_scenario(saved_example)
    phases = scenario.TrafficControl.Phase
    phases.loc[(phases.SignalID == "2") & (phases.PhaseID == "3"), "MinGreen"] = 7
    scenario.Demand.Inflow.loc[0, "EntryCount"] = 180
    scenario.Demand.Inflow.loc[0, "FlowRate"] = 720
    twin.save_concrete_scenario(tmp_path / "modified")
    twin.load_concrete_scenario(tmp_path / "modified")
    output = tmp_path / "output" / "SUMO"
    output.mkdir(parents=True)
    other = output / "notes.txt"
    other.write_text("preserve", encoding="utf-8")
    guide = output / "README.md"
    guide.write_text("# Field notes\n", encoding="utf-8")
    assert twin.prepare_simulation(end_time=29700, seed=[812])
    assert other.read_text(encoding="utf-8") == "preserve"
    assert guide.read_text(encoding="utf-8").startswith("# Field notes\n")
    flows = ET.parse(output / "sample.flow.xml").findall("flow")
    assert len(flows) == 16 and flows[0].get("number") == "180"
    signal = ET.parse(output / "sample.net.xml").find("tlLogic[@id='2']")
    assert signal.find("phase[@name='3']").get("minDur") == "7"


@pytest.mark.parametrize(
    ("file", "field", "value", "error"),
    [
        ("Demand/observation.csv", "MovementID", "bad", "Unknown MovementID"),
        ("Demand/inflow.csv", "EntryCount", "-1", "Invalid vehicle count"),
        ("Demand/turning_ratio.csv", "TurnRatio", "1.2", "Turn ratios"),
        ("Signal/movement_control.csv", "phase_no_protected", "99", "Unknown signal phase"),
        ("Signal/movement_control.csv", "phase_no_permitted", "99", "Unknown signal phase"),
        ("Signal/movement_control.csv", "rtor_allowed", "2", "rtor_allowed"),
        ("Network/movement.csv", "FromLinkID", "bad", "Unknown FromLinkID"),
    ],
)
def test_reject_invalid_scenario(saved_example, tmp_path, file, field, value, error):
    folder = shutil.copytree(saved_example, tmp_path / "scenario")
    frame = pd.read_csv(folder / file, dtype=str, keep_default_na=False)
    frame.loc[0, field] = value
    frame.to_csv(folder / file, index=False)
    with pytest.raises(ValueError, match=error):
        rt.ConcreteScenario.load(folder)


def test_reject_wrong_version_or_network(saved_example, tmp_path):
    folder = shutil.copytree(saved_example, tmp_path / "scenario")
    (folder / "Network/source.net.xml").write_text("<net/>", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        rt.ConcreteScenario.load(folder)
    (folder / "scenario.json").write_text('{"schema_version": 99}', encoding="utf-8")
    with pytest.raises(ValueError, match="schema version"):
        rt.ConcreteScenario.load(folder)


def test_zero_counts_and_disabled_control_round_trip(saved_example, tmp_path):
    """Keep the original example1 controllers and undefined splits for zero observations."""
    original = rt.ConcreteScenario.load(saved_example)
    network = tmp_path / "OpenDrive" / "sample.net.xml"
    network.parent.mkdir()
    shutil.copy(original.Supply.SumoNetwork, network)
    matches = original.Supply.Movement.drop(columns=["MovementID", "FromLinkID", "ToLinkID"]).rename(
        columns={"JunctionID": "JunctionID_OpenDrive", "NeedCalibration": "Need calibration?"}
    )
    volume = original.Demand.Observation.drop(columns=["MovementID", "Date"]).rename(
        columns={"TurnCode": "Turn"}
    )
    volume["Count"] = 0
    abstract = SimpleNamespace(
        input_config={"output_dir": str(tmp_path), "SUMO": {"is_control_data": False}},
        Network=SimpleNamespace(
            NetworkName="sample",
            OpenDriveNetwork=SimpleNamespace(OpenDrive_network=[original.Supply.Network, None]),
        ),
        MatchupTable=matches,
        Traffic=SimpleNamespace(Volume=volume),
        Control=SimpleNamespace(Signal={}),
    )
    scenario = rt.ConcreteScenario()
    scenario.get_unified_scenario(abstract)
    folder = scenario.save()
    guide = (folder / "README.md").read_text(encoding="utf-8")
    assert "0 signal plans" in guide and "0 vehicles" in guide
    assert "The observed share is" not in guide
    assert "| [Network/lane.csv](Network/lane.csv) |  | ✓ | ✓ |  |" in guide
    for path in (
        "Signal/signal_plan.csv",
        "Signal/phase.csv",
        "Signal/movement_control.csv",
        "Signal/detector.csv",
    ):
        assert f"| [{path}]({path}) |  |  |  |  |" in guide
    header = (folder / "Signal/movement_control.csv").read_text(encoding="utf-8").splitlines()
    assert header == ["SignalID,MovementID,phase_no_protected,phase_no_permitted,rtor_allowed"]
    reloaded = rt.ConcreteScenario.load(folder)
    assert reloaded.TrafficControl.Signal == {}
    assert vissim.signal_plans(reloaded) == []
    job = rt.SimPrep().create_aimsun_sim(reloaded, run_native=False)
    assert json.loads(job.read_text(encoding="utf-8"))["signals"] == []
    assert reloaded.Route.TurningRatio.TurnRatio.isna().all()
    assert reloaded.Demand.Inflow.EntryCount.eq(0).all()
    prep = sumo.SUMOPrep()
    prep.importNetwork(reloaded)
    assert [node.attrib for node in ET.parse(prep.Network).findall("tlLogic")] == [
        node.attrib for node in ET.parse(network).findall("tlLogic")
    ]
    assert "OpenDriveFromID" not in volume
    assert "MovementID" not in matches


def test_saved_scenario_rejects_bad_junction_and_phase_timing(saved_example):
    scenario = rt.ConcreteScenario.load(saved_example)
    scenario.TrafficControl.Phase.loc[0, "MinGreen"] = 100
    with pytest.raises(ValueError, match="Maximum green"):
        scenario.validate()
    scenario.TrafficControl.Phase.loc[0, "MinGreen"] = 5
    scenario.TrafficControl.SignalPlan.loc[0, "JunctionID"] = "4"
    with pytest.raises(ValueError, match="same junction"):
        scenario.validate()


@pytest.fixture
def replay(saved_example, tmp_path, monkeypatch):
    """Reject source reads and rematching in each saved-scenario adapter."""

    def unexpected_read(*args, **kwargs):
        pytest.fail("The original project has been removed. Use the saved scenario.")

    monkeypatch.setattr(pd, "read_excel", unexpected_read)
    monkeypatch.setattr(matching, "process_signal_from_utdf", unexpected_read)
    monkeypatch.setattr(rt.ConcreteScenario, "get_unified_scenario", unexpected_read)
    return rt.ConcreteScenario.load(saved_example, output_dir=tmp_path)


def test_aimsun_package_and_project_api(saved_example, tmp_path, replay):
    project = tmp_path / "config.yaml"
    project.write_text(yaml.safe_dump({"input_dir": str(tmp_path)}), encoding="utf-8")
    twin = rt.RealTwinAimsun(str(project), input_confirm=False)
    twin.load_concrete_scenario(saved_example)
    twin.generate_concrete_scenario()
    job = twin.prepare_simulation(run_native=False, seed=[812])
    assert job == tmp_path / "output" / "AIMSUN" / "scenario.json"
    assert job.with_name("import_scenario.py").is_file()
    guide = job.with_name("README.md").read_text(encoding="utf-8")
    assert "aconsole -script" in guide and "sample.xodr" in guide and "road_mapping.csv" in guide
    payload = json.loads(job.read_text(encoding="utf-8"))
    assert (payload["start"], payload["end"], payload["seed"]) == (28800, 32400, 812)
    assert len(payload["roads"]) == 59 and len(payload["movements"]) == 104
    assert len(payload["lane_ranges"]) == 104
    assert payload["lane_ranges"]["8/-310/-286"] == [1, 3, 1, 4]
    assert payload["lane_ranges"]["9/-285/-288"] == [0, 0, 0, 0]
    assert len(payload["states"]) == 4
    assert sum(sum(s["entry_vph"].values()) * s["duration"] / 3600 for s in payload["states"]) == 4061
    state = payload["states"][0]
    assert state["entry_vph"]["-309"] == 36
    assert state["turn_percent"]["12/-309/-293"] == pytest.approx(500 / 9)
    for _, keys in replay.Supply.Movement.groupby("FromLinkID").MovementID:
        assert sum(state["turn_percent"][key] for key in keys) == pytest.approx(100)
    assert len(payload["signals"]) == 6
    assert sum(len(plan["phases"]) for plan in payload["signals"]) == 32
    assert sum(len(plan["permissions"]) for plan in payload["signals"]) == 100
    assert sum(len(plan["detectors"]) for plan in payload["signals"]) == 50
    for plan in payload["signals"]:
        end = max(slot["start"] + slot["duration"] + slot["all_red"] for slot in plan["schedule"])
        assert end == pytest.approx(plan["plan"]["CycleLength"])


def test_explicit_and_ambiguous_workbook_references(tmp_path):
    source = EXAMPLE / "MatchupTable_updated.xlsx"
    site = pd.read_excel(source, skiprows=1, dtype=str).dropna(subset=["File_GridSmart"]).iloc[[0]].copy()
    site["File_GridSmart"] = "counts"
    site["Need calibration?"] = "Y"
    workbook = tmp_path / "MatchupTable.xlsx"
    matching.generate_matchup_table(site, workbook)
    with pytest.raises(FileNotFoundError, match="Missing GridSmart workbook"):
        matching.update_matchup_table(workbook, traffic_dir=tmp_path, is_control_data=False)
    counts = pd.read_excel(EXAMPLE / "Traffic/Shallowford+Amin_07112023.xls", header=None)
    counts.to_excel(tmp_path / "counts.xlsx", index=False, header=False)
    matches = matching.update_matchup_table(workbook, traffic_dir=tmp_path, is_control_data=False)
    assert matches.File_GridSmart.iloc[0] == "counts.xlsx"
    matching.generate_matchup_table(site, workbook)
    (tmp_path / "counts.xls").touch()
    with pytest.raises(ValueError, match="Specify the workbook extension"):
        matching.update_matchup_table(workbook, traffic_dir=tmp_path, is_control_data=False)


def test_stale_review_preserves_the_new_template(tmp_path):
    if not shutil.which("netconvert"):
        pytest.skip("SUMO netconvert is unavailable")
    shutil.copytree(EXAMPLE / "Traffic", tmp_path / "Traffic")
    config = {
        "input_dir": str(tmp_path),
        "Network": {"NetworkName": "sample"},
        "Traffic": "GridSmart",
        "SUMO": {"is_control_data": False},
    }
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    twin = rt.RealTwinSUMO(str(path), input_confirm=False)
    twin.generate_inputs(incl_sumo_net=str(EXAMPLE / "updated.net.xml"))
    template = tmp_path / "MatchupTable.xlsx"
    original = template.read_bytes()
    other = EXAMPLE.parent / "rt_chicago_roosevelt" / "MatchupTable_updated.xlsx"
    reviewed = tmp_path / other.name
    shutil.copy(other, reviewed)
    with pytest.raises(ValueError, match=r"row 3: .*Refill"):
        twin.generate_abstract_scenario()
    assert template.read_bytes() == original and reviewed.read_bytes() == other.read_bytes()


def test_reviewed_partial_turns_are_not_filled_by_position(tmp_path):
    rows = pd.read_excel(EXAMPLE / "MatchupTable_updated.xlsx", skiprows=1, dtype=str).iloc[:2].copy()
    rows.loc[1, ["Turn_GridSmart", "Turn_Synchro"]] = None
    workbook = tmp_path / "MatchupTable.xlsx"
    matching.generate_matchup_table(rows, workbook)
    matches = matching.update_matchup_table(workbook, EXAMPLE / "Control", EXAMPLE / "Traffic")
    assert matches.loc[0, ["Turn_GridSmart", "Turn_Synchro"]].tolist() == ["NBR", "NBR"]
    assert matches.loc[1, ["Turn_GridSmart", "Turn_Synchro"]].isna().all()


def test_inflows_use_first_sensor_on_each_branch_and_interval(tmp_path):
    from realtwin.func_lib._f_calibration.algo_sumo.util_cali_turn_inflow import inflows_from_counts

    network = tmp_path / "fork.net.xml"
    network.write_text(
        """<net>
        <junction id="start" type="dead_end"/>
        <junction id="split" type="priority" incLanes="entry_0"/>
        <junction id="fork" type="priority" incLanes="upstream_0"/>
        <edge id="entry" from="start" to="split"/>
        <edge id="upstream" from="split" to="fork"/>
        <edge id="west" from="fork" to="w"/>
        <edge id="east" from="fork" to="e"/>
        <connection from="entry" to="upstream" dir="s"/>
        <connection from="upstream" to="west" dir="l"/>
        <connection from="upstream" to="east" dir="r"/>
        </net>""",
        encoding="utf-8",
    )
    matches = pd.DataFrame(
        {"FromRoadID_OpenDrive": ["entry", "upstream", "west", "east"], "Need calibration?": "Y"}
    )
    counts = pd.DataFrame(
        [(0, 900, "upstream", 0), (0, 900, "west", 3), (900, 1800, "west", 5), (900, 1800, "east", 2)],
        columns=["IntervalStart", "IntervalEnd", "OpenDriveFromID", "Count"],
    )
    counts["IntersectionName"] = counts.OpenDriveFromID
    entries, missing, _ = inflows_from_counts(network, matches, counts, 0, 1800)
    assert not missing
    assert list(zip(entries.OpenDriveFromID, entries.Count)) == [("entry", 0), ("entry", 7)]


@pytest.mark.skipif(not shutil.which("netconvert"), reason="SUMO netconvert is unavailable")
def test_sumo_rebuilds_missing_junction_paths_only_once(saved_example, tmp_path):
    """Restoring the paths must retain road geometry and the indexed signal programs."""
    network = tmp_path / "reduced.net.xml"
    subprocess.run(
        [
            "netconvert",
            "-s",
            str(saved_example / "Network/source.net.xml"),
            "--no-internal-links",
            "true",
            "-o",
            str(network),
        ],
        check=True,
    )
    source = ET.parse(network)
    assert source.find("edge[@function='internal']") is None
    phase = source.find("tlLogic/phase")
    phase.set("state", "s" + phase.get("state")[1:])
    source.write(network)
    sumo.restore_junction_paths(network)
    restored = ET.parse(network)
    assert restored.find("edge[@function='internal']") is not None
    assert [x.attrib for x in source.findall("tlLogic/phase")] == [
        x.attrib for x in restored.findall("tlLogic/phase")
    ]
    for edge in source.findall("edge"):
        assert restored.find(f"edge[@id='{edge.get('id')}']/lane").attrib == edge.find("lane").attrib
    complete = network.read_bytes()
    sumo.restore_junction_paths(network)
    assert network.read_bytes() == complete


def test_sumo_supports_a_signal_without_permitted_turns(replay):
    from realtwin.func_lib._e_simulation._sumo_scenario import signal_programs

    control = replay.TrafficControl
    control.MovementControl = control.MovementControl.loc[
        control.MovementControl.phase_no_protected.ne("")
    ].copy()
    control.MovementControl["phase_no_permitted"] = ""
    lanes = replay.Supply.LaneConnection.merge(replay.Supply.Movement[["MovementID", "JunctionID"]])
    lanes["SUMOLinkIndex"] = lanes.LinkIndex.astype("Int64")
    for program in signal_programs(replay, lanes).values():
        assert program["Phases"].PermittedMovement.eq("").all()


def test_aimsun_console_failure_keeps_job(replay, tmp_path):
    template = tmp_path / "empty.ang"
    template.touch()
    with patch("realtwin.rt_aimsun.unified.run_aconsole", return_value=(50, "No license")) as launch:
        with pytest.raises(RuntimeError, match="exit 50"):
            rt.SimPrep().create_aimsun_sim(replay, aconsole="aconsole", template=template)
    command = launch.call_args.args[0]
    assert command[1] == "-script"
    assert Path(command[3]) == tmp_path / "AIMSUN" / "scenario.json"
    assert Path(command[3]).is_file() and not Path(command[5]).exists()
    assert (tmp_path / "AIMSUN" / "console.log").read_text(encoding="utf-8") == "No license"
    assert "aconsole -script" in (tmp_path / "AIMSUN" / "README.md").read_text(encoding="utf-8")


def test_native_export_rejects_invalid_inputs(replay):
    prep = rt.SimPrep()
    with pytest.raises(ValueError, match="No complete"):
        prep.create_aimsun_sim(replay, end_time=28801, run_native=False)
    with pytest.raises(ValueError, match="whole number"):
        prep.create_vissim_sim(replay, step_length=0.3)
    replay.Supply.Network = None
    for export in (prep.create_aimsun_sim, prep.create_vissim_sim):
        with pytest.raises(ValueError, match="saved OpenDRIVE"):
            export(replay)


def test_inconsistent_demand_rejected_before_export(replay):
    prep = rt.SimPrep()
    replay.Demand.Inflow.loc[0, "FlowRate"] += 1
    for export in (prep.create_sumo_sim, prep.create_aimsun_sim, prep.create_vissim_sim):
        with pytest.raises(ValueError, match="EntryCount and FlowRate disagree"):
            export(replay)
    replay.Demand.Inflow = replay.Demand.Inflow.loc[replay.Demand.Inflow.IntervalStart > 28800]
    for export in (prep.create_sumo_sim, prep.create_aimsun_sim, prep.create_vissim_sim):
        with pytest.raises(ValueError, match="inflows do not cover"):
            export(replay)


def test_legacy_simprep_still_accepts_existing_positional_arguments(replay):
    legacy = SimpleNamespace(Supply=replay.Supply, Demand=replay.Demand, Route=replay.Route)
    prep = rt.SimPrep()
    with patch.object(prep.AimsunSim, "importDemand") as demand:
        prep.create_aimsun_sim(legacy, 28800, 32400, 812, 0.1)
        demand.assert_called_once_with(legacy, 28800, 32400)
    with patch.object(vissim, "export_vissim") as export:
        prep.create_vissim_sim(legacy, 28800, 32400, 812, 0.1)
        export.assert_not_called()


def vissim_links_from_network(path):
    """Represent saved OpenDRIVE paths as imported Vissim links without starting COM."""
    tree = ET.parse(path)
    links = {}
    for road in tree.findall("road"):
        number = int(road.get("id"))
        junction = road.get("junction")
        links[number] = VissimLink(
            number,
            road_id=str(number),
            junction_key=None if junction == "-1" else junction,
            length=float(road.get("length")),
        )
    for entry in tree.findall("junction/connection"):
        origin, via = int(entry.get("incomingRoad")), int(entry.get("connectingRoad"))
        successor = tree.find(f"road[@id='{via}']/link/successor")
        destination = int(successor.get("elementId"))
        lanes = [abs(int(lane.get("from"))) for lane in entry.findall("laneLink")]
        for start, end in ((origin, via), (via, destination)):
            number = len(links) + 1
            links[number] = VissimLink(
                number,
                is_connector=True,
                from_link=start,
                to_link=end,
                from_pos=links[start].length,
                from_lanes=lanes if start == origin else [1],
                num_lanes=len(lanes) if start == origin else 1,
            )
    return links


@ROUTER
def test_roosevelt_exports_from_one_saved_scenario(tmp_path_factory, tmp_path):
    """Text IDs, calibration-only sites and incomplete UTDF records must survive relocation."""
    dataset = EXAMPLE.parent / "chicago_roosevelt"
    saved = build_bundle(tmp_path_factory, dataset, "roosevelt.net.xml", "city")
    scenario = rt.ConcreteScenario.load(saved, output_dir=tmp_path)
    moves = scenario.Supply.Movement
    unmeasured = moves[moves.NeedCalibration == "Y"]
    assert unmeasured.JunctionID.nunique() == 15
    assert unmeasured[["File_GridSmart", "IntersectionID_Synchro"]].eq("").all().all()
    assert len(moves) == 162 and len(scenario.Supply.LaneConnection) == 218
    assert scenario.Demand.Inflow.EntryCount.sum() == 3639
    control = scenario.TrafficControl
    assert len(control.Phase) == 52
    assert control.Phase[["MinGreen", "VehExt", "AllRed"]].notna().all().all()
    protected = control.MovementControl.set_index("MovementID").phase_no_protected
    assert len(control.Detector) == 53
    assert control.Detector.MovementID.map(protected).equals(control.Detector.PhaseID)

    prep = rt.SimPrep()
    prep.create_sumo_sim(scenario)
    job = prep.create_aimsun_sim(scenario, run_native=False)
    payload = json.loads(job.read_text(encoding="utf-8"))
    net = ET.parse(tmp_path / "SUMO/city.net.xml")
    config = ET.parse(tmp_path / "SUMO/city.sumocfg")
    assert float(config.find("time/end").get("value")) == payload["end"] == 32400
    assert len(net.findall("tlLogic[@type='NEMA']")) == len(payload["signals"]) == 7
    network = tmp_path / "VISSIM/city.xodr"
    roads = vissim.export_opendrive(scenario, network)
    assert network.read_bytes() == job.with_name("city.xodr").read_bytes()
    imported = vissim_links_from_network(network)
    mapped, native = vissim.native_movements(scenario, roads, imported)
    inputs, decisions, _ = vissim.demand_for_window(scenario, mapped, native, 28800, 32400)
    assert len(inputs) == 108 and sum(row.count for row in inputs) == 3639
    turns = ET.parse(tmp_path / "SUMO/city.turn.xml")
    assert len(turns.findall(".//edgeRelation")) == 4 * len(moves)
    states = {state["start"]: state for state in payload["states"]}
    for decision in decisions:
        state = states[decision.interval_start]
        total = sum(decision.routes.values())
        for move in mapped[mapped.FromLinkNo_Vissim == decision.from_link_no].itertuples():
            share = decision.routes[move.ToLinkNo_Vissim] / total
            assert share == pytest.approx(state["turn_percent"][move.MovementID] / 100)
    plans = vissim.signal_plans(scenario)
    files, errors = vissim.write_controllers(plans, network.parent)
    assert not errors and len(set(files)) == 7
    assert {plan.sc_no for plan in plans} == set(range(1, 8))
    assert {plan.synchro_intid for plan in plans} == set(control.SignalPlan.IntersectionID_Synchro)
    controls, _, _ = vissim.lane_controls(scenario, mapped, imported, plans)
    heads, _ = vissim.heads.heads_from_controls(controls, imported)
    detectors = vissim.lane_detectors(scenario, controls, imported)
    gaps, _ = vissim.heads.check_coverage(imported, heads, detectors)
    assert not gaps
    assert any(head.connector_no and head.scnd_sg_no for head in heads)
    missing = next(head for head in heads if head.connector_no)
    heads.remove(missing)
    gaps, _ = vissim.heads.check_coverage(imported, heads, detectors)
    assert gaps

    # Only fill a missing timing from a matching NEMA plan. Preserve explicit zeros.
    original = control.Phase.at[0, "MinGreen"]
    control.Phase.at[0, "MinGreen"] = float("nan")
    control.Phase.at[1, "MinGreen"] = 0
    control.SignalPlan.at[0, "CycleLength"] += 1
    control.complete_timings(scenario.Supply)
    assert pd.isna(control.Phase.at[0, "MinGreen"])
    control.SignalPlan.at[0, "CycleLength"] -= 1
    control.complete_timings(scenario.Supply)
    assert control.Phase.at[0, "MinGreen"] == original
    assert control.Phase.at[1, "MinGreen"] == 0


@pytest.mark.parametrize(
    "folder, movements, measured, entries, controllers",
    [
        ("rt_atlanta_northside_dr", 439, 264, 9109, 22),
        ("rt_chattanooga_mlk", 279, 146, 4020, 11),
        ("rt_chicago_roosevelt", 162, 104, 3639, 7),
        ("rt_nashville_murfreesboro_pike", 249, 195, 6296, 12),
        ("rt_phoenix", 764, 192, 9843, 13),
        ("rt_university_california_irvine", 836, 466, 11512, 24),
    ],
)
def test_corridor_matchups(tmp_path_factory, tmp_path, folder, movements, measured, entries, controllers):
    """Check reviewed turns and boundary counts after deleting the original project."""
    dataset = EXAMPLE.parent / folder
    bundle = build_bundle(tmp_path_factory, dataset, "updated.net.xml", "corridor")
    scenario = rt.ConcreteScenario.load(bundle, output_dir=tmp_path)
    moves = scenario.Supply.Movement
    assert len(moves) == movements
    assert moves.FromLinkID.equals(moves.FromRoadID_OpenDrive)
    assert moves.ToLinkID.equals(moves.ToRoadID_OpenDrive)
    assert moves.Turn_GridSmart.ne("").sum() == measured
    assert len(scenario.Demand.Observation) == 4 * measured
    assert scenario.Demand.Inflow.EntryCount.sum() == entries
    assert not scenario.Demand.Inflow.duplicated(["EntryLinkID", "IntervalStart"]).any()
    assert set(moves.loc[moves.Turn_Synchro.ne(""), "MovementID"]) == set(
        scenario.TrafficControl.MovementControl.MovementID
    )

    job = rt.SimPrep().create_aimsun_sim(scenario, run_native=False)
    payload = json.loads(job.read_text(encoding="utf-8"))
    assert len(payload["movements"]) == movements
    reviewed = set(zip(moves.FromLinkID, moves.ToLinkID))
    for connection in payload["continuation_lanes"]:
        assert (connection["FromLinkID"], connection["ToLinkID"]) not in reviewed
    assert sum(sum(state["entry_vph"].values()) / 4 for state in payload["states"]) == entries
    network = tmp_path / "VISSIM/corridor.xodr"
    roads = vissim.export_opendrive(scenario, network)
    links = vissim_links_from_network(network)
    mapped, native = vissim.native_movements(scenario, roads, links)
    inputs, decisions, _ = vissim.demand_for_window(scenario, mapped, native, 28800, 32400)
    assert decisions and sum(row.count for row in inputs) == entries
    plans = vissim.signal_plans(scenario)
    assert len(plans) == len(payload["signals"]) == controllers
    controls, _, _ = vissim.lane_controls(scenario, mapped, links, plans)
    heads, _ = vissim.heads.heads_from_controls(controls, links)
    detectors = vissim.lane_detectors(scenario, controls, links)
    stops = {number for c in controls if c.sg_no is None for number in c.connectors}
    gaps, _ = vissim.heads.check_coverage(links, heads, detectors, stop_only=stops)
    assert not gaps
    if folder == "rt_nashville_murfreesboro_pike":
        assert len(stops) == 1
        assert payload["lane_ranges"]["D4405/-117064.516/-117061"] == [0, 1, 0, 2]
        # Synchro records red starts. All three exports must use the leading green.
        from realtwin.func_lib._e_simulation._sumo_scenario import map_connections, signal_programs

        root = ET.parse(scenario.Supply.SumoNetwork).getroot()
        expected = {node.get("id"): float(node.get("offset")) for node in root.findall("tlLogic")}
        programs = signal_programs(scenario, map_connections(scenario, root))
        assert {key: program["Offset"] for key, program in programs.items()} == expected
        assert {s["plan"]["SignalID"]: s["plan"]["Offset"] for s in payload["signals"]} == expected
        assert {plan.junction_id: plan.offset for plan in plans} == expected
        assert scenario.TrafficControl.SignalPlan.set_index("SignalID").at["D4405", "Offset"] == 68
        assert expected["D4405"] == 32
    else:
        assert not stops


def test_vissim_readme_tracks_current_export_and_preserves_notes(tmp_path, replay):
    folder = tmp_path / "VISSIM"
    folder.mkdir()
    guide = folder / "README.md"
    guide.write_text("Project notes", encoding="utf-8")
    demand = folder / "sample_demand.inpx"
    complete = folder / "sample_demand_signals.inpx"
    controller = folder / "rbc_timings_1.prbc"
    for path in (demand, complete, controller):
        path.touch()
    write_scenario_readme("Vissim", complete, replay, controllers={controller.name: "Junction A"})
    text = guide.read_text(encoding="utf-8")
    assert complete.name in text and controller.name in text and "Junction A" in text
    guide.write_text(text + "Survey notes", encoding="utf-8")
    write_scenario_readme("Vissim", demand, replay)
    text = guide.read_text(encoding="utf-8")
    assert text.startswith("Project notes") and text.endswith("Survey notes")
    assert text.count("# Vissim scenario") == 1 and demand.name in text
    assert complete.name not in text and controller.name not in text


def test_controller_ids_and_split_link_names(replay):
    assert parse_link_name("126: RT126-0-Right Start") == ("126", "RT126")
    assert parse_link_name("126: RT126-0-Right End") == ("126", "RT126")
    table = replay.TrafficControl.SignalPlan
    table["IntersectionID_Synchro"] = ["station/A", "1", "2", "1", "0", "999999999999"]
    numbers = {p.junction_id: p.sc_no for p in vissim.signal_plans(replay)}
    assert len(set(numbers.values())) == 6 and min(numbers.values()) > 0
    assert numbers[table.JunctionID.iloc[2]] == 2
    replay.TrafficControl.SignalPlan = table.iloc[::-1]
    plans = vissim.signal_plans(replay)
    assert numbers == {p.junction_id: p.sc_no for p in plans}
    assert set(controller_file_ids(plans).values()) == {str(n) for n in numbers.values()}


def test_vissim_and_aimsun_share_saved_network_demand_and_control(replay, tmp_path):
    original = Path(replay.Supply.Network).read_bytes()
    # Move all first-interval demand on this approach to one turn without changing observations.
    turns = replay.Route.TurningRatio
    first = (turns.IntervalStart == 28800) & (turns.OpenDriveFromID == "-309")
    turns.loc[first, "TurnRatio"] = turns.loc[first, "OpenDriveToID"].eq("-293").astype(float)
    job = rt.SimPrep().create_aimsun_sim(replay, run_native=False, end_time=29700)
    payload = json.loads(job.read_text(encoding="utf-8"))
    assert len(payload["states"]) == 1
    assert payload["states"][0]["turn_percent"]["12/-309/-293"] == 100

    network = tmp_path / "VISSIM" / "sample.xodr"
    roads = vissim.export_opendrive(replay, network)
    assert network.read_bytes() == job.with_name("sample.xodr").read_bytes()
    assert Path(replay.Supply.Network).read_bytes() == original
    links = vissim_links_from_network(network)
    moves, native = vissim.native_movements(replay, roads, links)
    assert len(moves) == 104 and moves.InternalLinks_Vissim.ne("").all()
    inputs, decisions, _ = vissim.demand_for_window(replay, moves, native, 28800, 32400)
    assert len(inputs) == 64 and sum(entry.count for entry in inputs) == 4061
    assert len(decisions) == 120
    decision = next(d for d in decisions if d.from_link_no == native["-309"] and d.interval_start == 28800)
    assert decision.routes[native["-293"]] == sum(decision.routes.values()) == 9
    plans = vissim.signal_plans(replay)
    assert sum(len(plan.signal_groups) for plan in plans) == 32
    files, errors = vissim.write_controllers(plans, network.parent)
    assert len(files) == 6 and not errors
    controller = json.loads((network.parent / "rbc_timings_16.prbc").read_text(encoding="utf-8"))
    assert controller["Controller"]["Patterns"][0]["CycleLength"] == 1000
    plan22 = json.loads((network.parent / "rbc_timings_22.prbc").read_text(encoding="utf-8"))
    first_detector = plan22["Controller"]["VehicleDetectors"][0]
    assert first_detector["CalledSGs"] == [1] and first_detector["ExtendedSGs"] == []
    controls, _, _ = vissim.lane_controls(replay, moves, links, plans)
    assert len(controls) == 69
    assert len(vissim.lane_detectors(replay, controls, links)) == 68
    del links[native["-309"]]
    with pytest.raises(ValueError, match="Missing Vissim links"):
        vissim.native_movements(replay, roads, links)


def test_vissim_restores_only_missing_uturns(replay, tmp_path):
    network = tmp_path / "VISSIM/sample.xodr"
    roads = vissim.export_opendrive(replay, network)
    links = vissim_links_from_network(network)
    moves, native = vissim.native_movements(replay, roads, links)
    for link in replay.Supply.Link.itertuples():
        links[native[link.LinkID]].num_lanes = link.NumberOfLanes
    turn = moves[moves.Turn == "Uturn"].iloc[0]
    via = int(turn.InternalLinks_Vissim)
    connections = [number for number, link in links.items() if link.to_link == via]
    for number in connections:
        del links[number]
    with pytest.raises(ValueError, match="Missing Vissim turning paths"):
        vissim.native_movements(replay, roads, links)
    session = Mock()
    connector = session.net.Links.AddConnector.return_value
    connector.AttValue.side_effect = {"No": max(links) + 1, "Length2D": 3.2, "FromPos": 9.8}.__getitem__
    restored, _ = vissim.native_movements(replay, roads, links, session=session)
    assert restored.loc[restored.MovementID == turn.MovementID, "InternalLinks_Vissim"].item() == ""
    vissim.native_movements(replay, roads, links, session=session)
    session.net.Links.AddConnector.assert_called_once()


def test_vissim_lane_addition_uses_a_path_serving_the_next_turn(tmp_path):
    """The shortest path through a lane addition can lead to the wrong turn pocket."""
    network = ET.Element("network")
    for number, start, source_lane, end, target_lane in [
        (101, 1, 1, 11, 1),
        (102, 11, 1, 2, 1),
        (103, 1, 1, 12, 1),
        (104, 12, 1, 2, 2),
        (105, 2, 2, 13, 1),
        (106, 13, 1, 3, 1),
        (107, 4, 1, 1, 1),
    ]:
        connector = ET.SubElement(network, "link", no=str(number))
        ET.SubElement(connector, "fromLinkEndPt", link=str(start))
        ET.SubElement(connector, "toLinkEndPt", link=str(end))
        lane = ET.SubElement(ET.SubElement(connector, "lanes"), "lane")
        ET.SubElement(ET.SubElement(lane, "fromLanes"), "objectRef", key=f"{start} {source_lane}")
        ET.SubElement(ET.SubElement(lane, "toLanes"), "objectRef", key=f"{end} {target_lane}")

    decision = ET.SubElement(network, "vehicleRoutingDecisionStatic", no="7", link="1")
    routes = ET.SubElement(decision, "vehRoutSta")
    route = ET.SubElement(routes, "vehicleRouteStatic", no="5", destLink="3")
    sequence = ET.SubElement(route, "linkSeq")
    for key in (101, 11, 102, 2, 105, 13, 106):
        ET.SubElement(sequence, "intObjectRef", key=str(key))
    path = tmp_path / "lane-addition.inpx"
    tree = ET.ElementTree(network)
    tree.write(path)
    roads = {1, 2, 3}
    changes = vissim._lane_aligned_routes(path, roads)
    assert changes == {7: {5: [103, 12, 104, 2, 105, 13, 106]}}
    # A turn without a detector may need the original lane to trigger a signal call.
    detectors = [SimpleNamespace(link_no=2, lane=1)]
    assert not vissim._lane_aligned_routes(path, roads, detectors)
    detectors.append(SimpleNamespace(link_no=2, lane=2))
    assert vissim._lane_aligned_routes(path, roads, detectors) == changes
    # A road belonging to the original network cannot be substituted as a waypoint.
    assert not vissim._lane_aligned_routes(path, roads | {12})
    # An alternative that drops an incoming lane would just move the problem upstream.
    incoming = network.find("link[@no='103']/lanes/lane/fromLanes/objectRef")
    incoming.set("key", "1 2")
    tree.write(path)
    assert not vissim._lane_aligned_routes(path, roads)
    incoming.set("key", "1 1")
    tree.write(path)
    with pytest.raises(ValueError, match="decision 7, route 5"):
        vissim._check_route_paths(path, expected_paths=changes)

    for ref, key in zip(sequence, changes[7][5], strict=True):
        ref.set("key", str(key))
    tree.write(path)
    vissim._check_route_paths(path, expected_paths=changes)
    assert not vissim._lane_aligned_routes(path, roads)

    # Once an earlier connector fixes the arrival lanes, a partial match is unsafe.
    decision.set("link", "4")
    sequence.clear()
    for key in (107, 1, 101, 11, 102, 2, 105, 13, 106):
        ET.SubElement(sequence, "intObjectRef", key=str(key))
    tree.write(path)
    assert vissim._lane_aligned_routes(path, roads | {4})[7][5] == [107, 1, *changes[7][5]]
    arrival = network.find("link[@no='104']/lanes/lane/toLanes")
    ET.SubElement(arrival, "objectRef", key="2 1")
    tree.write(path)
    assert not vissim._lane_aligned_routes(path, roads | {4})


def test_vissim_unmeasured_routes_use_only_reachable_lanes(tmp_path):
    """At the last lane-change point, parallel paths still share one exit weight."""
    moves = pd.DataFrame(
        {
            "MovementID": ["right", "through", "reverse"],
            "FromLinkNo_Vissim": [5, 5, 5],
            "ToLinkNo_Vissim": [6, 7, 8],
            "Turn": ["right", "thru", "Uturn"],
        }
    )
    observations = pd.DataFrame(columns=["MovementID", "Count"])
    ratios = pd.DataFrame(columns=["MovementID", "TurnRatio"])
    scenario = SimpleNamespace(
        Demand=SimpleNamespace(Observation=observations), Route=SimpleNamespace(TurningRatio=ratios)
    )
    unmeasured = vissim._unmeasured_exits(scenario, moves)
    assert unmeasured == {5: {6, 7}}
    ratios.loc[0] = ["through", 0.6]
    assert not vissim._unmeasured_exits(scenario, moves)
    ratios.drop(index=0, inplace=True)
    observations.loc[0] = ["right", 0]
    assert not vissim._unmeasured_exits(scenario, moves)

    network = ET.fromstring('<network><link no="5"><lanes><lane/><lane/></lanes></link></network>')
    decision = ET.Element("vehicleRoutingDecisionStatic", no="3", link="5", pos="2")
    routes = ET.SubElement(decision, "vehRoutSta")
    for index, (exit_link, lanes) in enumerate([(6, [1]), (7, [1, 2]), (7, [2]), (8, [1])], 1):
        connector = ET.SubElement(network, "link", no=str(100 + index), emergStopDist="5")
        ET.SubElement(connector, "fromLinkEndPt", link="5", pos="6")
        group = ET.SubElement(connector, "lanes")
        for lane in lanes:
            refs = ET.SubElement(ET.SubElement(group, "lane"), "fromLanes")
            ET.SubElement(refs, "objectRef", key=f"5 {lane}")
        route = ET.SubElement(routes, "vehicleRouteStatic", no=str(index), destLink=str(exit_link))
        ET.SubElement(ET.SubElement(route, "linkSeq"), "intObjectRef", key=str(100 + index))
    network.append(decision)
    path = tmp_path / "merge.inpx"
    tree = ET.ElementTree(network)
    tree.write(path)
    rules = vissim._check_route_paths(path, unmeasured)
    assert rules[3] == {
        1: r"([VEHICLE\LANE\INDEX]=1)/1",
        2: r"([VEHICLE\LANE\INDEX]=1)/1+([VEHICLE\LANE\INDEX]=2)/2",
        3: r"([VEHICLE\LANE\INDEX]=2)/2",
        4: "0",
    }
    assert not vissim._check_route_paths(path, {})
    decision.set("pos", "0.5")
    tree.write(path)
    assert not vissim._check_route_paths(path, unmeasured)
    decision.set("pos", "2")
    ET.SubElement(network.find("link/lanes"), "lane")
    tree.write(path)
    assert not vissim._check_route_paths(path, unmeasured)


def test_vissim_rejects_routes_saved_without_a_path(tmp_path):
    """Even a zero-flow route must be usable if calibration later activates it."""
    path = tmp_path / "network_demand.inpx"
    model = (
        '<network><vehicleRoutingDecisionStatic no="117" link="30"><vehRoutSta>'
        '<vehicleRouteStatic no="1" destLink="292" relFlow="2 0:0">{}</vehicleRouteStatic>'
        "</vehRoutSta></vehicleRoutingDecisionStatic></network>"
    )
    path.write_text(model.format(""), encoding="utf-8")
    with pytest.raises(ValueError, match="decision 117, route 1 from link 30 to 292"):
        vissim._check_route_paths(path)

    path.write_text(model.format('<linkSeq><intObjectRef key="935"/></linkSeq>'), encoding="utf-8")
    vissim._check_route_paths(path)


def test_vissim_routes_preserve_entry_volume_and_parallel_turns(replay, tmp_path, monkeypatch):
    """Distribute each example1 turn across lane paths without adding demand."""
    network = tmp_path / "VISSIM" / "sample.xodr"
    roads = vissim.export_opendrive(replay, network)
    links = vissim_links_from_network(network)
    moves, native = vissim.native_movements(replay, roads, links)
    inputs, decisions, _ = vissim.demand_for_window(replay, moves, native, 28800, 32400)
    paths = vissim._parallel_paths(moves, links, decisions)
    origin, exit_link = native["-292"], native["-288"]
    assert len(paths) == 9
    assert len(paths[origin, exit_link]) == 2

    # The test network omits COM geometry. Supply only the two short entry tangents.
    for key in ("-317", "-326"):
        link = links[native[key]]
        link.num_lanes = int(replay.Supply.Link.set_index("LinkID").at[key, "NumberOfLanes"])
        link.points = [(0.0, 0.0), (1.0, 0.0)]
    # Two seconds of travel leaves too little time to receive a route and cross one lane.
    speed = float(replay.Supply.Link.set_index("LinkID").at["-317", "SpeedLimit"])
    exits = [link for link in links.values() if link.from_link == native["-317"]]
    for connector in exits:
        connector.from_pos = 2 * speed
    session = Mock()
    replay.Supply.Lane.loc[replay.Supply.Lane.LinkID == "-317", "Width"] = float("nan")
    approach = session.net.Links.ItemByKey.return_value
    approach.Lanes.ItemByKey.return_value.AttValue.return_value = 3.2
    approach.LinkPolyPts.GetMultipleAttributes.return_value = [(182.75,)]
    session.net.Links.ItemByKey.return_value.AttValue.return_value = 200
    upstream = [Mock(), Mock()]
    for no, obj in enumerate(upstream, 501):
        obj.AttValue.side_effect = {"Length2D": 69.99, "No": no}.__getitem__
    session.net.Links.AddLink.side_effect = upstream
    entries = vissim._prepare_approaches(session, replay, links, native, inputs, decisions)
    entry = session.net.Links.AddLink.call_args_list[0].args
    assert entry[2] == [3.2, 3.2]
    assert entry[1].count("182.75") == 2
    assert entries == {native["-317"]: 501, native["-326"]: 502}
    assert session.net.Links.AddConnector.call_count == 2
    assert sum(entry.count for entry in inputs) == 4061

    # At the four-second threshold the original entry has enough room.
    for connector in exits:
        connector.from_pos = 4 * speed
    one_entry = [item for item in inputs if item.link_no == native["-317"]]
    assert not vissim._prepare_approaches(session, replay, links, native, one_entry, decisions)

    monkeypatch.setattr(vissim.writer, "network_max_speed", lambda session: 120)
    intervals = {(t, t + 900): i for i, t in enumerate(range(28800, 32400, 900), 1)}
    monkeypatch.setattr(vissim.writer, "build_time_intervals", lambda *args: intervals)
    chosen = [d for d in decisions if d.from_link_no == origin]
    decision = session.net.VehicleRoutingDecisionsStatic.AddVehicleRoutingDecisionStatic.return_value
    routes = []

    def add_route(_number, _dest, _pos):
        route = Mock()
        routes.append(route)
        return route

    decision.VehRoutSta.AddVehicleRouteStatic.side_effect = add_route
    # A short merge may fit the marker but leave little room for a vehicle to react.
    monkeypatch.setattr(
        vissim.writer,
        "plan_decision_positions",
        lambda *args: ({(chosen[0].junction_id, origin): (origin, links[origin].length - 2)}, []),
    )
    count, written, warnings = vissim.writer.write_routing_decisions(
        session, chosen, 28800, links, combine=False, lane_paths=paths
    )
    assert any(f"link {origin}: 2.00 m" in warning for warning in warnings)
    assert (count, written) == (1, 5)
    assert sum(route.UpdateLinkSequence.call_count for route in routes) == 4
    for i, d in enumerate(chosen, 1):
        for route in routes[:2]:
            route.SetAttValue.assert_any_call(f"RelFlow({i})", d.routes[exit_link] / 2)
        assert sum(r.SetAttValue.call_args_list[i - 1].args[1] for r in routes) == pytest.approx(
            sum(d.routes.values())
        )


def test_vissim_project_dispatches_loaded_scenario(saved_example, tmp_path, replay):
    project = tmp_path / "config.yaml"
    project.write_text(yaml.safe_dump({"input_dir": str(tmp_path)}), encoding="utf-8")
    twin = rt.RealTwinVISSIM(str(project), input_confirm=False)
    scenario = twin.load_concrete_scenario(saved_example)
    twin.generate_concrete_scenario()
    with patch.object(vissim, "export_vissim") as export:
        assert twin.prepare_simulation(seed=123) == export.return_value
        export.assert_called_once_with(scenario, 28800, 36000, 123, 0.1, progid=None)


def test_aimsun_lane_change_distance_uses_the_road_type(monkeypatch):
    """A short approach can inherit the critical zone from the upstream road type."""
    road_type = SimpleNamespace(distanceZone1Att=1, distanceZone2Att=2)
    monkeypatch.setitem(sys.modules, "PyANGKernel", SimpleNamespace(GKRoadType=road_type))
    monkeypatch.setitem(sys.modules, "PyQt5.QtCore", SimpleNamespace(QVariant=float))
    road = Mock()
    road.getId.return_value = 12
    road.getName.return_value = "Urban"
    limits = {1: (300.0, True), 2: (40.0, True)}
    road.getDataValueByID.side_effect = limits.__getitem__
    section = Mock()
    section.getLanes.return_value = [0, 1, 2]
    section.getSpeed.return_value = 72
    section.getRoadType.return_value = road
    job = {
        "movements": [{"MovementID": key, "FromLinkID": "in"} for key in ("left", "through")],
        "states": [{"turn_percent": {"left": 10, "through": 90}}],
        "lane_ranges": {"left": [0, 0, 0, 0], "through": [1, 2, 0, 1]},
    }
    sections = {"in": section}
    changes = import_scenario._lane_change_distances(job, sections)
    assert changes["12"]["critical_m"] == 120
    road.setDataValueByID.assert_called_once_with(2, 120.0)

    # Shorter normal look-ahead, an already generous setting and unused exits.
    limits[1] = (160.0, True)
    assert import_scenario._lane_change_distances(job, sections)["12"]["critical_m"] == 80
    limits[2] = (90.0, True)
    assert not import_scenario._lane_change_distances(job, sections)
    limits[2] = (40.0, True)
    job["states"][0]["turn_percent"]["left"] = 0
    job["lane_ranges"]["through"] = [0, 2, 0, 2]
    assert not import_scenario._lane_change_distances(job, sections)


def test_aimsun_restores_unsurveyed_merge_lanes(tmp_path):
    """Preserve the rightmost lane of a merge without creating a measured turn."""
    from realtwin.rt_aimsun.unified import _continuation_lanes

    network = tmp_path / "source.net.xml"
    network.write_text(
        '<net><connection from="in" to="out" fromLane="0" toLane="0"/></net>', encoding="utf-8"
    )
    supply = SimpleNamespace(
        Link=pd.DataFrame({"LinkID": ["in", "out"], "NumberOfLanes": [1, 3]}),
        Movement=pd.DataFrame(columns=["FromLinkID", "ToLinkID"]),
        SumoNetwork=network,
    )
    continuations = _continuation_lanes(SimpleNamespace(Supply=supply))
    assert continuations == [{"FromLinkID": "in", "ToLinkID": "out", "lanes": [0, 0, 2, 2]}]

    sections = {1: Mock(), 2: Mock()}
    for road, section in sections.items():
        section.getName.return_value = f"RT{road}"
        section.getId.return_value = road
    turn = Mock()
    turn.getOrigin.return_value = sections[1]
    turn.getDestination.return_value = sections[2]
    node = Mock()
    node.getTurnings.return_value = [turn]
    model = Mock()
    model.getType.side_effect = str
    model.getCatalog().getObjectsByType.side_effect = {"GKSection": sections, "GKNode": {1: node}}.__getitem__
    job = {"movements": [], "roads": {"in": "1", "out": "2"}, "continuation_lanes": continuations}
    _, measured = import_scenario.map_network(model, job)
    assert not measured
    turn.setDestinationLanes.assert_called_once_with(2, 2)


def test_aimsun_model_writes_saved_tables(replay, monkeypatch):
    """Exercise the import script against example1 geometry with only the vendor bindings replaced."""
    path = rt.SimPrep().create_aimsun_sim(replay, run_native=False, step_length=0.2)
    job = json.loads(path.read_text(encoding="utf-8"))
    network = path.with_name(job["network"])
    tree = ET.parse(network)
    sections, nodes = {}, {}
    for road in tree.findall("road[@junction='-1']"):
        section = Mock()
        section.getName.return_value = road.get("name")
        section.getId.return_value = 1000 + int(road.get("id"))
        section.length2D.return_value = float(road.get("length"))
        section.getLanes.return_value = road.findall("lanes/laneSection/right/lane")
        section.getSpeed.return_value = 50.0
        section.getRoadType().getDataValueByID.return_value = (None, False)
        sections[road.get("id")] = section
    # Next 23 discards the RT road name and omits this short U-turn.
    origin = sections[job["roads"]["-285"]]
    destination = sections[job["roads"]["-288"]]
    origin.getName.return_value = ""
    origin.getExternalId.return_value = f"OpenDRIVE_{job['roads']['-285']}_0.000_right"
    for junction in tree.findall("junction"):
        node = Mock()
        node.getId.return_value = int(junction.get("id"))
        node.getTurnings.return_value = []
        nodes[junction.get("id")] = node
        for connection in junction.findall("connection"):
            road_id = connection.get("connectingRoad")
            road = tree.find(f"road[@id='{road_id}']")
            turning = Mock()
            turning.getSpeed.return_value = 50.0
            turning.getId.return_value = int(road_id)
            turning.getOrigin.return_value = sections[connection.get("incomingRoad")]
            turning.getDestination.return_value = sections[road.find("link/successor").get("elementId")]
            lanes = [abs(int(lane.get("from"))) for lane in connection.findall("laneLink")]
            turning.getOriginFromLane.return_value = min(lanes)
            turning.getOriginToLane.return_value = max(lanes)
            if turning.getOrigin() is origin and turning.getDestination() is destination:
                origin.getDestination.return_value = node
                destination.getOrigin.return_value = node
                node.getTurning.return_value = turning
            else:
                node.getTurnings.return_value.append(turning)

    model = Mock()
    model.getType.side_effect = str
    model.getCatalog().getObjectsByType.side_effect = {"GKSection": sections, "GKNode": nodes}.__getitem__
    objects = defaultdict(list)

    def create_object(kind, owner):
        assert owner is model
        item = Mock()
        objects[kind].append(item)
        return item

    kernel = Mock()
    kernel.GKSystem.getSystem().newObject.side_effect = create_object
    monkeypatch.setitem(sys.modules, "PyANGKernel", kernel)
    monkeypatch.setitem(sys.modules, "PyQt5.QtCore", Mock())
    mapping = import_scenario.create_model(model, job, network)
    assert len(mapping["sections"]) == 59 and len(mapping["turnings"]) == 104
    limits = mapping["turn_speed_limits"]
    assert set(limits) == {"9/-292/-290", "9/-285/-290", "4/-316/-313", "10/-325/-302"}
    assert limits["9/-292/-290"]["lane_changes"] == 2
    assert limits["9/-285/-290"]["lane_changes"] == 1
    assert limits["9/-292/-290"]["limit_kmh"] * 2 == pytest.approx(limits["9/-285/-290"]["limit_kmh"])
    kernel.GKTurningNewCmd().setTurning.assert_called_once_with(origin, 0, 0, destination, 0, 0)
    model.getCommander().addCommand.assert_called_once_with(kernel.GKTurningNewCmd())
    model.getCatalog().findByName.assert_called_once_with("Car", "GKVehicle")
    turn = origin.getDestination().getTurning.return_value
    turn.setOriginLanes.assert_called_once_with(0, 0)
    turn.setDestinationLanes.assert_called_once_with(0, 0)
    assert len(objects["GKTrafficState"]) == 4
    for state in objects["GKTrafficState"]:
        state.setVehicle.assert_called_once_with(model.getCatalog().findByName.return_value)
        assert state.setEntranceFlow.call_count == 16
        assert state.setTurningPercentage.call_count == 104
    objects["GKTrafficState"][0].setEntranceFlow.assert_any_call(sections[job["roads"]["-309"]], None, 36)
    assert objects["GKControlPlan"][0].createControlJunction.call_count == 6
    controller = objects["GKControlPlan"][0].createControlJunction.return_value
    assert controller.calcActuatedForceOff.call_count == 6
    controller.createPhase.return_value.setPassageTime.assert_any_call(0)
    assert len(objects["GKControlPlanSignal"]) == 80
    assert len(objects["GKDetector"]) == 50
    objects["GKScenario"][0].setMasterControlPlan.assert_called_once_with(objects["GKMasterControlPlan"][0])
    objects["GKReplication"][0].setRandomSeed.assert_called_once_with(812)
    objects["GKExperiment"][0].addReplication.assert_called_once_with(objects["GKReplication"][0])
    model.getCatalog().findByName.return_value = None
    with pytest.raises(ValueError, match="Car"):
        import_scenario.write_demand(model, job, {}, {})
    destination.getOrigin.return_value = None
    with pytest.raises(ValueError, match="No native Aimsun turning for 9/-285/-288"):
        import_scenario.map_network(model, job)
    del sections[job["roads"]["-309"]]
    with pytest.raises(ValueError, match="No Aimsun section"):
        import_scenario.map_network(model, job)

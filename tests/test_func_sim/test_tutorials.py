"""Exercise the in-memory and saved tutorial paths without a commercial simulator."""

import json
import shutil
from pathlib import Path

import pytest

import realtwin as rt
from tutorials import tutorial_realtwin_Aimsun as aimsun
from tutorials import tutorial_realtwin_SUMO as sumo
from tutorials import tutorial_realtwin_Vissim as vissim


@pytest.mark.skipif(
    not (shutil.which("sumo") and shutil.which("netconvert")), reason="SUMO tools are unavailable"
)
@pytest.mark.parametrize("save", [False, True])
def test_tutorial_build_and_replay(tmp_path, monkeypatch, save):
    """Use the live scenario, save now or later and replay without any source inputs."""
    monkeypatch.chdir(aimsun.ROOT)
    output = tmp_path / "tutorial output"
    saved = output / "my scenario"
    monkeypatch.setattr(aimsun, "RUN_NATIVE", False)
    monkeypatch.setattr(aimsun, "OUTPUT_DIR", output)
    monkeypatch.setattr(aimsun, "SCENARIO_DIR", saved)
    monkeypatch.setattr(aimsun, "SAVE_SCENARIO", save)
    scenario = aimsun.main()
    assert (output / "inputs" / "MatchupTable.xlsx").is_file()
    assert scenario.Demand.Inflow.EntryCount.sum() == 4061
    assert len(scenario.TrafficControl.SignalPlan) == 6
    assert not (output / "ConcreteScenario").exists()
    assert saved.exists() is save
    if not save:
        assert Path(scenario.Supply.SumoNetwork).parent == output / "OpenDrive"
        scenario.save(saved)

    job = output / "AIMSUN" / "scenario.json"
    payload = json.loads(job.read_text(encoding="utf-8"))
    assert (payload["start"], payload["end"], payload["seed"], payload["step_length"]) == (
        28800,
        32400,
        812,
        0.1,
    )
    assert len(payload["states"]) == 4
    first = payload["states"][0]
    assert first["entry_vph"]["-309"] == 36
    assert first["turn_percent"]["12/-309/-293"] == pytest.approx(500 / 9)

    folder = shutil.copytree(saved, tmp_path / "replay")
    monkeypatch.setattr(aimsun, "CONFIG_FILE", tmp_path / "missing.yaml")
    monkeypatch.setattr(aimsun, "SUMO_NET", tmp_path / "missing.net.xml")
    monkeypatch.setattr(aimsun, "LOAD_SCENARIO", True)
    monkeypatch.setattr(aimsun, "SCENARIO_DIR", folder)
    monkeypatch.setattr(aimsun, "OUTPUT_DIR", tmp_path / "export")
    loaded = aimsun.main()
    assert Path(loaded.Supply.SumoNetwork).parent == folder / "Network"
    replay = tmp_path / "export" / "AIMSUN" / "scenario.json"
    exported = json.loads(replay.read_text(encoding="utf-8"))
    assert exported["states"] == payload["states"]
    for original, restored in zip(payload["signals"], exported["signals"], strict=True):
        assert restored["schedule"] == original["schedule"]
        assert restored["permissions"] == original["permissions"]
        for before, after in zip(original["detectors"], restored["detectors"], strict=True):
            # Decimal detector lengths can round at the final digit during CSV transport.
            assert after == pytest.approx(before)


@pytest.mark.parametrize("tutorial", [sumo, aimsun, vissim])
def test_missing_explicit_scenario_does_not_build_example(tmp_path, monkeypatch, tutorial):
    monkeypatch.setattr(tutorial, "LOAD_SCENARIO", True)
    monkeypatch.setattr(tutorial, "SCENARIO_DIR", tmp_path / "missing")
    monkeypatch.setattr(tutorial, "OUTPUT_DIR", tmp_path)
    with pytest.raises(FileNotFoundError):
        tutorial.main()
    assert not (tmp_path / "inputs").exists()


def test_av_tutorial_inputs():
    root = sumo.ROOT
    config = rt.load_av_configs(root / "tutorials" / "realtwin_av_config.yaml")
    inputs = config["input"]
    assert len(config["veh_types"]) == len(config["pct_penetration"])
    for key in ("net_file", "flow_file", "turn_file"):
        assert (root / inputs["input_dir"] / inputs[key]).is_file()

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

"""Prepare the Shallowford Road example for Aimsun Next.

With a license, run this file as it is. To try the example without Aimsun,
set RUN_NATIVE to False below and open tutorials/output/AIMSUN/README.md.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import realtwin as rt
from realtwin.rt_aimsun.unified import _console_path

# The example already includes roads, traffic counts and traffic light timings.
ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = ROOT / "tutorials/realtwin_config.yaml"
SUMO_NET = ROOT / "datasets/example1/updated.net.xml"
OUTPUT_DIR = ROOT / "tutorials/output"
SCENARIO_DIR = OUTPUT_DIR / "ConcreteScenario"

# First run? Leave both settings as False. Simulator files are always written.
LOAD_SCENARIO = False  # True reads a saved folder and skips the original inputs.
SAVE_SCENARIO = False  # True saves the matched roads, counts and signals for later.
RUN_NATIVE = True  # False prepares the files without opening Aimsun or using a license.

# Leave these alone unless Real-Twin cannot find your Aimsun installation.
ACONSOLE_PATH: Path | None = None  # Path to aconsole.exe if needed.
TEMPLATE_PATH: Path | None = None  # Path to an empty .ang model containing the Car vehicle type.


def run_replication(model: Path, aconsole: Path | None = None) -> None:
    """Ask Aimsun to run the simulation it created for this model."""
    mapping = json.loads((model.parent / "network_mapping.json").read_text(encoding="utf-8"))
    replication = str(mapping["replication_id"])
    print(f"Running Aimsun simulation {replication} in {model}")
    subprocess.run(
        [
            str(_console_path(aconsole)),
            "--project",
            str(model),
            "--command",
            "execute",
            "--target",
            replication,
        ],
        cwd=model.parent,
        check=True,
    )


def main() -> rt.ConcreteScenario:
    """Prepare the files for Aimsun and run the model if requested."""
    if LOAD_SCENARIO:
        print(f"Reading the saved roads, traffic counts and signals from {SCENARIO_DIR}")
        scenario = rt.ConcreteScenario.load(SCENARIO_DIR, output_dir=OUTPUT_DIR)
    else:
        # The spreadsheet uses road numbers from the SUMO map, even for Aimsun and Vissim.
        print("Matching roads, traffic counts and traffic lights. The example workbook is already filled in.")
        if not SUMO_NET.is_file():
            raise FileNotFoundError(f"Cannot find the road map at {SUMO_NET}. Check SUMO_NET above.")
        twin = rt.RealTwinSUMO(input_config_file=str(CONFIG_FILE), verbose=True, input_confirm=False)
        twin.env_setup()

        # Work on copies so you can run the example again with the original files.
        source = Path(twin.input_config["input_dir"])
        inputs = OUTPUT_DIR / "inputs"
        inputs.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / "MatchupTable_updated.xlsx", inputs / "MatchupTable_updated.xlsx")
        shutil.copytree(source / "Traffic", inputs / "Traffic", dirs_exist_ok=True)
        if (twin.input_config.get("SUMO") or {}).get("is_control_data", True):
            shutil.copytree(source / "Control", inputs / "Control", dirs_exist_ok=True)
        twin.input_config.update(input_dir=str(inputs), output_dir=str(OUTPUT_DIR))
        twin.generate_inputs(incl_sumo_net=str(SUMO_NET))

        # Connect each turn to its counts and traffic lights. Save the result only if requested.
        twin.generate_abstract_scenario()
        twin.generate_concrete_scenario(save=False)
        scenario = twin.concrete_scenario
        if SAVE_SCENARIO:
            print(f"Saved scenario to {twin.save_concrete_scenario(SCENARIO_DIR)}")

    # Use the hours in the traffic counts. In example1 they cover 8 to 9 a.m.
    observations = scenario.Demand.Observation
    if observations.empty:
        raise ValueError("No traffic counts found. Check that the selected hours match your traffic data.")
    settings = {
        "start_time": int(observations.IntervalStart.min()),
        "end_time": int(observations.IntervalEnd.max()),
        "seed": 812,  # Use the same starting value for random choices on each run.
        "step_length": 0.1,  # Advance the simulation by one tenth of a second at a time.
    }

    print(f"Requested vehicle entries: {scenario.Demand.Inflow.EntryCount.sum():,}")
    print("Preparing the files for Aimsun.", flush=True)
    artifact = rt.SimPrep().create_aimsun_sim(
        scenario,
        **settings,
        run_native=RUN_NATIVE,
        aconsole=ACONSOLE_PATH,
        template=TEMPLATE_PATH,
    )
    if RUN_NATIVE:
        run_replication(artifact, ACONSOLE_PATH)
        print(f"Aimsun finished. Open {artifact} in Aimsun Next.")
    else:
        print(f"Aimsun files are ready. Open {artifact} to see the planned traffic and signals.")
        print("No simulation ran because RUN_NATIVE = False.")
    print(f"For a guide to these files, open {artifact.parent / 'README.md'}.")
    return scenario


if __name__ == "__main__":
    os.chdir(ROOT)  # Find the example files even if you started Python in another folder.
    scenario = main()

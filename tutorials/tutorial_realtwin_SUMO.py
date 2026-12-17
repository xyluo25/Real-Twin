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

"""Run one hour of morning traffic on Shallowford Road with SUMO.

The first run needs no edits. Read the counts at the end of the terminal output.
Open tutorials/output/SUMO/chatt.sumocfg in SUMO-GUI to watch the traffic.
"""

import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import realtwin as rt

# The example already includes roads, traffic counts and traffic light timings.
ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = ROOT / "tutorials/realtwin_config.yaml"
SUMO_NET = ROOT / "datasets/example1/updated.net.xml"
OUTPUT_DIR = ROOT / "tutorials/output"
SCENARIO_DIR = OUTPUT_DIR / "ConcreteScenario"

# First run? Leave both settings as False. Simulator files are always written.
LOAD_SCENARIO = False  # True reads a saved folder and skips the original inputs.
SAVE_SCENARIO = False  # True saves the matched roads, counts and signals for later.
RUN_SUMO = True  # False creates the SUMO files and stops before the simulation.
RUN_CALIBRATION = False  # Leave off until you have measured travel times. See tutorial_realtwin.md.


def main() -> rt.ConcreteScenario:
    """Create the SUMO files, then run the steps you chose above."""
    if LOAD_SCENARIO and RUN_CALIBRATION:
        raise ValueError("Set LOAD_SCENARIO = False to calibrate the original project.")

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
    if LOAD_SCENARIO:
        rt.SimPrep().create_sumo_sim(scenario, **settings)
    else:
        twin.prepare_simulation(**settings)

    config = OUTPUT_DIR / "SUMO" / f"{scenario.Supply.NetworkName}.sumocfg"
    print(f"To watch the traffic in SUMO-GUI, open {config}")
    if RUN_SUMO:
        print("Running SUMO here in the terminal. Wait for the traffic counts below.", flush=True)
        subprocess.run(
            ["sumo", "-c", config.name, "--duration-log.statistics", "--statistic-output", "statistics.xml"],
            cwd=config.parent,
            check=True,
        )
        results = config.parent / "statistics.xml"
        statistics = ET.parse(results)
        vehicles = statistics.find("vehicles")
        trips = statistics.find("vehicleTripStatistics")
        print(f"SUMO finished. Results are in {results}")
        if vehicles is not None and trips is not None:
            print(f"Entered the roads: {vehicles.get('inserted')}")
            print(f"Finished their trips: {trips.get('count')}")
            print(f"Still on the road: {vehicles.get('running')}")
            print(f"Still waiting to enter: {vehicles.get('waiting')}")
    else:
        print("The SUMO files are ready. Set RUN_SUMO = True to run the simulation.")

    if RUN_CALIBRATION:
        # The times below are examples. Replace them with times you measured in seconds.
        routes = {
            "route_1": {
                "time": 100,
                "route_list": ["-312", "-293", "-297", "-288", "-2881", "-286", "-302", "-323"],
            },
            "route_2": {
                "time": 150,
                "route_list": ["-310", "-286", "-302", "-3221", "-322", "-314"],
            },
        }
        twin.calibrate(sel_algo={"turn_inflow": "BO", "behavior": "BO"}, sel_behavior_routes=routes)
    return scenario


if __name__ == "__main__":
    os.chdir(ROOT)  # Find the example files even if you started Python in another folder.
    scenario = main()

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

"""Run the Shallowford Road example in PTV Vissim on Windows.

Save your work and close Vissim first. This script needs pywin32 and a Vissim
license that lets Python control Vissim (COM), even to create the model.
"""

import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import realtwin as rt
from realtwin.rt_vissim.com import VissimSession

# The example already includes roads, traffic counts and traffic light timings.
ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = ROOT / "tutorials/realtwin_config.yaml"
SUMO_NET = ROOT / "datasets/example1/updated.net.xml"
OUTPUT_DIR = ROOT / "tutorials/output"
SCENARIO_DIR = OUTPUT_DIR / "ConcreteScenario"

# First run? Leave both settings as False. Simulator files are always written.
LOAD_SCENARIO = False  # True reads a saved folder and skips the original inputs.
SAVE_SCENARIO = False  # True saves the matched roads, counts and signals for later.
RUN_SIMULATION = True  # False creates the Vissim model without running traffic.
VISSIM_PROGID: str | None = None  # Leave this alone to let Real-Twin find Vissim.


def main() -> rt.ConcreteScenario:
    """Export the Vissim model and run it when enabled."""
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
    print("Creating the model in Vissim. Keep other Vissim windows closed.", flush=True)
    model = rt.SimPrep().create_vissim_sim(scenario, **settings, progid=VISSIM_PROGID)
    print(f"Prepared Vissim model: {model}")
    print("Keep the .prbc files with the model. They control the traffic lights.")

    if RUN_SIMULATION:
        with VissimSession(progid=VISSIM_PROGID, visible=False) as session:
            session.load_net(model)
            session.vissim.Graphics.CurrentNetworkWindow.SetAttValue("QuickMode", 1)
            session.run_simulation()
            print(f"Completed Vissim runs: {session.vissim.Net.SimulationRuns.Count}")
    else:
        print("The model is ready. Set RUN_SIMULATION = True to run traffic through it.")
    print(f"For a guide to these files, open {model.parent / 'README.md'}.")
    return scenario


if __name__ == "__main__":
    os.chdir(ROOT)  # Find the example files even if you started Python in another folder.
    scenario = main()

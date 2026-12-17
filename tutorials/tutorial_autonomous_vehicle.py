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

"""Watch human-driven and automated vehicles share the road in SUMO-GUI.

This example uses its own files. To try a one-minute run, change sim_time
to 60 in tutorials/realtwin_av_config.yaml. Copy any previous results you
want to keep before starting. Each run replaces the output_AV folder.
"""

import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import realtwin as rt


if __name__ == "__main__":
    # Find the example files even if you started Python in another folder.
    os.chdir(Path(__file__).resolve().parents[1])
    config_file = Path("tutorials/realtwin_av_config.yaml")
    config = rt.load_av_configs(config_file)
    inputs = config["input"]

    # Use copies so the original road map and traffic files stay unchanged.
    working_dir = Path("tutorials/output/AV")
    working_dir.mkdir(parents=True, exist_ok=True)
    for key in ("net_file", "flow_file", "turn_file"):
        shutil.copy(Path(inputs["input_dir"]) / inputs[key], working_dir)
    inputs["input_dir"] = str(working_dir)

    print(f"Starting SUMO-GUI for {config['sim_time']} seconds of simulated traffic.")
    for vehicle, share in zip(config["veh_types"], config["pct_penetration"]):
        print(f"Planned share for {vehicle}: {share}%")

    simulation = rt.SimAV(path_config=config_file)
    simulation.run_simulation(av_config=config)

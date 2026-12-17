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

"""The module to prepare the simulation from the concrete scenario."""

from pathlib import Path

from ._native import export_window
from ._sumo import SUMOPrep
from ._aimsun import AimsunPrep
from ._vissim import VissimPrep


class SimPrep:
    '''Prepare simulation from concrete scenario'''

    def __init__(self, **kwargs):
        self.SUMOSim = SUMOPrep(**kwargs)
        self.AimsunSim = AimsunPrep(**kwargs)
        self.VissimSim = VissimPrep(**kwargs)

    def create_sumo_sim(self,
                        ConcreteScn,
                        start_time: float = 3600 * 8,
                        end_time: float = 3600 * 10,
                        seed: list | int = 812,
                        step_length: float = 0.1):
        """Prepare SUMO documents for simulation.

        Import external signals only when SUMO.is_control_data is enabled.
        """

        # check seed type
        if isinstance(seed, int):
            seed = [seed]
        elif isinstance(seed, list):
            pass
        else:
            raise TypeError("  :seed must be an integer or a list of integers.")
        if len(seed) > 1:
            print("  :Multiple seeds are provided, the first one will be used.")
            seed = seed[:1]

        # A network-only scenario has no observed intervals to clip the requested window to.
        if getattr(ConcreteScn, "is_unified", False) and not ConcreteScn.Demand.Observation.empty:
            start_time, end_time, first_seed = export_window(ConcreteScn, start_time, end_time, seed)
            seed = [first_seed]

        self.SUMOSim.importNetwork(ConcreteScn)
        self.SUMOSim.importDemand(ConcreteScn,
                                  start_time,
                                  end_time,
                                  seed)
        self.SUMOSim.generateConfig(ConcreteScn,
                                    start_time,
                                    end_time,
                                    seed,
                                    step_length)
        if ConcreteScn.input_config.get("SUMO", {}).get("is_control_data", True):
            self.SUMOSim.importSignal(ConcreteScn)
        # print("  :SUMO simulation is prepared.")

    def create_aimsun_sim(self,
                          ConcreteScn,
                          start_time: float = 3600 * 8,
                          end_time: float = 3600 * 10,
                          seed: list | int = 812,
                          step_length: float = 0.1, *, run_native: bool = True,
                          aconsole: str | Path | None = None,
                          template: str | Path | None = None) -> Path | None:
        """Export a saved scenario or retain the original Aimsun preparation path.

        For a portable import package without an Aimsun license, set run_native=False.
        """
        if getattr(ConcreteScn, "is_unified", False):
            from realtwin.rt_aimsun.unified import export_aimsun

            return export_aimsun(
                ConcreteScn, start_time, end_time, seed, step_length,
                run_native=run_native, aconsole=aconsole, template=template,
            )
        self.AimsunSim.importDemand(ConcreteScn, start_time, end_time)

    def create_vissim_sim(self,
                          ConcreteScn,
                          start_time: float = 3600 * 8,
                          end_time: float = 3600 * 10,
                          seed: list | int = 812,
                          step_length: float = 0.1, *, progid: str | None = None) -> Path | None:
        """Write the Vissim INPX model and controller files from a saved scenario."""
        if getattr(ConcreteScn, "is_unified", False):
            from realtwin.rt_vissim.unified import export_vissim

            return export_vissim(ConcreteScn, start_time, end_time, seed, step_length, progid=progid)

        print("  :VISSIM simulation preparation is not implemented yet.")
        self.VissimSim.verbose = True

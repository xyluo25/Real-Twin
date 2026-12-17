Supported Simulators
====================

The repository tutorials use Windows. Building the shared example requires
``sumo`` and ``netconvert``. Use ``SimPrep`` with a newly generated or
loaded ``ConcreteScenario`` and the exporter below. The scenario classes
also support separate projects with their own workbooks.

.. list-table::
   :header-rows: 1
   :widths: 15 25 60

   * - Simulator
     - Scenario class
     - Requirements and workflow
   * - SUMO
     - :class:`realtwin.RealTwinSUMO`
     - ``create_sumo_sim`` uses ``jtrrouter`` on ``PATH`` to prepare routes.
       The tutorial starts ``sumo`` after preparation by default.
   * - PTV Vissim
     - :class:`realtwin.RealTwinVISSIM`
     - ``create_vissim_sim`` uses the OpenDRIVE network, ``pywin32``
       and a Vissim COM license. Close any open Vissim sessions first.
   * - Aimsun Next
     - :class:`realtwin.RealTwinAimsun`
     - ``create_aimsun_sim`` with ``run_native=False`` prepares an offline
       import job from OpenDRIVE. Native import needs a licensed
       Aimsun Console and an empty ``.ang`` template.

For example, after constructing a SUMO instance:

.. code-block:: python

    twin.env_setup(sel_sim=["SUMO"])

Use ``["VISSIM"]`` with ``RealTwinVISSIM`` and ``["AIMSUN"]`` with
``RealTwinAimsun``. Calling ``env_setup()`` without an argument defaults to
that class's simulator. A SUMO instance does not prepare a native Vissim or
Aimsun scenario.

SUMO ``env_setup()`` can check/select a version and search additional executable
directories. For separate Aimsun projects, version checks and scenario stages use
``AIMSUN.aimsun_exe_path``, even when ``sel_dir`` is used for discovery.

All three scenario workflows support optional external signal control and
independent turn/inflow and behavior calibration with genetic algorithm (GA),
simulated annealing (SA), tabu search (TS), or Bayesian optimization (BO).
Disabling external control preserves existing source/model control objects;
it does not make a signalized network unsignalized. See
:doc:`realtwin_prepare` for the input locations and
:doc:`realtwin_generation` for executable examples.

The :class:`realtwin.SimAV` workflow is SUMO-specific and is described in
:doc:`autonomous_vehicles_simulation`.

Simulator information:

* `SUMO <https://sumo.dlr.de/docs/index.html>`_
* `Aimsun Next <https://www.aimsun.com/>`_
* `PTV Vissim <https://www.ptvgroup.com/en/solutions/ptv-vissim/>`_

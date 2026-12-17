===============
About Real-Twin
===============

ORNL's Real-Twin project is a streamlined scenario generation tool that automatically integrates real-world traffic data to create high-fidelity digital twins for simulating the impacts of connected and automated vehicles in micro-simulation environments.

The current Real-Twin package supports Windows only. Prepare the Python
environment, simulator installations, and licenses on Windows before running
the scenario or autonomous-vehicle workflows.

The tutorials match network movements, traffic counts and optional signal
data once. Use the concrete scenario in memory or save it as a portable
``ConcreteScenario`` directory. Either path lets you prepare SUMO, Vissim
and Aimsun from the same observations. Separate simulator projects also support
calibration using genetic algorithms (GA), simulated annealing (SA), tabu
search (TS) and Bayesian optimization (BO).

See :doc:`realtwin_simulator` for platform requirements,
:doc:`realtwin_prepare` for configuration and data preparation, and
:doc:`realtwin_generation` for the current repository examples. The optional
Vissim calibration settings use a simulated travel-time reference.
Replace it with field observations for empirical calibration.

Real-Twin Framework
===================

The framework is designed to be user-friendly, allowing users to easily generate realistic traffic scenarios by leveraging real-world data. It supports various micro-simulation platforms and is particularly useful for researchers and practitioners in the field of transportation systems, connected vehicles, and traffic management.

.. image:: ../_static/realtwin_framework_dev.png
    :width: 100%
    :alt: Real-Twin Framework Overview


Here is a simple example of how to use Real-Twin to generate a traffic scenario

Sample Location Selection
=========================

.. image:: ../_static/chatt_net_osm.png
    :width: 100%
    :alt: Original Location Selection


Sample Scenario Generation
==========================

.. image:: ../_static/chatt_net.png
    :width: 100%
    :alt: Extracted Network


Sample Calibration
==================

.. image:: ../_static/chatt_net.gif
    :width: 100%
    :alt: Calibration Process

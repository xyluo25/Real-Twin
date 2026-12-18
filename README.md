[![PyPI version](https://badge.fury.io/py/realtwin.svg)](https://badge.fury.io/py/realtwin)[![Downloads](https://static.pepy.tech/badge/realtwin)](https://pepy.tech/project/realtwin)[![](https://img.shields.io/pypi/wheel/gensim.svg)](https://pypi.org/project/realtwin/)[![](https://img.shields.io/pypi/pyversions/realtwin.svg)](https://www.python.org/)[![](https://readthedocs.org/projects/real-twin/badge/?version=latest)](https://real-twin.readthedocs.io/en/latest/?badge=latest)[![](https://img.shields.io/github/contributors/ORNL-Real-Sim/Real-Twin)](https://img.shields.io/github/contributors/ORNL-Real-Sim/Real-Twin)[![](https://img.shields.io/badge/License-GPL-blue.svg)](https://www.gnu.org/licenses/gpl-3.0.en.html)<!-- gh-dependents-info-used-by-start --><!-- gh-dependents-info-used-by-end -->

> - [Real-Twin](#real-twin)
>   - [🔁 Real-Twin: A Unified Simulation Scenario Generation Tool for Mobility Research](#-real-twin-a-unified-simulation-scenario-generation-tool-for-mobility-research)
>     - [✨ Key Features](#-key-features)
>   - [Installation](#installation)
>   - [Documentation](#documentation)
>   - [Quick Example](#quick-example---realtwin)
>   - [Call for Contributions](#call-for-contributions)
>   - [Funding](#funding)
>   - [Citation](#citation)

# Real-Twin

## 🔁 Real-Twin: A Unified Simulation Scenario Generation Tool for Mobility Research

**Real-Twin** is a unified, **simulation platform-agnostic scenario generation tool** designed to streamline and standardize the evaluation of emerging mobility technologies. It provides an end-to-end framework that includes robust workflows, integrated tools, and comprehensive metrics to generate, calibrate, and benchmark microscopic traffic simulation scenarios across multiple platforms.

### ✨ Key Features

- **Unified Scenario Generation**: Generate transferable, simulation-ready scenarios from heterogeneous data sources using a consistent workflow.
- **Automated Calibration Workflow**: Bridges simulation and real-world data, minimizing manual effort and making traffic simulation more accessible to researchers and engineers.
- **Simulation Platform Compatibility**: Supports **SUMO**, **VISSIM**, and **AIMSUN** for cross-platform scenario generation and benchmarking. Enables reliable comparisons and reproducibility across different simulation tools.
- **Consistent Scenarios across Different Simulators**: Generate comparable simulation scenarios across different microscopic traffic simulators, providing users the ability to conduct benchmarking and cross-validation that are crucial for ensuring the reliability and reproducibility of simulation results.
- **Emerging Technology Support**: Includes a scenario database and pipeline for studying **autonomous vehicles (AVs)**, with planned extensions to **CAVs**, **EVs**, and other advanced technologies.

## Installation

**Here for the tutorials?** Start with [your first Real-Twin traffic simulation](tutorials/tutorial_realtwin.md).
The guide shows how to open the project folder, install the tools and run the
included Shallowford Road example on Windows. You can use SUMO without an
Aimsun or Vissim license.

If you already have a Python environment, open it in the folder with
`pyproject.toml` and install this copy of Real-Twin.

```shell
python -m pip install -e .
```

To install the published package for your own project, use
`python -m pip install realtwin`. The tutorial scripts and datasets come with
the repository. Pandas 3 is supported on Python 3.11 and newer. Python 3.10
uses pandas 2.2 or 2.3 through the dependency requirements.

## Documentation

User guide and API documentation can be found at: [Official Documentation](https://real-twin.readthedocs.io/en/latest/)

## Quick Example - realtwin

With the project environment active and SUMO installed, run the following
command from the folder that contains `tutorials`. Leave the script unchanged.

```shell
python tutorials/tutorial_realtwin_SUMO.py
```

Look for **4,061 requested vehicle entries** and **SUMO finished**. The example
runs from 8 to 9 a.m. in the terminal. Open `tutorials/output/SUMO/chatt.sumocfg`
in SUMO-GUI to watch the traffic. Read `tutorials/output/SUMO/README.md` for a
guide to the files.

Next, [save the same roads, traffic counts and signals](tutorials/tutorial_realtwin.md#save-your-scenario)
to use in [Aimsun Next](tutorials/tutorial_realtwin.md#aimsun-next) or
[PTV Vissim](tutorials/tutorial_realtwin.md#ptv-vissim). You can also follow
[the notebooks](tutorials/tutorial_realtwin.md#use-a-notebook) one step at a time.

### Save the matched scenario and prepare SUMO

`RealTwinSUMO.generate_abstract_scenario()` reads the reviewed movement
workbook, GridSmart sheets and enabled Synchro tables. With interactive review
enabled it reads the workbook again after confirmation. Run this step again
after changing the source data. `generate_concrete_scenario()` resolves the
movement IDs, calculates demand, builds signal plans and automatically saves
`<output_dir>/ConcreteScenario/` by default. The tutorials use
`twin.generate_concrete_scenario(save=False)` and continue with
`twin.concrete_scenario`. Call `twin.save_concrete_scenario()` at any
point to save it. `twin.prepare_simulation()` works either way.

Copy the entire `ConcreteScenario` directory to another project or machine.
To generate SUMO files from that directory alone, install SUMO with
`jtrrouter` on your PATH and run the following Python code.

```python
import realtwin as rt

scenario = rt.ConcreteScenario.load("ConcreteScenario", output_dir="replay")
rt.SimPrep().create_sumo_sim(scenario, start_time=28800, end_time=32400, seed=812)
```

The result is in `replay/SUMO/`. It includes the network, flows, turn
probabilities, routes, `.sumocfg` and `network_mapping.csv`. This route needs
no project YAML, matchup workbook, `Traffic/`, `Control/` or staging
`OpenDrive/` directory. If you already have a configured `RealTwinSUMO`
instance, use `twin.load_concrete_scenario("ConcreteScenario")` followed by
`twin.prepare_simulation()`. Use `twin.save_concrete_scenario("another_copy")`
to save a second copy.

| Saved files | Contents |
| --- | --- |
| `README.md` | Beginner guide with a table of field meanings and units for each CSV, descriptions of the JSON fields, row counts, a worked example and replay commands. Keep personal notes outside the generated section. |
| `scenario.json`, `validation_report.json` | Schema version, units, time window, coordinates, relative paths, network checksums, validation and row counts |
| `Network/` | Node, link, lane, movement and lane connection CSVs, the native SUMO network and available OpenDRIVE files |
| `Demand/` | Turn observations, approach totals, boundary inflows and turning fractions |
| `Signal/` | Signal plans, active phases, movement permissions and detector geometry |

In version 2 of the saved scenario, `Signal/movement_control.csv` and
`scenario.TrafficControl.MovementControl` use these five columns.

| SignalID | MovementID | phase_no_protected | phase_no_permitted | rtor_allowed |
| --- | --- | --- | --- | --- |
| 12 | `12/-309/-293` | 1 | 8 | 1 |

In this example from `datasets/example1`, the driver has priority in phase 1
and must yield in phase 8. A blank phase cell means no assignment of that
kind on this row. Look up each number with the same `SignalID` in
`Signal/phase.csv`. The last column is independent. A 1 allows a right turn
on red after stopping and yielding. A 0 disables it. Both phase cells can be
blank for a stop-only right turn. If a movement has several phases of one
kind, extra rows keep one phase number per cell.

`ConcreteScenario.load()` reads earlier version 1 folders without modifying
them. The next save writes version 2. To keep the original, save to a new
folder. For code that needs one row per phase, use
`scenario.TrafficControl.phase_permissions()`. RealTwin still uses shared
lane information during matching. The CSV stores the resulting permissions.

`MovementID` joins a junction and its directed link pair to demand and signal
records. Signed link IDs and original workbook IDs are both preserved. SUMO
uses the bundled network for native geometry, lane connectivity and existing
signal programs. The converter uses the saved movement-to-lane mapping to build
the replacement NEMA programs. `network_mapping.csv` records the source and
exported link indices. Unified SUMO flows use `departLane="best"` so a
road-level count can use the lanes that serve each route. This can change
entry queues even when demand, routes and departure times stay fixed.

When a network omits internal lanes and the exported signals allow turns
after stopping on red, RealTwin uses SUMO `netconvert` to rebuild the paths
inside junctions. This lets vehicles yield inside the intersection. Road
geometry, signal programs and the original bundle stay intact. Check the
export warnings if `netconvert` is unavailable.

GridSmart counts cover 900-second intervals. Times are seconds after midnight.
The saved demand covers complete intervals inside the configured
`Calibration.scenario_config.sim_start_time` and `sim_end_time` bounds, or
the survey period when those bounds are absent. Choose export times within
that coverage. A zero approach count leaves the observed split undefined.
Unmeasured entry candidates marked `Y` have zero vehicles until calibrated.
All three adapters select the same complete, contiguous survey intervals.
They check that each hourly entry rate equals the interval count times
3,600 divided by the interval duration in seconds.

When the network changes, run `generate_inputs(incl_sumo_net=...)` on its
SUMO file. Fill the generated `MatchupTable.xlsx` and save your review as
`MatchupTable_updated.xlsx` in the same input directory. Keep the original
junction and signed road IDs. RealTwin checks each reviewed junction and
directed road pair before reading surveys or replacing the new template.
The first mismatch reports the workbook and row. Older tables that omit
the leading minus sign still work when the network resolves that ID.

Within a junction, RealTwin suggests turns by position only for a completely
blank turn column. Once you enter any GridSmart or Synchro codes, blanks in
that column stay unassigned. Flag partial survey coverage for calibration.
Along an unbranched path, the first observed approach supplies the boundary
count for each interval. Measurements after a split on separate branches
add together when no upstream observation covers the interval. A measured
zero counts as an observation.

For GridSmart workbooks a bare filename can refer to either `.xls` or
`.xlsx`. Specify the extension if both exist. Some matchup tables repeat
the junction ID at calibration-only sites with no observations or turns.
When the corresponding file or UTDF site is absent, RealTwin treats just
these references as unassigned. Explicit missing sources still fail.

When UTDF leaves a timing blank, RealTwin can fill it from the bundled
NEMA program only if the controller ID, cycle and phase set match uniquely.
Supplied values, including zeros, take precedence. A missing detector phase
uses the movement's sole protected phase or, when there is no protected
phase, its sole permitted phase. Ambiguous calls remain unassigned.
For a matched U-turn with no UTDF permission, the same NEMA check can
supply a single protected phase if every lane agrees and all other phases
are red. RealTwin logs the movement and phase when this happens.

The saved signal plan keeps the source offset and reference event. For a
coordinated UTDF first-red reference (`ReferencedTo=2`), the adapters
subtract the longest coordinated green plus its yellow and wrap by the
cycle length. The coordinated phases must reach red together. For example,
a red start of 68 s after a 32 s green and 4 s yellow gives a scheduled
green start of 32 s. All-red follows this event and is excluded.

### Prepare Aimsun and Vissim from the same directory

Use the same loaded object for all three simulators. The following example
uses the 08:00–09:00 window in `datasets/example1`. It assumes matching has
already produced `ConcreteScenario/`. Only the files inside that directory
are needed from the original project.

```python
import realtwin as rt

scenario = rt.ConcreteScenario.load("ConcreteScenario", output_dir="replay")
prep = rt.SimPrep()
window = dict(start_time=28800, end_time=32400, seed=812)

prep.create_sumo_sim(scenario, **window)
job = prep.create_aimsun_sim(scenario, run_native=False, **window)
inpx = prep.create_vissim_sim(scenario, **window)
```

Aimsun and Vissim require the bundled `Network/source.xodr`. Both write an
import copy with numeric road IDs and a `road_mapping.csv` linking the original
signed IDs to the new IDs. They verify the saved movements against the network
and use complete, contiguous demand intervals within the requested window.
The first seed is used if a list is supplied.

Each simulator folder has a `README.md` identifying the file to open,
the purpose of the other files, the export interval and requested demand.
For a portable Aimsun job it includes the import command. Add your notes
outside the RealTwin comment markers so they survive the next export.

| Saved data | Aimsun | Vissim |
| --- | --- | --- |
| Link and movement IDs | Resolve imported sections and turnings by road tag and endpoint pair | Resolve imported links and connector paths to each exit |
| Entry `FlowRate` in vehicles/hour | Traffic state entrance flows | Time-dependent vehicle inputs |
| `TurnRatio` and `ApproachCount` | Turning percentages per state | Relative route flows scaled by approach count. Single-exit approaches need no decision |
| Signal plans, phases, permissions and detectors | Control groups, ring and barrier schedule, interphases, detector calls and master control plan | Ring-barrier controllers, lane heads, detectors, conflict areas and right turns on red |

For an approach without an observed split, the adapters divide demand equally
among ordinary turns and give U-turns zero weight when another exit exists.
These fallback shares are assumptions. Vissim limits choices at some short
unmeasured approaches as described below. Saved observations are unchanged.
SUMO now writes the same assumed shares explicitly in `.turn.xml`. For
example1, 320 measured splits plus 96 unmeasured movement-intervals give
416 exported rows. Compare Vissim relative weights after summing parallel
paths by exit and normalizing by approach. A single exit has share one.
All three adapters preserve a zero vehicle extension. Vissim disables the
extension call for that group. A missing detector length recorded as zero
uses 15.24 m. Aimsun and Vissim shorten detectors to fit the available
section. SUMO NEMA uses controller-level detector lengths.

For a saved detector on a permissive-only lane of a multilane approach,
SUMO NEMA may skip the phase when traffic waits on that lane alone. The
SUMO adapter requests minimum recall on the corresponding phase when the
saved recall is zero and the movement cannot turn right on red. The signal
retains its yield indication and original timing limits. This changes when
the phase receives a call. See the [SUMO NEMA reference](https://sumo.dlr.de/docs/Simulation/NEMA.html).

**Aimsun.** `run_native=False` returns `replay/AIMSUN/scenario.json`. Keep
the job, `.xodr`, `road_mapping.csv` and `import_scenario.py` together.
The optional `continuation_lanes` list records lane ranges at connections
outside the surveyed movements, including merges and added turn lanes.
The importer corrects single native turnings without assigning additional
demand or signal phases. Older jobs without this list remain usable.
The default `prep.create_aimsun_sim(scenario, **window)` also invokes a
licensed Aimsun Console. It looks for `aconsole` on PATH or under the Windows
Aimsun Next installation and uses its empty `templates/Aimsun Template.ang`.
Supply `aconsole=` and `template=` to override those paths. A successful
import creates the `.ang` model and `network_mapping.json`. A failed console
run retains the job and `console.log`. On a licensed machine the package can
also be run from its own directory without installing RealTwin.

```text
aconsole -script import_scenario.py scenario.json "path/to/empty-template.ang" sample.ang
```

The template must contain a vehicle type named `Car`. The importer assigns
that type to each traffic state. With the Next 23 template, the experiment
uses exponential arrivals. Entry rates are in vehicles per hour, so the
realized count can vary from the requested volume.

The job stores each movement's turn type and inclusive lane ranges. Aimsun
numbers lanes from the left. A single native turning needs a continuous
destination range. When saved destination lanes have gaps, RealTwin warns
and uses the smallest range spanning those lanes. Check the original pairs
in `Network/lane_connection.csv`. Disconnected origin ranges still raise
an error to prevent departures from an unassigned lane.
RealTwin recognizes both RT tags and Next 23
OpenDRIVE section IDs. It restores an omitted U-turn only when the saved
lanes connect two sections at the same native node. For coordinated control,
it calculates force-offs and permissive periods after building both rings.
Creating the `.ang` prepares a replication. Running it is a separate step.

An active exit can require vehicles to cross lanes immediately after a turn.
RealTwin checks each incoming turn separately. When its arrival lanes
do not overlap a required exit, the importer allows three seconds per
minimum required lane change by limiting the entry turn speed.
The cap is the native section length in metres times
3.6 divided by that time in seconds. It applies only to a single native
turning and never raises the imported speed. Check `turn_speed_limits` in
`network_mapping.json` for the original and applied speeds in km/h. This
is a simulation assumption. The saved speed limits remain unchanged.

Aimsun's critical look-ahead tells drivers when lane changes become urgent.
For consistent lane selection across short sections, RealTwin uses the
largest distance needed by an active turn on each imported road type.
It allows three seconds per lane at the section speed, for up to two
urgent changes. Increases are capped at half the ordinary look-ahead.
Longer existing critical distances and individual turning overrides are
retained. Inspect `lane_change_distances` in `network_mapping.json` for
the original and applied values in metres. The waiting time before
missing a turn stays unchanged.

**Vissim.** Native export requires Windows, a licensed Vissim COM installation
and the existing Python COM support. Close Vissim first so RealTwin can start
a private session. Use `progid=` to select an installed version. The result in
`replay/VISSIM/` is `<network>_demand_signals.inpx` with the controller
`.prbc` files beside it, or `<network>_demand.inpx` without saved signal
plans. The folder includes the base model, ID mappings and `scenario.json`
with the export settings, routing assumptions and placement warnings.
Text and repeated intersection IDs receive distinct numeric controller
numbers. The original IDs remain in the controller notes and the job.
If Vissim omits a short U-turn during import, RealTwin uses the saved lane
pairs to create a direct connector. A right turn allowed only after stopping
with no assigned green phase gets a mandatory stop on its connector.
On very short links, RealTwin places the route endpoint inside the link.
It checks each saved route for a connecting path before adding signals.
If movements sharing one approach lane need different signal groups,
RealTwin places heads on their outgoing connectors and checks coverage
on each path. Check `meta.notes` for decisions closer to the first connector
than a vehicle can travel in one step at the maximum desired speed. Use
the run's `.err` file and `links.csv` to locate missed connections.

Vissim divides a movement's relative weight equally across its parallel
internal paths in every interval. Sum those routes by exit when comparing
with a saved turn. For approaches longer than 200 m, the adapter allows
lane selection from the start of the approach if the imported lane-change
distance is shorter. Existing decision and input APIs still work.

A routing decision can sit upstream of a lane addition. Vissim's shortest
path can put the driver in a turn lane even when the route continues
straight. If the path arrives in none of the lanes serving the next turn,
RealTwin checks for another internal road between the same two links that
reaches a serving lane. The alternative must accept every lane used by the
original approach. If the previous path reaches a lane with a detector,
the alternative must reach a detected lane serving the next turn. This
keeps drivers from bypassing a sensor needed to request green. RealTwin
preserves the external roads, final turn and route weights. After an earlier
connector has constrained incoming traffic, every receiving lane on the
alternative must serve the next turn. The exporter checks the path saved by Vissim and records
the revised sequences by decision and route in `meta.lane_aligned_routes`.

On unmeasured approaches where the last opportunity to stop for a lane
change is behind the routing decision for every ordinary exit, Vissim
uses a formula to choose equally among exits reachable from the current
lane. Parallel paths to one exit share its weight. Every lane must have
a way out and every ordinary exit must be represented. Observations
(including zeros) and calibrated shares take precedence. For these
decisions, `meta.lane_choice_formulas` in `scenario.json` records the
applied rule. The realized split depends on arrival lanes.

Vissim assigns the entry lane before the route. For active multilane
entrances, RealTwin allows one second to receive the route and three
seconds per possible lane crossing at the saved speed. When space is
insufficient, it adds the missing distance upstream, with a minimum of
three seconds of travel on the extra link. The link preserves the lane
count and starting elevation. Missing widths come from the native import.
A one-metre connector joins the new link to the original approach.
The input and decision move to this upstream link.
Check `meta.entry_links` and `meta.parallel_paths` in `scenario.json`.
These extra links affect network-wide trip distances and times. Compare
travel times between the original matched links for calibration.

Configured `RealTwinAimsun` and `RealTwinVISSIM` instances also accept
`twin.load_concrete_scenario("ConcreteScenario")` followed by
`twin.prepare_simulation()`. For Aimsun, pass `run_native=False` to prepare
only the import package. Calling the original project stages still runs the
workbook workflow. Calibration and Vissim's `compare_counts=True` option
still require the original project inputs.

For SUMO, disable external signal loading in the YAML configuration with:

```yaml
SUMO:
    is_control_data: false
```

Control CSVs are then optional; abstract generation
skips Synchro loading and signal ID reassignment, and simulation preparation
keeps the source network's existing signal logic. Initial matching still requires traffic data and
`MatchupTable.xlsx`. Omitting the flag preserves signal
loading. `generate_inputs()` sets it to false when the Control folder is missing
or empty; set `twin.input_config["SUMO"]["is_control_data"] = True` before generating
the abstract scenario if you subsequently add control data.

Vissim supports the same optional external control setting:

```yaml
VISSIM:
    is_control_data: false
```

Vissim input, abstract and concrete generation disable this flag when
`<input_dir>/Control` is missing or has no signal CSV files. An explicit `false`
also skips Synchro reads and the signal-loading stage when CSVs are present.
Demand generation continues, and simulation and calibration use
`<NetworkName>_demand.inpx` instead of `<NetworkName>_demand_signals.inpx`.
Existing source-network signals are retained. The flag defaults to `true`;
after adding control data, set `twin.input_config["VISSIM"]["is_control_data"] = True`
and regenerate the abstract and concrete scenarios to load it.

Aimsun also accepts optional external control:

```yaml
AIMSUN:
    is_control_data: false
```

Aimsun checks the `Control` folder beside `AIMSUN.model_fname`, matching its
existing data lookup. Input, abstract and concrete generation set the flag to
`false` when that folder is missing or has no signal CSV files. An explicit
`false` skips Synchro reads, detector generation, signal import and RealTwin
control-plan creation even when CSVs are present. Demand generation continues,
and simulation preparation creates the scenario without requiring or assigning
the RealTwin master control plan. Existing model control objects remain
unchanged. Calibration uses the same `.ang` model. Omitting the flag keeps
loading enabled when data is available; after adding signal CSVs, set
`twin.input_config["AIMSUN"]["is_control_data"] = True` and regenerate the abstract
and concrete scenarios.

SUMO input generation keeps the original `.net.xml` in `output/OpenDrive/`
and exports a separate `.xodr` with the same road and junction IDs. Simulation
preparation copies that SUMO network into `output/SUMO/`; it no longer rebuilds
the source through an OpenDrive round trip. Newly generated matchup tables keep
exact IDs, including leading `-` characters and underscores. Existing tables
that omitted `-` are accepted when only the corresponding negative SUMO ID exists;
if both IDs exist, the exact match takes precedence.

For an explicit conversion, use the helpers with separate output paths:

```python
from realtwin.rt_sumo.xodr_sumo import xodr_from_net_xml, xodr_to_net_xml

odr_map = xodr_from_net_xml("source.net.xml", "export.xodr")
sumo_net = xodr_to_net_xml("export.xodr", "converted.net.xml")
```

The export stores original SUMO lane IDs and signal programs in OpenDrive
`userData`; OpenDrive lane IDs remain local integers. The reverse helper restores
source IDs for roads and lanes that correspond one to one, junction IDs, and
signal programs and connection indices. Geometry and internal connections can
change during native conversion, and split roads keep generated segment IDs.
Conversion raises an error if saved signal connections cannot be restored.
Arbitrary OpenDrive files without this metadata retain native generated SUMO IDs
and record their OpenDrive origins. Both helpers require `netconvert` on `PATH`
(or an explicit executable path) and importable `sumolib`.

## Bayesian optimization for calibration

BO is available for SUMO and Aimsun turn/inflow and driving-behavior calibration
through `RealTwinSUMO.calibrate()` and
`RealTwinAimsun.calibrate()`. Vissim turn/inflow and behavior calibration use the same BO
implementation through `RealTwinVISSIM.calibrate()`. Install its optional
Gaussian-process dependencies in the Python environment used to run Real-Twin:

```powershell
conda run -n rt python -m pip install -e ".[bo]"
```

For an installed release containing BO, use `python -m pip install "realtwin[bo]"`.
SUMO and `jtrrouter` must be available on `PATH`, and `SUMO_HOME` must point to
the SUMO installation. Prepare the scenario using the existing workflow first.
GA remains the default; select BO explicitly at the calibration step:

```python
twin.calibrate(
    sel_algo={"turn_inflow": "BO", "behavior": "BO"},
    sel_behavior_routes=sel_behavior_routes,
    update_turn_inflow_algo={"bo_config": {"max_evaluations": 50}},
    update_behavior_algo={"bo_config": {"max_evaluations": 30}},
)
```

Here `sel_behavior_routes` is the existing mapping of observed travel times in
seconds and SUMO edges, for example
`{"route_1": {"time": 100, "route_list": ["edge_1", "edge_2"]}}`.
Use actual routes from your network. SUMO behavior-only calibration uses existing
turn/inflow output when present, or the network and demand from `prepare_simulation()`
when turn/inflow calibration has not been run.

Shared settings belong under `Calibration.bo_config` in the YAML configuration.
Per-stage overrides above merge with these shared settings.

| Setting | Default | Meaning |
| --- | --- | --- |
| `kernel_type` | `RBF` | `RBF`, `Matern`, `RationalQuadratic`, `ExpSineSquared`, or `Combined` (RBF plus white noise) |
| `target` | `0` | Desired minimum fitness |
| `tolerance` | `3` | Stop when best fitness is at most `target + tolerance` |
| `random_points` | `4000` | Candidate pool size; at least `max_evaluations` |
| `max_evaluations` | `100` | Objective evaluations per run, including initialization |
| `total_run` | `1` | Independent runs, from 1 through 1000 |
| `seed` | `812` | Run seeds are `seed`, `seed + 1`, and so on |

The periodic kernel uses one fixed period per parameter, equal to that parameter's
bound span. Its covariance supports multiple parameters.

Turn/inflow fitness is mean GEH. Behavior fitness is travel-time RMSE for SUMO
and travel-time MAE for Aimsun, both in seconds.
Choose each stage's tolerance accordingly. Turn ratios use bounds `[0, 1]`;
inflow bounds use `Calibration.turn_inflow.max_inflow`. Behavior uses
`Calibration.behavior.params_ranges` in the existing parameter order:
`min_gap`, `acceleration`, `deceleration`, `sigma`, `tau`, `emergencyDecel`.

The implementation adapts the GitLab Real-Twin BO workflow: space-filling
initial samples, a Gaussian-process surrogate, and expected improvement blended
with decreasing exploration. It normalizes parameters by their bounds, supports
constant objectives and fixed parameters, and does not increase the requested
evaluation budget. A fixed seed reproduces the search for a deterministic
objective; simulator randomness and existing behavior-parameter repairs can
still affect simulation results.

Each enabled stage runs its best candidate once more to restore the generated
simulation files. This final application is **one additional simulation per
stage**, outside the search budget and CSV evaluation history. Outputs are saved
under `output/SUMO/turn_inflow/turn_inflow_bo_result/` and
`output/SUMO/behavior/behavior_bo_result/`:

- `sumo_bayesopt_<N>runs_results.csv`: fitness at every evaluation.
- `sumo_bayesopt_<N>runs_points.csv`: proposed parameter values and fitness.
- `sumo_bayesopt_<N>runs_best_per_run.csv`: best candidate and elapsed search time for each run.
- Per-run and best-run convergence PNGs showing evaluated fitness and best fitness so far.

CSV parameters retain the source names `param_1`, `param_2`, etc. Turn parameters
precede inflow parameters; SUMO behavior parameters follow the order above.
Aimsun and Vissim output conventions are described below.

### Independent calibration stages

For SUMO and Aimsun, set the two switches independently in your existing YAML
configuration. For a behavior-only run:

```yaml
Calibration:
    turn_inflow:
        is_calibration: false
    behavior:
        is_calibration: true
```

Keep the rest of your configuration, including the model/network paths and BO
settings. Reverse the flags for turn/inflow-only calibration, or enable both to
run them in sequence. Disabled stages can be omitted from `sel_algo`; their
algorithm selections are ignored. If both flags are false, `calibrate()`
returns `False` without starting calibration.

For an existing `RealTwinAimsun` instance with behavior enabled:

```python
twin.calibrate(
    sel_algo={"behavior": "BO"},
    sel_behavior_routes=[("Subpath1", 2071, 2092, 60.0)],
    update_behavior_algo={"bo_config": {"max_evaluations": 30}},
)
```

Each Aimsun route is `(name, start_section_id, end_section_id, observed_seconds)`;
replace these sample IDs with sections in your model. Routes can also be stored
in `Calibration.behavior.sel_behavior_routes`. An enabled behavior stage with
no routes returns `False` and explains the missing input without changing the
enable flag. Turn/inflow-only calibration needs no behavior routes:

```python
twin.calibrate(sel_algo={"turn_inflow": "BO"})
```

Aimsun behavior-only calibration uses demand already in the model. It exports
replication metadata and creates the requested subpaths without running the
turn/inflow optimizer. Complete `env_setup()` and prepare an Aimsun model with
a replication and SQLite output before calibration. BO runs in the Python
environment hosting Real-Twin; the Aimsun console continues to run the existing
assignment and simulation scripts.

Aimsun BO searches normalized `[0, 1]` inputs. Turning weights are converted
to percentages summing to 100 per approach; normalized inflows are multiplied
by `Calibration.turn_inflow.max_inflow` in vehicles/hour. Behavior values are
mapped once to their physical ranges. `params_ranges` accepts the shared names
listed above or their Aimsun equivalents, in canonical CSV parameter order:
`MinDist`, `MaxAcc`, `NormalDec`, `SensitivityFactor`, `MinHeadway`, `MaxDec`.
The assignment CSV is reordered for Aimsun's existing script.

Aimsun exports `aimsun_bayesopt_<N>runs_results.csv`,
`aimsun_bayesopt_<N>runs_points.csv`, `aimsun_bayesopt_<N>runs_best_per_run.csv`,
and convergence PNGs under `turn_inflow_bo_result/` or
`behavior_bo_result/` beside the `.ang` model. Its `param_*` columns
contain normalized inputs. As in SUMO, the best candidate is applied in one
additional simulation per enabled stage, outside the search budget.

### Calibration code organization

The shared functions in
[`_calibration_workflow.py`](realtwin/func_lib/_f_calibration/_calibration_workflow.py)
validate stage selections, merge overrides, and dispatch GA/SA/TS/BO.
GA model construction and result exports are implemented directly in each
calibration adapter.
Each simulator keeps its stage preparation, route handling, result paths,
and cleanup in its own calibration workflow. The BO search and result exporter
remain in `algo_sumo/_bayesian_opt_util.py` and `algo_sumo/_bayesian_opt.py`,
with simulator-specific objective callbacks and parameter bounds supplied by adapters.

Aimsun's [`_console.py`](realtwin/rt_aimsun/_console.py) owns subprocess output
capture. Both Aimsun calibration modules still expose `run_aconsole` for existing
callers. The calibration regression tests cover stage independence, default
algorithms, override precedence, best-candidate application, and output exports.

### Vissim run checks

Vissim's import stage writes `<output_dir>/VISSIM/dataset.json`. Standalone
stages use this record to find the site's `Traffic` and `Control` folders.
Use `--dataset-dir` at import to select the dataset root, or pass
`--traffic-dir` and `--control-dir` directly to the stages that read them.
For a build that predates the record, pass the directories explicitly.

After concrete generation, run `twin.prepare_simulation(compare_counts=True)`
to compare the configured demand window with the observed GridSmart counts in
the Vissim matchup table. The run reports volume agreement by movement and
approach, GEH, and turn-share gaps. It saves
`<model>_ingested_vs_simulated.csv` beside the model. Blank simulated and GEH
cells indicate movements without an exclusive counter site.

### Vissim calibration

`RealTwinVISSIM.calibrate()` searches unmeasured vehicle inputs and turn splits
using GA (default), SA, TS, or BO. Prepare the demand/signals network first, fill in
the Vissim `MatchupTable.xlsx` with observed GridSmart files, and mark the
junctions to adjust with `Need calibration? = Y`. Enable
`Calibration.turn_inflow.is_calibration` for this stage. Behavior calibration
is independently enabled by `Calibration.behavior.is_calibration` and minimizes
route travel-time MAE in seconds. When both are enabled, behavior uses the model
saved by turn/inflow calibration. A demand stage with no variables passes its
input model forward, so a previous output cannot be mistaken for this run.

```python
twin.input_config["Calibration"]["turn_inflow"]["is_calibration"] = True
twin.input_config["Calibration"]["behavior"]["is_calibration"] = False
twin.calibrate(
    sel_algo={"turn_inflow": "SA"},
    update_turn_inflow_algo={
        "sa_config": {"epoch": 2, "step_size": 0.05},
        "turn_inflow": {"max_inflow": 500, "seed": 42, "optimizer_seed": 812},
    },
)
```

The package stage receives the live settings and per-call overrides without
changing the shared `Calibration` mapping or reloading the original YAML file.
`realtwin/rt_vissim/calibrate_vissim.py` imports `TurnInflowCaliVissim` from
`cali_turn_inflow.py` and `BehaviorCaliVissim` from `cali_behavior.py`, and calls
the shared `run_calibration_algorithm` dispatcher. Both adapters expose
`run_GA`, `run_SA`, `run_TS` and `run_BO`, matching the Aimsun contract.
BO uses the existing `BayesianOptimization` with normalized parameter bounds and the shared
`bo_config` keys described above. For example, select
`sel_algo={"turn_inflow": "BO"}` with
`update_turn_inflow_algo={"bo_config": {"max_evaluations": 20}}`.
It uses `<output_dir>/VISSIM/<NetworkName>_demand_signals.inpx` (or
`<NetworkName>_demand.inpx` when `VISSIM.is_control_data` is false), the adjacent
matchup/link/movement tables, and `<input_dir>/Traffic`. The effective
`scenario_config` supplies the time window (seconds after midnight), GEH target
and accepted share. `calibration_time_step` is seconds per simulation step and
must correspond to 1–20 Vissim steps per second. Counts must cover complete
15-minute intervals across the entire window without gaps, and all observed movements must have
network paths that can be measured.

Optional `turn_inflow` settings are `objective` (`approach` or `movement`),
`budget` (approximate optimizer simulation count), `seed` (Vissim),
`optimizer_seed`, and `out` (a separate calibrated `.inpx` path). `VISSIM.progid`
can pin the installed COM version. Each candidate resets the simulation and
reuses the same seed. The best demand is saved to
`<source_stem>_calibrated_<algo>.inpx` by default, with history/approach CSVs,
a summary JSON recording effective settings, and progress charts. The source
network is preserved. BO also writes `vissim_bayesopt_*` CSVs and convergence
plots to `<calibrated_stem>_bo_result/`. A stage failure raises an exception; successful or
no-variable runs return `True`, and disabled/unsupported calibration returns
`False`.

GA/SA/TS honor `max_epoch`, `max_fe`, `max_time` (seconds) and `max_early_stop`
from their stage block, falling back to `scenario_config` when present. The
algorithm's `epoch` remains a cap. BO uses `bo_config.max_evaluations`,
`total_run`, `target` and `tolerance` for its existing shared stop behavior.

Behavior requires native Vissim `params_ranges`, explicit `driving_behavior_ids`,
and routes as `[name, start_link, end_link, observed_seconds]`. Measurements run
from position zero on the start link to the end of the end link, aggregating
completed vehicles across all vehicle classes. For example, for a model using
Wiedemann 74 driving behavior 1:

```python
twin.calibrate(
    sel_algo={"behavior": "SA"},
    sel_behavior_routes=[["corridor", 33, 23, 30.0]],  # replace with your link IDs/measurement
    update_turn_inflow_algo={"turn_inflow": {"is_calibration": False}},
    update_behavior_algo={
        "behavior": {
            "is_calibration": True,
            "driving_behavior_ids": [1],
            "params_ranges": {"W74ax": [1.0, 3.0], "W74bxAdd": [1.0, 4.0]},
            "route_positions": {"corridor": {"start": 0.0, "end": 0.5}},
            "seed": 42, "optimizer_seed": 812,
        },
        "sa_config": {"epoch": 2, "step_size": 0.05},
    },
)
```

Use ranges appropriate to your model and observations. Supported continuous
parameters are `W74ax`, `W74bxAdd`, `W74bxMult`, `W99cc0` and `W99cc2`–`W99cc9`.
The selected driving behaviors must use the corresponding Wiedemann model.
`W99cc1Distr` is a distribution reference and is not a continuous headway.
SUMO/Aimsun parameter names in the shared defaults must be replaced explicitly.
For a configuration shared across simulators, put Vissim's settings under
`Calibration.behavior.vissim`, for example:

```yaml
Calibration:
    behavior:
        is_calibration: true
        vissim:
            driving_behavior_ids: [1]
            calibration_time_step: 0.1
            params_ranges:
                W74ax: [1.0, 3.0]
                W74bxAdd: [1.0, 4.0]
```

This block replaces the corresponding shared behavior settings for Vissim;
native ranges replace the whole shared range mapping. Per-call
`update_behavior_algo` settings then take precedence. The shared configuration
is unchanged. Enabled behavior inputs are validated before either calibration
stage starts, so missing ranges or routes raise a descriptive `ValueError`
directly in the calling process.
Stage `calibration_time_step` values override the shared scenario step. The
tutorial uses 0.1 seconds to match its signal controller's 10 updates per second.

Routes can also be provided in `Calibration.behavior.sel_behavior_routes`;
Vissim-specific routes can go in `Calibration.behavior.vissim.sel_behavior_routes`.
The method argument takes precedence. Missing completed vehicles receive
`missing_route_penalty + observed_seconds` (default penalty: 10,000 seconds).
If the best candidate still lacks any route measurement, calibration raises
an error without saving a calibrated model. Behavior writes
`<source_stem>_behavior_<algo>.inpx`, history/routes CSVs and a summary JSON;
BO also exports its convergence results. Behavior settings support `budget`,
`seed`, `optimizer_seed`, `out` and independent algorithm/scenario overrides.
Optional `route_positions` maps route names to `start`/`end` positions in metres
along their respective links. Match them to the field measurement locations and
place them where vehicles cross: a connector can divert vehicles before the
physical end of a link. Defaults are zero on the start link and the full end-link
length. The summary records the actual marker positions.
It also preserves an optional `reference_source` mapping, so simulated tutorial
references can be distinguished from field observations.
The optional Vissim calibration example in the tutorial YAML uses links 9 to 15, with
markers at 0.0 and 0.5 metres respectively. Its 39.198670-second target is a
Vissim baseline mean for 162 completed vehicles during 08:00–09:00, seed 42;
it is a simulated example reference, not a measured field travel time. The
reference record is [bundled with the original model](datasets/example1/output/VISSIM/behavior_reference/Shallowford_WB_baseline.json).
Verify the native IDs in a new export and replace the route target and its
`reference_source` metadata with field observations for real calibration.

For standalone validation use
`python -m realtwin.rt_vissim.06_calibrate_turn_inflow --help` and pass
`--inpx`, `--matchup`, `--links`, `--movements`, `--traffic-dir`, and optionally
`--config <yaml-or-json>`. `--dry-run` validates settings and lists variables
without starting Vissim. `--stage behavior --inpx <model> --config <config>`
selects behavior and does not require Traffic or matchup tables. Real calibration requires Windows, pywin32 and a
Vissim COM licence.

## Quick Example - Autonomous Vehicle

```python
import realtwin as rt

# Please refer to the official documentation for more details on RealTwin preparation before running the simulation

if __name__ == '__main__':

    # Step 1: Prepare/generate configuration file (in YAML format)
    rt.prepare_av_configs()
    CONFIG_FILE = "path-to-generated-config-file"

    # Step 2: Update the configuration file
    # Manually update the configuration file from User.

    # Step 3: initialize the SimAV object
    sim = rt.SimAV(input_config_file=CONFIG_FILE, verbose=True)

    # Step 4: Simulation generation
    sim.run_simulation()

```

## Call for Contributions

The realtwin project welcomes your expertise and enthusiasm!

Small improvements or fixes are always appreciated. If you run into any problems, find bugs, or think of useful improvements and enhancements, feel free to open an issue. If you add a feature or fix a bug yourself and want it considered for integration, feel free to open a pull request with the changes. Please provide a detailed description of what the pull request is doing and briefly list any significant changes made. If it's in regards to a specific issue, please include or link the issue number.

Writing code isn't the only way to contribute to realtwin. You can also:

- review pull requests
- help us stay on top of new and old issues
- develop tutorials, presentations, and other educational materials
- develop graphic design for our brand assets and promotional materials
- translate website content
- help with outreach and onboard new contributors
- write grant proposals and help with other fundraising efforts

For more information about the ways you can contribute to realtwin, visit our GitHub. If you' re unsure where to start or how your skills fit in, reach out! You can ask by opening a new issue or leaving a comment on a relevant issue that is already open on GitHub.

## Funding

This work is supported by the US Department of Energy, Vehicle Technologies Office, Energy Efficient Mobility Systems (EEMS) program, under project Real-Twin (EEMS114).

## Citation

To cite usage of Real-Twin, please use the folowing bibtex:

```bibtex

@article{xu2025automated,
  title        = {Developing An Automated Microscopic Traffic Simulation Scenario Generation Tool},
  author       = {Xu, Guanhao and Saroj, Abhilasha and Wang, Chieh (Ross) and Shao, Yunli},
  journal      = {Transportation Research Record},
  year         = {2025},
  doi          = {https://doi.org/10.1177/03611981251349433},
  publisher    = {SAGE for the National Academy of Sciences: Transportation Research Board},
}

@misc{ doecode_147051,
title = {Real-Twin},
author = {Wang, Chieh (Ross) and Xu, Guanhao and Saroj, Abhilasha and Luo, Xiangyong (Roy) and Yuan, Jinghui and Shao, Yunli},
doi = {10.11578/dc.20250602.3},
url = {https://doi.org/10.11578/dc.20250602.3},
howpublished = {[Computer Software] \url{https://doi.org/10.11578/dc.20250602.3}},
year = {2025},
month = {jun}
}

```

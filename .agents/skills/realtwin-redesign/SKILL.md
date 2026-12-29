---
name: realtwin-redesign
description: Plan, implement, review or validate RealTwin ConcreteScenario changes using the nine-phase v3 roadmap. Use for v1/v2 compatibility, schema or storage changes, RTDB and GMNS mappings, demand, signals, SUMO, Aimsun or Vissim replay, calibration revisions, or maintaining the redesign guidance.
---

# RealTwin ConcreteScenario redesign

Read [AGENTS.md](../../../AGENTS.md) and [the working proposal](../../../docs/redesign/ConcreteScenario_Redesign.md). Run commands from the repository root unless a replay example specifies a dataset directory.

## Interpret the request

- Use [section 12](../../../docs/redesign/ConcreteScenario_Redesign.md#12-recommended-implementation-roadmap) for phase numbers and acceptance criteria. The [13 original recommendations](../../../docs/redesign/ConcreteScenario_Redesign_Recommendations.txt) explain the reasoning. Their earlier directional labels remain in the archive. Use the working proposal for v3 names.
- Distinguish a phase from a document section. For example, **phase 5** adds SQLite and CSV support. **Section 5** maps the Python objects. Map an older stage request by the stated deliverable. If the number and requested outcome conflict, resolve that ambiguity before changing behavior.
- Inspect `SCHEMA_VERSION`, `TABLES`, `ConcreteScenario.load` and `save` and the relevant tests. The reviewed package saves v2. Check [the changelog](../../../CHANGELOG.md) and current diff for work already in progress. For a continuation request, follow [Where to resume](../../../docs/redesign/ConcreteScenario_Redesign.md#where-to-resume) and start at the first unverified acceptance check within the requested scope.
- For a plan or review, trace the affected records, identify compatibility risks and give testable recommendations. For implementation, reproduce the gap in a focused test before making a small change. For documentation, check links, numbered sections, field names and phase references against the source material and code.

## Locate the code

| Task | Starting points |
| --- | --- |
| File matching | `realtwin/func_lib/_c_abstract_scenario/` contains `rt_matchup_table_generation.py` and `rt_demand_generation.py`. Trace the reviewed inputs into `get_unified_scenario`. |
| Common rows | Under `realtwin/func_lib/_d_concrete_scenario/` inspect `_supply.py`, `_demand.py`, `_route.py` and `_trafficControl.py`. |
| Save, reload and validation | In the same folder inspect `_schema.py`, `_concreteScenario.py` including `_finish` and `validate`, and `_readme.py`. Check [RealTwinSUMO](../../../realtwin/rt_sumo/rt_sumo.py) for project entry points. |
| Simulator preparation | Under `realtwin/func_lib/_e_simulation/` inspect `_generate_simulation.py`, `_native.py`, `_sumo.py`, `_sumo_scenario.py` and `_scenario_readme.py`. Check `realtwin/rt_aimsun/unified.py` and `realtwin/rt_vissim/unified.py` for native input mappings. |

## Choose the requested phase

| Phase and design reference | How to check the change |
| --- | --- |
| [1. Schema and units](../../../docs/redesign/ConcreteScenario_Redesign.md#7-table-definitions-and-migration) | Trace a v2 field through `_schema.py`, `_concreteScenario.py` and its consumer. Record the row key, type, unit, null rule, v3 destination and reverse mapping. Check links, lanes, intervals and old file versions. |
| [2. Source mappings](../../../docs/redesign/ConcreteScenario_Redesign.md#supporting-information-inside-the-snapshot) | Trace a source key from the reviewed workbook or provider to the common row. Preserve dataset, site, revision and native key. Test a repeated code at two sites and a signed or escaped ID. Recover the legacy columns without rematching. |
| [3. Demand and calculated values](../../../docs/redesign/ConcreteScenario_Redesign.md#72-demand) | In `_demand.py` and `_route.py`, separate turning counts and entries from derived values. Check the same approach, class and interval before and after migration. Test missing values, zero totals, overrides, conflicting providers and multiple lane paths. |
| [4. Controllers and permissions](../../../docs/redesign/ConcreteScenario_Redesign.md#73-signal) | Trace `_trafficControl.py` through each affected exporter. Resolve controller and local plan numbers together. Check lane-specific rules, concurrent phase assignments, right-on-red without a green phase, detectors and program changes. Convert an offset once. |
| [5. SQLite and CSV](../../../docs/redesign/ConcreteScenario_Redesign.md#6-recommended-file-structure) | Test v1/v2 load and explicit v3 save to a new folder. Compare SQLite and CSV after relocation. Check foreign keys, checksums, rollback, optional assets, calculated values, README fields and user notes. Run the offline replay below. |
| [6. Direct RTDB import](../../../docs/redesign/ConcreteScenario_Redesign.md#9-direct-import-from-realtwin-database) | Check the [pinned SQL and API definitions](../../../docs/redesign/ConcreteScenario_Redesign.md#source-references) before writing a query. Select one network revision and time window using read-only access. Compare matched keys, counts and signal plans with the file path. Disconnect RTDB before replay. |
| [7. GMNS import and export](../../../docs/redesign/ConcreteScenario_Redesign.md#10-integration-risks-and-units) | Verify import and export using the same network. Map actual physical lanes, units, coordinates and controller relationships. Test a turn pocket and a non-contiguous set of lane pairs. Describe any information the exchange would lose. |
| [8. Calibration revisions](../../../docs/redesign/ConcreteScenario_Redesign.md#11-calibration-and-replay) | Record the baseline ID, original values, changed entries, ratios or signal times, and the reason. Reload the accepted revision and its parent separately. Compare observations and outputs for the same period. Keep driver settings with the run. |
| [9. Independent network assets](../../../docs/redesign/ConcreteScenario_Redesign.md#105-native-network-geometry) | Treat reconstruction as research. Compare generated road files with both originals using topology, lane paths, geometry, signals and matched native runs. Preserve the originals while equivalence is unproven. |

## Trace one record before checking totals

- Read travel direction as `node_id_from` to `node_id_to`, `link_id_from` to `link_id_to` and `lane_id_from` to `lane_id_to`. Resolve `lane_index_from` and `lane_index_to` on their respective roads. Use the [v2 migration tables](../../../docs/redesign/ConcreteScenario_Redesign.md#71-network) when reading old columns.
- Keep `mvmt_id` separate from `connection_id`. RTDB `network.movement.id` identifies a connection. Its `movement_id` can repeat. Match counts only to a unique logical turn. Sum observations before joining lane paths.
- Keep `phase_no_protected`, `phase_no_permitted` and `rtor_allowed` independent. An empty `connection_id` applies the rule to a whole turn. Verify that each lane-specific rule belongs to its turn. Report unrepresentable rules with controller, movement and interval.
- Record source date format, time zone, vehicle class, units, projection and lane convention. Use intervals that include the start and exclude the end. Preserve an unknown count separately from zero. Leave the observed fraction undefined at zero approach volume.

## Check compatibility and offline replay

1. Exercise `RealTwinSUMO.generate_concrete_scenario` with its default save and with `save=False` when relevant. Compare `save_concrete_scenario`, `load_concrete_scenario` and `ConcreteScenario.load` against the old fixtures. Verify that `Supply`, `Demand`, `Route.TurningRatio` and `TrafficControl` still expose the expected values and original input files are unchanged.
2. Copy the snapshot alone into a temporary project. Use a fresh instance and a separate output directory. Block raw workbook, `Traffic/`, `Control/` and database access. Use the [runnable replay example](../../../docs/redesign/ConcreteScenario_Redesign.md#91-proposed-api-and-existing-replay) for the saved one-hour study. The `from_database` block there is a proposal.
3. Check SUMO model files, the Aimsun job with `run_native=False` and Vissim adapter inputs against the same network, time window, entries, routes, phases, detectors and offsets. The native Aimsun and Vissim steps require their installed tools. Report actual runs separately from package generation.

## Run the relevant checks

Run these commands in a Python environment with the project and pytest installed. Check that `sumo`, `netconvert` and `jtrrouter` are on `PATH` for the SUMO checks.

Start with `datasets/example1`. For the 08:00–08:15 turn `12/-309/-295`, two possible exit lanes share one observation of two vehicles. A total of four exposes a duplicated join. Keep fixture values in tests.

```sh
python -m pytest -q -rs tests/test_func_sim/test_unified_scenario.py -k "example1_matched_tables or movement_control_combines or zero_counts_and_disabled_control"
```

For implementation regressions, run the full module including saved-scenario replay and the six corridor cases.

```sh
python -m pytest -q -rs tests/test_func_sim/test_unified_scenario.py
```

For each implementation phase, add cases for behavior beyond the current suite. The [six-corridor evidence](../../../docs/redesign/ConcreteScenario_Redesign.md#3-evidence-from-the-six-datasets) applies to the reviewed fixtures. Keep these values out of package logic.

## Leave a clear handoff

Record the phase and deliverable, the affected schema versions and files, the commands and datasets used, the results and any check still open. For before-and-after comparisons, include the interval, seed settings, observed values and changes in output. Distinguish local RTDB exports from live queries and offline checks from completed native runs. Update the proposal when a design decision changes and the changelog when behavior or guidance changes.

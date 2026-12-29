# RealTwin ConcreteScenario redesign

> A **ConcreteScenario** is a saved, validated snapshot of a road network, its traffic demand and its traffic controls for a specific area and time period. It contains enough information to prepare the same study in SUMO, Aimsun and Vissim without reopening the original data sources.

**Current behavior.** RealTwin saves schema v2 and reads v1 and v2. A saved scenario can already supply SUMO, Aimsun and Vissim. The SQLite format, direct database importer, GMNS adapters and full calibration from a saved snapshot are **v3 proposals**. The [reader and writer](../../realtwin/func_lib/_d_concrete_scenario/_concreteScenario.py) and [schema](../../realtwin/func_lib/_d_concrete_scenario/_schema.py) determine what works in this checkout.

**How to use this document.** Sections 1–13 follow the [original recommendations](ConcreteScenario_Redesign_Recommendations.txt) in order. This is the working design for future changes. It uses the later `_from` and `_to` convention for RealTwin fields. The archive preserves the earlier examples. For development, use the **nine phases in [section 12](#12-recommended-implementation-roadmap)**. A section number identifies a topic. A phase number identifies work.

| If you want to… | Read |
| --- | --- |
| Understand the problem | [1. Definition](#1-what-should-a-concretescenario-be) · [2. Current package](#2-review-of-the-current-concretescenario) · [3. Six corridors](#3-evidence-from-the-six-datasets) · [4. RTDB and GMNS](#4-roles-of-realtwin-database-and-gmns) |
| Change a file or field | [5. Python objects](#5-recommended-concretescenario-definition) · [6. Files](#6-recommended-file-structure) · [7. Fields](#7-table-definitions-and-migration) · [8. Relationships](#8-relationships-between-tables) |
| Build an importer or test a model | [9. Database import](#9-direct-import-from-realtwin-database) · [10. Integration checks](#10-integration-risks-and-units) · [11. Calibration](#11-calibration-and-replay) |
| Choose the next change | [12. Roadmap and acceptance checks](#12-recommended-implementation-roadmap) · [13. Design decisions](#13-design-decisions) |

<a name="1-one-scenario-from-two-input-paths"></a>

## 1. What should a ConcreteScenario be?

**Match once, reuse the same study.** The network says where vehicles can go. Demand says how many vehicles enter and turn. Signals say when movements may proceed. Metadata records the area, period, units and sources. A **movement** is one turn from one directed road to another. It links the count to the road network and to the signal rules.

![Two paths produce the same scenario, which supplies SUMO, Aimsun and Vissim.](figures/01-workflow.drawio.png)

**File path.** Today RealTwin prepares `MatchupTable.xlsx` from network connections. A reviewer saves the matches in `MatchupTable_updated.xlsx`. RealTwin reads the reviewed rows, referenced traffic observations and signal records, then resolves the network IDs. Keep this path for GRIDSMART, Synchro and other file-based sources.

**Proposed database path.** Select the study boundary, network revision, survey date, time zone, time interval and vehicle classes. Read the linked RTDB records in a consistent database snapshot. Resolve the active programs and preserve the source identifiers. This path bypasses the intermediate workbooks and UTDF files. A database-only build still needs compatible network assets or a verified way to generate them.

**Shared path.** Validate the same relationships and units for both inputs. Save the matched records and the required road files. The three exporters then read the saved scenario. Synchro currently supplies signal data during matching. GMNS is an exchange format that needs its own field mapping.

After a save, a copied scenario must work without `MatchupTable.xlsx`, `MatchupTable_updated.xlsx`, `Traffic/`, `Control/` or a live database connection. Keep simulation results and working copies outside the snapshot.

**Edit the diagrams** · Open [ConcreteScenario_Redesign.drawio](ConcreteScenario_Redesign.drawio) in draw.io or the VS Code draw.io extension. The seven tabs match the numbered filenames in `figures/`. Diagram numbers are independent of section and phase numbers. Each preview also contains the editable source for its page. Make shared changes in the multi-page file, then export that page with its diagram data included to refresh the matching preview.

## 2. Review of the current ConcreteScenario

The [v2 table registry](../../realtwin/func_lib/_d_concrete_scenario/_schema.py) lists **13 CSVs with 101 columns in total**. The six reviewed folders each contain 18 files. The paths below are relative to `output/ConcreteScenario/`.

| Location | Saved in v2 | Python owner or purpose |
| --- | --- | --- |
| Root | `README.md`, `scenario.json`, `validation_report.json` | Guide, manifest with units and asset checksums, validation findings |
| `Network/` | `node.csv`, `link.csv`, `lane.csv`, `movement.csv`, `lane_connection.csv` | `Supply` holds the matched network. |
| `Network/` | `source.net.xml`, `source.xodr` | `Supply.SumoNetwork` and `Supply.Network` preserve native geometry and connections. |
| `Demand/` | `observation.csv`, `approach_volume.csv`, `inflow.csv`, `turning_ratio.csv` | `Demand` holds the first three tables. `Route.TurningRatio` holds the last. |
| `Signal/` | `signal_plan.csv`, `phase.csv`, `movement_control.csv`, `detector.csv` | `TrafficControl` holds timings, permissions and detector data. |

Keep the reviewed matches, validation, asset checksums, field guide and support for old scenarios. Editing a total separately from its counts can leave two conflicting values. Reusing an intersection code across providers can assign a signal to the wrong turn. The proposed design gives each fact one place to live and keeps its source identifiable.

<a name="8-what-the-data-shows"></a>

## 3. Evidence from the six datasets

The table summarizes the saved v2 scenarios for 08:00–09:00. A multi-connection turn has more than one allowed lane pair. Each count record covers a movement and an interval.

| Corridor | Movements | Lane connections | Multi-connection turns | Count records |
| --- | ---: | ---: | ---: | ---: |
| [Atlanta](../../datasets/rt_atlanta_northside_dr/output/ConcreteScenario/README.md) | 439 | 581 | 106 | 1,056 |
| [Chattanooga](../../datasets/rt_chattanooga_mlk/output/ConcreteScenario/README.md) | 279 | 311 | 29 | 584 |
| [Chicago](../../datasets/rt_chicago_roosevelt/output/ConcreteScenario/README.md) | 162 | 218 | 38 | 416 |
| [Nashville](../../datasets/rt_nashville_murfreesboro_pike/output/ConcreteScenario/README.md) | 249 | 303 | 48 | 780 |
| [Phoenix](../../datasets/rt_phoenix/output/ConcreteScenario/README.md) | 764 | 933 | 126 | 768 |
| [UC Irvine](../../datasets/rt_university_california_irvine/output/ConcreteScenario/README.md) | 836 | 1,018 | 153 | 1,864 |
| **Total** | **2,729** | **3,364** | **500** | **5,468** |

- **Count once per movement.** Summing observed counts gives 214,056 turn events. Repeating counts across all matching lane pairs yields 436,536. Neither total represents distinct vehicles entering the study areas.
- **Calculate derived quantities.** A temporary in-memory SQLite check reproduced 1,524 approach totals and 5,468 observed turning ratios, preserving undefined ratios for 69 zero-volume approach intervals. It also reproduced the [example1](../../datasets/example1/) results. Previously calibrated ratios require separate overrides during migration.
- **Keep boundary estimates.** The six saved folders contain 588 entry-flow interval records flagged for calibration.
- **Use the existing demand relationship.** All 5,468 observations matched the six corresponding DBMS repository `traffic_counts.csv` exports by signed link pair, date, interval and count. The exports used one vehicle category. This comparison used local files. Live PostgreSQL, multiple vehicle classes and native simulation equivalence still require separate validation.

Use these values as regression examples for these saved inputs. A new source may have different totals, time windows and lane arrangements. Never put fixture IDs or counts in package logic.

## 4. Roles of RealTwin Database and GMNS

| System | Responsibility | What goes into this study |
| --- | --- | --- |
| RealTwin Database (RTDB) | Store network revisions, observations, source identities, controller configuration and schedules across studies. | Select a consistent area, period, vehicle classes and active programs. Retain keys needed to trace each row back to its source. |
| General Modeling Network Specification (GMNS) | Define exchange terminology and conventions for roads, lanes, movements and signals. | Translate official fields, lane numbers, units and relationships at import and export. Report any detail that cannot be represented. |
| ConcreteScenario | Freeze the selected records and geometry so the same study can be prepared again. | Include the relevant plans and measurements. Leave unrelated schedules, cabinet history and other study areas in RTDB. |

Both import paths must produce the same internal field names and pass the same [relationship checks](#8-relationships-between-tables). A RealTwin SQLite file needs a mapping step for GMNS exchange. Synchro remains an input for matching. A future Synchro exporter would be separate work.

## 5. Recommended ConcreteScenario definition

Keep the four public components small. Store **five network tables, two demand tables and four signal tables**. Metadata, source mappings, validation results and calculated views are additional supporting information.

| Current access to preserve | Proposed access | How the value is supplied |
| --- | --- | --- |
| Manifest, location and validation report | `Metadata` | Study identity, time, projection, source information and checks |
| `Supply.Node`, `Supply.Link`, `Supply.Lane` | `Network.Node`, `Network.Link`, `Network.Lane` | `node`, `link`, `lane` |
| `Supply.Movement`, `Supply.LaneConnection` | `Network.Movement`, `Network.LaneConnection` | `movement`, `lane_connection` |
| `Demand.Observation`, `Demand.Inflow` | `Demand.TurningFlow`, `Demand.EntryFlow` | `turning_flow`, `entry_flow` |
| `Demand.ApproachVolume`, `Route.TurningRatio` | `Demand.ApproachVolume`, `Demand.TurningRatio` | Calculated views with explicit overrides applied for simulation |
| `TrafficControl.SignalPlan`, `TrafficControl.Phase` | `Signal.TimingPlan`, `Signal.TimingPhase` | `timing_plan`, `timing_phase` |
| `TrafficControl.MovementControl`, `TrafficControl.Detector` | `Signal.MovementControl`, `Signal.Detector` | `movement_control`, `detector` |
| `Behavior` and simulator settings | Run configuration | Keep driver parameters, simulation step and seed with the run. |

Use compatibility accessors over the same data. Preserve the legacy columns, working asset paths and existing entry points, including [RealTwinSUMO](../../realtwin/rt_sumo/rt_sumo.py) generation with `save=False`, `save_concrete_scenario`, `load_concrete_scenario`, `ConcreteScenario.load` and `SimPrep`. Load old folders without writing to them. An upgrade saves a new revision to a separate directory.

### Supporting information inside the snapshot

| Record | What to keep |
| --- | --- |
| Scenario | `scenario_id`, `schema_version`, `network_name`, study boundary, network revision, survey date, `time_from`, `time_to`, time zone, units, coordinate reference system, source projection and offset, signal settings and optional parent revision. |
| Source mapping | Scope the original key by `source_system`, `source_dataset`, network revision and intersection or controller context. Map it to `entity_type` and `entity_id` in this scenario. Keep the original text, including punctuation and leading zeros. |
| Assets and validation | Relative paths, checksums, row counts, unresolved references, coverage gaps, conversion assumptions and validation status. |

For example, node `12` in `example1` corresponds to Synchro site `4`. A provider's `NBR` turn code can occur at many intersections. Keep both the site and dataset with that code. Use `entity_id` for the scenario's local object key and `source_key` for the provider's original identifier. These clarify the archive's mapping example, where `scenario_id` meant the local object. Reserve `Metadata.scenario_id` for the whole snapshot. A `turning_flow.source_id` should identify its source mapping so the original measurement can be traced.

<a name="2-what-to-save"></a>

## 6. Recommended file structure

![The 18 current files become four files in the proposed default layout.](figures/02-storage.drawio.png)

The six reviewed folders each contain 13 CSVs, two JSONs, a README and two road files. The proposed default reduces **18 files to 4**. It keeps the road files because the present exporters still depend on them.

| Proposed file | Purpose and consumer |
| --- | --- |
| `README.md` | Explain the study, units, file roles, table fields, validation findings, one worked turn and replay steps. Preserve user notes when regenerating the guide. |
| `scenario.sqlite` | Store 11 transportation tables, scenario metadata, source mappings and validation results. Provide calculated values through views. RealTwin reads this file for all three exporters. |
| `Assets/source.net.xml` | SUMO uses the network and existing signal programs. Aimsun also reads lane connections outside the matched turns. |
| `Assets/source.xodr` | Aimsun and Vissim import the OpenDRIVE geometry. Keep a separate elevation file only when the source supplies one that the user wants to preserve. |

The [current save and load implementation](../../realtwin/func_lib/_d_concrete_scenario/_concreteScenario.py) already bundles assets and checks their contents. Preserve that guarantee. Store the relative paths and checksums inside the snapshot, verify them on load and leave simulator working copies outside the folder. If the required OpenDRIVE file is missing, report which exports are unavailable.

| Storage choice | Typical files | When to use it | Trade-off |
| --- | ---: | --- | --- |
| Current v2 | 18 | Existing saved projects | Several files hold related or calculated values. |
| Proposed CSV save or export | 15 | Spreadsheet review and readable Git changes | Eleven data CSVs, a JSON manifest with supporting information, a README and two assets must travel together. |
| Proposed SQLite default | 4 | Sharing, validation and database exchange | Excel users need a CSV export. Git cannot show individual rows in a binary database. |

**SQLite is the proposed default.** Use Python's `sqlite3` to write all database rows for a revision in one transaction with foreign keys enabled. Stage the assets beside the database and verify their checksums before publishing the folder. An interrupted save must leave the last usable revision intact.

**CSV remains an option.** A complete CSV save uses the same 11 table names as [section 7](#7-table-definitions-and-migration), each with a `.csv` suffix under `Network/`, `Demand/` or `Signal/`. Use `scenario.json` for metadata, mappings, checksums and validation results. Include `README.md` and the two files under `Assets/`. A single CSV exported for inspection is only a report. Treat reviewed edits as a new revision after validation.

The GMNS project also publishes [optional SQLite templates](https://zephyr-data-specs.github.io/GMNS/changelog/).

## 7. Table definitions and migration

These are **proposed v3 names**. Use `snake_case` for the shared schema. Read old column names in the versioned loader and translate external names in the relevant adapter. Preserve source values when a conversion changes their meaning or precision. The tables below describe the fields and their meaning. Finalize SQL types, constraints and nullability in phase 1.

[7.1 Network](#71-network) · [7.2 Demand](#72-demand) · [7.3 Signal](#73-signal) · [RTDB field mapping](#92-database-mapping) · [GMNS direction mapping](#101-source-identities-and-direction)

<a name="4-network-and-direction"></a>

### 7.1 Network

#### Use one rule for every directional pair

**Read each pair in the order a vehicle travels.** A link starts at one node and ends at another. At a junction, the vehicle leaves one link and enters the next. The same logic applies to the lanes.

| Relationship | From | To | Meaning |
| --- | --- | --- | --- |
| Endpoints of a road link | `node_id_from` | `node_id_to` | Start and end nodes of this directed link |
| Roads joined by a movement | `link_id_from` | `link_id_to` | Link used to enter the junction and link used to leave it |
| Exact path through a junction | `lane_id_from` | `lane_id_to` | Lane before and lane after the turn |
| Lane positions in an RTDB exchange | `lane_index_from` | `lane_index_to` | Lane positions within the respective links |
| Optional shapes in a joined view | `link_geometry_from` | `link_geometry_to` | Geometries of the two directed links, exposed only for exchange |

Use `node_id` for the intersection where a turn happens and `link_id` for the road containing a lane. These fields identify a single object. Apply paired suffixes only when a relationship has two ends. Use the same convention for future origin and destination pairs such as `zone_id_from` and `zone_id_to`.

Translate external field names at the import and export boundary. The proposal retains the official GMNS names in a GMNS exchange and the existing column names when reading old scenarios.

#### Five network tables

| Table | One row represents | Proposed fields | RTDB source |
| --- | --- | --- | --- |
| `node` | An intersection or road endpoint | `node_id`, `node_name`, `node_type`, `x_coord`, `y_coord`, `z_coord`, `ctrl_type` | `network.node` and controller information |
| `link` | A road segment in one direction | `link_id`, `node_id_from`, `node_id_to`, `name`, `facility_type`, `length`, `free_speed`, `speed_limit`, `lanes`, `capacity`, `grade`, `directed`, `geometry` | `network.link`, including `link_name`, `link_type`, `num_lanes`, `grade_percent` and `geom` |
| `lane` | One lane on a link | `lane_id`, `link_id`, `lane_index`, `lane_type`, `width`, `speed_limit`, `length`, `allowed_uses`, `disallowed_uses`, `geometry` | `network.lane` plus source geometry and vehicle restrictions |
| `movement` | A logical turn or crossing | `mvmt_id`, `node_id`, `link_id_from`, `link_id_to`, `type`, `mvmt_code`, `bearing`, `need_calibration` | Group validated `network.movement` rows by junction and directed link pair |
| `lane_connection` | One permitted lane-to-lane path | `connection_id`, `mvmt_id`, `lane_id_from`, `lane_id_to`, optional `controller_id` and `source_connection_index` | One `network.movement` row, resolving each lane from the link and its lane index |

These definitions follow the concepts in the GMNS [node](https://zephyr-data-specs.github.io/GMNS/spec/node/), [link](https://zephyr-data-specs.github.io/GMNS/spec/link/), [lane](https://zephyr-data-specs.github.io/GMNS/spec/lane/) and [movement](https://zephyr-data-specs.github.io/GMNS/spec/movement/) tables. Exact lane pairs preserve paths that a continuous range of lane numbers could misrepresent. A blank or ambiguous lane reference should trigger a review before a lane-dependent export.

Use `source_connection_index` to retain the original SUMO link index when present. It only has meaning with its source signal. Preserve that context in the source mapping. A connection can exist without a traffic signal.

#### A worked movement from example1

![A left turn from link -309 to link -295 has two possible lane paths but one observed count.](figures/04-movement.drawio.png)

At junction `12`, two vehicles turned left between 08:00 and 08:15. The matched network allows two paths from lane `-309_1`. The counts do not show how the two drivers split between those exits.

| mvmt_id | link_id_from | link_id_to | lane_id_from | lane_id_to |
| --- | --- | --- | --- | --- |
| `12/-309/-295` | `-309` | `-295` | `-309_1` | `-295_0` |
| `12/-309/-295` | `-309` | `-295` | `-309_1` | `-295_1` |

This is a joined view for inspection. Save **one movement, two lane connections and one observation**. A query that joins observations to both lane connections before adding the counts would incorrectly report four vehicles.

#### Resolve identifiers without losing the original data

1. Preserve signed IDs, punctuation, leading zeros and source UUIDs as text. Map each source key into a stable scenario ID. Retain the old escaped `MovementID` values when upgrading a v2 scenario.
2. Use `network.movement.id` to identify one RTDB connection. The Chicago export contains 457 different row IDs and only 25 distinct source `movement_id` values. A source movement number can repeat across different road pairs.
3. Check that the incoming link ends at the movement node and the outgoing link begins there. Check that each lane belongs to the correct link. Preserve each lane pair independently.
4. Resolve a count from its link pair only when the network context identifies a unique turn. If multiple logical turns share the same pair, require an explicit source match. Report the affected rows instead of guessing.

#### Upgrade the existing directional fields

| Current v2 table | Existing fields | Proposed fields |
| --- | --- | --- |
| `Network/link.csv` | `FromNodeID`, `ToNodeID` | `node_id_from`, `node_id_to` |
| `Network/movement.csv` | `JunctionID`, `FromLinkID`, `ToLinkID` | `node_id`, `link_id_from`, `link_id_to` |
| `Network/lane_connection.csv` | `FromLaneID`, `ToLaneID` | `lane_id_from`, `lane_id_to` |
| `Network/lane.csv` | `LaneIndex` | `lane_index`. Resolve `lane_index_from` and `lane_index_to` by joining through the two lane IDs. |
| `Demand/approach_volume.csv` | `JunctionID`, `FromLinkID` | `node_id`, `link_id_from` in the calculated view |

#### Other network fields to carry forward

| v2 table | Fields and destination in v3 |
| --- | --- |
| `node` | `NodeID` → `node_id`, `X`, `Y`, `Z` → `x_coord`, `y_coord`, `z_coord`, `NodeType` → `node_type`. Retain the source projection. |
| `link` | `LinkID` → `link_id`, `Length` → `length`, `SpeedLimit` → `speed_limit`, `NumberOfLanes` → `lanes`, `Geometry` → `geometry`. Only populate `free_speed` from a verified source. |
| `lane` | `LaneID` → `lane_id`, `LinkID` → `link_id`, `Width` → `width`. Carry `Length`, `SpeedLimit` and `Geometry` as for links. Map `AllowedVehicles` and `DisallowedVehicles` to `allowed_uses` and `disallowed_uses`. |
| `movement` | `MovementID` → `mvmt_id`, `Turn` → `type`, `Bearing` → `bearing`, `NeedCalibration` → `need_calibration`. Preserve `Numbering` as the legacy direction code. Keep the original provider codes even when a verified common `mvmt_code` exists. |
| `lane_connection` | Resolve `MovementID` to `mvmt_id`. Retain `TLSID` and `LinkIndex` as the native signal and state index. Map the controller explicitly and assign a stable `connection_id` to each path. |

Move these provider fields off the common movement row. Preserve each association in the [source mapping](#supporting-information-inside-the-snapshot) so an existing script can recover its original columns.

| Source | v2 fields to retain |
| --- | --- |
| OpenDRIVE | `FromRoadID_OpenDrive`, `ToRoadID_OpenDrive` |
| GRIDSMART | `File_GridSmart`, `Date_GridSmart`, `IntersectionName_GridSmart`, `Turn_GridSmart` |
| Synchro | `File_Synchro`, `IntersectionID_Synchro`, `Turn_Synchro` |

<a name="5-demand-and-counts"></a>

### 7.2 Demand

![Four measured turns form an approach total of nine vehicles. Turning fractions and entry flows feed the exporters.](figures/05-demand.drawio.png)

#### Two saved tables

| Table | What to store | Source and uniqueness |
| --- | --- | --- |
| `turning_flow` | `turning_flow_id`, `mvmt_id`, `veh_type`, `veh_count`, `time_from`, `time_to`, `source_id`, optional `turn_ratio_override` | Read `demand.turning_flow` by `link_id_from` and `link_id_to`. Keep one selected observation per movement, vehicle class and interval. |
| `entry_flow` | `entry_link_id`, `veh_type`, `veh_count`, `time_from`, `time_to`, `source_type`, `need_calibration`, optional `calibrated_count` | One boundary link, vehicle class and interval. Record whether the starting volume was measured, derived, estimated or missing. |

When several providers measure the same turn, keep their provenance and apply an explicit selection rule before calculating totals. Adding duplicate provider records would inflate the traffic demand. Keep aggregate vehicle counts distinct from overlapping vehicle-class records.

An entry link may be several intersections away from a sensor. Follow the network to the first observed approach on each relevant branch. Avoid counting farther downstream measurements twice. Save the result because calibration can change it independently from the measured turns.

#### Three calculated values

| Output | Calculation | Boundary condition |
| --- | --- | --- |
| `approach_volume` | Sum measured turning counts by `node_id`, `link_id_from`, vehicle class and interval. | An observed zero is valid. Flag incomplete coverage. |
| `turning_ratio` | Divide a turn count by its approach total. | Leave the observed fraction undefined when the total is zero. |
| Hourly entry rate | Multiply the selected entry count by 3,600 and divide by the duration in seconds. | Reject empty, reversed or overlapping intervals for the same series. |

For `example1`, junction `12` on July 11, 2023, 08:00–08:15, the incoming link is `-309`.

| Turn | link_id_to | Observed vehicles | Observed fraction |
| --- | --- | ---: | ---: |
| Right | `-293` | 5 | 55.56% |
| Through | `-296` | 2 | 22.22% |
| Left | `-295` | 2 | 22.22% |
| U-turn | `-294` | 0 | 0.00% |
| **Approach** | | **9** | **100.00%** |

A missing count, an observed zero and a calibrated zero have different meanings. An unmeasured turn can carry an explicit override while the observation remains unknown. Keep that turn out of the measured totals.

The current [traffic matching code](../../realtwin/func_lib/_d_concrete_scenario/_demand.py) computes these totals. [Vissim](../../realtwin/rt_vissim/unified.py) still needs approach volumes for route weights, so keep the calculated view available to the exporter.

#### Migrate v2 demand without losing observations

| v2 table | Proposed handling |
| --- | --- |
| `observation` | Resolve `MovementID` to `mvmt_id`. `Count` supplies `veh_count`. Preserve `IntersectionName`, `TurnCode` and `Date` with the source record. Combine the survey date with `IntervalStart` and `IntervalEnd` in seconds after midnight. Record the source time zone and vehicle class or explicitly mark them unresolved. |
| `approach_volume` | Recompute `ApproachCount` and compare it to the saved value for each approach and interval. Report mismatches before replacing stored totals with a view. |
| `turning_ratio` | Compare `TurnRatio` to the calculated fraction for `MovementID` and the interval. Retain documented adjustments as `turn_ratio_override`. Keep `NeedCalibration` in review information. A difference alone cannot establish that someone calibrated the ratio. Preserve and flag unexplained differences. |
| `inflow` | Map `EntryLinkID`, `EntryCount` and `NeedCalibration` to `entry_link_id`, `veh_count` and `need_calibration`. Keep `IntersectionName` with the source. Recalculate `FlowRate` for the selected count and check against the legacy rate. A flagged initial zero may represent an unknown entry. |

The time conversion applies to every v2 demand table. Use an explicit source date format. For example, Chicago stores March 11, 2025 as `03112025`. Chattanooga stores October 29, 2024 as `10292024`. The `example1` source uses `7/11/2023` for July 11, 2023. Resolve ambiguous dates from study context before combining records.

For simulation, prefer a supplied `calibrated_count` over the entry baseline and a supplied `turn_ratio_override` over the observed fraction. Check presence explicitly so a zero override takes effect. A complete set of effective fractions must lie in [0, 1] and sum to one within a documented tolerance when routing traffic. If observations give no usable split, report the missing coverage and any exporter fallback. For a 15-minute interval, 100 vehicles correspond to 400 vehicles per hour.

Future studies may add `Demand.OriginDestination` or `Demand.VehicleTrip` from RTDB. Create these tables only for studies that supply those data.

<a name="6-signals-and-operating-plans"></a>

### 7.3 Signal

![A schedule selects a pattern. Controller-local references supply timings, sequence, splits and detectors.](figures/06-signals.drawio.png)

A **controller** operates a traffic light. A **plan** says how it operates during a particular period. A **phase** is a timed part of the plan that allows selected movements to proceed. A **movement rule** identifies which phase serves a particular turn and whether the driver must yield.

#### Four signal tables

| Table | One row represents | Proposed fields |
| --- | --- | --- |
| `timing_plan` | One controller program active during one interval | `timing_plan_id`, `controller_id`, `node_id`, `pattern_no`, `control_type`, `cycle_length`, `offset`, `offset_reference`, `time_from`, `time_to` |
| `timing_phase` | One numbered phase within a plan | `timing_phase_id`, `timing_plan_id`, `signal_phase_num`, `ring`, `barrier`, `position`, `min_green`, `max_green`, `yellow`, `red_clear`, `extension`, `min_gap`, `time_before_reduce`, `time_to_reduce`, `recall`, `inhibit_max`, `split_time`, `coordinated_phase` |
| `movement_control` | A rule for a turn or an individual lane connection | `controller_id`, `mvmt_id`, optional `connection_id`, `phase_no_protected`, `phase_no_permitted`, `rtor_allowed` |
| `detector` | A sensor and its call settings for the applicable program | `detector_id`, `controller_id`, `detector_no`, `veh_detector_plan`, optional `mvmt_id`, `link_id`, `start_lane`, `end_lane`, `call_phase`, `length`, `position`, `delay`, `extend` |

#### Migrate v2 controls

| v2 table | Proposed handling |
| --- | --- |
| `signal_plan` | Preserve `SignalID` and `IntersectionID_Synchro` as source IDs, map `JunctionID` to `node_id` and resolve the controller separately. Map `ControlType`, `CycleLength` and `Offset` to `control_type`, `cycle_length` and `offset`. Keep both `ReferencePhase` and `ReferencedTo` when resolving `offset_reference`. Include the active interval in the plan identity. |
| `phase` | Resolve `SignalID` to the active plan. `PhaseID` becomes `signal_phase_num` within that plan. Keep `Ring`, `Barrier` and `Position` as sequence information. Convert `MinGreen`, `MaxGreen`, `Yellow`, `AllRed`, `VehExt` and `MinGap` to `min_green`, `max_green`, `yellow`, `red_clear`, `extension` and `min_gap`. Preserve `Recall`, `InhibitMax`, `TimeBeforeReduce` and `TimeToReduce`. |
| `movement_control` | Resolve `SignalID` and `MovementID`. Keep all three v2 permission fields unchanged. For v1, reuse [the legacy permission reader](../../realtwin/func_lib/_d_concrete_scenario/_trafficControl.py) before mapping to v3. |
| `detector` | Preserve `DetectorID`. Resolve `SignalID`, `MovementID` and `PhaseID` to the controller, movement and call phase. Keep `Length` and `Position` in metres. Detector position measures distance back from the stop line. Phase position describes order in a sequence. |

#### What a movement rule means

| controller_id | mvmt_id | connection_id | phase_no_protected | phase_no_permitted | rtor_allowed |
| --- | --- | --- | ---: | ---: | ---: |
| `12` | `12/-309/-293` | | 1 | 8 | 1 |

In this v2 example, `SignalID` follows junction `12`. The table shows the proposed v3 representation. A driver has priority in phase 1, must yield in phase 8 and may turn right on red after stopping and yielding. A blank `connection_id` applies the rule to the whole turn. If permissions vary across lanes, use explicit connection rows. Reject conflicting whole-turn and lane-specific rules.

Keep `rtor_allowed` independent. Nashville has a right turn with no green phase assignment. Preserve additional rows when a movement has several phases of one kind. Verify each exporter's limits before writing a model. The current Vissim adapter accepts at most one protected and one permitted group per movement.

Produce [GMNS signal phase relationships](https://zephyr-data-specs.github.io/GMNS/spec/signal_phase_mvmt/) as an export view. Map the associated [controller](https://zephyr-data-specs.github.io/GMNS/spec/signal_controller/), [timing plan](https://zephyr-data-specs.github.io/GMNS/spec/signal_timing_plan/) and phase identifiers explicitly. Report permissions that cannot be represented losslessly, such as a right-on-red-only rule with no associated phase.

<a name="3-how-the-tables-fit-together"></a>

## 8. Relationships between tables

![Eleven related transportation tables with movement and lane connection as separate records.](figures/03-tables.drawio.png)

A **primary key** identifies one row. A **foreign key** points to a row in another table. For example, `turning_flow.mvmt_id` points to `movement.mvmt_id`. Several observations can refer to the same turn at different times.

| Start with | Follow these references | Check before saving or exporting |
| --- | --- | --- |
| A directed link | `link.node_id_from` and `link.node_id_to` → `node.node_id`. `lane.link_id` → `link.link_id`. | Both ends exist. Within a link, each lane index identifies one lane under the declared convention. |
| A turn | `movement.node_id` → `node`. `link_id_from` and `link_id_to` → `link`. | The links meet at the named junction in travel order. A turn can have several lane paths. |
| A lane path | `lane_connection.mvmt_id` → `movement`. `lane_id_from` and `lane_id_to` → `lane`. | The two lanes belong to the corresponding links of that turn. Keep exact pairs even when there are gaps in the lane numbers. |
| A count or entry | `turning_flow.mvmt_id` → `movement`. `entry_flow.entry_link_id` → `link`. | Select a single observation per turn, class and interval. Sum at the movement level before joining lane paths. Preserve a separate boundary entry series. |
| An operating plan | `timing_plan.node_id` → `node`. `timing_phase.timing_plan_id` → `timing_plan`. | Resolve one applicable plan per controller and instant. A phase number is local to its plan. |
| A permission or detector | `movement_control.mvmt_id` → `movement`. Optional `connection_id` → `lane_connection`. Resolve detector calls against their active controller program. | A specific connection belongs to the stated turn. Each phase exists in the applicable plan. Check detector link and lane coverage where known. |

Use the checks in both importers and after loading a copy. A useful error identifies the table, affected key, time period and source record, then explains which relationship needs review.

## 9. Direct import from RealTwin Database

**Proposed path.** Select the network revision, area, date, time zone, interval and vehicle classes in one consistent read. Read only the relevant network, counts and active plans. Build the same tables as the file path, validate them, package compatible assets and close the connection. A database user should be able to skip intermediate Excel, GRIDSMART and Synchro UTDF files.

### 9.1 Proposed API and existing replay

The following is **pseudocode for phase 6**. `ConcreteScenario.from_database` is not available in v2. The caller would supply a read-only connection, a defined study area, source time zone, vehicle selection and matching road assets. The final signature remains open.

```python
import realtwin as rt

scenario = rt.ConcreteScenario.from_database(
    connection=db_connection,
    study_area=study_area,
    date="2025-03-11",
    start_time="08:00:00",
    end_time="09:00:00",
)
scenario.validate()
scenario.save("output/ConcreteScenario")
```

**Existing Python entry points.** With a saved v2 folder and a complete 08:00–09:00 study, run from the dataset directory. Use a fresh output directory for each run. The example prepares a SUMO scenario and an offline Aimsun import job.

```python
import realtwin as rt

scenario = rt.ConcreteScenario.load("output/ConcreteScenario", output_dir="output/replay")
scenario.validate()
prep = rt.SimPrep()
prep.create_sumo_sim(scenario, start_time=28800, end_time=32400)
prep.create_aimsun_sim(scenario, start_time=28800, end_time=32400, run_native=False)
```

Where native tools are available, `prep.create_aimsun_sim(scenario, start_time=28800, end_time=32400)` requests native Aimsun generation and `prep.create_vissim_sim(scenario, start_time=28800, end_time=32400)` requests Vissim generation through COM. Verify model creation and simulation completion separately. For other studies, use the actual saved intervals.

### 9.2 Database mapping

| RTDB source | Scenario target | Resolution rule |
| --- | --- | --- |
| `network.node` | `node` | Map `node_id`, `node_type`, `lon`, `lat` and the source coordinate system. Derive `ctrl_type` from verified control information. |
| `network.link` | `link` | Retain the directed endpoints. Map `link_name`, `link_type`, `num_lanes`, `grade_percent` and `geom` to `name`, `facility_type`, `lanes`, `grade` and `geometry` with explicit units. Check `length`, `capacity` and `free_speed`. |
| `network.lane` | `lane` | Resolve the parent link and lane order. Verify what `speed` means before mapping it to `speed_limit`. Preserve restrictions and geometry. |
| `network.movement` | `movement`, `lane_connection`, `movement_control` | Resolve the turn by node, ordered link pair and `turn_type`. Keep each source row ID and exact lane pair. Copy the protected, permitted and right-on-red fields at their actual scope. |
| `demand.turning_flow` | `turning_flow` | Preserve `id` through the source mapping. Resolve a unique movement from the two links. Select `veh_type`, `veh_count`, `time_from` and `time_to`. |
| Study boundary and counts | `entry_flow` | Use a measured boundary count if available, otherwise derive or estimate it and record the method. Flag missing coverage. |
| `signal.controller`, `signal.schedule`, `signal.day_plan`, `signal.action`, `signal.pattern` | `timing_plan` | Resolve controller, node, active interval and pattern. Map `cycle_time` to `cycle_length` and `offset_time` to `offset` with its reference. |
| `signal.phase_plan`, `signal.sequence`, `signal.split` | `timing_phase` | Resolve the green settings and recall flags, phase order, `split_time` and coordination. Retain the original plan numbers. |
| `signal.veh_detector` and verified geometry | `detector` | Preserve the detector identity and plan, call phase, delay and extension. Resolve its physical position and lanes separately. |

### 9.3 Resolve the active signal program

1. Match `signal.controller.node_id` to the scenario intersection. Preserve the controller ID separately. In `example1`, network junction `12` corresponds to Synchro site `4`. Source numbers can differ even when they refer to the same physical location.
2. Use `signal.schedule`, `signal.day_plan` and `signal.action` to select the active `signal.pattern`. Split a study window at any program change. Reject ambiguous selections or unsupported switching instead of silently using the first pattern.
3. Match every local plan number **together with `controller_id`**. Join `phase_plan_no` to `signal.phase_plan`, `sequence_no` to `signal.sequence` and `split_no` to `signal.split`. Match phase rows by `phase_no`. A split number identifies a group. The actual duration is `split_time` in seconds.
4. Select the applicable minimum and maximum greens, ring order and coordination reference. Record which minimum and maximum settings were used. Map `extension_seconds` and `min_gap_seconds` to `extension` and `min_gap`. Keep yellow and red clearance separate. Preserve the original offset and reference event so each exporter converts it exactly once. A [GMNS timing phase](https://zephyr-data-specs.github.io/GMNS/spec/signal_timing_phase/) can expose their sum as clearance.
5. Read permissions from `network.movement`. Match detectors by controller, detector plan and detector number. RTDB controller settings alone cannot reconstruct every sensor's position, length and lane coverage. Retain verified geometry from the source, or flag what is missing.

Keep phase numbers scoped to the controller and active plan. Check each assignment against each applicable plan. If the source varies permission by program, preserve the program scope in a separate revision or add a plan-specific relationship before accepting the data. An exporter must report unsupported overlaps, pedestrian settings or phase assignments.

A future importer should use parameterized, read-only queries. Keep credentials outside the scenario. Compare both input paths using the same study, inspect unresolved rows individually and disconnect RTDB before replay.

## 10. Integration risks and units

### 10.1 Source identities and direction

Map RTDB UUIDs, signed SUMO IDs, Synchro site numbers and exported row IDs explicitly. Match within the same study and network revision. A source sequence number or a repeated turn code alone cannot identify a movement. Keep the following translations at the data boundary.

| RealTwin v3 | GMNS or original recommendation | Handling |
| --- | --- | --- |
| `node_id_from`, `node_id_to` | GMNS `from_node_id`, `to_node_id` | Preserve the start and end of the directed link. |
| `link_id_from`, `link_id_to` | GMNS `ib_link_id`, `ob_link_id` | Preserve the incoming and outgoing roads at the same junction. |
| `lane_id_from`, `lane_id_to` | Archive `ib_lane_id`, `ob_lane_id` | Retain exact lane pairs. Export ranges only when they describe exactly the same paths. |
| `lane_index_from`, `lane_index_to` | RTDB lane positions on each link | Resolve through the corresponding link and verified lane order. Convert to GMNS `lane_num` by physical position. |
| `node_name`, `ctrl_type` | GMNS `name`, `ctrl_type` | Keep a display name distinct from the stable identifier. |

### 10.2 Units, coordinates and lanes

| Quantity | Common representation | Check |
| --- | --- | --- |
| Length, speed and duration | Metres, metres per second and seconds | Verify ingestion units first. Divide a confirmed km/h speed by 3.6. Keep the speed limit separate from free-flow speed. |
| Counts, rates and fractions | Vehicles per interval, vehicles per hour and a fraction from 0 to 1 | Treat a percentage as display text. Verify whether the provider reports a count or a rate. |
| Coordinates and bearing | WGS84 longitude and latitude for geographic exchange, degrees clockwise from north for bearings | Keep the source coordinate system, SUMO projection and offset. Transform local coordinates before writing geographic values. Report unknown transformations. |
| Lane position | Explicit source convention and physical lane order | SUMO index zero is on the right in the reviewed data. Check through lanes and turn pockets separately. |

The Chicago export and SUMO records share numeric speeds such as `27.78` even though RTDB documentation mentions km/h. The RTDB lane comments and import code also differ. Confirm both conventions with the source before conversion. For a simple three-lane through road, left to right may map SUMO indexes `2, 1, 0` to GMNS numbers `1, 2, 3`. Do not generalize that shortcut to turn pockets. Declare units in the [GMNS configuration](https://zephyr-data-specs.github.io/GMNS/spec/config/).

### 10.3 Demand timestamps

Use dated intervals with an explicit time zone. Include the start and exclude the end. RTDB SQL defines `time_from` and `time_to`. The reviewed Django `TurningFlow` model omits both and exposes `veh_count` as `flow`. Start with a read-only query or view that includes the timestamps. Reject an unresolved time window or overlapping observations for the same series.

### 10.4 Controller relationships

Keep `node_id`, `controller_id`, `pattern_no`, `phase_plan_no`, `sequence_no` and `split_no` distinct. Verify every local reference against its controller and active interval as described in [section 9.3](#93-resolve-the-active-signal-program). Flag unsupported switching, overlaps, pedestrian settings or detector layouts before preparing an affected model.

### 10.5 Native network geometry

The common tables do not yet reproduce all geometry and connections. Preserve both native files with the correct revision. SUMO reads `source.net.xml`. Aimsun uses `source.xodr` plus SUMO lane connections, and Vissim uses `source.xodr`. Check IDs against the common tables and report which models cannot be prepared when an asset is missing.

<a name="7-calibration-and-replay"></a>

## 11. Calibration and replay

![Calibration compares the baseline observations with simulated results and saves accepted changes as a new revision.](figures/07-calibration.drawio.png)

Keep the baseline immutable. A traffic sensor can record 100 vehicles, a model can estimate 120 entries, and calibration can select 115. Retain all three values with their sources when they describe the same location and interval.

| Information | Where it belongs |
| --- | --- |
| Measured turning counts | Baseline `turning_flow` records |
| Initial entry estimates | Baseline `entry_flow` with estimation method and review flag |
| Accepted entry counts and turning ratios | Scenario revision linked to the baseline, with the adjusted values and reason |
| Driver behavior and numerical settings | Simulator-specific run configuration, including software version, time step and seed |
| Observed travel times, model outputs and error measures | Referenced validation inputs and run results used to assess the revision |

Today, loading the saved scenario supports simulator preparation. Some calibration paths still use the original mappings. Treat fully independent calibration as a later acceptance goal. When carrying a calibrated demand revision to another simulator, compare its results again.

Shared adjustments can include entry demand, turning proportions and supported changes to signal timing. Record the parent revision, original and selected values, affected time window, reason and supporting run. Keep SUMO car-following parameters, Vissim driving behavior and Aimsun vehicle settings with their respective runs. Use matched intervals to compare turn counts, route coverage and travel times. Include missed turns and vehicle removals when available.

<a name="9-implementation-and-acceptance-checks"></a>

## 12. Recommended implementation roadmap

Use these **nine phase numbers** in development requests, reviews and change notes. This table replaces the earlier six-stage summary. A request for *phase 3* concerns demand calculations. *Section 3* contains the evidence for those calculations. For older references to a stage, match its stated goal to the work below before making a change.

| Phase | Priority | Deliverable | Evidence for acceptance |
| --- | --- | --- | --- |
| [1. Schema and units](#7-table-definitions-and-migration) | Highest | Define the 11 tables, keys, units, dates, nulls and directional names. Record how every v2 field maps to a stored value, a view or a source record. | Trace all 13 current tables and the manifest. Check unique IDs, valid references, lane ownership, units and intervals. Preserve v1 and v2 loading. |
| [2. Source mappings](#supporting-information-inside-the-snapshot) | Highest | Separate provider identifiers and codes from shared rows. Preserve the source dataset, native network revision and site context. | Round-trip signed IDs, escaped IDs, repeated turn codes and original workbook fields. Reject ambiguous matches and name the affected records. |
| [3. Demand and calculated values](#72-demand) | Highest | Store turning and entry counts. Derive totals, rates and ratios. Retain explicit overrides and coverage flags. | Reproduce the [six-corridor baseline](#3-evidence-from-the-six-datasets). Test missing and zero counts, duplicate providers, multiple classes and lane paths, and a zero override. |
| [4. Controllers and permissions](#73-signal) | Highest | Separate controller and node identities. Resolve active plans and support whole-turn and lane-specific permissions. | Test controller-local numbers, program changes, conflicting rules, multiple phases, right-on-red alone and missing detector geometry. Check phase and offset translation in each exporter. |
| [5. SQLite and CSV](#6-recommended-file-structure) | High | Add versioned SQLite save and load with calculated views, optional CSV save and export, assets, checksums and a field guide. | Read v1/v2 unchanged. Save v3 separately, reload both v3 formats in a new location and compare IDs, counts, overrides and all three exporters. Detect a broken reference, missing asset and interrupted save. |
| [6. Direct RTDB import](#9-direct-import-from-realtwin-database) | High | Read the selected study directly, resolve IDs and active settings, then validate and save through the shared path. | Compare file and database paths for the same revision and period, explain unmatched rows and replay with RTDB disconnected. Record whether the test used an export, fixture or live database. |
| [7. GMNS import and export](#10-integration-risks-and-units) | High | Implement both directions of exchange. Translate names, physical lanes, units, coordinates and phase relationships. | Round-trip representable rows. Compare link direction, turn pockets and lane paths. Report any lost or unsupported detail explicitly. |
| [8. Calibration revisions](#11-calibration-and-replay) | Medium | Apply shared adjustments in a candidate, keep run settings separate and record an accepted revision. | Reload the parent and child independently. Verify unchanged measurements, applied overrides and comparable before-and-after metrics for the same period. |
| [9. Independent network assets](#105-native-network-geometry) | Future | Investigate building SUMO and OpenDRIVE assets from common data. Continue bundling the originals during evaluation. | Compare topology, lane paths, geometry, signal control, route coverage and native runs across the same studies. Keep the originals until equivalence is demonstrated. |

### Where to resume

Review the [changelog](../../CHANGELOG.md), current tests and unfinished changes for the requested phase. If the checkout still has only the reviewed v2 behavior, the first deliverable is a phase 1 field specification. For each row in [section 7](#7-table-definitions-and-migration), confirm the key, data type, allowed missing values, unit, source and round-trip rule. Test unresolved cases such as a missing class or time zone before choosing a default.

### Checks for each implementation phase

1. Record the current behavior and add a focused test for the change. Start with [example1](../../datasets/example1/). For its 08:00–09:00 study the existing tests expect 104 movements, 148 lane connections, 320 observations, 88 approach totals and 64 entry rows.
2. Run the [scenario regression module](../../tests/test_func_sim/test_unified_scenario.py) across the six corridors. Add cases for the new phase. The current tests exercise v2 behavior. They cannot establish that proposed v3 features work.
3. For export changes, replay a relocated copy with raw inputs unavailable. Compare the same saved intervals, movement keys, entries, routes, lane permissions, detector settings and offsets. Explain any difference before changing a default. Record native runs separately from offline checks.
4. Preserve the old folder and current APIs. Update the affected schema documentation, generated field guide, tests and changelog. Record completed work, remaining limits and the next unverified check. See the [project skill](../../.agents/skills/realtwin-redesign/SKILL.md) for commands and code locations.

## 13. Design decisions

| Decision | Reason |
| --- | --- |
| One snapshot with `Metadata`, `Network`, `Demand` and `Signal` | File users and database users can prepare the same study for all three simulators. |
| Eleven transportation tables, SQLite by default and optional CSV | Keep one authoritative revision, a four-file package for these studies and a readable exchange for spreadsheet users. |
| One turn with exact lane connections and scoped signal rules | Measure a turn once while preserving every legal lane path and phase permission. |
| Stored observations and entries with calculated totals and fractions | Recompute dependent values and preserve explicit calibration changes without altering evidence. |
| Shared `snake_case` names and separate source mappings | Use RTDB relationships and GMNS terminology without losing provider IDs, directional meaning or units. |
| Preserve old readers, Python access and both road assets | Existing projects remain usable while the new format and independent reconstruction are tested. |

### Source references

The review used the [RealTwin v2 tables](../../realtwin/func_lib/_d_concrete_scenario/_schema.py) at `1a8e76b` and [RealTwin Database](https://github.com/xyluo25/Real-Twin-DBMS/tree/3e3aa83c81efbffd8e7b45d546a63c68d93144ec) at `3e3aa83`. Recheck the version in use before implementing a mapping.

- **RealTwin** — [Current schema](../../realtwin/func_lib/_d_concrete_scenario/_schema.py), [network matching](../../realtwin/func_lib/_d_concrete_scenario/_supply.py), [signal matching](../../realtwin/func_lib/_d_concrete_scenario/_trafficControl.py), [shared export logic](../../realtwin/func_lib/_e_simulation/_native.py) and [scenario regression tests](../../tests/test_func_sim/test_unified_scenario.py).
- **RealTwin Database** — [Network SQL](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/sql/step2_create_network_tables.sql), [demand SQL](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/sql/step4_create_demand_tables.sql), [signal SQL](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/sql/step3_create_traffic_signal_tables.sql), [Django models](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/api/models.py), [import views](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/api/views.py) and [integration guide](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/DATABASE_INTEGRATION.md).
- **GMNS** — [Specification overview](https://zephyr-data-specs.github.io/GMNS/), [complete table definitions](https://zephyr-data-specs.github.io/GMNS/spec/) and [SQLite template history](https://zephyr-data-specs.github.io/GMNS/changelog/).

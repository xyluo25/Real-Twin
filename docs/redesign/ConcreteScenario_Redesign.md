# RealTwin ConcreteScenario redesign

**Design proposal for schema version 3** · Review baseline [RealTwin v2 tables](../../realtwin/func_lib/_d_concrete_scenario/_schema.py) at `1a8e76b` and [RealTwin Database](https://github.com/xyluo25/Real-Twin-DBMS/tree/3e3aa83c81efbffd8e7b45d546a63c68d93144ec) at `3e3aa83`.

> A **ConcreteScenario** is a saved, validated snapshot of a road network, its traffic demand and its traffic controls for a specific area and time period. It contains enough information to prepare the same study in SUMO, Aimsun and Vissim without reopening the original data sources.

## Decision at a glance

Keep the existing **match once, reuse many times** workflow. Add a second way to build the same snapshot directly from RealTwin Database (RTDB). Store the common tables together, keep the original measurements separate from calibration changes and use the same field names in every importer.

| Question | Proposed answer |
| --- | --- |
| What does the user copy? | One folder with a guide, one SQLite database and the two road files needed for the current three-simulator workflow. |
| What connects the three subjects? | A **movement** identifies a turn between two roads. Traffic counts refer to the turn. Signal rules can apply to the whole turn or to a specific lane connection. |
| How do I read direction? | The suffix `_from` identifies where a vehicle comes from. The suffix `_to` identifies where it goes. |
| What should RealTwin calculate? | Approach totals, observed turning ratios and hourly rates. Keep original counts, estimates and calibration changes available for review. |
| What stays compatible? | Keep the version 1 and 2 readers, existing Python entry points and a CSV option for people who use Excel. |

The current package saves version 2. This proposal requires a new SQLite writer and direct database importer.

**Edit the diagrams** · Open [ConcreteScenario_Redesign.drawio](ConcreteScenario_Redesign.drawio) in draw.io or the VS Code draw.io extension. The seven numbered tabs correspond to the figures below. Each preview also contains the editable source for its page. Make shared changes in the multi-page file, then export that page with its diagram data included to refresh the matching preview.

[Workflow](#1-one-scenario-from-two-input-paths) · [Files](#2-what-to-save) · [Tables](#3-how-the-tables-fit-together) · [Network](#4-network-and-direction) · [Demand](#5-demand-and-counts) · [Signals](#6-signals-and-operating-plans) · [Calibration](#7-calibration-and-replay) · [Evidence](#8-what-the-data-shows) · [Rollout](#9-implementation-and-acceptance-checks)

## 1. One scenario from two input paths

![Two paths produce the same scenario, which supplies SUMO, Aimsun and Vissim.](figures/01-workflow.drawio.png)

**File path.** Today RealTwin prepares `MatchupTable.xlsx` from network connections. A reviewer saves the matches in `MatchupTable_updated.xlsx`. RealTwin reads the reviewed rows, referenced traffic observations and signal records, then resolves the network IDs. Keep this path for GRIDSMART, Synchro and other file-based sources.

**Database path.** Select the study boundary, network revision, survey date, time zone, time interval and vehicle classes. Read the linked RTDB records in a consistent database snapshot. Resolve the active programs and preserve the source identifiers. A database user should be able to skip the Excel and UTDF round trip. A database-only build still needs compatible network assets or a verified way to generate them.

**Shared path.** Validate the same relationships and units for both inputs. Save the matched records and the required road files. The three exporters then read the saved scenario. Synchro currently supplies signal data during matching. GMNS is an exchange format that needs its own field mapping.

## 2. What to save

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
| Proposed CSV export | 15 | Spreadsheet review and readable Git changes | Eleven data CSVs, a JSON manifest with supporting information, a README and two assets must travel together. |
| Proposed SQLite default | 4 | Sharing, validation and database exchange | Excel users need a CSV export. Git cannot show individual rows in a binary database. |

Keep one authoritative copy per revision. Export CSVs on request and validate reviewed edits as a new revision. The GMNS project also publishes [optional SQLite templates](https://zephyr-data-specs.github.io/GMNS/changelog/). RealTwin needs extra demand, source and simulator information, so a RealTwin snapshot requires a conversion step for GMNS exchange.

## 3. How the tables fit together

![Eleven related transportation tables with movement and lane connection as separate records.](figures/03-tables.drawio.png)

A **primary key** identifies one row. A **foreign key** points to a row in another table. For example, `turning_flow.mvmt_id` points to `movement.mvmt_id`. Several observations can refer to the same turn at different times.

| Public component | What it answers | Proposed stored tables | Current API to preserve |
| --- | --- | --- | --- |
| `Metadata` | Where and when was this scenario built? | Scenario settings, source mappings and validation information | Existing manifest and validation behavior |
| `Network` | Which roads and lane paths can vehicles use? | `node`, `link`, `lane`, `movement`, `lane_connection` | `Supply` |
| `Demand` | How much traffic enters and how does it turn? | `turning_flow`, `entry_flow` | `Demand.Observation`, `Demand.Inflow`, `Demand.ApproachVolume`, `Route.TurningRatio` |
| `Signal` | Who has permission to move, and when? | `timing_plan`, `timing_phase`, `movement_control`, `detector` | `TrafficControl` and its existing tables |

The three transportation components account for 5 + 2 + 4 tables. The supporting metadata lives in the same SQLite file and does not count toward those 11. Driver behavior, random seeds and simulator settings belong to a recorded run. Preserve access through existing APIs where callers depend on them.

### Supporting information inside the snapshot

| Record | What to keep |
| --- | --- |
| Scenario | `scenario_id`, `schema_version`, `network_name`, study boundary, network revision, survey date, `time_from`, `time_to`, time zone, units, coordinate reference system, source projection and offset, signal settings and optional parent revision. |
| Source mapping | `entity_type`, `entity_id`, `source_system`, `source_dataset`, `source_key` and the relevant source context. One entity can have several source identifiers. |
| Assets and validation | Relative paths, checksums, row counts, unresolved references, coverage gaps, conversion assumptions and validation status. |

Move workbook names, original OpenDRIVE IDs, GRIDSMART intersection labels, survey turn codes, Synchro site numbers and native controller indexes into the source mapping where appropriate. Preserve their original values. A turn code such as `NBR` needs a dataset and intersection to identify the correct observation.

## 4. Network and direction

### Use one rule for every directional pair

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

### Five network tables

| Table | One row represents | Proposed fields | RTDB source |
| --- | --- | --- | --- |
| `node` | An intersection or road endpoint | `node_id`, `node_name`, `node_type`, `x_coord`, `y_coord`, `z_coord`, `ctrl_type` | `network.node` and controller information |
| `link` | A road segment in one direction | `link_id`, `node_id_from`, `node_id_to`, `name`, `facility_type`, `length`, `free_speed`, `speed_limit`, `lanes`, `capacity`, `grade`, `directed`, `geometry` | `network.link`, including `link_name`, `link_type`, `num_lanes`, `grade_percent` and `geom` |
| `lane` | One lane on a link | `lane_id`, `link_id`, `lane_index`, `lane_type`, `width`, `speed_limit`, `length`, `allowed_uses`, `disallowed_uses`, `geometry` | `network.lane` plus source geometry and vehicle restrictions |
| `movement` | A logical turn or crossing | `mvmt_id`, `node_id`, `link_id_from`, `link_id_to`, `type`, `mvmt_code`, `bearing`, `need_calibration` | Group validated `network.movement` rows by junction and directed link pair |
| `lane_connection` | One permitted lane-to-lane path | `connection_id`, `mvmt_id`, `lane_id_from`, `lane_id_to`, optional `controller_id` | One `network.movement` row, resolving each lane from the link and its lane index |

These definitions follow the concepts in the GMNS [node](https://zephyr-data-specs.github.io/GMNS/spec/node/), [link](https://zephyr-data-specs.github.io/GMNS/spec/link/), [lane](https://zephyr-data-specs.github.io/GMNS/spec/lane/) and [movement](https://zephyr-data-specs.github.io/GMNS/spec/movement/) tables. Exact lane pairs preserve paths that a continuous range of lane numbers could misrepresent. A blank or ambiguous lane reference should trigger a review before a lane-dependent export.

### A worked movement from example1

![A left turn from link -309 to link -295 has two possible lane paths but one observed count.](figures/04-movement.drawio.png)

At junction `12`, two vehicles turned left between 08:00 and 08:15. Both started in lane `-309_1`. The network allows either receiving lane. The counts do not show how the two drivers split between those exits.

| mvmt_id | link_id_from | link_id_to | lane_id_from | lane_id_to |
| --- | --- | --- | --- | --- |
| `12/-309/-295` | `-309` | `-295` | `-309_1` | `-295_0` |
| `12/-309/-295` | `-309` | `-295` | `-309_1` | `-295_1` |

This is a joined view for inspection. Save **one movement, two lane connections and one observation**. A query that joins observations to both lane connections before adding the counts would incorrectly report four vehicles.

### Resolve identifiers without losing the original data

1. Preserve signed IDs, punctuation, leading zeros and source UUIDs as text. Map each source key into a stable scenario ID. Retain the old escaped `MovementID` values when upgrading a v2 scenario.
2. Use `network.movement.id` to identify one RTDB connection. The Chicago export contains 457 different row IDs and only 25 distinct source `movement_id` values. A source movement number can repeat across different road pairs.
3. Check that the incoming link ends at the movement node and the outgoing link begins there. Check that each lane belongs to the correct link. Preserve each lane pair independently.
4. Resolve a count from its link pair only when the network context identifies a unique turn. If multiple logical turns share the same pair, require an explicit source match. Report the affected rows instead of guessing.

### Upgrade the existing directional fields

| Current v2 table | Existing fields | Proposed fields |
| --- | --- | --- |
| `Network/link.csv` | `FromNodeID`, `ToNodeID` | `node_id_from`, `node_id_to` |
| `Network/movement.csv` | `JunctionID`, `FromLinkID`, `ToLinkID` | `node_id`, `link_id_from`, `link_id_to` |
| `Network/lane_connection.csv` | `FromLaneID`, `ToLaneID` | `lane_id_from`, `lane_id_to` |
| `Network/lane.csv` | `LaneIndex` | `lane_index`. Resolve `lane_index_from` and `lane_index_to` by joining through the two lane IDs. |
| `Demand/approach_volume.csv` | `JunctionID`, `FromLinkID` | `node_id`, `link_id_from` in the calculated view |

## 5. Demand and counts

![Four measured turns form an approach total of nine vehicles. Turning fractions and entry flows feed the exporters.](figures/05-demand.drawio.png)

### Two saved tables

| Table | What to store | Source and uniqueness |
| --- | --- | --- |
| `turning_flow` | `turning_flow_id`, `mvmt_id`, `veh_type`, `veh_count`, `time_from`, `time_to`, `source_id`, optional `turn_ratio_override` | Read `demand.turning_flow` by `link_id_from` and `link_id_to`. Keep one selected observation per movement, vehicle class and interval. |
| `entry_flow` | `entry_link_id`, `veh_type`, `veh_count`, `time_from`, `time_to`, `source_type`, `need_calibration`, optional `calibrated_count` | One boundary link, vehicle class and interval. Record whether the starting volume was measured, derived, estimated or missing. |

When several providers measure the same turn, keep their provenance and apply an explicit selection rule before calculating totals. Adding duplicate provider records would inflate the traffic demand. Keep aggregate vehicle counts distinct from overlapping vehicle-class records.

An entry link may be several intersections away from a sensor. Follow the network to the first observed approach on each relevant branch. Avoid counting farther downstream measurements twice. Save the result because calibration can change it independently from the measured turns.

### Three calculated values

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

Keep the original count unchanged. A calibrated ratio takes precedence for simulation when available. Validate the full set of selected ratios for an approach and interval together. A missing count, an observed zero and a calibrated zero have different meanings. Allow an override with an unknown observation for a previously unmeasured turn.

The current [traffic matching code](../../realtwin/func_lib/_d_concrete_scenario/_demand.py) computes these totals. [Vissim](../../realtwin/rt_vissim/unified.py) still needs approach volumes for route weights, so keep the calculated view available to the exporter.

## 6. Signals and operating plans

![A schedule selects a pattern. Controller-local references supply timings, sequence, splits and detectors.](figures/06-signals.drawio.png)

A **controller** operates a traffic light. A **plan** says how it operates during a particular period. A **phase** is a timed part of the plan that allows selected movements to proceed. A **movement rule** identifies which phase serves a particular turn and whether the driver must yield.

### Four signal tables

| Table | One row represents | Proposed fields |
| --- | --- | --- |
| `timing_plan` | One controller program active during one interval | `timing_plan_id`, `controller_id`, `node_id`, `pattern_no`, `control_type`, `cycle_length`, `offset`, `offset_reference`, `time_from`, `time_to` |
| `timing_phase` | One numbered phase within a plan | `timing_phase_id`, `timing_plan_id`, `signal_phase_num`, `ring`, `barrier`, `position`, `min_green`, `max_green`, `yellow`, `red_clear`, `extension`, `min_gap`, `time_before_reduce`, `time_to_reduce`, `recall`, `inhibit_max`, `split_time`, `coordinated_phase` |
| `movement_control` | A rule for a turn or an individual lane connection | `controller_id`, `mvmt_id`, optional `connection_id`, `phase_no_protected`, `phase_no_permitted`, `rtor_allowed` |
| `detector` | A sensor and its call settings for the applicable program | `detector_id`, `controller_id`, `detector_no`, `veh_detector_plan`, optional `mvmt_id`, `link_id`, `start_lane`, `end_lane`, `call_phase`, `length`, `position`, `delay`, `extend` |

### Resolve RTDB records in this order

1. Match `signal.controller.node_id` to the scenario intersection. Preserve the controller ID separately. In `example1`, network junction `12` corresponds to Synchro site `4`. Source numbers can differ even when they refer to the same physical location.
2. Use `signal.schedule`, `signal.day_plan` and `signal.action` to select the active `signal.pattern`. Split a study window at any program change. Reject ambiguous selections or unsupported switching instead of silently using the first pattern.
3. Match every local plan number **together with `controller_id`**. Join `phase_plan_no` to `signal.phase_plan`, `sequence_no` to `signal.sequence` and `split_no` to `signal.split`. Match phase rows by `phase_no`. A split number identifies a group. The actual duration is `split_time` in seconds.
4. Resolve the applicable minimum and maximum greens, ring order and coordination reference. Keep yellow and red clearance separate. Preserve the original offset and reference event so each exporter converts it exactly once. A [GMNS timing phase](https://zephyr-data-specs.github.io/GMNS/spec/signal_timing_phase/) can expose their sum as clearance.
5. Read permissions from `network.movement`. Match detectors by controller, detector plan and detector number. RTDB controller settings alone cannot reconstruct every sensor's position, length and lane coverage. Retain verified geometry from the source, or flag what is missing.

Keep phase numbers scoped to the controller and active plan. Check each assignment against each applicable plan. If the source varies permission by program, preserve the program scope in a separate revision or add a plan-specific relationship before accepting the data. An exporter must report unsupported overlaps, pedestrian settings or phase assignments.

### What a movement rule means

| controller_id | mvmt_id | connection_id | phase_no_protected | phase_no_permitted | rtor_allowed |
| --- | --- | --- | ---: | ---: | ---: |
| `12` | `12/-309/-293` | | 1 | 8 | 1 |

In this v2 example, the controller key follows junction `12`. A driver has priority in phase 1, must yield in phase 8 and may turn right on red after stopping and yielding. A blank `connection_id` applies the rule to the whole turn. If permissions vary across lanes, use explicit connection rows. Reject conflicting whole-turn and lane-specific rules.

Keep `rtor_allowed` independent. Nashville has a right turn with no green phase assignment. Preserve additional rows when a movement has several phases of one kind. Verify each exporter's limits before writing a model. The current Vissim adapter accepts at most one protected and one permitted group per movement.

Produce [GMNS signal phase relationships](https://zephyr-data-specs.github.io/GMNS/spec/signal_phase_mvmt/) as an export view. Map the associated [controller](https://zephyr-data-specs.github.io/GMNS/spec/signal_controller/), [timing plan](https://zephyr-data-specs.github.io/GMNS/spec/signal_timing_plan/) and phase identifiers explicitly. Report permissions that cannot be represented losslessly, such as a right-on-red-only rule with no associated phase.

## 7. Calibration and replay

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

## 8. What the data shows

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

## 9. Implementation and acceptance checks

### Resolve integration risks before enabling direct imports

| Risk | Recommended rule |
| --- | --- |
| Timestamps and classes | RTDB SQL includes `time_from` and `time_to`. The reviewed Django `TurningFlow` model omits both and exposes `veh_count` through `flow`. Start with a read-only query or view that includes timestamps, then align the API. Use explicit time zones and intervals that include the start and exclude the end. |
| Counts and rates | Confirm whether each source reports vehicles per interval or vehicles per hour. Normalize values explicitly. Keep missing records distinct from zeros. |
| Coordinates | For exchange, use WGS84 longitude and latitude where possible. Keep the SUMO projection and offset. Transform local coordinates before writing geographic geometry. Reject an unknown transformation. |
| Speed and length | Use metres, seconds and metres per second internally. The RTDB documentation describes km/h, but the Chicago export repeats the same numeric speed values found in the SUMO-based records. Confirm the source unit before converting. Keep posted limits distinct from free-flow speed. |
| Lane order | Current SUMO indexes start at zero on the right. Database comments and the import code differ. Verify the actual source convention. GMNS uses lane numbering rules that can distinguish turn pockets. Map physical lanes explicitly and declare units in the [GMNS configuration](https://zephyr-data-specs.github.io/GMNS/spec/config/). |
| Native assets | Match road and lane IDs to the network revision. Preserve the original SUMO network and OpenDRIVE geometry until a database-only reconstruction reproduces connectivity and behavior. |

### Suggested sequence

| Stage | Change | Acceptance check |
| --- | --- | --- |
| 1. Define the schema | Agree on row meanings, IDs, directional names, units, dates and source mappings. | Every reference resolves to its intended object. No source code or native identifier is lost. |
| 2. Preserve existing scenarios | Load v1 and v2 through the existing public API. Map fields in memory and save v3 to a new folder on request. | The original folder is unchanged. Existing scripts can still prepare all supported models. |
| 3. Consolidate storage | Introduce SQLite, foreign-key checks, calculated views and optional CSV export. | Reopen a copied snapshot offline. Verify counts, ratios, asset checksums and explicit overrides. |
| 4. Import RTDB | Select a consistent network, time period, observations and active signal plans. | Compare the direct import with the file path using the same inputs. Explain every unmatched row. |
| 5. Export GMNS and simulator models | Translate field names, lane conventions and signal relationships in dedicated adapters. | Compare road connectivity, entries, routes, phase permissions, detectors and offsets. Reject unsupported losses. |
| 6. Validate calibration and portability | Test revisions and alternative data sources. | Preserve baseline observations, replay accepted changes and report simulator differences for the same study period. |

Use `datasets/example1` for the first end-to-end check and all six corridors for regression coverage. Add cases for missing observations, explicit zeros, multiple vehicle classes, shared lanes, program changes and detectors without geometry. Compare against the v2 baseline before changing any default. Run native simulations separately from offline export checks.

### Source references

- **RealTwin** — [Current schema](../../realtwin/func_lib/_d_concrete_scenario/_schema.py), [network matching](../../realtwin/func_lib/_d_concrete_scenario/_supply.py), [signal matching](../../realtwin/func_lib/_d_concrete_scenario/_trafficControl.py), [shared export logic](../../realtwin/func_lib/_e_simulation/_native.py) and [scenario regression tests](../../tests/test_func_sim/test_unified_scenario.py).
- **RealTwin Database** — [Network SQL](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/sql/step2_create_network_tables.sql), [demand SQL](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/sql/step4_create_demand_tables.sql), [signal SQL](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/sql/step3_create_traffic_signal_tables.sql), [Django models](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/api/models.py), [import views](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/api/views.py) and [integration guide](https://github.com/xyluo25/Real-Twin-DBMS/blob/3e3aa83c81efbffd8e7b45d546a63c68d93144ec/DATABASE_INTEGRATION.md).
- **GMNS** — [Specification overview](https://zephyr-data-specs.github.io/GMNS/), [complete table definitions](https://zephyr-data-specs.github.io/GMNS/spec/) and [SQLite template history](https://zephyr-data-specs.github.io/GMNS/changelog/).

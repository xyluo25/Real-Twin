# RealTwin ConcreteScenario redesign

Apply this guidance to the shared scenario, its importers, storage, calibration and simulator exporters. Work on the part the user requested. A request for a review or plan leaves the implementation unchanged.

## Find the right reference

1. **Current behavior** comes from the [schema](realtwin/func_lib/_d_concrete_scenario/_schema.py), [reader and writer](realtwin/func_lib/_d_concrete_scenario/_concreteScenario.py) and [scenario tests](tests/test_func_sim/test_unified_scenario.py). At the reviewed baseline, RealTwin writes v2 and loads v1 and v2. Check the checkout before describing a feature as available.
2. **Proposed behavior** is defined in [ConcreteScenario_Redesign.md](docs/redesign/ConcreteScenario_Redesign.md). Its 13 sections follow the [original recommendations](docs/redesign/ConcreteScenario_Redesign_Recommendations.txt). Keep the text file as a historical record. Use the Markdown field names for new work.
3. **Development work** uses the nine phases in [section 12](docs/redesign/ConcreteScenario_Redesign.md#12-recommended-implementation-roadmap). Use the [`$realtwin-redesign` skill](.agents/skills/realtwin-redesign/SKILL.md) for code locations, validation commands and handoff. Check completion against the code and recorded test results.

The roadmap groups phases 1–4 around the schema, source IDs, demand and signals. Phase 5 covers SQLite and CSV, phase 6 reads RTDB, phase 7 exchanges GMNS, phase 8 preserves calibration revisions and phase 9 investigates native network reconstruction. For older stage numbers, identify the named deliverable first. For a continuation request, follow [Where to resume](docs/redesign/ConcreteScenario_Redesign.md#where-to-resume) and state the next check that lacks evidence.

## Preserve the shared study

- Match once. Prepare SUMO, Aimsun and Vissim from a relocated snapshot without `MatchupTable.xlsx`, `MatchupTable_updated.xlsx`, `Traffic/`, `Control/` or a live database. Keep simulator output outside the snapshot. Some current calibration paths still need source data.
- Preserve v1/v2 readers, existing Python access and the original folder. Write upgrades to a new destination. Keep native road files until equivalent reconstruction is demonstrated.
- Use the [field definitions](docs/redesign/ConcreteScenario_Redesign.md#7-table-definitions-and-migration) and [relationship checks](docs/redesign/ConcreteScenario_Redesign.md#8-relationships-between-tables). Use `snake_case` and paired `_from` and `_to` in travel order. Keep identifiers as text. Translate legacy, RTDB, GMNS and simulator conventions at their boundaries.
- Count a movement once regardless of its lane paths. Preserve missing values, measured zeros, estimates and overrides separately. Keep controller identities, phase permissions and right-on-red rules distinct. Report ambiguous matches and unsupported conversions with affected keys.
- Keep common validation in RealTwin and simulator-specific translations in the adapters. Reuse existing readers and exporters. Avoid dataset-specific logic. Follow the surrounding Python style, type hints and Google-style docstrings for public APIs and dataclasses.

## Verify and hand off

- Use `datasets/example1` first and all six `datasets/rt_*` corridors for implementation regressions. Use temporary copies for tests and `<dataset>/output/` for requested persistent runs. Compare offline preparation and native runs separately.
- When a saved field or file changes, update the [guide generator](realtwin/func_lib/_d_concrete_scenario/_readme.py), the field and simulator tables, and the relevant tests. Explain the units and purpose in plain language. Preserve user notes.
- Maintain design decisions and acceptance checks in the Markdown proposal. Update the [editable draw.io source](docs/redesign/ConcreteScenario_Redesign.drawio) and affected black-and-white previews with embedded diagram data when the diagrams change.
- Record completed work in [CHANGELOG.md](CHANGELOG.md). Include the phase, behavior verified, evidence, skipped checks and any remaining gap. Keep unimplemented items labeled as proposals. Commit or push only on explicit request.

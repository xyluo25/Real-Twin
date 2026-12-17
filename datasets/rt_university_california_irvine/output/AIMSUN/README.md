<!-- RealTwin scenario files -->
# Aimsun scenario

Open `university_california_irvine.ang` in Aimsun Next and run the prepared replication.

The simulation runs from 28800 to 32400 seconds after midnight. Requested demand is **11,512 vehicles** across 71 entries. RealTwin flags 36 entries for calibration. Check `Demand/inflow.csv` in the saved concrete scenario before interpreting zero counts.

## Scenario files

| File | Purpose |
| --- | --- |
| `university_california_irvine.ang` | Native network, demand, control settings, experiment and replication. |
| `network_mapping.json` | Maps sections, nodes and turns to native IDs. Records turn speeds and critical lane selection distances. |
| `scenario.json` | Import job with lane ranges, entrance rates in vehicles/hour, turn percentages and signals. |
| `import_scenario.py` | Aimsun Console script that builds the native model from this job and the OpenDRIVE file. |
| `console.log` | Console messages from native model creation. |
| `university_california_irvine.xodr` | OpenDRIVE network with numeric road IDs for native import. |
| `road_mapping.csv` | Crosswalk from the original saved link IDs to the numeric road IDs. |

## Using these files

- Check `console.log` if RealTwin reports an import failure. A .sqlite file stores simulation results when database output is enabled.
- Keep the job, script, OpenDRIVE file and road mapping together. Arrival sampling can change the number of vehicles that actually enter. Check lane_change_distances in network_mapping.json after import. It lists the road types where drivers start preparing for mandatory lane changes earlier. The job also records lane ranges where roads merge or gain a lane outside a surveyed turn. A single turning uses a continuous destination lane range. If RealTwin warns about gaps, compare the range with the saved `Network/lane_connection.csv`.
- Where an approach has no measured split, ordinary exits normally share demand equally. U-turns receive zero when another exit exists.
<!-- End RealTwin scenario files -->

## One-hour validation run

The file `university_california_irvine.sqlite` holds the simulated results for the replication identified by `network_mapping.json`. The MISYS table summarizes the whole network, MISECT covers road sections and MITURN covers turns. Read `run.log` for the final completion message. The files `section_geometry.json` and `readback.json` record the lanes and settings read back from the native model. `readback.log` is the inspection log.

See [the comparison](../Comparison/README.md) for counts and limitations. Copy the model to a separate folder before rerunning if you want to keep these results.

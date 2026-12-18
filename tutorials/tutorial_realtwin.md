# Your first Real-Twin traffic simulation

How many vehicles finish their trips by 9 a.m. on Shallowford Road in Chattanooga? Run the included [example1](../datasets/example1) to find out. Real-Twin combines a road map, traffic counts and traffic light timings. SUMO then simulates the hour from 8 to 9 a.m.

**Start with SUMO.** The example is ready to run. You can leave the code and spreadsheets as they are. If you have already set up this project, [run the example](#run-the-example).

Already finished the first run? [Choose your next tutorial](#what-would-you-like-to-do-next).

## Start here

### 1. Open the project folder

For this Windows tutorial, you need three things.

- The **full Real-Twin project folder**, including the example files. If you downloaded a ZIP file, extract it first.
- [Python](https://www.python.org/) version 3.10 or newer.
- [Eclipse SUMO](https://sumo.dlr.de/docs/index.html), the traffic simulator. This example needs no commercial license.

In File Explorer, find the folder where you see **`pyproject.toml`, `datasets` and `tutorials` together**. Click the address bar, type `powershell` and press **Enter**. Keep this window open.

### 2. Check your tools

Copy each line into PowerShell and press **Enter**. Wait for each command to finish.

```powershell
python --version
Get-Command sumo, netconvert, jtrrouter
```

Look for a Python version and **three programs**. SUMO runs traffic, `netconvert` prepares the roads and `jtrrouter` creates routes for the vehicles. If a command fails, [check the setup tips](#if-something-goes-wrong) before continuing.

### 3. Install Real-Twin once

These commands create a private Python folder named `.venv` for this project and install Real-Twin there. Copy the final dot too. It tells Python to install the project in the current folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
```

If you already use a Python environment for this project, activate it, run `python -m pip install -e .` and use `python` in place of `.\.venv\Scripts\python.exe` throughout the guide.

## Run the example

Leave all the settings as they are. Run the [SUMO example](tutorial_realtwin_SUMO.py) from the same window.

```powershell
.\.venv\Scripts\python.exe tutorials\tutorial_realtwin_SUMO.py
```

If you prefer an editor, select `.venv\Scripts\python.exe` as your Python interpreter, open `tutorial_realtwin_SUMO.py` and click **Run**. You only need to run it once.

SUMO prints results in the terminal. A pause while it simulates traffic is normal. If you see a request to update `MatchupTable.xlsx`, let the script continue. The example includes a completed workbook.

### Did it work?

Look for **`Requested vehicle entries: 4,061`** and **`SUMO finished`**. The script saves the totals in `tutorials/output/SUMO/statistics.xml`. Here is one run with SUMO 1.21.0.

| What the script prints | Example | What it means |
| --- | ---: | --- |
| Entered the roads | 4,061 | These vehicles made it onto the map. |
| Finished their trips | 3,942 | These vehicles reached the end of their routes by 9 a.m. |
| Still on the road | 119 | These vehicles entered but had more driving to do. |
| Still waiting to enter | 0 | No vehicles were waiting outside the map at 9 a.m. |

The clock stops at 9 a.m. even if someone started driving at 8:59. In this run, **3,942 + 119 = 4,061**. Finished trips can vary with your SUMO version.

### Watch the traffic

Open `tutorials/output/SUMO/chatt.sumocfg` in SUMO-GUI, or run the command below. If the clock is paused, press the play button.

```powershell
sumo-gui -c tutorials/output/SUMO/chatt.sumocfg
```

**Your first run is complete.** Read `tutorials/output/SUMO/README.md` for a guide to the files. Copy the whole `SUMO` folder before rerunning if you want to keep these results.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| Python cannot find the script or `pyproject.toml` | Run `Get-Location`. Open PowerShell again in the folder that contains both `datasets` and `tutorials`. |
| PowerShell cannot find `python` | Install Python 3.10 or newer, then open a new PowerShell window and try `python --version`. |
| PowerShell cannot find a SUMO program | Find the `bin` folder containing `sumo.exe` in your SUMO installation. Add that folder to your Windows user `Path`, the list of folders Windows searches for programs. Open a new PowerShell window and repeat step 2. |
| `No module named ...` or the `.venv` command fails | Repeat step 3 in the project folder. Use the same Python program for installation and the tutorial. In an editor, select `.venv\Scripts\python.exe`. |
| `Flow ... has no instances` | Some entry roads have zero vehicles in a time period. SUMO skips them. For this example, check that the run reaches `SUMO finished`. |
| You cannot find `ConcreteScenario` | Saving the shared data is optional. See [Save your scenario](#save-your-scenario). |
| A saved folder is missing or a file has changed | Check `SCENARIO_DIR` and copy the entire saved folder again. To start fresh with the example, set `LOAD_SCENARIO = False`. |

## What would you like to do next?

- [See how a right turn becomes a percentage](#check-one-movement)
- [Save the roads, traffic counts and lights for another simulator](#save-your-scenario)
- [Try Aimsun Next](#aimsun-next) or [PTV Vissim](#ptv-vissim)
- [Work through the example one step at a time in a notebook](#use-a-notebook)
- [Use your own data](#use-your-own-data) or [adjust the model to measured travel times](#optional-calibration)
- [Try a mix of human-driven and automated vehicles](#autonomous-vehicle-experiment)

## How matching works

The [settings file](realtwin_config.yaml) points to four sources in [datasets/example1](../datasets/example1). The scripts copy the files they need into `tutorials/output/` so you can repeat the exercise with the original data.

| Source | Question it answers |
| --- | --- |
| `updated.net.xml` | Where are the roads and lanes? Which turns can a driver make? |
| `Traffic/` | How many vehicles did the cameras count in each 15-minute period? |
| `Control/Synchro_signal.csv` | When do the traffic lights let drivers move? |
| `MatchupTable_updated.xlsx` | Which road and turn go with each camera count and traffic light? |

The workbook connects the other three sources. This is **matching**. All three tutorials use SUMO tools during this step because the spreadsheet uses the road numbers in the SUMO map.

You may see two workbooks in `tutorials/output/inputs/`. Real-Twin creates `MatchupTable.xlsx` from the road map. Real-Twin uses the completed `MatchupTable_updated.xlsx` for matching when it exists. In that case, editing the first file alone will have no effect.

## Check one movement

A **movement** is one way through an intersection. For example, a driver arrives at intersection 12 on road `-309` and turns right onto road `-293`. Real-Twin labels that turn `12/-309/-293`. Keep the minus signs when you search for it.

From 8 to 8:15 a.m., **9 vehicles** entered on that road and **5 turned right**.

- The right-turn share is 5 divided by 9, or **55.56%**. It tells the simulator how likely a driver is to turn right.
- An hourly rate of **36 vehicles per hour** describes the same 9 vehicles in 15 minutes. There are four quarter hours in an hour.

To see the original numbers, [save your scenario](#save-your-scenario) and open the following files in `ConcreteScenario/`. In the first period, `IntervalStart` is `28800` because 8 a.m. is 28,800 seconds after midnight.

| File | What to look for |
| --- | --- |
| `Demand/inflow.csv` | Road `-309` has `EntryCount` of 9 and `FlowRate` of 36. |
| `Demand/observation.csv` | Turn `12/-309/-293` has `Count` of 5. |
| `Demand/turning_ratio.csv` | `TurnRatio` is about 0.556. SUMO uses this fraction. Aimsun uses 55.56%. |
| `Signal/movement_control.csv` | `phase_no_protected` is 1 and `phase_no_permitted` is 8. The driver has priority in phase 1 and yields in phase 8. A 1 in `rtor_allowed` allows a right turn on red after stopping and yielding. |

**Missing measurements matter.** The example has 104 movements. For 24 of them, the model has no measured turning share. Real-Twin normally divides traffic equally among ordinary exits on an unmeasured approach. In Vissim, the available lane can limit that choice. In this example, four roads in `Demand/inflow.csv` have `NeedCalibration = Y`. They start at zero entries because counts are missing. Drivers may still use those roads in real life.

## Save your scenario

Real-Twin calls the combined roads, traffic counts and light timings a **concrete scenario**. During the first run, it uses these data directly. You can save them once and give the same data to another simulator.

1. Open [tutorial_realtwin_SUMO.py](tutorial_realtwin_SUMO.py) in a text editor.
2. Find the lines near the top with these three names. Change them to the values below and **save the file**.

   ```python
   LOAD_SCENARIO = False
   SAVE_SCENARIO = True
   RUN_SUMO = False
   ```

3. Run the [same SUMO command](#run-the-example) again. This prepares the files without running another hour of traffic.
4. Open `tutorials/output/ConcreteScenario/README.md`. It explains how Real-Twin built each file. The tables list every field in the same order as the CSV, with units and plain-language definitions.

Keep the entire `ConcreteScenario` folder together. `Network/` contains the roads, `Demand/` contains the traffic counts and turns, and `Signal/` contains the traffic light plans. The two files `scenario.json` and `validation_report.json` list the contents and the checks Real-Twin performed.

## Replay a saved directory

In the script for the simulator you want to use, set `LOAD_SCENARIO = True` and `SAVE_SCENARIO = False`. Save the script and run it. To simulate in SUMO again, also set `RUN_SUMO = True`.

Real-Twin now reads `SCENARIO_DIR`. It skips the original settings file, workbooks, `Traffic/` and `Control/`. If you moved the folder, change `SCENARIO_DIR` to the folder that directly contains `scenario.json`. Keep `Network/source.xodr` with it for Aimsun and Vissim.

**Changed the original counts or map?** Set `LOAD_SCENARIO = False` to read your changes. Set `SAVE_SCENARIO = True` if you want to update the saved copy too.

## Aimsun Next

**To try it without a license**, open [tutorial_realtwin_Aimsun.py](tutorial_realtwin_Aimsun.py), set `RUN_NATIVE = False` and save. If you already saved a scenario, set `LOAD_SCENARIO = True` to reuse it. Otherwise the script builds the example for you.

```powershell
.\.venv\Scripts\python.exe tutorials\tutorial_realtwin_Aimsun.py
```

Open `tutorials/output/AIMSUN/README.md`. Keep these four files together.

- `scenario.json` gives Aimsun the input traffic and signal settings.
- `chatt.xodr` contains the roads.
- `road_mapping.csv` connects the old and new road numbers.
- `import_scenario.py` tells Aimsun how to build the model.

**With an Aimsun license**, set `RUN_NATIVE = True` in the script and run the same command. It builds and runs the model. Open `AIMSUN/chatt.ang` in Aimsun Next. The [Aimsun notebook](tutorial_realtwin_Aimsun.ipynb) starts with the license-free steps.

If the script cannot find Aimsun, set `ACONSOLE_PATH` to the location of `aconsole.exe`. If it needs an empty model, set `TEMPLATE_PATH` to an empty `.ang` file that includes the vehicle type `Car`. For an import error, check `AIMSUN/console.log`.

## PTV Vissim

You need Windows and a Vissim license that lets Python control the program through COM. This applies even if you only want to create the model.

1. Save your work and close any open Vissim windows.
2. Open [tutorial_realtwin_Vissim.py](tutorial_realtwin_Vissim.py). To reuse saved data, set `LOAD_SCENARIO = True`. To create the model without running traffic, set `RUN_SIMULATION = False`. Save any changes.
3. Install the Python connection to Vissim once, then run the script.

   ```powershell
   .\.venv\Scripts\python.exe -m pip install pywin32
   .\.venv\Scripts\python.exe tutorials\tutorial_realtwin_Vissim.py
   ```

Open `tutorials/output/VISSIM/chatt_demand_signals.inpx` in Vissim. Keep the `.prbc` files beside it so the traffic lights work. During a full run, look for `Completed Vissim runs` in PowerShell. Leave `VISSIM_PROGID` alone unless you need to choose a specific Vissim version.

### Compare the same hour

Each program should get the same requested entries for the example. Check these before comparing how many trips finished.

| 8:00–8:15 | 8:15–8:30 | 8:30–8:45 | 8:45–9:00 | Total |
| ---: | ---: | ---: | ---: | ---: |
| 965 | 975 | 1,030 | 1,091 | **4,061** |

SUMO and Vissim use entry counts for each period. Aimsun stores hourly rates, so divide them by four to get a 15-minute count. Different choices about gaps, lane changes and traffic lights can lead to different numbers of completed trips.

## Use a notebook

A notebook puts instructions, Python code and results on the same page. Install Jupyter once and start it from your project folder.

```powershell
.\.venv\Scripts\python.exe -m pip install notebook
.\.venv\Scripts\python.exe -m jupyter notebook
```

In Jupyter, open the `tutorials` folder. Choose [the SUMO notebook](tutorial_realtwin_SUMO.ipynb) to follow one turn through the model or [the Aimsun notebook](tutorial_realtwin_Aimsun.ipynb) to check the planned traffic without a license. Select the first box of code, press **Shift + Enter** and wait for it to finish. Continue down the page in order. If you restart the notebook, run the boxes from the top again.

## Use your own data

Start with a copy of [realtwin_config.yaml](realtwin_config.yaml). A YAML file is a text file of settings. Keep the spaces at the start of each line so the settings stay in the right groups.

1. Put your map, `Traffic/` folder, `Control/` folder and reviewed `MatchupTable_updated.xlsx` together in a new project folder. Each row in the workbook needs to refer to roads and observations at the same site.
2. In your copy of the settings, change `input_dir` to that folder, choose a short `NetworkName` and set the start and end times to match the counts. Check `Traffic` and `Control` against your data.
3. In a copy of the tutorial script inside `tutorials/`, change `CONFIG_FILE` to your settings file and `SUMO_NET` to your map. Choose a **new `OUTPUT_DIR`** for each site. This keeps earlier results and working copies separate.
4. Set `LOAD_SCENARIO = False` and `SAVE_SCENARIO = True`. Run your copy, then check one known turn in the saved files before comparing simulators.

If you need to create the workbook first, follow the [input preparation guide](../docs/source/pages/realtwin_prepare.rst). The example scripts expect a completed workbook before they start.

If you only have traffic counts, change the existing `SUMO:` section in your settings file as shown below. SUMO keeps the traffic lights already in its map. Aimsun and Vissim receive no external signal plans.

```yaml
SUMO:
    is_control_data: false
```

<details>
<summary>Optional Python example for reusing a saved scenario</summary>

After [saving the example](#save-your-scenario), run this Python code from the project folder. It prepares SUMO and Aimsun files under `tutorials/output/replay/` without starting either simulation. Both calls use the same saved data.

```python
import realtwin as rt

scenario = rt.ConcreteScenario.load(
    "tutorials/output/ConcreteScenario", output_dir="tutorials/output/replay"
)
settings = dict(start_time=28800, end_time=32400, seed=812, step_length=0.1)
prep = rt.SimPrep()
prep.create_sumo_sim(scenario, **settings)
job = prep.create_aimsun_sim(scenario, run_native=False, **settings)
print(job)
```

For only the first 15 minutes, change `end_time` to `29700`. You can also call `prep.create_vissim_sim(scenario, **settings)` with a licensed copy of Vissim. The [scenario generation guide](../docs/source/pages/realtwin_generation.rst) shows the matching calls and other ways to save or load the data.

</details>

## Optional calibration

**Calibration** means adjusting the model to match real measurements. Skip this until you have measured travel times.

For example, time a trip between two intersections. Compare it with the same trip in SUMO. The script contains example times of 100 and 150 seconds. Replace them with measured seconds for the listed routes. If you change the routes, use the exact road numbers from your map, including any minus signs.

The SUMO example can try different driving settings automatically. Install the extra tools for this search first.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[bo]"
```

Set `SUMO_HOME` to the folder that contains SUMO's `bin` and `tools` folders. Use `LOAD_SCENARIO = False` and `RUN_CALIBRATION = True` in the SUMO script. The example adjusts driving behavior and leaves entry counts unchanged. For other settings, see the [calibration guide](../README.md#bayesian-optimization-for-calibration).

For Vissim, the [sample travel time](../datasets/example1/output/VISSIM/behavior_reference/Shallowford_WB_baseline.json) comes from a previous simulation. Use your own route, measurement positions and observed time for a real study.

## Autonomous-vehicle experiment

This separate example opens SUMO-GUI and uses [its own map and counts](../datasets/autonomous_veh). It mixes human-driven vehicles (40%), automated vehicles (30%) and connected automated vehicles (30%).

**Start with one minute.** In [realtwin_av_config.yaml](realtwin_av_config.yaml), change `sim_time: 3600` to `sim_time: 60` and save the file. Each run replaces `tutorials/output/AV/output_AV/`. Copy any files you want to keep first.

```powershell
.\.venv\Scripts\python.exe tutorials\tutorial_autonomous_vehicle.py
```

Watch the vehicles in SUMO-GUI. After the run, find `chatt.sumocfg`, the routes and detector output in `tutorials/output/AV/output_AV/`. To try a different mix, edit `pct_penetration` in the same order as `veh_types`. Keep the total at 100. Set `sim_time` back to `3600` for one hour.

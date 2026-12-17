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
import io
import re
import os
from pathlib import Path
import numpy as np
import pandas as pd
from realtwin.func_lib._c_abstract_scenario.rt_matchup_table_generation import generate_matchup_table


def process_signal_from_utdf(file_utdf: object) -> dict[str, pd.DataFrame]:
    """Process the signal data and return a dictionary of DataFrames.

    Args:
        file_utdf (object): the path to the UTDF file containing signal data.

    Returns:
        dict[str, pd.DataFrame]: A dictionary where keys are table names and values
        are DataFrames containing the data from those tables.
    """

    SignalDict = {}
    current_table = None
    current_table_data = []

    with open(file_utdf, 'r', encoding='utf-8') as f:
        file_lines = f.readlines()

    removal_flag = 0
    for line in file_lines:
        line = line.strip()

        # Check if it's a line to be skipped
        if removal_flag == 1:
            removal_flag = 0
            continue

        # Check if it's a table name (indicated by square brackets)
        if line.startswith("["):
            removal_flag = 1
            if current_table is None:
                # Remove square brackets and ]
                current_table = line[1:-1].split(',')[0].rstrip(']')
            else:
                # Store the previous table data in the dictionary
                if current_table_data:  # Check if there's data to store
                    # Read data as strings
                    df = pd.read_csv(io.StringIO(
                        '\n'.join(current_table_data)), dtype=str)
                    SignalDict[current_table] = df

                # Start a new table
                # Remove the square brackets and extra commas
                current_table = line[1:-1].split(',')[0].rstrip(']')
                current_table_data = []
        else:
            # Accumulate table data
            current_table_data.append(line)

    # Store the last table in the dictionary
    if current_table_data:
        SignalDict[current_table] = pd.read_csv(
            io.StringIO('\n'.join(current_table_data)), dtype=str)

    return SignalDict


# Helper function for sorting: extract the alphabetic base and numeric suffix
def sort_key(movement: str) -> tuple[int, int]:
    """Extracts the base and suffix from a movement string for sorting."""

    base_order = [
        'NBR', 'NBT', 'NBL', 'NER', 'NET', 'NEL',
        'EBR', 'EBT', 'EBL', 'SER', 'SET', 'SEL',
        'SBR', 'SBT', 'SBL', 'SWR', 'SWT', 'SWL',
        'WBR', 'WBT', 'WBL', 'NWR', 'NWT', 'NWL'
    ]
    match = re.match(r"([A-Z]+)(\d*)", movement)
    if match:
        base = match.group(1)
        suffix_str = match.group(2)
        suffix = int(suffix_str) if suffix_str else 0
        try:
            base_index = base_order.index(base)
        except ValueError:
            base_index = len(base_order)
        return (base_index, suffix)
    return (len(base_order), 0)


# Helper function: determine if a value is missing or equivalent to 0 (as a number or string).
def is_missing_or_zero(val) -> bool:
    """Check if a value is missing or equivalent to zero."""

    if pd.isna(val):
        return True
    val_str = str(val).strip()
    if val_str in {"", "0"}:
        return True

    try:
        if float(val_str) == 0:
            return True
    except ValueError:
        pass
    return False


def update_matchup_table(path_matchup_table: str, control_dir: str = "", traffic_dir: str = "",
                         *, is_control_data: bool = True, signal_cache: dict | None = None,
                         traffic_cache: dict | None = None, reviewed_table: pd.DataFrame | None = None) -> pd.DataFrame:
    """ Update the match table with data from user prepared demands and Synchro UTDF file.

    Args:
        path_matchup_table (str): the match table that contains the user input.
        control_dir (str): the directory where the Synchro UTDF files are located.
        traffic_dir (str): the directory where the traffic data files are located.
        Defaults to "", which means the current directory.
        is_control_data (bool): Whether to read Synchro control files. Defaults to True.
        signal_cache: Parsed UTDF tables shared within one matching run, keyed by file name.
        traffic_cache: GridSmart sheets shared within one matching run, keyed by file name.
        reviewed_table: Already checked workbook rows. Write the result to path_matchup_table.

    Returns:
        pd.DataFrame: Completed movement mapping, including manual turn assignments.
    """

    if reviewed_table is None:
        MatchupTable_UserInput = pd.read_excel(path_matchup_table, skiprows=1, dtype=str)
    else:
        MatchupTable_UserInput = reviewed_table.copy()

    # Forward fill missing values in merged columns
    merged_columns = ["JunctionID_OpenDrive", "File_Synchro"]
    MatchupTable_UserInput[merged_columns] = MatchupTable_UserInput[merged_columns].ffill()
    if traffic_cache is None:
        traffic_cache = {}
    requested_calibration = MatchupTable_UserInput["Need calibration?"].eq("Y")
    MatchupTable_UserInput["Need calibration?"] = "Y"

    movement_order = ["NBR", "NBT", "NBL", "NBU", "EBR", "EBT", "EBL", "EBU",
                      "SBR", "SBT", "SBL", "SBU", "WBR", "WBT", "WBL", "WBU"]

    # Process each unique JunctionID_OpenDrive where File_GridSmart has input
    for junction_id in MatchupTable_UserInput["JunctionID_OpenDrive"].unique():
        subset = MatchupTable_UserInput[MatchupTable_UserInput["JunctionID_OpenDrive"] == junction_id]

        # Get the file path from File_GridSmart if available
        file_name = subset["File_GridSmart"].dropna().iloc[0] if not subset["File_GridSmart"].isna().all() else None

        if file_name:
            if not Path(file_name).suffix:
                # Some workbooks use bare junction IDs even at unmeasured sites.
                xls = Path(traffic_dir) / f"{file_name}.xls"
                xlsx = Path(traffic_dir) / f"{file_name}.xlsx"
                if xls.is_file() and xlsx.is_file():
                    raise ValueError(f"Specify the workbook extension for {file_name} in File_GridSmart.")
                details = ["Date_GridSmart", "IntersectionName_GridSmart", "Turn_GridSmart"]
                if (file_name == junction_id and requested_calibration.loc[subset.index].any()
                        and subset[details].isna().all().all() and not xls.exists() and not xlsx.exists()):
                    MatchupTable_UserInput.loc[subset.index, "File_GridSmart"] = None
                    continue
                file_name += ".xlsx" if xlsx.is_file() else ".xls"
                if file_name.endswith(".xlsx"):
                    MatchupTable_UserInput.loc[subset.index, "File_GridSmart"] = file_name
            # Preserve explicit requests to calibrate an otherwise measured site.
            if not requested_calibration.loc[subset.index].any():
                MatchupTable_UserInput.loc[subset.index, "Need calibration?"] = "N"

            # Load the GridSmart file
            gs_file_path = Path(traffic_dir) / file_name

            try:
                if file_name not in traffic_cache:
                    traffic_cache[file_name] = pd.read_excel(gs_file_path, header=None, dtype=str)
                gs_data = traffic_cache[file_name]
            except FileNotFoundError as exc:
                raise FileNotFoundError(f"Missing GridSmart workbook for junction {junction_id}: {gs_file_path}") from exc

            # Extract IntersectionName_GridSmart
            intersection_row = gs_data[gs_data.iloc[:, 0] == "Intersection"].index
            if not intersection_row.empty:
                intersection_col = gs_data.iloc[intersection_row[0], 1:].first_valid_index()
                if intersection_col is not None:
                    intersection_name = gs_data.iloc[intersection_row[0], intersection_col]
                    MatchupTable_UserInput.loc[MatchupTable_UserInput["JunctionID_OpenDrive"]
                                               == junction_id, "IntersectionName_GridSmart"] = intersection_name

            # Extract Date_GridSmart
            date_row = gs_data[gs_data.iloc[:, 0] == "Date"].index
            if not date_row.empty:
                date_col = gs_data.iloc[date_row[0], 1:].first_valid_index()
                if date_col is not None:
                    date_value = gs_data.iloc[date_row[0], date_col]
                    MatchupTable_UserInput.loc[MatchupTable_UserInput["JunctionID_OpenDrive"]
                                               == junction_id, "Date_GridSmart"] = date_value

            # A reviewed junction may intentionally leave unmatched turns blank.
            # Positional guesses here can duplicate a measured turn.
            if subset["Turn_GridSmart"].notna().any():
                continue

            # Identify movement columns outside loop
            movement_columns = {}
            for col in gs_data.columns[1:]:
                for movement in ("Right", "Through", "Left"):
                    if gs_data.iloc[:, col].eq(movement).any():
                        movement_columns[movement] = col

            # Extract Turning Movements
            GridSmartTurns = []

            for direction, prefix in zip(["Northbound", "Eastbound", "Southbound", "Westbound"],
                                         ["NB", "EB", "SB", "WB"]):
                direction_row = gs_data[gs_data.iloc[:, 0] == direction].index
                if not direction_row.empty:
                    movement_row = direction_row[0]

                    # Check if movements exist and add to list
                    if "Right" in movement_columns and pd.notna(gs_data.iloc[movement_row,
                                                                             movement_columns["Right"]]):
                        GridSmartTurns.append(f"{prefix}R")
                    if "Through" in movement_columns and pd.notna(gs_data.iloc[movement_row,
                                                                               movement_columns["Through"]]):
                        GridSmartTurns.append(f"{prefix}T")
                    if "Left" in movement_columns and pd.notna(gs_data.iloc[movement_row,
                                                                            movement_columns["Left"]]):
                        GridSmartTurns.append(f"{prefix}L")
                        GridSmartTurns.append(f"{prefix}U")

            # Sort GridSmartTurns
            GridSmartTurns = sorted(
                GridSmartTurns,
                key=lambda x: movement_order.index(x) if x in movement_order else len(movement_order))

            # Fill Turn_GridSmart column
            rows_to_fill = subset.index.tolist()
            for i, turn in enumerate(GridSmartTurns):
                if i < len(rows_to_fill):
                    if pd.isna(subset.at[rows_to_fill[i], "Turn_GridSmart"]):
                        MatchupTable_UserInput.at[rows_to_fill[i], "Turn_GridSmart"] = turn
                else:
                    print(f'  :There are more turning movements in {file_name} '
                          f'than OpenDrive junction: {junction_id}.')

    if not is_control_data:
        generate_matchup_table(MatchupTable_UserInput, path_matchup_table)
        return MatchupTable_UserInput

    # Initialize a cache for Synchro files to avoid re-reading files
    synchro_cache = signal_cache if signal_cache is not None else {}

    # Process each unique JunctionID_OpenDrive for File_Synchro
    for junction_id in MatchupTable_UserInput["JunctionID_OpenDrive"].unique():
        subset = MatchupTable_UserInput[MatchupTable_UserInput["JunctionID_OpenDrive"] == junction_id]

        # Get the File_Synchro value (if provided)
        file_synchro_name = subset["File_Synchro"].dropna(
        ).iloc[0] if not subset["File_Synchro"].isna().all() else None
        if subset["IntersectionID_Synchro"].dropna().empty:
            continue

        intersection_id_synchro = subset["IntersectionID_Synchro"].dropna().iloc[0]
        # Use the cache if this file was already read
        if file_synchro_name in synchro_cache:
            signal_dict = synchro_cache[file_synchro_name]
        else:
            synchro_file_path = f"{os.path.join(control_dir, file_synchro_name)}"
            signal_dict = process_signal_from_utdf(synchro_file_path)
            synchro_cache[file_synchro_name] = signal_dict

        # Ensure the 'Lanes' table exists
        lanes_df = signal_dict.get('Lanes')
        if lanes_df is None:
            print(f'No "Lanes" table found in "{file_synchro_name}".')
            continue

        # 2.1: Subset rows where INTID equals IntersectionID_Synchro and RECORDNAME is in the allowed list.
        allowed_recordnames = ["Lanes", "Shared", "Phase1",
                               "PermPhase1", "Phase2", "PermPhase2", "Phase3", "PermPhase3"]
        subset_lanes = lanes_df[
            (lanes_df['INTID'].astype(str) == str(intersection_id_synchro)) & (
                lanes_df['RECORDNAME'].astype(str).isin(allowed_recordnames))
        ]

        if subset_lanes.empty:
            if (intersection_id_synchro == junction_id and requested_calibration.loc[subset.index].any()
                    and subset["Turn_Synchro"].isna().all()
                    and not lanes_df["INTID"].astype(str).eq(junction_id).any()):
                MatchupTable_UserInput.loc[subset.index, "IntersectionID_Synchro"] = None
                continue
            raise ValueError(f"No UTDF lane records for intersection {intersection_id_synchro} in {file_synchro_name}.")

        if subset["Turn_Synchro"].notna().any():
            continue

        for col in subset_lanes.columns:
            if not col.endswith('T'):
                continue

            base = col[:-1]  # Extract base like 'XY' from 'XYT'
            try:
                phaseid = subset_lanes.loc[subset_lanes['RECORDNAME'] == 'Phase1', col].values[0]
                shareid_val = subset_lanes.loc[subset_lanes['RECORDNAME'] == 'Shared', col].values[0]
            except IndexError:
                continue  # Skip if 'Phase1' or 'Shared' row not found
            except KeyError:
                continue  # Skip if col not in subset_lanes

            if pd.isna(phaseid) or pd.isna(shareid_val):
                continue  # Skip if any value is missing

            try:
                shareid = int(float(shareid_val))
                # print(shareid)
            except ValueError:
                continue

            if shareid == 0:
                continue

            if shareid in [1, 3] and base + 'L' in subset_lanes.columns:
                # Left turn logic
                l_col = base + 'L'
                l_phase = subset_lanes.loc[subset_lanes['RECORDNAME'] == 'Phase1', l_col].values[0] if not subset_lanes.loc[subset_lanes['RECORDNAME'] == 'Phase1', l_col].empty else np.nan
                l_perm = subset_lanes.loc[subset_lanes['RECORDNAME'] == 'PermPhase1', l_col].values[0] if not subset_lanes.loc[subset_lanes['RECORDNAME'] == 'PermPhase1', l_col].empty else np.nan
                if pd.isna(l_phase) and pd.isna(l_perm):
                    subset_lanes.loc[subset_lanes['RECORDNAME'] == 'PermPhase1', l_col] = phaseid

            if shareid in [2, 3] and base + 'R' in subset_lanes.columns:
                # Right turn logic
                r_col = base + 'R'
                r_phase = subset_lanes.loc[subset_lanes['RECORDNAME'] == 'Phase1', r_col].values[0] if not subset_lanes.loc[subset_lanes['RECORDNAME'] == 'Phase1', r_col].empty else np.nan
                r_perm = subset_lanes.loc[subset_lanes['RECORDNAME'] == 'PermPhase1', r_col].values[0] if not subset_lanes.loc[subset_lanes['RECORDNAME'] == 'PermPhase1', r_col].empty else np.nan
                if pd.isna(r_phase) and pd.isna(r_perm):
                    subset_lanes.loc[subset_lanes['RECORDNAME'] == 'Phase1', r_col] = phaseid

        # 2.2: Reindex the row numbering (reset the index)
        subset_lanes.reset_index(drop=True, inplace=True)

        # Drop columns based on the condition applied to row 1 (first row, index 0)
        cols_to_drop = []
        for col in subset_lanes.columns:
            # Get the value in the first row (row 1)
            val_first = subset_lanes.at[0, col]
            if is_missing_or_zero(val_first):
                # Exception 1: if any value from row 3 onward (i.e. index 2 and beyond) is valid, we keep the column.
                if subset_lanes.shape[0] > 2:
                    subsequent_valid = subset_lanes[col].iloc[2:].apply(
                        lambda x: not is_missing_or_zero(x)).any()
                else:
                    subsequent_valid = False

                # Exception 2: for any column ending with 'R', check if the corresponding XYT column meets the criteria.
                exception2_keep = False
                if col.endswith("R"):
                    col_t = col[:-1] + "T"
                    if col_t in subset_lanes.columns and subset_lanes.shape[0] > 1:
                        try:
                            val_first_t = float(subset_lanes.at[0, col_t])
                            val_second_t = float(
                                subset_lanes.at[1, col_t]) if subset_lanes.shape[0] > 1 else 0
                            if val_first_t > 0 and val_second_t > 1:
                                exception2_keep = True
                        except ValueError:
                            pass

                # Drop the column only if neither exception applies.
                if not subsequent_valid and not exception2_keep:
                    cols_to_drop.append(col)

        # Drop the columns that do not meet the exceptions
        subset_lanes = subset_lanes.copy()
        subset_lanes.drop(columns=cols_to_drop, inplace=True)

        # Finally, get the column names and save them in the variable 'movements',
        # while excluding the unwanted columns
        movements = [col for col in subset_lanes.columns if col not in [
            'RECORDNAME', 'INTID', 'PED', 'HOLD']]

        # Sort the original movements using the sort_key
        sorted_movements = sorted(movements, key=sort_key)

        # For each sorted movement that ends with 'L', immediately add the variant (replace ending 'L' with 'U')
        enhanced_movements = []
        for mov in sorted_movements:
            enhanced_movements.append(mov)
            if mov.endswith("L"):
                variant = mov[:-1] + "U"
                enhanced_movements.append(variant)

        # Fill the Turn_Synchro column for the current JunctionID_OpenDrive
        rows_to_fill = subset.index.tolist()
        for i, movement in enumerate(enhanced_movements):
            if i < len(rows_to_fill):
                if pd.isna(subset.at[rows_to_fill[i], "Turn_Synchro"]):
                    MatchupTable_UserInput.at[rows_to_fill[i], "Turn_Synchro"] = movement
            else:
                print(f'  :There are more turning movements in {file_synchro_name} '
                      f'than OpenDrive junction {junction_id}.')

    # save the updated MatchupTable_UserInput to the same file
    generate_matchup_table(MatchupTable_UserInput, path_matchup_table)
    return MatchupTable_UserInput


def generate_turn_demand(*, path_matchup_table: str | pd.DataFrame,
                         control_dir: str,
                         traffic_dir: str, output_dir: str = "",
                         traffic_cache: dict | None = None) -> list[pd.DataFrame]:
    """ Generate turn demand from user input lookup table and Synchro UTDF files.

    Args:
        path_matchup_table: Reviewed workbook path or the completed movement table.
        traffic_cache: GridSmart sheets already loaded during matching.
        control_dir (str): Directory where Synchro UTDF files are located.
            Defaults to "", which means the current directory.
        output_dir (str): Directory to save the output files.
            Defaults to "", which means the current directory.
        traffic_dir (str): Directory where demand files are located.
            Defaults to "Traffic".

    See Also:
        demand_dir: check sample demand files in datasets/Traffic directory

    Example:
        >>> path_matchup_table = "./MatchupTable_OpenDrive_with user input.xlsx"
        >>> TurnDf, IDRef = generate_turn_demand(path_matchup_table, signal_dir="",
            output_dir="./Output", demand_dir="Traffic")

    Returns:
        list[pd.DataFrame]: A list containing two DataFrames:
            - TurnDf: DataFrame with turn demand data.
            - IDRef: DataFrame with reference IDs for OpenDrive turns (demand lookup table).
    """

    if isinstance(path_matchup_table, str):
        # get the updated lookup table
        try:
            MatchupTable_UserInput = pd.read_excel(path_matchup_table, skiprows=1, dtype=str)
            # MatchupTable_UserInput = update_matchup_table(path_matchup_table, control_dir, traffic_dir)
        except Exception as e:
            raise Exception("Error loading user updated lookup table") from e
    elif isinstance(path_matchup_table, pd.DataFrame):
        MatchupTable_UserInput = path_matchup_table.copy()
    else:
        raise ValueError("path_matchup_table must be a string or a DataFrame.")

    merged_columns = ["JunctionID_OpenDrive", "File_Synchro"]
    MatchupTable_UserInput[merged_columns] = MatchupTable_UserInput[merged_columns].ffill()

    turn_values = ["NBR", "NBT", "NBL", "NBU", "EBR", "EBT", "EBL", "EBU",
                   "SBR", "SBT", "SBL", "SBU", "WBR", "WBT", "WBL", "WBU"]
    TurnDf_list = []
    IDRef_list = []

    # Process each unique JunctionID_OpenDrive where File_GridSmart has input
    for junction_id in MatchupTable_UserInput["JunctionID_OpenDrive"].unique():
        subset = MatchupTable_UserInput[MatchupTable_UserInput["JunctionID_OpenDrive"] == junction_id]

        # Get the file path from File_GridSmart if available
        file_name = subset["File_GridSmart"].dropna().iloc[0] if not subset["File_GridSmart"].isna().all() else None

        if file_name:
            if '.' not in Path(file_name).name:
                file_name = file_name + '.xls'            
            # Retrieve the IntersectionName_GridSmart
            intersection_name = subset["IntersectionName_GridSmart"].dropna().iloc[0] if not subset["IntersectionName_GridSmart"].isna().all() else "Unknown"
            df_lookup = subset.loc[subset.Turn_GridSmart.isin(turn_values), [
                "Turn_GridSmart", "FromRoadID_OpenDrive", "ToRoadID_OpenDrive"
            ]].rename(columns={
                "Turn_GridSmart": "Turn", "FromRoadID_OpenDrive": "OpenDriveFromID",
                "ToRoadID_OpenDrive": "OpenDriveToID",
            })
            df_lookup["IntersectionName"] = intersection_name
            IDRef_list.append(df_lookup)
            gs_file_path = os.path.join(traffic_dir, file_name)
            df = (traffic_cache or {}).get(file_name)
            if df is None:
                df = pd.read_excel(gs_file_path, header=None)

            # Find the first row that contains a time value in the first column
            time_row_index = df[df[0].astype(str).str.match(r'^\d{1,2}:\d{2}$', na=False)].index.min()

            # Determine the starting row for data extraction
            start_row = time_row_index - 2 if pd.notna(time_row_index) else None

            if start_row is not None:
                # The direction row spans several columns in the original sheet.
                directions = df.iloc[start_row].ffill().fillna("")
                turns = df.iloc[start_row + 1].fillna("")
                df_data = df.iloc[start_row + 2:].copy()
                df_data.columns = directions.astype(str) + turns.astype(str)

                # Remove spaces from column names
                df_data.columns = [col.replace(" ", "") for col in df_data.columns]

                # Rename the first column to "Time"
                df_data.columns = ["Time", *df_data.columns[1:]]

                # Exclude spacer columns within merged headers, retaining the time column.
                df_data = df_data.loc[:, (turns.ne('').to_numpy()) | (df.columns == 0)]

                # Drop data of "Total"
                df_data = df_data[df_data["Time"] != "Total"]

                # Convert data columns to numeric
                for col in df_data.columns[1:]:  # Excluding 'Time' column
                    df_data[col] = pd.to_numeric(df_data[col], errors='coerce').fillna(0).astype(int)

                # Remove 'Unassigned' columns
                df_data = df_data.loc[:, ~df_data.columns.str.contains(r'Unassigned', na=False)]

                # Standardize column names for directions
                df_data.columns = [col.replace("Northbound", "NB")
                                   .replace("Southbound", "SB")
                                   .replace("Westbound", "WB")
                                   .replace("Eastbound", "EB") for col in df_data.columns]

                # Define expected columns and ensure all are present
                expected_columns = ["IntersectionName", "Time", "NBR", "NBT", "NBL", "NBU",
                                    "EBR", "EBT", "EBL", "EBU", "SBR", "SBT", "SBL", "SBU",
                                    "WBR", "WBT", "WBL", "WBU"]
                df_data = df_data.reindex(columns=expected_columns, fill_value="")
                # df_data = df_data.reindex(columns=expected_columns, fill_value=None)

                df_data["IntersectionName"] = intersection_name

                # Append processed data to list
                TurnDf_list.append(df_data)

    if not TurnDf_list:
        raise ValueError("No GridSmart time intervals found. Check File_GridSmart and the Traffic directory.")
    TurnDf = pd.concat(TurnDf_list, ignore_index=True)
    IDRef = pd.concat(IDRef_list, ignore_index=True)
    IDRef = IDRef[["IntersectionName", "Turn", "OpenDriveFromID", "OpenDriveToID"]]

    if output_dir:
        # Ensure the output directory exists
        os.makedirs(output_dir, exist_ok=True)
        # Save the DataFrame to a CSV file
        TurnDf.to_excel(os.path.join(output_dir, "GridSmart_demand.xlsx"), index=False)
        IDRef.to_excel(os.path.join(output_dir, "GridSmart_lookuptable.xlsx"), index=False)

    # replace "" to numpy.nan
    # TurnDf = TurnDf.replace("", np.nan)
    # IDRef = IDRef.replace("", np.nan)
    IDRef = IDRef.dropna(subset=['OpenDriveFromID', 'OpenDriveToID'])

    # drop '' in column OpenDriveFromID and OpenDriveToID
    IDRef = IDRef[IDRef["OpenDriveFromID"].astype(str) != ""]
    IDRef = IDRef[IDRef["OpenDriveToID"].astype(str) != ""]
    return [TurnDf, IDRef]

# if __name__ == "__main__":
#     path_matchup_table = "./MatchupTable_OpenDrive_with user input.xlsx"
#     output_dir = "./"
#     TurnDf, IDRef = generate_turn_demand(path_matchup_table, output_dir="./")

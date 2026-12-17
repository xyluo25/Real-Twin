##############################################################
# Created Date: Thursday, November 19th 2026
# Contact Info: luoxiangyong01@gmail.com
# Author/Copyright: Mr. Xiangyong Luo
##############################################################

"""Prepare Chicago Roosevelt turning counts with SUMO or RTDB link IDs."""

import os
from datetime import date, datetime, time, timedelta
from math import isfinite
from pathlib import Path
from typing import Literal
from xml.etree import ElementTree

import pandas as pd
import sumolib

if __package__:
    from realtwin_tool.tool_rt.get_traffic_int_id_from_lon_lat import (
        get_traffic_int_id_from_lon_lat,
    )
else:
    from get_traffic_int_id_from_lon_lat import get_traffic_int_id_from_lon_lat


CSV_COLUMNS = [
    "turn_flow_id",
    "link_id_from",
    "link_id_to",
    "veh_type",
    "veh_count",
    "time_from",
    "time_to",
]
APPROACHES = ("NB", "EB", "SB", "WB")
DIRECTIONS = dict(
    zip(("northbound", "eastbound", "southbound", "westbound"), APPROACHES)
)
TURN_CODES = {"right": "R", "thru": "T", "through": "T", "left": "L", "uturn": "U"}
INTERVAL = timedelta(minutes=15)


def _read_turn_counts(path: Path) -> pd.DataFrame:
    """Read one GridSmart workbook into timed, directional turning observations."""
    # Opening a stream also supports the OOXML workbooks named .xls.
    with path.open("rb") as source:
        rows = pd.read_excel(source, header=None, engine="openpyxl")
    labels = rows[0].astype("string").str.strip().str.lower()
    date_values = rows.loc[labels.eq("date"), 1]
    time_headers = rows.index[labels.eq("time")]
    if len(date_values) != 1 or len(time_headers) != 1 or time_headers[0] == 0:
        raise ValueError(f"{path.name} must have a Date and a two-row Time header.")

    report_date = date_values.iloc[0]
    if isinstance(report_date, datetime):
        report_date = report_date.date()
    elif not isinstance(report_date, date):
        try:
            report_date = datetime.strptime(
                str(report_date).strip().zfill(8), "%m%d%Y"
            ).date()
        except ValueError as exc:
            raise ValueError(
                f"Invalid survey date in {path.name}. Expected MMDDYYYY."
            ) from exc

    header_row = time_headers[0]
    approaches = rows.iloc[header_row - 1, 1:].ffill()
    turn_columns = {}
    for column, label in rows.iloc[header_row, 1:].dropna().items():
        turn = str(label).strip().lower()
        if turn in {"total", "unassigned"}:
            continue
        approach = DIRECTIONS.get(str(approaches[column]).strip().lower())
        turn_code = TURN_CODES.get(turn, turn.upper())
        if approach is None or turn_code not in {"R", "T", "L", "U"}:
            raise ValueError(f"Unrecognized movement header {label!r} in {path.name}.")
        turn_columns[column] = approach + turn_code
    if not turn_columns or len(set(turn_columns.values())) != len(turn_columns):
        raise ValueError(f"{path.name} must identify each approach and turn once.")

    interval_starts = {}
    for row_number, value in rows.iloc[header_row + 1 :, 0].dropna().items():
        label = str(value).strip()
        if label.lower() in {"", "total"}:
            continue
        try:
            starts_at = (
                value
                if isinstance(value, time)
                else datetime.strptime(label, "%H:%M").time()
            )
        except ValueError as exc:
            raise ValueError(f"Invalid interval {label!r} in {path.name}.") from exc
        if starts_at.minute % 15 or starts_at.second or starts_at.microsecond:
            raise ValueError(
                f"Interval {label!r} in {path.name} must start on a 15-minute boundary."
            )
        interval_starts[row_number] = datetime.combine(report_date, starts_at)

    if not interval_starts or len(set(interval_starts.values())) != len(
        interval_starts
    ):
        raise ValueError(f"{path.name} must contain distinct turning-count intervals.")

    counts = rows.loc[list(interval_starts), list(turn_columns)].rename(
        columns=turn_columns
    )
    counts["time_from"] = pd.Series(interval_starts)
    counts = counts.melt(
        id_vars="time_from", var_name="traffic_turn", value_name="veh_count"
    )
    try:
        vehicles = pd.to_numeric(counts["veh_count"], errors="raise").fillna(0)
    except ValueError as exc:
        raise ValueError(f"Invalid vehicle count in {path.name}.") from exc
    if vehicles.lt(0).any() or vehicles.mod(1).ne(0).any():
        raise ValueError(
            f"{path.name} contains a count that is not a nonnegative integer."
        )

    counts["veh_count"] = vehicles.astype("int64")
    return counts


def _sumo_edge(road_id: str, edges: dict[str, tuple[str, str]]) -> str:
    """Resolve the exact edge ID or the older workbook's unsigned ID."""
    if road_id in edges:
        return road_id
    if f"-{road_id}" in edges:
        return f"-{road_id}"
    raise ValueError(f"MatchupTable road {road_id!r} is missing from the SUMO network.")


def _read_matchup(
    path: Path, network_path: Path, junction_ids: set[str]
) -> pd.DataFrame:
    """Build a lookup of observed turn codes to connected SUMO edge pairs."""
    network = ElementTree.parse(network_path)
    edges = {
        edge.attrib["id"]: (edge.attrib["from"], edge.attrib["to"])
        for edge in network.findall("edge")
        if "from" in edge.attrib and "to" in edge.attrib
    }
    connections = {
        (row.attrib["from"], row.attrib["to"]) for row in network.findall("connection")
    }
    fields = [
        "JunctionID_OpenDrive",
        "Bearing",
        "FromRoadID_OpenDrive",
        "ToRoadID_OpenDrive",
        "Turn",
        "Turn_GridSmart",
    ]
    table = pd.read_excel(
        path, skiprows=1, usecols=fields, dtype="string", engine="openpyxl"
    )
    table["JunctionID_OpenDrive"] = table["JunctionID_OpenDrive"].ffill().str.strip()
    table = table.loc[table["JunctionID_OpenDrive"].isin(junction_ids), fields].fillna(
        ""
    )

    matches = []
    for junction, bearing, road_from, road_to, turn, observed_turn in table.itertuples(
        index=False, name=None
    ):
        if not road_to:
            continue
        bearing = float(bearing)
        if not isfinite(bearing):
            raise ValueError(f"Nonfinite approach bearing at junction {junction}.")
        approach = APPROACHES[int((bearing + 45) % 360 // 90)]
        # Explicit report labels disambiguate nearby exits with the same SUMO turn.
        traffic_turn = observed_turn.strip().upper()
        if traffic_turn:
            if traffic_turn[:2] != approach or traffic_turn[2:] not in {
                "R",
                "T",
                "L",
                "U",
            }:
                raise ValueError(
                    f"GridSmart turn {traffic_turn!r} conflicts with the bearing "
                    f"of {road_from} at junction {junction}."
                )
        else:
            turn_code = TURN_CODES.get(turn.strip().lower())
            if turn_code is None:
                raise ValueError(
                    f"Unrecognized SUMO turn {turn!r} at junction {junction}."
                )
            traffic_turn = approach + turn_code

        edge_from = _sumo_edge(road_from.strip(), edges)
        edge_to = _sumo_edge(road_to.strip(), edges)
        if (edge_from, edge_to) not in connections or (
            edges[edge_from][1] != junction or edges[edge_to][0] != junction
        ):
            raise ValueError(
                f"{edge_from} -> {edge_to} is not a connection at {junction}."
            )
        matches.append((junction, traffic_turn, edge_from, edge_to))

    return pd.DataFrame(
        matches, columns=["junction_id", "traffic_turn", "link_id_from", "link_id_to"]
    )


def build_turning_flows(dataset: Path) -> pd.DataFrame:
    """Join surveyed 15-minute counts to SUMO links through the matchup workbook.

    Timestamps retain the report's local date and clock time. Reports supply
    aggregate counts, which use RTDB's default `car` vehicle type.
    """
    network_path = dataset / "updated.net.xml"
    traffic = dataset / "Traffic"
    junction_matches = get_traffic_int_id_from_lon_lat(network_path, traffic)
    if not junction_matches:
        raise ValueError(f"No traffic workbooks found in {traffic}.")
    junction_by_workbook = {
        filename: match if isinstance(match, str) else str(match["junction_id"])
        for filename, match in junction_matches.items()
    }

    lookup = _read_matchup(
        dataset / "MatchupTable_updated.xlsx",
        network_path,
        set(junction_by_workbook.values()),
    ).drop_duplicates()
    ambiguous = lookup.loc[
        lookup.duplicated(["junction_id", "traffic_turn"], keep=False)
    ]
    if not ambiguous.empty:
        raise ValueError(
            "Multiple network connections match a traffic turn.\n"
            f"{ambiguous.to_string(index=False)}"
        )

    observations = pd.concat(
        [
            _read_turn_counts(traffic / filename).assign(
                junction_id=junction, workbook=filename
            )
            for filename, junction in junction_by_workbook.items()
        ],
        ignore_index=True,
    )
    rows = observations.merge(
        lookup, on=["junction_id", "traffic_turn"], how="left", validate="many_to_one"
    )
    has_links = rows["link_id_from"].notna()
    unmatched_counts = rows.loc[~has_links & rows["veh_count"].gt(0)]
    if not unmatched_counts.empty:
        unmatched_turns = unmatched_counts.groupby(["workbook", "traffic_turn"])[
            "veh_count"
        ].sum()
        raise ValueError(
            f"Positive counts have no mapped turn:\n{unmatched_turns.to_string()}"
        )

    rows = (
        rows.loc[has_links]
        .sort_values(["time_from", "junction_id", "traffic_turn"])
        .reset_index(drop=True)
    )
    if rows.empty or rows.duplicated(["link_id_from", "link_id_to", "time_from"]).any():
        raise ValueError("Expected one observation per matched link pair and interval.")
    rows["turn_flow_id"] = rows.index + 1
    rows["veh_type"] = "car"
    rows["time_to"] = rows["time_from"] + INTERVAL
    return rows[CSV_COLUMNS]


def _with_rtdb_link_ids(counts: pd.DataFrame, network_path: Path) -> pd.DataFrame:
    """Match directed SUMO geometry to links in the configured RTDB."""
    import django
    from django.apps import apps

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "realtwin_dbms.settings")
    if not apps.ready:
        django.setup()

    from django.contrib.gis.geos import LineString

    from api.models import Link

    edge_ids = set(counts["link_id_from"]) | set(counts["link_id_to"])
    network = sumolib.net.readNet(str(network_path), withConnections=False)
    edges_by_shape = {}
    for edge_id in sorted(edge_ids):
        edge = network.getEdge(edge_id)
        shape = edge.getRawShape() or edge.getShape()
        coordinates = tuple(network.convertXY2LonLat(x, y) for x, y in shape)
        if len(coordinates) < 2:
            raise ValueError(f"SUMO edge {edge_id} requires a line geometry.")
        if coordinates in edges_by_shape:
            raise ValueError(
                f"SUMO edges {edges_by_shape[coordinates]} and {edge_id} "
                "share the same directed geometry."
            )
        edges_by_shape[coordinates] = edge_id

    # Use the same projected, directed geometry as the SUMO link converter.
    geometries = [LineString(coordinates, srid=4326) for coordinates in edges_by_shape]
    rtdb_links = Link.objects.filter(geom__in=geometries).values_list(
        "link_id", "node_id_from_id", "node_id_to_id", "geom"
    )
    matched_links = {}
    for link_id, node_from, node_to, geometry in rtdb_links:
        edge_id = edges_by_shape[geometry.coords]
        if edge_id in matched_links:
            raise ValueError(f"Multiple RTDB links match SUMO edge {edge_id}.")
        matched_links[edge_id] = (str(link_id), node_from, node_to)

    missing_edges = sorted(edge_ids - matched_links.keys())
    if missing_edges:
        raise ValueError(
            f"The configured RTDB has no matching geometry for {', '.join(missing_edges)}."
        )
    link_matches = pd.DataFrame.from_dict(
        matched_links, orient="index", columns=["link_id", "node_id_from", "node_id_to"]
    )

    incoming_node = counts["link_id_from"].map(link_matches["node_id_to"])
    outgoing_node = counts["link_id_to"].map(link_matches["node_id_from"])
    if incoming_node.isna().any() or incoming_node.ne(outgoing_node).any():
        raise ValueError("Matched RTDB links must share a node at each turn.")

    return counts.assign(
        link_id_from=counts["link_id_from"].map(link_matches["link_id"]),
        link_id_to=counts["link_id_to"].map(link_matches["link_id"]),
    )


def demand_mapping(
    *,
    link_id_type: Literal["sumo", "rtdb"] = "sumo",
    output_path: str | Path | None = None,
) -> Path:
    """Write the Chicago Roosevelt turning-flow CSV and return its path.

    Args:
        link_id_type: Export SUMO edge IDs or link UUIDs from the configured RTDB.
        output_path: Optional custom destination. Each ID type has its own
            default filename under `output/RTDB`.
    """
    if link_id_type not in ("sumo", "rtdb"):
        raise ValueError("link_id_type must be 'sumo' or 'rtdb'.")

    dataset = Path(__file__).resolve().parent
    exports = dataset / "output" / "RTDB"
    counts = build_turning_flows(dataset)
    if link_id_type == "rtdb":
        counts = _with_rtdb_link_ids(counts, dataset / "updated.net.xml")
        default_name = "roosevelt_rt_turning_flow.csv"
    else:
        default_name = "roosevelt_turning_flow.csv"

    csv_path = Path(output_path) if output_path is not None else exports / default_name
    counts.to_csv(csv_path, index=False, date_format="%Y-%m-%d %H:%M:%S")
    return csv_path


if __name__ == "__main__":
    print(demand_mapping())

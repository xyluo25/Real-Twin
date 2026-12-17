##############################################################
# Created Date: Thursday, November 19th 2026
# Contact Info: luoxiangyong01@gmail.com
# Author/Copyright: Mr. Xiangyong Luo
##############################################################

"""Map GridSmart traffic reports directly to SUMO network links."""

from datetime import date, datetime, time, timedelta
from math import isfinite
from pathlib import Path

import pandas as pd
import sumolib
from pyproj import Geod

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
    "link_from_geom",
    "link_to_geom",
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


def _turning_flow_rows(
    observations: pd.DataFrame, lookup: pd.DataFrame
) -> pd.DataFrame:
    """Map unique turn pairs and format the surveyed counts for CSV export."""
    ambiguous = lookup.loc[
        lookup.duplicated(["junction_id", "traffic_turn"], keep=False)
    ]
    if not ambiguous.empty:
        raise ValueError(
            "Multiple network connections match a traffic turn.\n"
            f"{ambiguous.to_string(index=False)}"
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
    return rows


def map_traffic_with_network(
    path_traffic: str | Path,
    path_net: str | Path,
    output_path: str | Path | None = None,
) -> Path:
    """Write turning-flow counts with SUMO link IDs and WGS84 link geometry.

    Each link geometry is a WKT LINESTRING in longitude, latitude order.

    Args:
        path_traffic: Directory of GridSmart workbooks with intersection coordinates.
        path_net: SUMO network XML with a geographic projection.
        output_path: Optional destination CSV. Defaults to
            `<network>_traffic_flow.csv` beside the network.

    Returns:
        Path to the generated CSV.

    Raises:
        ValueError: A positive count has no network turn, a reported turn
            matches multiple link pairs, or a link has unusable geometry.
    """
    network_path = Path(path_net)
    traffic_dir = Path(path_traffic)
    junction_matches = get_traffic_int_id_from_lon_lat(network_path, traffic_dir)
    if not junction_matches:
        raise ValueError(f"No traffic workbooks found in {traffic_dir}.")
    observations = pd.concat(
        [
            _read_turn_counts(traffic_dir / filename).assign(
                junction_id=match if isinstance(match, str) else match["junction_id"],
                workbook=filename,
            )
            for filename, match in junction_matches.items()
        ],
        ignore_index=True,
    )
    network = sumolib.net.readNet(str(network_path))
    geodesic = Geod(ellps="WGS84")
    # Clockwise change in compass sector from the incoming to the outgoing lane.
    turn_by_offset = ("T", "R", "U", "L")
    matches = []

    for junction_id, junction_counts in observations.groupby("junction_id"):
        junction = network.getNode(junction_id)
        connected_pairs = [
            (incoming, outgoing)
            for incoming in junction.getIncoming()
            for outgoing in incoming.getOutgoing()
        ]
        approach_sectors = {}
        departure_sectors = {}
        for toward_junction, edges, sectors in (
            (True, {incoming for incoming, _ in connected_pairs}, approach_sectors),
            (False, {outgoing for _, outgoing in connected_pairs}, departure_sectors),
        ):
            for edge in edges:
                shape = edge.getLanes()[0].getShape()
                points = reversed(shape) if toward_junction else iter(shape)
                endpoint = next(points, None)
                adjacent = next((point for point in points if point != endpoint), None)
                if endpoint is None or adjacent is None:
                    raise ValueError(
                        f"SUMO link {edge.getID()} requires a usable lane shape."
                    )
                start, end = (
                    (adjacent, endpoint) if toward_junction else (endpoint, adjacent)
                )
                bearing, _, _ = geodesic.inv(
                    *network.convertXY2LonLat(*start), *network.convertXY2LonLat(*end)
                )
                if not isfinite(bearing):
                    raise ValueError(
                        f"Could not measure the bearing of SUMO link {edge.getID()}."
                    )
                sectors[edge.getID()] = int((bearing + 45) % 360 // 90)

        reported_turns = set(junction_counts["traffic_turn"])
        for incoming, outgoing in connected_pairs:
            link_from = incoming.getID()
            link_to = outgoing.getID()
            approach = approach_sectors[link_from]
            offset = (departure_sectors[link_to] - approach) % len(APPROACHES)
            traffic_turn = APPROACHES[approach] + turn_by_offset[offset]
            if traffic_turn in reported_turns:
                matches.append((junction_id, traffic_turn, link_from, link_to))

    lookup = pd.DataFrame(
        matches, columns=["junction_id", "traffic_turn", "link_id_from", "link_id_to"]
    )
    flows = _turning_flow_rows(observations, lookup)
    link_ids = set(flows["link_id_from"]) | set(flows["link_id_to"])
    geometry_by_link = {}
    for link_id in link_ids:
        edge = network.getEdge(link_id)
        shape = edge.getRawShape() or edge.getShape()
        if not shape or len(shape) < 2:
            raise ValueError(f"SUMO link {link_id} requires at least two shape points.")
        wkt_points = []
        for x, y in shape:
            lon, lat = network.convertXY2LonLat(x, y)
            if not (isfinite(lon) and isfinite(lat)):
                raise ValueError(f"Could not project the shape of SUMO link {link_id}.")
            wkt_points.append(f"{lon} {lat}")
        geometry_by_link[link_id] = f"LINESTRING ({', '.join(wkt_points)})"
    flows["link_from_geom"] = flows["link_id_from"].map(geometry_by_link)
    flows["link_to_geom"] = flows["link_id_to"].map(geometry_by_link)

    output_path_ = (
        Path(output_path)
        if output_path is not None
        else network_path.with_name(
            f"{network_path.stem.removesuffix('.net')}_traffic_flow.csv"
        )
    )
    flows.to_csv(
        output_path_, columns=CSV_COLUMNS, index=False, date_format="%Y-%m-%d %H:%M:%S"
    )
    return output_path_


if __name__ == "__main__":
    path_traffic = "./Traffic/"
    path_net = "./updated.net.xml"
    path_output = "./roosevelt_traffic_flow.csv"
    map_traffic_with_network(path_traffic, path_net, path_output)

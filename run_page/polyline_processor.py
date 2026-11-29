from typing import List, Tuple
import polyline
import os
import math
from haversine import haversine

try:
    IGNORE_POLYLINE = (
        polyline.decode(os.getenv("IGNORE_POLYLINE"))
        if os.getenv("IGNORE_POLYLINE")
        else []
    )
except Exception:
    print("IGNORE_POLYLINE is not a valid polyline")
    exit(1)

try:
    IGNORE_RANGE = int(os.getenv("IGNORE_RANGE", "0")) / 1000
    IGNORE_START_END_RANGE = int(os.getenv("IGNORE_START_END_RANGE", "0")) / 1000
except ValueError:
    print("IGNORE_RANGE or IGNORE_START_END_RANGE is not a number")
    exit(1)


def point_distance_in_range(
    point: Tuple[float], center_point: Tuple[float], distance: int
) -> bool:
    return haversine(point, center_point) < distance


def point_in_list_points_range(
    point: Tuple[float], points: List[Tuple[float]], distance: int
) -> bool:
    return any([point_distance_in_range(point, p, distance) for p in points])


def range_hiding(
    polyline: List[Tuple[float]], points: List[Tuple[float]], distance: int
) -> List[Tuple[float]]:
    return [
        point
        for point in polyline
        if not point_in_list_points_range(point, points, distance)
    ]


def start_end_hiding(polyline: List[Tuple[float]], distance: int) -> List[Tuple[float]]:
    if distance <= 0:
        return polyline
    start_index, end_index = len(polyline), -1

    starting_distance = 0
    for i in range(1, len(polyline)):
        starting_distance += haversine(polyline[i], polyline[i - 1])
        if starting_distance > distance:
            start_index = i
            break

    ending_distance = 0
    for i in range(len(polyline) - 2, -1, -1):
        ending_distance += haversine(polyline[i], polyline[i + 1])
        if ending_distance > distance:
            end_index = i
            break

    if start_index >= end_index:
        return []

    return polyline[start_index : end_index + 1]


def crosses_hidden_area(start, end, centers, distance):
    """Also reject sparse segments that cross a privacy circle between vertices."""
    if distance <= 0:
        return False
    for lat, lon in centers:
        scale = math.cos(math.radians(lat))

        def xy(point):
            return (
                math.radians((point[1] - lon + 180) % 360 - 180) * 6371 * scale,
                math.radians(point[0] - lat) * 6371,
            )

        ax, ay = xy(start)
        bx, by = xy(end)
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        t = max(0, min(1, -(ax * dx + ay * dy) / length)) if length else 0
        if (ax + t * dx) ** 2 + (ay + t * dy) ** 2 <= (distance * 1.01) ** 2:
            return True
    return False


def filter_out(polyline_str):
    if not polyline_str:
        return
    pl = polyline.decode(polyline_str)
    if not pl:
        return polyline_str

    new_pl = start_end_hiding(pl, IGNORE_START_END_RANGE)
    # Keep one continuous visible segment. Joining points across a hidden area
    # would draw an invented straight line through that area.
    segments, segment = [], []
    for point in new_pl:
        hidden = point_in_list_points_range(point, IGNORE_POLYLINE, IGNORE_RANGE)
        if IGNORE_START_END_RANGE > 0:
            hidden |= point_in_list_points_range(
                point, [pl[0], pl[-1]], IGNORE_START_END_RANGE
            )
        crossing = segment and (
            crosses_hidden_area(segment[-1], point, IGNORE_POLYLINE, IGNORE_RANGE)
            or crosses_hidden_area(
                segment[-1], point, [pl[0], pl[-1]], IGNORE_START_END_RANGE
            )
        )
        if hidden or crossing:
            if len(segment) >= 2:
                segments.append(segment)
            segment = []
        if not hidden:
            segment.append(point)
    if len(segment) >= 2:
        segments.append(segment)
    if not segments:
        return
    longest = max(
        segments,
        key=lambda points: sum(haversine(a, b) for a, b in zip(points, points[1:])),
    )
    return polyline.encode(longest)

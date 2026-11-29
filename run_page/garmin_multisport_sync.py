"""Import Garmin summaries without losing sport types or GPS-less activities."""

import argparse
import datetime as dt
import json
import math
import os
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

import polyline
from garminconnect.client import Client

from generator.db import Activity, init_db
from polyline_processor import filter_out

ROOT = Path(__file__).resolve().parent.parent
PUBLISHED_SPORTS = {"Run", "Walk", "Hike", "Kayak", "Ride", "TrackMe"}


def sport_type(key):
    if "running" in key:
        return "Run"
    if "cycling" in key or key in {"biking", "mountain_biking"}:
        return "Ride"
    return {
        "hiking": "Hike",
        "walking": "Walk",
        # Garmin exports Track Me recordings under its generic 'other' type.
        "other": "TrackMe",
        "track_me": "TrackMe",
        "strength_training": "Strength",
        "yoga": "Yoga",
        "pilates": "Pilates",
        "meditation": "Meditation",
        "basketball": "Basketball",
        "kayaking_v2": "Kayak",
        "swimming": "Swim",
        "lap_swimming": "Swim",
        "open_water_swimming": "Swim",
    }.get(key, key.replace("_", " ").title() or "Other")


def timestamp(value):
    return str(value or "").replace("T", " ")[:19]


def utc_timestamp(value):
    if not value:
        return ""
    parsed = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo:
        parsed = parsed.astimezone(dt.timezone.utc)
    return parsed.strftime("%Y-%m-%d %H:%M:%S")


def inside_ring(x, y, ring):
    inside = False
    for i, (x1, y1, *_) in enumerate(ring):
        x2, y2, *_ = ring[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def contains(geometry, lon, lat):
    polygons = (
        geometry["coordinates"]
        if geometry["type"] == "MultiPolygon"
        else [geometry["coordinates"]]
    )
    return any(
        inside_ring(lon, lat, rings[0])
        and not any(inside_ring(lon, lat, hole) for hole in rings[1:])
        for rings in polygons
    )


class Locations:
    """Resolve broad administrative regions locally; no GPS is sent to a geocoder."""

    def __init__(self):
        self.us = json.loads(
            (ROOT / "run_page/us-states.json").read_text(encoding="utf-8")
        )["features"]
        self.cn = json.loads(
            (ROOT / "src/assets/china-provinces.json").read_text(encoding="utf-8")
        )["features"]
        self.world = json.loads(
            (ROOT / "src/static/world.zh.json").read_text(encoding="utf-8")
        )["features"]
        self.cache = {}

    def resolve(self, point):
        if (
            not point
            or len(point) != 2
            or not all(isinstance(n, (int, float)) and math.isfinite(n) for n in point)
        ):
            return None
        lat, lon = point
        if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
            return None
        key = (round(lat, 3), round(lon, 3))
        if key in self.cache:
            return self.cache[key]
        result = None
        for features, code, country in [
            (self.us, "US", "United States"),
            (self.cn, "CN", "China"),
        ]:
            for feature in features:
                if contains(feature["geometry"], lon, lat):
                    result = {
                        "country": country,
                        "country_code": code,
                        "region": feature["properties"]["name"],
                    }
                    break
            if result:
                break
        if not result:
            for feature in self.world:
                if contains(feature["geometry"], lon, lat):
                    p = feature["properties"]
                    result = {
                        "country": p["name"],
                        "country_code": p["iso_a2"],
                        "region": None,
                    }
                    break
        self.cache[key] = result
        return result


def read_route(path):
    root = ElementTree.parse(path).getroot()
    segments = []
    for segment in root.findall(".//{*}trkseg"):
        points = [
            (float(p.attrib["lat"]), float(p.attrib["lon"]))
            for p in segment.findall("{*}trkpt")
        ]
        if len(points) >= 2:
            segments.extend(points)
    return polyline.encode(segments) if len(segments) >= 2 else None


def cropped_duplicate(legacy, native):
    """Match a cropped legacy export to one Garmin recording conservatively."""
    if legacy.type != native.type or not legacy.start_date or not native.start_date:
        return False
    if not legacy.summary_polyline or not native.summary_polyline:
        return False
    start = dt.datetime.fromisoformat(utc_timestamp(legacy.start_date))
    other_start = dt.datetime.fromisoformat(utc_timestamp(native.start_date))
    duration = (
        legacy.elapsed_time or legacy.moving_time or dt.timedelta()
    ).total_seconds()
    other_duration = (
        native.elapsed_time or native.moving_time or dt.timedelta()
    ).total_seconds()
    if (
        min(duration, other_duration) < 300
        or abs((start - other_start).total_seconds()) > 900
    ):
        return False
    end = start + dt.timedelta(seconds=duration)
    other_end = other_start + dt.timedelta(seconds=other_duration)
    overlap = (min(end, other_end) - max(start, other_start)).total_seconds()
    if (
        abs((end - other_end).total_seconds()) > 900
        or overlap / min(duration, other_duration) < 0.85
        or overlap / max(duration, other_duration) < 0.75
        or not native.distance
        or not 0.65 <= (legacy.distance or 0) / native.distance <= 1.15
    ):
        return False
    points = polyline.decode(legacy.summary_polyline)
    route = polyline.decode(native.summary_polyline)
    if len(points) < 2 or len(route) < 2:
        return False
    # The legacy route can be much sparser than Garmin's. Compare with segments,
    # not just sampled vertices, so simplification alone does not prevent a match.
    scale = math.cos(math.radians(points[0][0]))
    route_xy = [(lon * scale * 111195, lat * 111195) for lat, lon in route]

    def near_route(point):
        lat, lon = point
        x, y = lon * scale * 111195, lat * 111195
        for (ax, ay), (bx, by) in zip(route_xy, route_xy[1:]):
            dx, dy = bx - ax, by - ay
            length = dx * dx + dy * dy
            t = (
                max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / length))
                if length
                else 0
            )
            if (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2 <= 100**2:
                return True
        return False

    samples = points[:: max(1, len(points) // 20)]
    return sum(near_route(p) for p in samples) / len(samples) >= 0.8


def sync(client, db_path, output, gpx_dir):
    session = init_db(str(db_path))
    rows = session.query(Activity).all()
    metadata = {}
    locations = Locations()
    summaries = []
    for start in range(0, 100000, 100):
        page = client.connectapi(
            "/activitylist-service/activities/search/activities",
            params={"start": start, "limit": 100},
        )
        if not page:
            break
        summaries.extend(page)
    gpx_dir.mkdir(parents=True, exist_ok=True)
    recovered = failures = duplicates = added = 0
    for item in summaries:
        source_id = item["activityId"]
        local = timestamp(item.get("startTimeLocal") or item.get("startDateLocal"))
        utc = timestamp(item.get("startTimeGMT") or item.get("startDateGMT"))
        if not local or not utc:
            raise ValueError("Garmin activity is missing its start timestamp")
        distance = float(item.get("distance") or 0)
        matches = [
            r
            for r in rows
            if r.run_id == -int(source_id)
            or (
                r.type
                == sport_type(item.get("activityType", {}).get("typeKey", "other"))
                and (
                    utc_timestamp(r.start_date) == utc
                    or (not r.start_date and r.start_date_local == local)
                )
                and abs((r.distance or 0) - distance) <= max(50, distance * 0.03)
            )
        ]
        if matches:
            row = max(matches, key=lambda r: len(r.summary_polyline or ""))
            for duplicate in matches:
                if duplicate is not row:
                    session.delete(duplicate)
                    rows.remove(duplicate)
                    duplicates += 1
        else:
            # A separate ID namespace avoids collisions with legacy Strava IDs.
            row = Activity(run_id=-int(source_id))
            session.add(row)
            rows.append(row)
            added += 1
        key = item.get("activityType", {}).get("typeKey", "other")
        row.name = item.get("activityName") or sport_type(key)
        row.type = sport_type(key)
        row.start_date, row.start_date_local = utc, local
        row.distance = distance
        row.moving_time = dt.timedelta(
            seconds=float(item.get("movingDuration") or item.get("duration") or 0)
        )
        row.elapsed_time = dt.timedelta(
            seconds=float(item.get("elapsedDuration") or item.get("duration") or 0)
        )
        row.average_speed = float(item.get("averageSpeed") or 0)
        row.average_heartrate = item.get("averageHR")
        status = "not_recorded"
        path = gpx_dir / f"{source_id}.gpx"
        if item.get("hasPolyline"):
            try:
                if not path.exists():
                    path.write_bytes(
                        client.download(
                            f"/download-service/export/gpx/activity/{source_id}"
                        )
                    )
                route = read_route(path)
                if route:
                    if not row.summary_polyline:
                        recovered += 1
                    row.summary_polyline = route
                status = "available" if row.summary_polyline else "unavailable"
            except Exception as error:
                failures += 1
                status = "available" if row.summary_polyline else "download_failed"
                print(
                    f"GPX unavailable for activity {source_id}: {type(error).__name__}"
                )
        else:
            # Indoor/manual summaries remain visible without an invented route.
            row.summary_polyline = None
        point = [item.get("startLatitude"), item.get("startLongitude")]
        metadata[row.run_id] = {
            "source": "Garmin",
            "source_id": str(source_id),
            "subtype": key,
            "gps_status": status,
            "elevation_gain": item.get("elevationGain"),
            "location_details": locations.resolve(point),
        }
    native_rows = [r for r in rows if r.run_id in metadata]
    cropped_duplicates = 0
    for legacy in list(rows):
        if legacy.run_id in metadata:
            continue
        candidates = [r for r in native_rows if cropped_duplicate(legacy, r)]
        # Ambiguous matches remain intact for manual review.
        if len(candidates) == 1:
            session.delete(legacy)
            rows.remove(legacy)
            cropped_duplicates += 1
    # Older activities may have two legacy imports and no current Garmin copy.
    # Collapse only mutually matching groups, never a chain of overlapping events.
    legacy_rows = [r for r in rows if r.run_id not in metadata]
    edges = {r.run_id: set() for r in legacy_rows}
    by_id = {r.run_id: r for r in legacy_rows}
    for index, row in enumerate(legacy_rows):
        for other in legacy_rows[index + 1 :]:
            if cropped_duplicate(row, other) or cropped_duplicate(other, row):
                edges[row.run_id].add(other.run_id)
                edges[other.run_id].add(row.run_id)
    visited = set()
    legacy_duplicates = 0
    for run_id in edges:
        if run_id in visited:
            continue
        pending, component = [run_id], set()
        while pending:
            current = pending.pop()
            if current not in component:
                component.add(current)
                pending.extend(edges[current] - component)
        visited.update(component)
        if len(component) < 2 or any(
            edges[key] & component != component - {key} for key in component
        ):
            continue
        group = [by_id[key] for key in component]
        keep = max(
            group,
            key=lambda r: (len(r.summary_polyline or ""), r.distance or 0, -r.run_id),
        )
        for duplicate in group:
            if duplicate is not keep:
                session.delete(duplicate)
                rows.remove(duplicate)
                legacy_duplicates += 1
    # Publish only after all summary updates complete successfully.
    session.flush()
    result = []
    for row in sorted(rows, key=lambda r: r.start_date_local):
        if row.type not in PUBLISHED_SPORTS:
            continue
        data = row.to_dict()
        # Legacy reverse-geocoded strings can contain street/house addresses.
        # Publish only the broad administrative location_details below.
        data["location_country"] = ""
        original_route = data.get("summary_polyline")
        data["summary_polyline"] = filter_out(original_route)
        data.update(metadata.get(row.run_id, {}))
        if original_route and not data["summary_polyline"]:
            data["gps_status"] = "hidden_by_privacy"
        data.setdefault(
            "gps_status", "available" if data["summary_polyline"] else "unavailable"
        )
        if not data.get("location_details") and original_route:
            points = polyline.decode(original_route)
            if points:
                data["location_details"] = locations.resolve(points[0])
        result.append(data)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    session.commit()
    temporary.replace(output)
    print(
        json.dumps(
            {
                "garmin_activities": len(summaries),
                "added": added,
                "deduplicated": duplicates,
                "cropped_duplicates": cropped_duplicates,
                "legacy_duplicates": legacy_duplicates,
                "routes_recovered": recovered,
                "download_failures": failures,
                "published": len(result),
                "types": dict(Counter(r["type"] for r in result)),
                "gps": dict(Counter(r["gps_status"] for r in result)),
            }
        )
    )
    engine = session.get_bind()
    session.close()
    engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "run_page/data.db")
    parser.add_argument(
        "--output", type=Path, default=ROOT / "src/static/activities.json"
    )
    parser.add_argument("--gpx-dir", type=Path, default=ROOT / "GPX_OUT")
    args = parser.parse_args()
    secret = os.environ.get("GARMIN_SECRET_STRING")
    if not secret:
        parser.error("Set GARMIN_SECRET_STRING using the existing Garmin token JSON")
    api = Client(domain="garmin.com")
    api.loads(secret)
    sync(api, args.db, args.output, args.gpx_dir)

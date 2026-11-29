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


def sport_type(key):
    if "running" in key:
        return "Run"
    if "cycling" in key or key in {"biking", "mountain_biking"}:
        return "Ride"
    return {
        "hiking": "Hike",
        "walking": "Walk",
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
            if (
                utc_timestamp(r.start_date) == utc
                or (not r.start_date and r.start_date_local == local)
            )
            and abs((r.distance or 0) - distance) <= max(50, distance * 0.03)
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
    # Publish only after all summary updates complete successfully.
    session.flush()
    result = []
    for row in sorted(rows, key=lambda r: r.start_date_local):
        data = row.to_dict()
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

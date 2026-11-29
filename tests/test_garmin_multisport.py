import json
import sys
import tempfile
import unittest
import datetime as dt
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "run_page"))
import polyline
from haversine import haversine
from garmin_multisport_sync import Locations, cropped_duplicate, sport_type, sync
from polyline_processor import filter_out
from generator.db import Activity, init_db


class FakeGarmin:
    def __init__(self):
        self.activities = [
            {
                "activityId": 1,
                "activityName": "Indoor",
                "startTimeLocal": "2026-01-01 08:00:00",
                "startTimeGMT": "2026-01-01 13:00:00",
                "activityType": {"typeKey": "treadmill_running"},
                "distance": 3000,
                "duration": 1200,
                "hasPolyline": False,
            },
            {
                "activityId": 2,
                "activityName": "Bike",
                "startDateLocal": "2026-01-02 08:00:00",
                "startDateGMT": "2026-01-02 13:00:00",
                "activityType": {"typeKey": "cycling"},
                "distance": 20000,
                "duration": 3600,
                "averageSpeed": 5.55,
                "hasPolyline": False,
            },
            {
                "activityId": 3,
                "activityName": "Strength",
                "startTimeLocal": "2026-01-03 08:00:00",
                "startTimeGMT": "2026-01-03 13:00:00",
                "activityType": {"typeKey": "strength_training"},
                "distance": 0,
                "duration": 1800,
                "hasPolyline": False,
            },
            {
                "activityId": 4,
                "activityName": "County Track Me",
                "startTimeLocal": "2026-01-04 08:00:00",
                "startTimeGMT": "2026-01-04 13:00:00",
                "activityType": {"typeKey": "other"},
                "distance": 10000,
                "duration": 1800,
                "hasPolyline": False,
            },
        ]

    def connectapi(self, path, params):
        return self.activities[params["start"] : params["start"] + params["limit"]]

    def download(self, path):
        raise AssertionError("GPS-less records must not request an invented route")


class MultisportTests(unittest.TestCase):
    def test_types_and_gpsless_records_are_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            db, output = root / "data.db", root / "activities.json"
            api = FakeGarmin()
            sync(api, db, output, root / "GPX")
            first = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual([a["type"] for a in first], ["Run", "Ride", "TrackMe"])
            self.assertEqual(first[0]["subtype"], "treadmill_running")
            self.assertTrue(
                all(
                    a["gps_status"] == "not_recorded" and a["summary_polyline"] is None
                    for a in first
                )
            )
            session = init_db(str(db))
            self.assertEqual(
                session.query(Activity).filter_by(type="Strength").count(), 1
            )
            for row in session.query(Activity):
                row.start_date += "+00:00"
                if row.run_id == -4:
                    row.type = "Other"
            session.commit()
            engine = session.get_bind()
            session.close()
            engine.dispose()
            sync(api, db, output, root / "GPX")
            self.assertEqual(first, json.loads(output.read_text(encoding="utf-8")))

    def test_cropped_duplicate_requires_matching_time_type_and_geometry(self):
        route = [(40, -85 + i * 0.001) for i in range(31)]
        native = Activity(
            type="Run",
            start_date="2026-11-14 01:44:04",
            distance=2642.51,
            elapsed_time=dt.timedelta(seconds=1834),
            summary_polyline=polyline.encode(route),
        )
        legacy = Activity(
            type="Run",
            start_date="2026-11-14 01:47:23+00:00",
            distance=2263.17,
            elapsed_time=dt.timedelta(seconds=1756),
            summary_polyline=polyline.encode(route[3:-2]),
        )
        self.assertTrue(cropped_duplicate(legacy, native))
        legacy.type = "Ride"
        self.assertFalse(cropped_duplicate(legacy, native))
        legacy.type = "Run"
        legacy.start_date = "2026-11-15 01:47:23"
        self.assertFalse(cropped_duplicate(legacy, native))
        legacy.start_date = "2026-11-14 01:47:23"
        legacy.summary_polyline = polyline.encode(
            [(lat + 1, lon) for lat, lon in route]
        )
        self.assertFalse(cropped_duplicate(legacy, native))

    def test_duplicate_cleanup_is_idempotent_and_preserves_other_dates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            route = [(40, -85 + i * 0.001) for i in range(31)]
            session = init_db(str(root / "data.db"))
            for run_id, date, offset in [
                (7, "01", "03"),
                (8, "02", "03"),
                (9, "02", "04"),
            ]:
                session.add(
                    Activity(
                        run_id=run_id,
                        name="Legacy",
                        type="Run",
                        distance=2500,
                        start_date=f"2026-01-{date} 13:{offset}:00",
                        start_date_local=f"2026-01-{date} 08:{offset}:00",
                        moving_time=dt.timedelta(seconds=1050),
                        summary_polyline=polyline.encode(route[2:-2]),
                    )
                )
            session.commit()
            engine = session.get_bind()
            session.close()
            engine.dispose()
            api = FakeGarmin()
            api.activities = api.activities[:1]
            api.activities[0]["hasPolyline"] = True
            (root / "GPX").mkdir()
            (root / "GPX/1.gpx").write_text(
                "<gpx><trk><trkseg>"
                + "".join(f'<trkpt lat="{a}" lon="{b}"/>' for a, b in route)
                + "</trkseg></trk></gpx>"
            )
            output = root / "activities.json"
            sync(api, root / "data.db", output, root / "GPX")
            first = json.loads(output.read_text())
            self.assertEqual({r["run_id"] for r in first}, {-1, 8})
            sync(api, root / "data.db", output, root / "GPX")
            self.assertEqual(first, json.loads(output.read_text()))

    def test_privacy_hides_short_routes_and_both_endpoint_radii(self):
        with patch("polyline_processor.IGNORE_START_END_RANGE", 0.25):
            short = polyline.encode([(40, -85), (40, -84.999)])
            self.assertIsNone(filter_out(short))
            # Both middle vertices are outside the circle, but their connecting
            # line crosses the original start. Do not publish that hidden crossing.
            sparse_loop = polyline.encode(
                [(40, -85), (40, -84.98), (40, -85.02), (40, -85)]
            )
            self.assertIsNone(filter_out(sparse_loop))
            route = [(40, -85 + i * 0.001) for i in range(31)]
            visible = polyline.decode(filter_out(polyline.encode(route)))
            self.assertTrue(all(haversine(p, route[0]) >= 0.25 for p in visible))
            self.assertTrue(all(haversine(p, route[-1]) >= 0.25 for p in visible))

    def test_sync_crops_future_routes_without_compounding_or_modifying_originals(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "polyline_processor.IGNORE_START_END_RANGE", 0.25
        ):
            root = Path(directory)
            route = [(40, -85 + i * 0.001) for i in range(31)]
            gpx = (
                "<gpx><trk><trkseg>"
                + "".join(f'<trkpt lat="{lat}" lon="{lon}"/>' for lat, lon in route)
                + "</trkseg></trk></gpx>"
            )
            (root / "GPX").mkdir()
            api = FakeGarmin()
            api.activities = api.activities[:1]
            api.activities[0]["hasPolyline"] = True
            output = root / "activities.json"
            (root / "GPX/1.gpx").write_text(gpx)
            sync(api, root / "data.db", output, root / "GPX")
            first = json.loads(output.read_text())
            api.activities.append(
                {
                    **api.activities[0],
                    "activityId": 2,
                    "startTimeLocal": "2026-01-02 08:00:00",
                    "startTimeGMT": "2026-01-02 13:00:00",
                }
            )
            (root / "GPX/2.gpx").write_text(gpx)
            sync(api, root / "data.db", output, root / "GPX")
            second = json.loads(output.read_text())
            self.assertEqual(second[:1], first)
            self.assertEqual(len(second), 2)
            for record in second:
                visible = polyline.decode(record["summary_polyline"])
                self.assertTrue(all(haversine(p, route[0]) >= 0.25 for p in visible))
                self.assertTrue(all(haversine(p, route[-1]) >= 0.25 for p in visible))
                self.assertLess(haversine(visible[0], route[0]), 0.4)
            self.assertEqual((root / "GPX/1.gpx").read_text(), gpx)
            session = init_db(str(root / "data.db"))
            self.assertTrue(
                all(
                    row.summary_polyline == polyline.encode(route)
                    for row in session.query(Activity)
                )
            )
            engine = session.get_bind()
            session.close()
            engine.dispose()

    def test_types_do_not_default_to_run(self):
        self.assertEqual(sport_type("hiking"), "Hike")
        self.assertEqual(sport_type("cycling"), "Ride")
        self.assertEqual(sport_type("trail_running"), "Run")
        self.assertEqual(sport_type("kayaking_v2"), "Kayak")
        self.assertEqual(sport_type("other"), "TrackMe")
        self.assertEqual(sport_type("track_me"), "TrackMe")

    def test_locations_use_real_boundaries(self):
        locations = Locations()
        self.assertEqual(locations.resolve([42.73, -84.55])["country_code"], "US")
        self.assertEqual(locations.resolve([42.73, -84.55])["region"], "Michigan")
        self.assertEqual(locations.resolve([39.90, 116.40])["country_code"], "CN")
        self.assertIsNone(locations.resolve([None, None]))
        self.assertIsNone(locations.resolve([0, 0]))


if __name__ == "__main__":
    unittest.main()

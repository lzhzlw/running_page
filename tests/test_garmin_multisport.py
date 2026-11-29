import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "run_page"))
from garmin_multisport_sync import Locations, sport_type, sync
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
            self.assertEqual([a["type"] for a in first], ["Run", "Ride", "Strength"])
            self.assertEqual(first[0]["subtype"], "treadmill_running")
            self.assertEqual(first[-1]["distance"], 0)
            self.assertTrue(
                all(
                    a["gps_status"] == "not_recorded" and a["summary_polyline"] is None
                    for a in first
                )
            )
            session = init_db(str(db))
            for row in session.query(Activity):
                row.start_date += "+00:00"
            session.commit()
            engine = session.get_bind()
            session.close()
            engine.dispose()
            sync(api, db, output, root / "GPX")
            self.assertEqual(first, json.loads(output.read_text(encoding="utf-8")))

    def test_types_do_not_default_to_run(self):
        self.assertEqual(sport_type("hiking"), "Hike")
        self.assertEqual(sport_type("cycling"), "Ride")
        self.assertEqual(sport_type("trail_running"), "Run")
        self.assertEqual(sport_type("kayaking_v2"), "Kayak")

    def test_locations_use_real_boundaries(self):
        locations = Locations()
        self.assertEqual(locations.resolve([42.73, -84.55])["country_code"], "US")
        self.assertEqual(locations.resolve([42.73, -84.55])["region"], "Michigan")
        self.assertEqual(locations.resolve([39.90, 116.40])["country_code"], "CN")
        self.assertIsNone(locations.resolve([None, None]))
        self.assertIsNone(locations.resolve([0, 0]))


if __name__ == "__main__":
    unittest.main()

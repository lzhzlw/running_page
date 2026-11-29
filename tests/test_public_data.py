import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_public_data import validate_paths, validate_records


class PublicBoundaryTests(unittest.TestCase):
    def test_raw_files_cannot_be_committed(self):
        for path in [
            "GPX_OUT/track.gpx",
            "other/raw.db",
            "run_page/sync.py",
            "privacy-settings.json",
            "data/private.key",
        ]:
            with self.assertRaises(ValueError):
                validate_paths([path])
        validate_paths(["src/static/activities.json", "assets/start.svg"])

    def test_private_fields_and_precise_addresses_are_rejected(self):
        row = {"run_id": 1, "type": "TrackMe", "location_country": ""}
        validate_records([row])
        for record in [
            {**row, "source_id": "private-id"},
            {**row, "location_country": "Private street"},
            {**row, "location_details": {"street": "Private"}},
        ]:
            with self.assertRaises(ValueError):
                validate_records([record])

    def test_empty_duplicate_and_unrequested_exports_are_rejected(self):
        row = {"run_id": 1, "type": "Run"}
        for records in [[], [row, row], [{**row, "type": "Strength"}]]:
            with self.assertRaises(ValueError):
                validate_records(records)

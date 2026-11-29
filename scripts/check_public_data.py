"""Reject raw files, private fields and detailed addresses in the public repo."""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPORTS = {"Run", "Ride", "Walk", "Hike", "Kayak", "TrackMe"}
FIELDS = {
    "run_id",
    "name",
    "distance",
    "moving_time",
    "type",
    "subtype",
    "start_date",
    "start_date_local",
    "summary_polyline",
    "average_heartrate",
    "average_speed",
    "elevation_gain",
    "gps_status",
    "location_details",
    "location_country",
}
RAW_DIRS = {"GPX_OUT", "TCX_OUT", "FIT_OUT", "Workouts", "activities", "run_page"}


def validate_paths(paths):
    for filename in paths:
        path = Path(filename)
        if (
            path.parts[0] in RAW_DIRS
            or path.suffix.lower()
            in {".gpx", ".tcx", ".fit", ".db", ".sqlite", ".sqlite3", ".pem", ".key"}
            or path.name
            in {
                "garmin_tokens.json",
                "privacy-settings.json",
                "imported.json",
                "synced_activity.json",
            }
            or "deploy_key" in path.name.lower()
        ):
            raise ValueError(f"Private file cannot be published: {filename}")


def validate_records(records):
    if not isinstance(records, list) or not records:
        raise ValueError("Public activity export must be nonempty")
    seen = set()
    for record in records:
        if set(record) - FIELDS:
            raise ValueError("Unapproved fields in public activity export")
        if record.get("type") not in SPORTS or record.get("run_id") in seen:
            raise ValueError("Invalid sport or duplicate activity ID")
        seen.add(record["run_id"])
        if record.get("location_country") not in ("", None):
            raise ValueError("Detailed legacy address cannot be published")
        location = record.get("location_details")
        if location is not None and set(location) - {
            "country",
            "country_code",
            "region",
        }:
            raise ValueError("Only broad administrative locations may be published")


def main():
    tracked = (
        subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    validate_paths([path for path in tracked if path])
    records = json.loads(
        (ROOT / "src/static/activities.json").read_text(encoding="utf-8")
    )
    validate_records(records)
    print(
        f"Public boundary checked: {len(records)} redacted activities; no raw data tracked"
    )


if __name__ == "__main__":
    main()

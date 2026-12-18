# munich-last-mile-metrics
"""Daily snapshot collector for the Munich construction-sites dataset.

What it does
- Asks the Munich open data portal (CKAN API) for the dataset's resources.
- Downloads the GeoJSON file (the city overwrites it as time passes).
- Saves a compressed copy with today's date, but only when the content changed.
- Appends one row per run to a manifest CSV, so every day is recorded
  (including days with no change or with errors).

Data source: Landeshauptstadt Muenchen - opendata.muenchen.de
Licence: Datenlizenz Deutschland - Namensnennung 2.0 (check the dataset page)

NOTE: written without the ability to run it against the live portal.
Run it once by hand and fix anything the portal does differently.
"""
import csv
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import sys

import requests

DATASET_ID = "baustellen_4_weeks_opendata"
API_URL = f"https://opendata.muenchen.de/api/3/action/package_show?id={DATASET_ID}"
OUT_DIR = pathlib.Path("data/snapshots/baustellen")
MANIFEST = OUT_DIR / "manifest.csv"
TIMEOUT = 60


def pick_resource(resources):
    """Prefer a GeoJSON resource, then JSON, then anything that looks like it."""
    for wanted in ("geojson", "json"):
        for r in resources:
            if (r.get("format") or "").lower() == wanted and r.get("url"):
                return r
    for r in resources:
        url = (r.get("url") or "").lower()
        if url.endswith((".geojson", ".json")):
            return r
    return None


def last_hash():
    if not MANIFEST.exists():
        return None
    with MANIFEST.open(newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r.get("sha256")]
    return rows[-1]["sha256"] if rows else None


def write_manifest_row(row):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    new_file = not MANIFEST.exists()
    with MANIFEST.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["date_utc", "status", "saved_file", "sha256", "bytes", "features", "message"]
        )
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def main():
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    row = {"date_utc": today, "status": "", "saved_file": "", "sha256": "", "bytes": "", "features": "", "message": ""}
    try:
        meta = requests.get(API_URL, timeout=TIMEOUT)
        meta.raise_for_status()
        resources = meta.json()["result"]["resources"]
        resource = pick_resource(resources)
        if resource is None:
            raise RuntimeError("No GeoJSON/JSON resource found: " + ", ".join(r.get("format", "?") for r in resources))

        data = requests.get(resource["url"], timeout=TIMEOUT)
        data.raise_for_status()
        content = data.content
        digest = hashlib.sha256(content).hexdigest()
        row["sha256"] = digest
        row["bytes"] = len(content)

        try:
            row["features"] = len(json.loads(content).get("features", []))
        except Exception:
            row["features"] = ""

        if digest == last_hash():
            row["status"] = "unchanged"
            row["message"] = "Same content as the previous saved snapshot"
        else:
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            path = OUT_DIR / f"baustellen_{today}.geojson.gz"
            with gzip.open(path, "wb") as f:
                f.write(content)
            row["status"] = "saved"
            row["saved_file"] = path.name
    except Exception as exc:  # keep the failure in the manifest, then fail the run
        row["status"] = "error"
        row["message"] = str(exc)[:300]
        write_manifest_row(row)
        print("ERROR:", exc, file=sys.stderr)
        sys.exit(1)

    write_manifest_row(row)
    print(row)


if __name__ == "__main__":
    main()
"""Daily snapshot collector for Munich's four-week construction restrictions feed.

Each successful run stores the exact GeoJSON response as a dated gzip snapshot
and appends a manifest record. Dates use Europe/Berlin. Failed runs are recorded
in the manifest and exit non-zero so GitHub Actions visibly reports failure.
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import hashlib
import json
import os
import pathlib
import sys
import time
from zoneinfo import ZoneInfo

import requests

DATASET_ID = os.getenv("MUNICH_DATASET_ID", "baustellen_4_weeks_opendata")
API_URL = f"https://opendata.muenchen.de/api/3/action/package_show?id={DATASET_ID}"
FALLBACK_WFS_URL = "https://geoportal.muenchen.de/geoserver/mor_wfs/ows?service=WFS&version=1.1.0&request=GetFeature&typeName=mor_wfs:baustellen_opendata&outputFormat=application/json"
OUT_DIR = pathlib.Path("snapshot-collector/data/snapshots/baustellen")
MANIFEST = pathlib.Path("snapshot-collector/data/manifest.csv")
TIMEOUT = 60
USER_AGENT = "MunichLastMileMetricsSnapshotCollector/0.1 (public portfolio project)"


def request_with_retry(url: str, attempts: int = 3) -> requests.Response:
    last_error = None
    for attempt in range(attempts):
        try:
            response = requests.get(
                url, timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}
            )
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            last_error = exc
            if attempt < attempts - 1:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Request failed after {attempts} attempts: {last_error}")


def choose_geojson(resources: list[dict]) -> dict:
    candidates = []
    for resource in resources:
        fmt = str(resource.get("format") or "").lower()
        name = str(resource.get("name") or "").lower()
        url = str(resource.get("url") or "")
        if not url:
            continue
        score = 0
        if "geojson" in fmt:
            score += 10
        if "geojson" in name:
            score += 5
        if url.lower().endswith((".geojson", ".json")):
            score += 2
        if "wfs" in name or "wfs" in url.lower():
            score += 1
        if score:
            candidates.append((score, resource))
    if not candidates:
        available = ", ".join(
            f"{r.get('name', '?')} [{r.get('format', '?')}]"
            for r in resources
        )
        raise RuntimeError(f"No GeoJSON/JSON resource found. Resources: {available}")
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def append_manifest(record: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "collected_at_utc", "collection_date_munich", "status",
        "dataset_id", "resource_name", "resource_url", "saved_file",
        "sha256", "bytes", "features", "message",
    ]
    new_file = not MANIFEST.exists()
    with MANIFEST.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        if new_file:
            writer.writeheader()
        writer.writerow({key: record.get(key, "") for key in fields})


def main() -> int:
    now_utc = dt.datetime.now(dt.timezone.utc)
    local_date = now_utc.astimezone(ZoneInfo("Europe/Berlin")).date().isoformat()
    record = {
        "collected_at_utc": now_utc.isoformat(),
        "collection_date_munich": local_date,
        "status": "error",
        "dataset_id": DATASET_ID,
        "message": "",
    }

    try:
        try:
            package_response = request_with_retry(API_URL)
            package = package_response.json()
            if not package.get("success") or "result" not in package:
                raise RuntimeError("CKAN package_show returned an unsuccessful response")
            dataset = package["result"]
            resource = choose_geojson(dataset.get("resources", []))
        except (RuntimeError, ValueError) as exc:
            # Previously verified WFS endpoint from the successful manifest.
            # The catalogue may be unavailable while the geospatial service is up.
            print(f"Catalogue unavailable; trying last verified WFS URL: {exc}", file=sys.stderr)
            resource = {"name": "WFS (GeoJSON) - catalogue fallback", "url": FALLBACK_WFS_URL}
        record["resource_name"] = resource.get("name", "")
        record["resource_url"] = resource.get("url", "")

        data_response = request_with_retry(resource["url"])
        raw = data_response.content
        if not raw:
            raise RuntimeError("The GeoJSON response was empty")

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Downloaded resource is not valid JSON: {exc}") from exc

        if payload.get("type") != "FeatureCollection" or not isinstance(payload.get("features"), list):
            raise RuntimeError("Expected a GeoJSON FeatureCollection with a features array")

        digest = hashlib.sha256(raw).hexdigest()
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        snapshot_path = OUT_DIR / f"baustellen_{local_date}.geojson.gz"

        # Preserve the first successful observation for a date. A manual rerun
        # must be an idempotent no-op, not a failed workflow or an overwrite.
        if snapshot_path.exists():
            existing = gzip.decompress(snapshot_path.read_bytes())
            existing_digest = hashlib.sha256(existing).hexdigest()
            existing_payload = json.loads(existing)
            record.update({
                "status": "skipped_existing",
                "saved_file": snapshot_path.as_posix(),
                "sha256": existing_digest,
                "bytes": len(existing),
                "features": len(existing_payload.get("features", [])),
                "message": "A snapshot for this Munich date already exists; preserved without overwrite",
            })
            append_manifest(record)
            print(json.dumps(record, ensure_ascii=False))
            return 0

        with gzip.open(snapshot_path, "wb", compresslevel=9) as output:
            output.write(raw)

        record.update({
            "status": "success",
            "saved_file": snapshot_path.as_posix(),
            "sha256": digest,
            "bytes": len(raw),
            "features": len(payload["features"]),
            "message": "Snapshot captured and validated",
        })
        append_manifest(record)
        print(json.dumps(record, ensure_ascii=False))
        return 0

    except Exception as exc:
        record["message"] = str(exc)[:500]
        append_manifest(record)
        print(f"COLLECTION FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

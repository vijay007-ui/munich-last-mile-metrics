# Munich Last-Mile Metrics

A portfolio project for governed analytics engineering, Munich geospatial context and evidence-based AI.

## Daily Munich construction snapshots

The `snapshot-collector/` component archives the Munich Open Data Portal dataset **Baustellen – Temporäre Einschränkungen beim Gehen, Fahren und Parken**. It captures the current GeoJSON feed once per day, validates it, saves a dated compressed snapshot and records every run in a CSV manifest.

### Where to see collection activity

1. Open the **Actions** tab in this repository.
2. Select **Daily Munich construction snapshot**.
3. Open a run to inspect its status and logs.
4. Browse `snapshot-collector/data/snapshots/baustellen/` for dated `.geojson.gz` files.
5. Open `snapshot-collector/data/manifest.csv` to see collection dates, hashes, feature counts and failures.

The workflow runs daily at 06:20 UTC (07:20 or 08:20 Munich time, depending on daylight saving time). It can also be started manually from **Actions → Daily Munich construction snapshot → Run workflow**.

### Important limitations

- Collection begins with the first successful run after this workflow is enabled. No earlier snapshots are fabricated.
- The source dataset describes current and planned restrictions within roughly the next four weeks; it is not a historical archive.
- A missed run remains a gap. The manifest is the audit trail.
- GitHub scheduled workflows can be delayed. Check the Actions tab and manifest rather than assuming a run happened.
- The first successful run for a Munich calendar date is preserved; a later manual rerun will not overwrite it with a different observation.

### Source and attribution

Source: Landeshauptstadt München, Open Data Portal — [Baustellen – Temporäre Einschränkungen beim Gehen, Fahren und Parken](https://opendata.muenchen.de/dataset/baustellen_4_weeks_opendata).

Dataset licence metadata identifies **Datenlizenz Deutschland – Namensnennung 2.0 (DL-DE BY 2.0)**. Verify the current dataset page and attribution requirements before redistribution or reuse. This repository is an independent portfolio project and is not affiliated with the City of Munich.

## Local run

```bash
python -m pip install -r snapshot-collector/requirements.txt
python snapshot-collector/collector.py
```

The collector uses the CKAN `package_show` API to locate the dataset's current GeoJSON resource. It validates the response before saving it.

## Repository structure

```text
snapshot-collector/
  collector.py
  requirements.txt
  README.md
  data/
    manifest.csv
    snapshots/
      baustellen/
.github/
  workflows/
    daily-snapshot.yml
```

## Project data policy

The construction feed is real public contextual data. Operational shipments, couriers, routes and delivery outcomes added later will be synthetic and clearly labelled. Public context combined with synthetic operations does not establish real-world causality.

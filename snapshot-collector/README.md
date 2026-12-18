# Munich construction snapshot collector

This component captures one daily observation of the Munich Open Data Portal's four-week construction restriction feed.

- Source dataset ID: `baustellen_4_weeks_opendata`
- API: CKAN `package_show`
- Format: validated GeoJSON FeatureCollection, stored as gzip
- Date basis: Europe/Berlin
- Schedule: daily through GitHub Actions
- Audit trail: `data/manifest.csv`

See the root README for the Actions interface, source attribution and limitations.

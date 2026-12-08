# Data sources

Status: skeleton. Columns marked TODO are for the user or a later task. Add a link and access date for each.

| Source | Link | Coverage | Strengths | Limits | Status |
|---|---|---|---|---|---|
| NOAA Storm Events (original, NCEI) | https://www.ncei.noaa.gov/stormevents/ | TODO | TODO | Times are local standard time (EST-5, no DST) | TODO |
| NOAA Storm Events, ESRI-packaged (Living Atlas) | https://services.arcgis.com/jIL9msH9OI208GCb/arcgis/rest/services/NOAA_Storm_Events_Database_1950-2021_v2/FeatureServer/0 | 1950-2021 | Directly queryable in ArcGIS | Ends 2021 | Used in A1 join |
| NWS Local Storm Reports (LSR) | https://mesonet.agron.iastate.edu/ (IEM archive) | TODO | TODO | Coordinates rounded to 0.01 degree; times UTC | Used in A1 join |
| News | TODO | TODO | TODO | TODO | TODO |
| RITIS | https://ritis.org | TODO | TODO | Raw only; see Waze note and terms | TODO |
| TrafficView | TODO | TODO | TODO | TODO | TODO |
| SmartRoads | TODO | TODO | TODO | TODO | TODO |
| MWCOG TPB boundaries | https://gis.mwcog.org/wa/rest/services/RTDC/Boundaries/MapServer | TPB Modeled Area, TPB Members | Authoritative | None | Standing rule, see README_BOUNDARIES.md |

## RITIS rules
- Keep all RITIS data in raw form under `data/raw/` (gitignored). Commit only a manifest with file names and checksums.
- Check RITIS data-use terms before any raw file goes into a shared package.
- Waze note: TODO (user to supply wording; what the Waze feed is and its limits).

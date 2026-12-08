# TPB_share_Dec

TPB package: July 8 2019 flood closures, future-work proposal, spatial database. Git started 2026-12-08.

## Layout
- `A1_flood_closure_2019-07-08/` flood closure procedure, validation, caveats
  - `closure_extract_v1_v2/` closure CSV/KML/shapefile (v1, v2, validation set)
  - `July8_2019_model_review_20261202/`, `Virginia_0931_review_20261202/` last week's review packages
  - `scripts/ncei_lsr_join/`, `data/` NCEI vs LSR join on the TPB Modeled Area
- `A2_future_work/` memo, 3 slides (ML model, BCA, why now, why us), first-slide names
- `A3_spatial_db/` TRIP projects, RITIS (year, frequency, duration, right-censored 95%/90%), NOAA Atlas
- `docs/` `DATA_SOURCES.md`, `reference/` (TPB model user guide)
- `config/`, `scripts/` TPB boundary rule and `tpb_flag.py`
- `data/raw/` RITIS raw files. Not committed. See its README.

## Rules
- `README_BOUNDARIES.md` and `AGENTS.MD`: Modeled Area plus the `outside_tpb_member_area` flag, reported in every TPB result.
- One commit per task. The user pushes.

## Not in git
File geodatabases (`*.gdb/`) stay on disk but are gitignored: binary, large, and ArcGIS rewrites them. The CSV/GeoJSON exports next to them carry the same data. `data/raw/` (RITIS) is also ignored.

## Known duplicates, not deleted
- `TPB_GIS_handoff_20261124/TPB_GIS_handoff_20261124/` repeats the outer folder.
- `va_070419_071119.csv` exists in 3 places; `atlas_storm_service_export.json` (17 MB) in 2.
- Zips repeat their folders.

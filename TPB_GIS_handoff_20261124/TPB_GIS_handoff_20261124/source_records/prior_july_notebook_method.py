from __future__ import annotations

from pathlib import Path
from textwrap import dedent

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "03_july8_2019_case_study.ipynb"


def md(text: str):
    return nbf.v4.new_markdown_cell(dedent(text).strip())


def code(text: str):
    return nbf.v4.new_code_cell(dedent(text).strip())


cells = [
    md(
        """
        # July 8, 2019 Flash Flood Case

        DOT-first scan of archived RITIS incident exports. Waze stays contextual.
        """
    ),
    md("## 1. Setup"),
    code(
        r"""
        from pathlib import Path
        import re

        import folium
        from folium.plugins import MarkerCluster
        import geopandas as gpd
        import matplotlib.pyplot as plt
        import pandas as pd
        import seaborn as sns

        from rclosures.boundary import add_cog_boundary_to_map, load_cog_boundary, points_in_cog_boundary

        sns.set_theme(style="whitegrid")
        pd.set_option("display.max_columns", 80)

        CASE_DIR = Path(r"C:\Users\akothawala\projectdata\july82019")
        OUT_DIR = CASE_DIR / "outputs"
        OUT_DIR.mkdir(parents=True, exist_ok=True)

        csv_files = sorted(CASE_DIR.glob("*.csv"))
        cog_boundary = load_cog_boundary()
        csv_files
        """
    ),
    md("## 2. Slide Evidence"),
    code(
        r"""
        slide_evidence = pd.DataFrame([
            {"evidence_id": "S01", "text": "Crash w/ Injury, I-495 NB (IL) past GWMP", "road": "I-495", "location_hint": "past GWMP", "type": "crash"},
            {"evidence_id": "S02", "text": "Tractor Trailer Crash, I-495 EB (IL) past MD-187", "road": "I-495", "location_hint": "past MD-187", "type": "crash"},
            {"evidence_id": "S03", "text": "High Water, Constitution Ave at 15th NW", "road": "CONSTITUTION AVE", "location_hint": "15th NW", "type": "high water"},
            {"evidence_id": "S04", "text": "High Water, Canal Road SB past Arizona Ave", "road": "CANAL ROAD", "location_hint": "Arizona Ave", "type": "high water"},
            {"evidence_id": "S05", "text": "High Water, US-50 at Prosperity Ave", "road": "US-50", "location_hint": "Prosperity Ave", "type": "high water"},
            {"evidence_id": "S06", "text": "High Water, I-66 WB at Patrick Henry Dr", "road": "I-66", "location_hint": "Patrick Henry Dr", "type": "high water"},
            {"evidence_id": "S07", "text": "High Water, VA-110 at Memorial Bridge", "road": "VA-110", "location_hint": "Memorial Bridge", "type": "high water"},
            {"evidence_id": "S08", "text": "High Water, GWMP near DCA Airport", "road": "GWMP", "location_hint": "DCA Airport", "type": "high water"},
            {"evidence_id": "S09", "text": "High Water, I-295 SB before Overlook Ave SW", "road": "I-295", "location_hint": "Overlook Ave SW", "type": "high water"},
            {"evidence_id": "S10", "text": "High Water, US-50 east of MD-295", "road": "US-50", "location_hint": "MD-295", "type": "high water"},
            {"evidence_id": "S11", "text": "High Water, S. Capitol St at Malcolm X Ave SE", "road": "S CAPITOL ST", "location_hint": "Malcolm X Ave SE", "type": "high water"},
        ])
        slide_evidence
        """
    ),
    md("## 3. Load RITIS Exports"),
    code(
        r"""
        frames = []
        for path in csv_files:
            temp = pd.read_csv(path)
            temp["input_file"] = path.name
            frames.append(temp)

        events = pd.concat(frames, ignore_index=True)
        events["start_time"] = pd.to_datetime(events["Start time"], errors="coerce", utc=True).dt.tz_convert("America/New_York")
        events["closed_time"] = pd.to_datetime(events["Closed time"], errors="coerce", utc=True).dt.tz_convert("America/New_York")
        events["duration_min"] = pd.to_numeric(
            events["Duration (Incident clearance time)"].astype(str).str.extract(r"(\d+)")[0],
            errors="coerce",
        )
        events["is_waze"] = events["Agency"].str.upper().eq("WAZE")
        events["is_dot"] = ~events["is_waze"]

        print(f"rows: {len(events):,}")
        events.groupby(["input_file", "is_waze"]).size().rename("rows").reset_index()
        """
    ),
    md("## 4. COG Boundary Filter"),
    code(
        r"""
        events_in_cog = points_in_cog_boundary(events, lat_col="Latitude", lon_col="Longitude", boundary=cog_boundary)
        print(f"records with valid points inside COG boundary: {len(events_in_cog):,} / {len(events):,}")
        events_in_cog.groupby(["input_file", "is_waze"]).size().rename("rows").reset_index()
        """
    ),
    md("## 5. July 8 DOT Candidate Filter"),
    code(
        r"""
        text_cols = [
            "Standardized Type", "Agency-specific Type", "Agency-specific Sub Type", "Location",
            "Road", "Direction", "County", "State", "EDC Incident Type", "Operator Notes",
        ]
        events_in_cog["search_text"] = (
            events_in_cog[text_cols].fillna("").astype(str).agg(" ".join, axis=1).str.lower()
        )

        keywords = [
            "flood", "flooding", "flooded", "high water", "standing water",
            "water over", "weather", "rain", "closure", "closed", "crash", "collision",
            "disabled", "debris", "tree",
        ]
        pattern = "|".join(re.escape(k) for k in keywords)

        primary_window = (
            events_in_cog["start_time"].ge(pd.Timestamp("2019-07-08 00:00", tz="America/New_York"))
            & events_in_cog["start_time"].le(pd.Timestamp("2019-07-08 14:00", tz="America/New_York"))
        )
        candidate = events_in_cog[
            events_in_cog["is_dot"]
            & primary_window
            & events_in_cog["search_text"].str.contains(pattern, na=False)
        ].copy()

        print(f"DOT candidates, Jul 8 00:00-14:00: {len(candidate):,}")
        candidate[[
            "Agency", "Standardized Type", "Agency-specific Type", "Start time", "Closed time",
            "Location", "Road", "Direction", "County", "State", "Latitude", "Longitude",
            "Duration (Incident clearance time)",
        ]].head(25)
        """
    ),
    md("## 6. Quick Counts"),
    code(
        r"""
        fig, ax = plt.subplots(figsize=(9, 4))
        candidate.groupby(candidate["start_time"].dt.hour).size().plot(kind="bar", ax=ax, color="#4477aa")
        ax.set_title("DOT candidates by start hour, July 8")
        ax.set_xlabel("Hour")
        ax.set_ylabel("Incidents")
        plt.tight_layout()
        """
    ),
    code(
        r"""
        top_types = candidate.groupby(["Standardized Type", "Agency-specific Type"]).size().sort_values(ascending=False).head(15)

        fig, ax = plt.subplots(figsize=(10, 5))
        top_types.sort_values().plot(kind="barh", ax=ax, color="#66aa55")
        ax.set_title("Top DOT candidate incident types")
        ax.set_xlabel("Incidents")
        ax.set_ylabel("")
        plt.tight_layout()
        """
    ),
    code(
        r"""
        fig, ax = plt.subplots(figsize=(10, 4))
        sns.histplot(candidate["duration_min"].dropna().clip(upper=240), bins=30, ax=ax, color="#cc6677")
        ax.set_title("DOT candidate duration, clipped at 240 minutes")
        ax.set_xlabel("Incident clearance duration, minutes")
        plt.tight_layout()
        """
    ),
    md("## 7. Flood Deep Dive"),
    code(
        r"""
        flood_terms = "flood|flooding|flooded|high water|standing water|water over|ponding"
        closure_terms = "closed|closure|blocked|all lanes|lane|ramp"
        flood = candidate[candidate["search_text"].str.contains(flood_terms, na=False)].copy()
        flood["closure_text_flag"] = flood["search_text"].str.contains(closure_terms, na=False)
        flood["has_lanes_closed"] = pd.to_numeric(flood["Max Lanes Closed"], errors="coerce").fillna(0).gt(0)
        flood["explicit_closure_flag"] = flood["closure_text_flag"] | flood["has_lanes_closed"]

        print(f"Flood-related DOT candidates inside COG: {len(flood):,}")
        flood.sort_values("start_time")[[
            "Agency", "Standardized Type", "Agency-specific Type", "Start time", "Closed time",
            "Location", "Road", "Direction", "County", "Latitude", "Longitude",
            "Max Lanes Closed", "Open/Closed", "duration_min", "explicit_closure_flag",
        ]].head(40)
        """
    ),
    code(
        r"""
        flood_summary = (
            flood.groupby(["Agency", "Standardized Type", "Agency-specific Type"], dropna=False)
            .agg(
                rows=("Location", "count"),
                explicit_closure_rows=("explicit_closure_flag", "sum"),
                median_duration_min=("duration_min", "median"),
            )
            .sort_values("rows", ascending=False)
        )
        flood_summary.head(20)
        """
    ),
    code(
        r"""
        fig, ax = plt.subplots(figsize=(9, 4))
        flood.groupby(flood["start_time"].dt.hour).size().plot(kind="bar", ax=ax, color="#2c7fb8")
        ax.set_title("Flood-related DOT candidates by start hour")
        ax.set_xlabel("Hour")
        ax.set_ylabel("Incidents")
        plt.tight_layout()
        """
    ),
    code(
        r"""
        fig, ax = plt.subplots(figsize=(10, 4))
        sns.histplot(flood["duration_min"].dropna().clip(upper=240), bins=25, ax=ax, color="#41ab5d")
        ax.set_title("Flood-related DOT candidate duration, clipped at 240 minutes")
        ax.set_xlabel("Incident clearance duration, minutes")
        plt.tight_layout()
        """
    ),
    md("## 8. Slide Text Match"),
    code(
        r"""
        def road_hit(row, evidence):
            hay = str(row["search_text"]).upper()
            road = evidence["road"].upper()
            hint = evidence["location_hint"].upper()
            road_ok = road in hay or road.replace("-", " ") in hay
            hint_tokens = [tok for tok in re.split(r"[^A-Z0-9]+", hint) if len(tok) >= 3]
            hint_ok = any(tok in hay for tok in hint_tokens)
            return road_ok and hint_ok

        matches = []
        for _, ev in slide_evidence.iterrows():
            hit = candidate[candidate.apply(lambda row: road_hit(row, ev), axis=1)].copy()
            hit["evidence_id"] = ev["evidence_id"]
            hit["slide_text"] = ev["text"]
            matches.append(hit)

        slide_matches = pd.concat(matches, ignore_index=True) if matches else pd.DataFrame()
        print(f"candidate rows with simple slide text match: {len(slide_matches):,}")
        slide_matches[[
            "evidence_id", "slide_text", "Agency", "Standardized Type", "Agency-specific Type",
            "start_time", "closed_time", "Location", "Road", "Direction", "County", "Latitude", "Longitude",
        ]].head(30)
        """
    ),
    md("## 9. Map"),
    code(
        r"""
        map_df = candidate.dropna(subset=["Latitude", "Longitude"]).copy()
        center = [map_df["Latitude"].mean(), map_df["Longitude"].mean()]
        fmap = folium.Map(location=center, zoom_start=10, tiles=None, control_scale=True)
        folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
            attr="Tiles &copy; Esri",
            name="Esri World Street Map",
            control=True,
        ).add_to(fmap)

        add_cog_boundary_to_map(fmap, cog_boundary)

        cluster = MarkerCluster(name="DOT candidates").add_to(fmap)
        for _, row in map_df.iterrows():
            popup = "<br>".join([
                f"<b>Agency</b>: {row['Agency']}",
                f"<b>Type</b>: {row['Standardized Type']}",
                f"<b>Agency type</b>: {row['Agency-specific Type']}",
                f"<b>Start</b>: {row['start_time']}",
                f"<b>Closed</b>: {row['closed_time']}",
                f"<b>Road</b>: {row['Road']}",
                f"<b>Direction</b>: {row['Direction']}",
                f"<b>Location</b>: {row['Location']}",
                f"<b>Duration min</b>: {row['duration_min']}",
            ])
            folium.CircleMarker(
                [row["Latitude"], row["Longitude"]],
                radius=5,
                color="#d7191c",
                fill=True,
                fill_opacity=0.75,
                popup=folium.Popup(popup, max_width=360),
                tooltip=f"{row['Road']} | {row['Location']}",
            ).add_to(cluster)

        folium.LayerControl(collapsed=False).add_to(fmap)
        map_path = OUT_DIR / "july8_dot_candidates_esri_map.html"
        fmap.save(map_path)
        print(map_path)
        fmap
        """
    ),
    md("## 10. Save Candidate Outputs"),
    code(
        r"""
        keep_cols = [
            "Agency", "Standardized Type", "Agency-specific Type", "Agency-specific Sub Type",
            "Start time", "Closed time", "start_time", "closed_time", "Open/Closed",
            "Location", "Road", "Direction", "County", "State", "Latitude", "Longitude",
            "EDC Incident Type", "Duration (Incident clearance time)", "duration_min",
            "Operator Notes", "input_file",
        ]
        out_csv = OUT_DIR / "july8_dot_candidate_events.csv"
        candidate[keep_cols].to_csv(out_csv, index=False)

        flood_out_csv = OUT_DIR / "july8_flood_related_dot_candidate_events.csv"
        flood[keep_cols + ["closure_text_flag", "has_lanes_closed", "explicit_closure_flag"]].to_csv(flood_out_csv, index=False)

        gdf = gpd.GeoDataFrame(
            candidate[keep_cols].copy(),
            geometry=gpd.points_from_xy(candidate["Longitude"], candidate["Latitude"], crs="EPSG:4326"),
        )
        out_geojson = OUT_DIR / "july8_dot_candidate_events.geojson"
        gdf.to_file(out_geojson, driver="GeoJSON")

        print(out_csv)
        print(flood_out_csv)
        print(out_geojson)
        """
    ),
]

nb = nbf.v4.new_notebook(cells=cells)
nb.metadata = {
    "kernelspec": {"display_name": "rclosures (.venv)", "language": "python", "name": "rclosures"},
    "language_info": {"name": "python", "pygments_lexer": "ipython3"},
}
nbf.write(nb, NOTEBOOK)
print(f"wrote {NOTEBOOK}")

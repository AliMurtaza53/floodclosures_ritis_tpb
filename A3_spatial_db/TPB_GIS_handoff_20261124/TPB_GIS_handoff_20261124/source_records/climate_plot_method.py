"""
NCR Climate Threshold Pipeline (v4)

Run:
  py -3.14 climate_pipeline_v4.py

Produces data/compiled_climate_data.csv and data/NCR_*_Panel.png
"""
from __future__ import annotations

import glob
import os
import textwrap

import matplotlib

matplotlib.use("Agg")  # no interactive kernel needed
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

# Prefer ./data next to this script; fall back to Colab Drive path
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_LOCAL_DATA = os.path.join(_SCRIPT_DIR, "data")
data_directory = _LOCAL_DATA if os.path.isdir(_LOCAL_DATA) else "/content/drive/MyDrive/noaa_climateexplorer_plots"

# NCR: DC + 6 counties (cities excluded)
ncr_jurisdictions = {
    "11001": "District of Columbia",
    "51059": "Fairfax County, VA",
    "24031": "Montgomery County, MD",
    "24033": "Prince George's County, MD",
    "51013": "Arlington County, VA",
    "51107": "Loudoun County, VA",
    "51153": "Prince William County, VA",
}

variables = {
    "days_pcpn_gt_2in": 'Days > 2" Precipitation',
    "days_pcpn_gt_3in": 'Days > 3" Precipitation',
    "days_tmax_gt_95f": "Days > 95\u00b0F Max Temp",
}

axis_labels = {
    "days_pcpn_gt_2in": "Days per year with more than 2in precip",
    "days_pcpn_gt_3in": "Days per year with more than 3in precip",
    "days_tmax_gt_95f": "Days per year with max temp above 95\u00b0F",
}

chart_titles = {
    "days_pcpn_gt_2in": 'Heavy rain days: more than 2 inches of precipitation',
    "days_pcpn_gt_3in": 'Extreme rain days: more than 3 inches of precipitation',
    "days_tmax_gt_95f": "Extreme heat days: maximum temperature above 95°F",
}

BASELINE_YEARS = (1961, 1990)
NCR_TITLE_COLOR = "#B30000"  # make the region-average panel header stand out

figure_captions = {
    "days_pcpn_gt_2in": (
        "Gray bars show observed days with more than 2 inches of rain (1950–2013). "
        "Shading shows the range of climate-model results; the blue and red lines are "
        "the model average for lower and higher emissions. The first panel averages "
        "the National Capital Region and shows the full range across its counties."
    ),
    "days_pcpn_gt_3in": (
        "Gray bars show observed days with more than 3 inches of rain (1950–2013). "
        "Shading shows the range of climate-model results; the blue and red lines are "
        "the model average for lower and higher emissions. The first panel averages "
        "the National Capital Region and shows the full range across its counties."
    ),
    "days_tmax_gt_95f": (
        "Gray bars show observed days with maximum temperature above 95°F (1950–2013). "
        "Shading shows the range of climate-model results; the blue and red lines are "
        "the model average for lower and higher emissions. The first panel averages "
        "the National Capital Region and shows the full range across its counties."
    ),
}

COLORS = {
    "Observed": "#808080",
    "Hindcast": "#A9A9A9",
    "RCP 4.5 (Lower)": "#3B7FC4",
    "RCP 8.5 (Higher)": "#D6483A",
}

compiled_records: list[dict] = []


def format_geo_name_for_filename(geo_name: str) -> str:
    # Apostrophe -> underscore so "Prince George's" matches Prince_George_s_County-*.csv
    name = geo_name.replace(", VA", "").replace(", MD", "").replace("'", "_")
    return "_".join(name.split())


def ncr_region_aggregate(df: pd.DataFrame) -> pd.DataFrame:
    """Mean of geo means; envelope = min of mins / max of maxes across geographies."""
    return df.groupby(["Year", "Scenario"], as_index=False).agg(
        Mean=("Mean", "mean"), Min=("Min", "min"), Max=("Max", "max")
    )


def _find_value_column(df_raw: pd.DataFrame, var_id: str) -> str:
    cols = list(df_raw.columns)
    if var_id in cols:
        return var_id
    stem = var_id.split("_gt_")[0]
    stem_matches = [c for c in cols if c.startswith(stem)]
    if stem_matches:
        return stem_matches[0]
    generic_matches = [c for c in cols if c.startswith("days_")]
    if generic_matches:
        return generic_matches[0]
    raise ValueError(f"No value column found for {var_id} among columns {cols}")


def add_observed(year, value, threshold, geo_name):
    compiled_records.append(
        {
            "Year": int(year),
            "Threshold": threshold,
            "Jurisdiction": geo_name,
            "Scenario": "Observed",
            "Mean": float(value),
            "Min": np.nan,
            "Max": np.nan,
        }
    )


def add_hindcast(year, mean, mn, mx, threshold, geo_name):
    compiled_records.append(
        {
            "Year": int(year),
            "Threshold": threshold,
            "Jurisdiction": geo_name,
            "Scenario": "Hindcast",
            "Mean": float(mean),
            "Min": float(mn),
            "Max": float(mx),
        }
    )


def add_projection(year, mean, mn, mx, rcp_label, threshold, geo_name):
    compiled_records.append(
        {
            "Year": int(year),
            "Threshold": threshold,
            "Jurisdiction": geo_name,
            "Scenario": rcp_label,
            "Mean": float(mean),
            "Min": float(mn),
            "Max": float(mx),
        }
    )


def run_extraction():
    print(f"Reading CSVs from: {data_directory}")
    for var_id, var_label in variables.items():
        for _fips, geo_name in ncr_jurisdictions.items():
            formatted_geo_name = format_geo_name_for_filename(geo_name)

            hist_obs_pattern = os.path.join(
                data_directory, f"{formatted_geo_name}-annual-hist_obs-{var_id}.csv"
            )
            for file_path in glob.glob(hist_obs_pattern):
                try:
                    df_raw = pd.read_csv(file_path)
                    df_raw.columns = [c.strip() for c in df_raw.columns]
                    val_col = _find_value_column(df_raw, var_id)
                    for _, row in df_raw.iterrows():
                        add_observed(row["year"], row[val_col], var_label, geo_name)
                    print(f"  ok observed  {var_label} / {geo_name}")
                except Exception as e:
                    print(f"  ERR {os.path.basename(file_path)}: {e}")
            if not glob.glob(hist_obs_pattern):
                print(f"  missing hist_obs for {geo_name} ({var_label})")

            hist_mod_pattern = os.path.join(
                data_directory, f"{formatted_geo_name}-annual-hist_mod-{var_id}.csv"
            )
            for file_path in glob.glob(hist_mod_pattern):
                try:
                    df_raw = pd.read_csv(file_path)
                    df_raw.columns = [c.strip() for c in df_raw.columns]
                    for _, row in df_raw.iterrows():
                        add_hindcast(
                            row["year"],
                            row["weighted_mean"],
                            row["min"],
                            row["max"],
                            var_label,
                            geo_name,
                        )
                    print(f"  ok hindcast  {var_label} / {geo_name}")
                except Exception as e:
                    print(f"  ERR {os.path.basename(file_path)}: {e}")
            if not glob.glob(hist_mod_pattern):
                print(f"  missing hist_mod for {geo_name} ({var_label})")

            proj_pattern = os.path.join(
                data_directory, f"{formatted_geo_name}-annual-proj_mod-{var_id}.csv"
            )
            for file_path in glob.glob(proj_pattern):
                try:
                    df_raw = pd.read_csv(file_path)
                    df_raw.columns = [c.strip() for c in df_raw.columns]
                    for _, row in df_raw.iterrows():
                        y = row["year"]
                        if "rcp45_weighted_mean" in df_raw.columns:
                            add_projection(
                                y,
                                row["rcp45_weighted_mean"],
                                row["rcp45_min"],
                                row["rcp45_max"],
                                "RCP 4.5 (Lower)",
                                var_label,
                                geo_name,
                            )
                        if "rcp85_weighted_mean" in df_raw.columns:
                            add_projection(
                                y,
                                row["rcp85_weighted_mean"],
                                row["rcp85_min"],
                                row["rcp85_max"],
                                "RCP 8.5 (Higher)",
                                var_label,
                                geo_name,
                            )
                    print(f"  ok projected {var_label} / {geo_name}")
                except Exception as e:
                    print(f"  ERR {os.path.basename(file_path)}: {e}")
            if not glob.glob(proj_pattern):
                print(f"  missing proj_mod for {geo_name} ({var_label})")


def _split_scenarios(df: pd.DataFrame):
    return (
        df[df["Scenario"] == "Observed"].sort_values("Year"),
        df[df["Scenario"] == "Hindcast"].sort_values("Year"),
        df[df["Scenario"] == "RCP 4.5 (Lower)"].sort_values("Year"),
        df[df["Scenario"] == "RCP 8.5 (Higher)"].sort_values("Year"),
    )


def _draw_panel(ax, panel_df, title, baseline_years, ylabel=None, show_ylabel=False,
                highlight_title=False):
    obs, hindcast, rcp45, rcp85 = _split_scenarios(panel_df)

    if not hindcast.empty:
        ax.fill_between(
            hindcast["Year"],
            hindcast["Min"],
            hindcast["Max"],
            color=COLORS["Hindcast"],
            alpha=0.5,
            linewidth=0,
            zorder=1,
        )
    if not obs.empty:
        ax.bar(
            obs["Year"],
            obs["Mean"],
            color=COLORS["Observed"],
            width=0.85,
            alpha=0.8,
            zorder=2,
        )

    for series, key in ((rcp45, "RCP 4.5 (Lower)"), (rcp85, "RCP 8.5 (Higher)")):
        if series.empty:
            continue
        ax.fill_between(
            series["Year"],
            series["Min"],
            series["Max"],
            color=COLORS[key],
            alpha=0.35,
            linewidth=0,
            zorder=1,
        )
        ax.plot(series["Year"], series["Mean"], color=COLORS[key], linewidth=1.6, zorder=3)

    baseline_mask = (obs["Year"] >= baseline_years[0]) & (obs["Year"] <= baseline_years[1])
    baseline_avg = (
        obs.loc[baseline_mask, "Mean"].mean()
        if not obs.empty and baseline_mask.any()
        else np.nan
    )
    if pd.notna(baseline_avg):
        ax.axhline(baseline_avg, color="#555555", linestyle=":", linewidth=1.0, zorder=4)

    ax.axvline(2005, color="#444444", linestyle="--", linewidth=0.9, zorder=4)
    ax.set_xlim(1950, 2100)
    ax.xaxis.set_major_locator(mticker.MultipleLocator(25))
    ax.set_ylim(bottom=0)
    ax.set_title(
        title,
        fontsize=14 if highlight_title else 12,
        weight="bold",
        color=NCR_TITLE_COLOR if highlight_title else "black",
    )
    if show_ylabel and ylabel:
        ax.set_ylabel(ylabel, fontsize=11)


def generate_plots(df_master, baseline_years=BASELINE_YEARS):
    plt.rcParams.update(
        {
            "font.size": 11,
            "axes.labelsize": 11,
            "axes.titlesize": 13,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "axes.axisbelow": True,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
        }
    )
    saved_paths = []
    geos = list(ncr_jurisdictions.values())

    for var_id, var_label in variables.items():
        sub_df = df_master[df_master["Threshold"] == var_label]
        if sub_df.empty:
            print(f"  no data to plot for {var_label}")
            continue

        fig, axes = plt.subplots(2, 4, figsize=(22, 12.5), sharex=True, facecolor="white")
        axes_flat = axes.ravel()

        panels = [("NCR Average (all jurisdictions)", ncr_region_aggregate(sub_df))]
        panels += [(geo, sub_df[sub_df["Jurisdiction"] == geo]) for geo in geos]

        ylabel = axis_labels.get(var_id, var_label)
        for i, (title, panel_df) in enumerate(panels):
            _draw_panel(
                axes_flat[i],
                panel_df,
                title,
                baseline_years,
                ylabel=ylabel,
                show_ylabel=(i % 4 == 0),
                highlight_title=(i == 0),
            )

        ymax = np.nanmax(sub_df[["Mean", "Max"]].to_numpy())
        if np.isfinite(ymax) and ymax > 0:
            for ax in axes_flat:
                ax.set_ylim(0, ymax * 1.08)

        handles = [
            plt.Rectangle((0, 0), 1, 1, color=COLORS["Observed"], alpha=0.8),
            plt.Rectangle((0, 0), 1, 1, color=COLORS["Hindcast"], alpha=0.5),
            plt.Rectangle((0, 0), 1, 1, color=COLORS["RCP 4.5 (Lower)"], alpha=0.4),
            plt.Rectangle((0, 0), 1, 1, color=COLORS["RCP 8.5 (Higher)"], alpha=0.4),
        ]
        labels = [
            "Observed (1950\u20132013)",
            "Modeled history range (hindcast min\u2013max)",
            "Lower emissions (RCP 4.5) \u2013 mean + model range",
            "Higher emissions (RCP 8.5) \u2013 mean + model range",
        ]
        # NYT-style: large headline + dek above the charts
        fig.suptitle(
            chart_titles.get(var_id, var_label),
            weight="bold",
            fontsize=22,
            x=0.01,
            y=0.985,
            ha="left",
        )
        dek = "\n".join(textwrap.wrap(figure_captions.get(var_id, ""), width=118))
        fig.text(0.01, 0.935, dek, ha="left", va="top", fontsize=14, color="#222222")
        fig.legend(
            handles,
            labels,
            loc="lower center",
            ncol=2,
            frameon=True,
            fontsize=13,
            bbox_to_anchor=(0.5, 0.005),
            handlelength=1.8,
            columnspacing=1.4,
            borderpad=0.8,
        )
        fig.tight_layout(rect=[0, 0.07, 1, 0.88])

        output_png = os.path.join(data_directory, f"NCR_{var_id}_Panel.png")
        fig.savefig(output_png, dpi=200, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        saved_paths.append(output_png)
        print(f"Saved: {output_png}")

    return saved_paths


def main():
    compiled_records.clear()
    run_extraction()
    if not compiled_records:
        raise SystemExit("No records compiled. Check data_directory and file naming.")

    df_master = pd.DataFrame(compiled_records).drop_duplicates()
    print(f"\nCompiled {len(df_master)} rows across {df_master['Jurisdiction'].nunique()} jurisdictions")

    csv_output_path = os.path.join(data_directory, "compiled_climate_data.csv")
    df_master.to_csv(csv_output_path, index=False)
    print(f"Wrote {csv_output_path}")

    paths = generate_plots(df_master)
    print(f"Done. {len(paths)} panel(s).")


if __name__ == "__main__":
    main()

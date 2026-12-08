"""Flag points against the TPB Modeled Area (layer 0) and TPB Members (layer 1). Rule and sources: README_BOUNDARIES.md.
Usage: python tpb_flag.py in.csv out.csv --lat lat --lon lon     |     python tpb_flag.py --selftest
Stdlib only. Needs network access to gis.mwcog.org (the logic itself is checked offline by --selftest)."""
import argparse, csv, json, urllib.parse, urllib.request

BASE = "https://gis.mwcog.org/wa/rest/services/RTDC/Boundaries/MapServer/"
NAME = {0: "NAMELSAD", 1: "TPBMember.NAMELSAD"}
BUFFER_M = 1100  # LSR coordinates are rounded to 0.01 degree, about 1 km

def names(layer, lat, lon, dist=None):
    q = {"f": "json", "where": "1=1", "geometry": json.dumps({"x": lon, "y": lat, "spatialReference": {"wkid": 4326}}), "geometryType": "esriGeometryPoint",
         "inSR": "4326", "spatialRel": "esriSpatialRelIntersects", "outFields": NAME[layer], "returnGeometry": "false"}
    if dist: q.update(distance=dist, units="esriSRUnit_Meter")
    with urllib.request.urlopen(BASE + f"{layer}/query?" + urllib.parse.urlencode(q), timeout=60) as r:
        j = json.load(r)
    if "error" in j: raise RuntimeError(j["error"])
    return ";".join(sorted(f["attributes"][NAME[layer]].strip() for f in j["features"]))

def flags(a0, a1, b0, b1):
    """a = names at the exact point (layer 0, 1), b = names within the buffer. Pure function."""
    return {"in_tpb_modeled_area": int(bool(a0)), "tpb_modeled_jurisdiction": a0, "outside_tpb_member_area": int(not a1),
            "tpb_member_jurisdiction": a1, "near_boundary_1km": int((a0, a1) != (b0, b1))}

def flag_point(lat, lon):
    return flags(names(0, lat, lon), names(1, lat, lon), names(0, lat, lon, BUFFER_M), names(1, lat, lon, BUFFER_M))

def selftest():
    f = flags("Fairfax County", "Fairfax County", "Fairfax County", "Fairfax County")
    assert (f["in_tpb_modeled_area"], f["outside_tpb_member_area"], f["near_boundary_1km"]) == (1, 0, 0)
    f = flags("Howard County", "", "Howard County", "")  # modeled only, not a member
    assert (f["in_tpb_modeled_area"], f["outside_tpb_member_area"]) == (1, 1)
    f = flags("", "", "", "")  # outside the model: drop the feature
    assert f["in_tpb_modeled_area"] == 0
    assert flags("Frederick County", "Frederick County", "Frederick County;Washington County", "Frederick County")["near_boundary_1km"] == 1
    print("selftest ok")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("src", nargs="?"); ap.add_argument("dst", nargs="?")
    ap.add_argument("--lat", default="lat"); ap.add_argument("--lon", default="lon"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest or not a.src: selftest(); raise SystemExit
    rows = list(csv.DictReader(open(a.src, encoding="utf-8")))
    out = [dict(r, **flag_point(float(r[a.lat]), float(r[a.lon]))) for r in rows]
    w = csv.DictWriter(open(a.dst, "w", newline="", encoding="utf-8"), fieldnames=list(out[0]))
    w.writeheader(); w.writerows(out)
    inside = [r for r in out if r["in_tpb_modeled_area"]]
    print(f"{len(out)} rows; {len(out) - len(inside)} outside the Modeled Area (drop); of {len(inside)} inside: "
          f"{sum(r['outside_tpb_member_area'] for r in inside)} outside TPB Members (flag 1), {sum(1 - r['outside_tpb_member_area'] for r in inside)} inside (flag 0)")

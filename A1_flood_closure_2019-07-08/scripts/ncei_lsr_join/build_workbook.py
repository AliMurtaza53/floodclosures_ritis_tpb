"""Build NCEI vs LSR comparison workbook for 2019-07-08 (README, Full_Join, Clean_Subset).
Run: python3 -I build_workbook.py && python3 -I make_xlsx.py   (needs openpyxl). Self-checks run at the end.
"""
import os, re, sys
from collections import Counter
from datetime import datetime, timedelta
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ncei_lsr_join import OUT, STATE, hav, jac, load_lsr, load_ncei, load_tpb_flags, toks

W0, W1 = datetime(2019, 7, 8, 5), datetime(2019, 7, 9, 5)  # 2019-07-08 as NCEI sees it (EST), in UTC
L = [l for l in load_lsr() if W0 <= l["valid_utc"] < W1]
N = [n for n in load_ncei() if W0 <= n["begin_utc"] < W1 and n["STATE"] in STATE]
OUT_OF_WINDOW = len(load_ncei()) - len(N)

def cty(s):
    s = re.sub(r"\(C\)|CITY OF|[.'\s]", "", s.upper())
    return {"DISTRICTOFCOLUMB": "DISTRICTOFCOLUMBIA"}.get(s, s)

def edt(u): return (u - timedelta(hours=4)).strftime("%Y-%m-%d %H:%M")
def utc(u): return u.strftime("%Y-%m-%d %H:%M")
def est(u): return (u - timedelta(hours=5)).strftime("%Y-%m-%d %H:%M")

# ---- candidate pairs and one-to-one greedy assignment ----------------------------------
GENERIC = set("water level run creek gauge flood stage feet rose rapidly above crested river branch west cresting passed gage rose".split())
def gauge(n, l): return n["SOURCE"] == "River/Stream Gage" and l["source"] == "MESONET"
cands = []
for n in N:
    nlat, nlon = float(n["BEGIN_LAT"]), float(n["BEGIN_LON"])
    nt = toks(n["EVENT_NARRATIVE"])
    for l in L:
        d = hav(nlat, nlon, l["lat"], l["lon"])
        sim = jac(nt, toks(l["text"]))
        dt = (n["begin_utc"] - l["valid_utc"]).total_seconds() / 60
        same_c = cty(n["CZ_NAME"]) == cty(l["county"])
        near = d <= 8
        ok = (near and (sim >= 0.45 or (sim >= 0.25 and d <= 5 and abs(dt) <= 120))) \
            or (sim >= 0.6 and abs(dt) <= 15 and d <= 50) \
            or (gauge(n, l) and d <= 10 and abs(dt) <= 720 and (nt & toks(l["text"]) - GENERIC))
        if ok:
            cands.append((sim + 0.25 * same_c - 0.02 * min(d, 10) - (0.0005 * abs(dt)), n, l, d, dt, sim, same_c))
cands.sort(key=lambda c: -c[0])
pair, usedN, usedL = [], set(), set()
for sc, n, l, d, dt, sim, same_c in cands:
    if n["OBJECTID"] in usedN or l["lsr_id"] in usedL: continue
    usedN.add(n["OBJECTID"]); usedL.add(l["lsr_id"]); pair.append((n, l, d, dt, sim, same_c))

def quality(sim, d, dt, g):
    if sim >= 0.9 and abs(dt) <= 1: return "A_identical_text"
    if sim >= 0.45 and abs(dt) <= 15: return "B_strong"
    if sim >= 0.45: return "C_same_event_time_differs"
    if g: return "E_gauge_same_stream"
    return "D_weak_time_space_only"

recs = []  # one dict per join row
for n, l, d, dt, sim, same_c in pair:
    recs.append(dict(n=n, l=l, d=d, dt=dt, sim=sim, same_c=same_c, q=quality(sim, d, dt, gauge(n, l)), status="MATCHED"))
for n in N:
    if n["OBJECTID"] not in usedN: recs.append(dict(n=n, l=None, status="NCEI_ONLY"))
for l in L:
    if l["lsr_id"] not in usedL: recs.append(dict(n=None, l=l, status="LSR_ONLY"))
recs.sort(key=lambda r: (r["n"]["begin_utc"] if r["n"] else r["l"]["valid_utc"]))
for i, r in enumerate(recs, 1): r["join_id"] = f"J{i:03d}"  # ids assigned before the TPB filter, so they stay stable

# ---- TPB boundary rule: analyse inside the TPB Modeled Area; flag rows outside the TPB Members area (1/0) ----------------
TPB = load_tpb_flags()
for r in recs:
    r["tpb"] = {p: TPB[(src, key)] if r[p] else None for p, src, key in
                (("n", "NCEI", r["n"] and int(r["n"]["OBJECTID"])), ("l", "LSR", r["l"] and r["l"]["lsr_idx"]))}
    r["rep"] = r["tpb"]["n"] or r["tpb"]["l"]  # the point Clean_Subset uses: NCEI if present, else LSR
EXCLUDED = [r for r in recs if not r["rep"]["modeled"]]
recs = [r for r in recs if r["rep"]["modeled"]]
def dis(r):
    a, b = r["tpb"]["n"], r["tpb"]["l"]
    return int(bool(a["members"]) != bool(b["members"]) or bool(a["modeled"]) != bool(b["modeled"])) if a and b else None

kN, kL = sum(1 for r in recs if r["n"]), sum(1 for r in recs if r["l"])
outm = [r for r in recs if not r["rep"]["members"]]
lsr_edge = [r for r in recs if r["tpb"]["l"] and not r["tpb"]["l"]["modeled"]]

def clean(s): return str(s).replace("—", "-").replace("–", "-")

# ---- Full_Join -------------------------------------------------------------------------
FJ = ["join_id", "match_status", "match_quality", "dt_min_ncei_minus_lsr", "dist_km", "text_similarity", "county_agree", "type_agree", "outside_tpb_member_area", "tpb_sources_disagree",
      "lsr_id", "lsr_valid_utc", "lsr_valid_edt", "lsr_type", "lsr_lat", "lsr_lon", "lsr_wfo", "lsr_state", "lsr_county", "lsr_place", "lsr_source", "lsr_remark", "lsr_product_id",
      "lsr_in_tpb_modeled_area", "lsr_tpb_modeled_jur", "lsr_outside_tpb_member_area", "lsr_tpb_member_jur", "lsr_near_boundary_1km",
      "ncei_objectid", "ncei_event_id", "ncei_episode_id", "ncei_event_type", "ncei_state", "ncei_cz_name", "ncei_cz_type", "ncei_cz_timezone",
      "ncei_begin_local_est", "ncei_begin_utc", "ncei_begin_edt", "ncei_end_utc", "ncei_begin_lat", "ncei_begin_lon", "ncei_end_lat", "ncei_end_lon",
      "ncei_begin_location", "ncei_source", "ncei_wfo", "ncei_damage_property", "ncei_narrative",
      "ncei_in_tpb_modeled_area", "ncei_tpb_modeled_jur", "ncei_outside_tpb_member_area", "ncei_tpb_member_jur", "ncei_near_boundary_1km"]
fj_rows = []
for r in recs:
    n, l = r["n"], r["l"]
    row = {"join_id": r["join_id"], "match_status": r["status"], "match_quality": r.get("q", "")}
    if l:
        row.update(lsr_id=l["lsr_id"], lsr_valid_utc=utc(l["valid_utc"]), lsr_valid_edt=edt(l["valid_utc"]), lsr_type=l["type"], lsr_lat=l["lat"], lsr_lon=l["lon"],
                   lsr_wfo=l["wfo"], lsr_state=l["state"], lsr_county=l["county"], lsr_place=l["place"], lsr_source=l["source"], lsr_remark=l["text"], lsr_product_id=l["product"])
    if n:
        row.update(ncei_objectid=int(n["OBJECTID"]), ncei_event_id=int(n["EVENT_ID"]), ncei_episode_id=int(n["EPISODE_ID"]), ncei_event_type=n["EVENT_TYPE"], ncei_state=n["STATE"],
                   ncei_cz_name=n["CZ_NAME"], ncei_cz_type=n["CZ_TYPE"], ncei_cz_timezone=n["CZ_TIMEZONE"], ncei_begin_local_est=est(n["begin_utc"]), ncei_begin_utc=utc(n["begin_utc"]),
                   ncei_begin_edt=edt(n["begin_utc"]), ncei_end_utc=utc(n["end_utc"]), ncei_begin_lat=float(n["BEGIN_LAT"]), ncei_begin_lon=float(n["BEGIN_LON"]),
                   ncei_end_lat=float(n["END_LAT"]) if n["END_LAT"] else None, ncei_end_lon=float(n["END_LON"]) if n["END_LON"] else None,
                   ncei_begin_location=n["BEGIN_LOCATION"], ncei_source=n["SOURCE"], ncei_wfo=n["WFO"], ncei_damage_property=n["DAMAGE_PROPERTY"], ncei_narrative=n["EVENT_NARRATIVE"])
    for p, pre in (("l", "lsr"), ("n", "ncei")):
        f = r["tpb"][p]
        if f: row.update({f"{pre}_in_tpb_modeled_area": int(bool(f["modeled"])), f"{pre}_tpb_modeled_jur": f["modeled"], f"{pre}_outside_tpb_member_area": int(not f["members"]),
                          f"{pre}_tpb_member_jur": f["members"], f"{pre}_near_boundary_1km": f["near"]})
    row["outside_tpb_member_area"] = int(not r["rep"]["members"]); row["tpb_sources_disagree"] = dis(r)
    if r["status"] == "MATCHED":
        row.update(dt_min_ncei_minus_lsr=round(r["dt"]), dist_km=round(r["d"], 2), text_similarity=round(r["sim"], 2),
                   county_agree=r["same_c"], type_agree=l["type"].title() == n["EVENT_TYPE"])
    fj_rows.append({k: clean(v) if isinstance(v, str) else v for k, v in row.items()})

# ---- Clean_Subset ----------------------------------------------------------------------
CS = ["event_key", "sources_present", "event_type", "begin_utc", "begin_edt", "lat", "lon", "coord_source", "coord_precision_note", "state", "county", "place",
      "description", "reporter", "ncei_event_id", "lsr_product_id", "match_quality", "dt_min_ncei_minus_lsr", "dist_km", "text_similarity", "flag_time_sync", "flag_spatial",
      "outside_tpb_member_area", "tpb_modeled_jurisdiction", "tpb_member_jurisdiction", "near_boundary_1km", "tpb_sources_disagree"]
cs_rows = []
for r in recs:
    n, l = r["n"], r["l"]
    if n:
        lat, lon, cs_, prec = float(n["BEGIN_LAT"]), float(n["BEGIN_LON"]), "NCEI BEGIN_LAT/LON", "4 decimals (about 10 m); NCEI may place the point at a nearby named location"
        t = n["begin_utc"]; et = n["EVENT_TYPE"]; st = STATE[n["STATE"]]; cn = n["CZ_NAME"].title().replace("'S", "'s"); pl = n["BEGIN_LOCATION"].title(); desc = n["EVENT_NARRATIVE"]; rep = n["SOURCE"]
    else:
        lat, lon, cs_, prec = l["lat"], l["lon"], "LSR lat/lon", "2 decimals (about 1 km)"
        t = l["valid_utc"]; et = l["type"].title(); st = l["state"]; cn = l["county"].title().replace("'S", "'s"); pl = l["place"].title(); desc = l["text"].capitalize(); rep = l["source"].title()
    if r["status"] == "MATCHED":
        sync = "OK" if abs(r["dt"]) <= 15 else "TIME_DIFFERS_%+dmin" % round(r["dt"])
        sp = "<=1km" if r["d"] <= 1 else "<=3km" if r["d"] <= 3 else "<=8km" if r["d"] <= 8 else "COORD_CONFLICT_%dkm" % round(r["d"])
        if r["d"] > 8:
            prec += ". LSR point differs by %.0f km (LSR %.2f,%.2f); verify before spatial use" % (r["d"], l["lat"], l["lon"])
        extra = dict(match_quality=r["q"], dt_min_ncei_minus_lsr=round(r["dt"]), dist_km=round(r["d"], 2), text_similarity=round(r["sim"], 2))
    else:
        sync, sp, extra = "NA_single_source", "NA_single_source", {}
    cs_rows.append({k: clean(v) if isinstance(v, str) else v for k, v in dict(
        event_key=r["join_id"], sources_present={"MATCHED": "LSR+NCEI", "NCEI_ONLY": "NCEI only", "LSR_ONLY": "LSR only"}[r["status"]], event_type=et, begin_utc=utc(t), begin_edt=edt(t),
        lat=lat, lon=lon, coord_source=cs_, coord_precision_note=prec, state=st, county=cn, place=pl, description=desc, reporter=rep,
        ncei_event_id=int(n["EVENT_ID"]) if n else None, lsr_product_id=l["product"] if l else None, flag_time_sync=sync, flag_spatial=sp, outside_tpb_member_area=int(not r["rep"]["members"]), tpb_modeled_jurisdiction=r["rep"]["modeled"],
        tpb_member_jurisdiction=r["rep"]["members"] or "NOT A TPB MEMBER (modeled area only)", near_boundary_1km=r["rep"]["near"], tpb_sources_disagree=dis(r), **extra).items()})

# ---- statistics for README ---------------------------------------------------------------
M = [r for r in recs if r["status"] == "MATCHED"]
qc = Counter(r["q"] for r in M)
within5 = {h: sum(1 for r in M if r["q"][0] in "AB" and abs(r["dt"] - (h - 5) * 60) <= 5) for h in (3, 4, 5, 6, 7)}
nAB = sum(1 for r in M if r["q"][0] in "AB")
dists = sorted(r["d"] for r in M)
med = dists[len(dists) // 2]
nonid = [r for r in M if r["q"][0] != "A"]
tdiff = [r for r in M if r["q"].startswith("C")]
typeagree = sum(1 for r in M if r["l"]["type"].title() == r["n"]["EVENT_TYPE"])
cagree = sum(1 for r in M if r["same_c"])
n_only = [r for r in recs if r["status"] == "NCEI_ONLY"]
l_only = [r for r in recs if r["status"] == "LSR_ONLY"]
print("LSR", kL, "NCEI", kN, "excluded outside modeled", [r["join_id"] for r in EXCLUDED], "outside members", len(outm), "matched", len(M), dict(qc), "ncei_only", len(n_only), "lsr_only", len(l_only))
print("within +-5 min if NCEI offset to UTC were h:", within5, "of", nAB)
print("dist median %.2f max %.2f" % (med, dists[-1]), "type agree", typeagree, "county agree", cagree)
for r in n_only: print("NCEI_ONLY", r["n"]["OBJECTID"], r["n"]["begin_local"], r["n"]["CZ_NAME"], r["n"]["EVENT_NARRATIVE"][:70])
for r in l_only: print("LSR_ONLY", r["l"]["lsr_id"], edt(r["l"]["valid_utc"]), r["l"]["type"], r["l"]["county"], r["l"]["text"][:70])
for r in tdiff + [x for x in M if x["q"].startswith("D")]: print(r["q"], r["n"]["OBJECTID"], r["l"]["lsr_id"], round(r["dt"]), round(r["d"], 1), round(r["sim"], 2))
import json
STATS = dict(nL=kL, nN=kN, winL=len(L), winN=len(N), exN=sum(1 for r in EXCLUDED if r["n"]), exL=sum(1 for r in EXCLUDED if r["l"]), outm=len(outm),
             outm_ncei=sum(1 for r in outm if r["status"] != "LSR_ONLY"), outm_lsr_only=sum(1 for r in outm if r["status"] == "LSR_ONLY"),
             outm_names=sorted({r["rep"]["modeled"] for r in outm}), near=sum(r["rep"]["near"] for r in recs), disagree=sum(1 for r in recs if dis(r)),
             lsr_outside_modeled=[r["join_id"] for r in lsr_edge], excluded=[r["join_id"] for r in EXCLUDED], nM=len(M), qc=dict(qc), within5=within5, nAB=nAB, med=med, maxd=dists[-1], typeagree=typeagree, cagree=cagree,
             n_only=len(n_only), l_only=len(l_only), oow=OUT_OF_WINDOW)
json.dump(STATS, open(os.path.join(OUT, "_stats.json"), "w"))
json.dump(dict(fj=fj_rows, cs=cs_rows, FJ=FJ, CS=CS), open(os.path.join(OUT, "_tabs.json"), "w"), default=str)

# ---- self-checks -------------------------------------------------------------------------
assert len(recs) == len(M) + len(n_only) + len(l_only)
assert len(M) + len(n_only) == kN and len(M) + len(l_only) == kL
assert kN + STATS["exN"] == len(N) and kL + STATS["exL"] == len(L)
assert all(r["outside_tpb_member_area"] in (0, 1) for r in fj_rows + cs_rows) and all(r["rep"]["modeled"] for r in recs)
assert len({r["join_id"] for r in recs}) == len(recs)
assert all(34 < r["lat"] < 41 and -80 < r["lon"] < -75 for r in cs_rows)
assert all(not re.search("[–—]", str(v)) for row in fj_rows + cs_rows for v in row.values())

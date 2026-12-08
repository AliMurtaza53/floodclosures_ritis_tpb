"""Join NWS LSR (IEM) and NOAA NCEI Storm Events flood records for 2019-07-08 (DC/MD/VA).
Time rules: LSR valid = UTC. NCEI BEGIN_DATE_TIME = local standard time (CZ_TIMEZONE EST-5, no DST) -> UTC = +5 h.
Coordinates: both WGS84 lat/lon (verified: ArcGIS layer SR 4326, geometry == BEGIN_LAT/LON).
Inputs: data/raw_pulls/2019-07-08 (LSR from IEM, NCEI live ArcGIS pull, TPB flags from MWCOG layers). Outputs: data/processed.
"""
import csv, math, os, re
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
IN = os.path.join(HERE, "..", "..", "data", "raw_pulls", "2019-07-08")
OUT = os.path.join(HERE, "..", "..", "data", "processed")
STOP = set("the a an of and at on in to near between due was were is are by for with from road rd street st avenue ave drive dr lane ln court ct closed flooded flooding flood water over reported".split())

# --- loaders ---------------------------------------------------------------
def load_lsr():
    out = []
    for i, line in enumerate(open(os.path.join(IN, "lsr_2019-07-08.psv"), encoding="utf-8").read().splitlines()):
        v = line.split("|")
        assert len(v) == 13, (i, len(v))
        out.append(dict(lsr_idx=i, lsr_id=f"LSR-{i+1:03d}", valid_utc=datetime.strptime(v[0], "%Y-%m-%dT%H:%MZ"), lat=float(v[1]), lon=float(v[2]),
                        type=v[3], wfo=v[4], state=v[5], county=v[6], place=v[7], source=v[8], text=v[11], product=v[12]))
    return out

def load_tpb_flags():
    """(source, key) -> dict(modeled, members, near). Key: LSR 0-based row index, NCEI OBJECTID. Server-side point-in-polygon against the
    MWCOG TPB Modeled Area (layer 0) and TPB Members (layer 1); see ../../README_BOUNDARIES.md."""
    out = {}
    for line in open(os.path.join(IN, "tpb_flags_2019-07-08.psv"), encoding="utf-8").read().splitlines():
        src, key, mod, mem, near = line.split("|")
        out[(src, int(key))] = dict(modeled=mod, members=mem, near=int(near))
    return out

def parse_ncei_time(s):  # '08-JUL-19 09:15:00', local standard time
    return datetime.strptime(s.title(), "%d-%b-%y %H:%M:%S")

def load_ncei():
    F = ["OBJECTID", "EVENT_ID", "EPISODE_ID", "EVENT_TYPE", "STATE", "CZ_NAME", "CZ_TYPE", "CZ_TIMEZONE", "BEGIN_DATE_TIME", "END_DATE_TIME",
         "BEGIN_LAT", "BEGIN_LON", "END_LAT", "END_LON", "BEGIN_LOCATION", "SOURCE", "WFO", "DAMAGE_PROPERTY", "Event_Start_DateTime", "EVENT_NARRATIVE"]
    rows = []
    for line in open(os.path.join(IN, "ncei_live_2019-07-08.psv"), encoding="utf-8").read().splitlines():  # 72 rows, live ArcGIS pull
        v = line.split("|"); assert len(v) == len(F)
        rows.append(dict(zip(F, v)))
    out = []
    for r in rows:
        tz = r["CZ_TIMEZONE"]; assert tz == "EST-5", tz
        b = parse_ncei_time(r["BEGIN_DATE_TIME"]); e = parse_ncei_time(r["END_DATE_TIME"])
        ev = datetime(1970, 1, 1) + timedelta(milliseconds=int(r["Event_Start_DateTime"]))
        assert ev == b, (r["OBJECTID"], ev, b)  # epoch field is the naive local time read as UTC
        out.append(dict(r, begin_utc=b + timedelta(hours=5), end_utc=e + timedelta(hours=5), begin_local=b))
    return out

# --- helpers ---------------------------------------------------------------
def hav(a, b, c, d):
    R = 6371.0088
    p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

def toks(s):
    return {t for t in re.findall(r"[a-z0-9]+", s.lower()) if t not in STOP and len(t) > 1}

def jac(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0

STATE = {"DISTRICT OF COLUMBIA": "DC", "MARYLAND": "MD", "VIRGINIA": "VA"}
TYPE = {"FLASH FLOOD": "Flash Flood", "FLOOD": "Flood", "COASTAL FLOOD": "Coastal Flood"}

if __name__ == "__main__":
    L, N = load_lsr(), load_ncei()
    W0, W1 = datetime(2019, 7, 8, 5), datetime(2019, 7, 9, 5)  # 2019-07-08 in EST (NCEI local day), UTC
    N = [n for n in N if W0 <= n["begin_utc"] < W1 and n["STATE"] in STATE]
    L = [l for l in L if W0 <= l["valid_utc"] < W1]
    print(len(L), "LSR", len(N), "NCEI")
    cand = []
    for n in N:
        nlat, nlon = float(n["BEGIN_LAT"]), float(n["BEGIN_LON"])
        for l in L:
            d = hav(nlat, nlon, l["lat"], l["lon"])
            if d <= 8:
                dt = (n["begin_utc"] - l["valid_utc"]).total_seconds() / 60
                cand.append((jac(toks(n["EVENT_NARRATIVE"]), toks(l["text"])), d, dt, n["OBJECTID"], l["lsr_id"]))
    cand.sort(key=lambda x: (-x[0], x[1]))
    for c in cand[:90]: print("%.2f d=%.1fkm dt=%+.0fmin %s %s" % c)

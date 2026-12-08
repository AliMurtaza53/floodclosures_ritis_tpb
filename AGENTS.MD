# Agent rules for TPB_share_Dec

## TPB spatial work (standing rule, added 2026-12-08)
- Analysis area is the MWCOG TPB Modeled Area (layer 0, dissolved). Every feature must fall inside it.
- Every TPB-related spatial result carries a 1/0 flag `outside_tpb_member_area` (1 = in the modeled area but not in any TPB Member jurisdiction, layer 1).
- Report the flag counts in every TPB-related result and README.
- Sources and method: `README_BOUNDARIES.md`, `config/tpb_boundaries.json`, `scripts/tpb_flag.py`.

## Git trail (standing rule, added 2026-12-08)
- One commit per task. Rule and boundary commits stay separate from analysis commits.
- No history rewrites, no secrets, no credentials. The user pushes.
- Small raw pulls are committed with checksums. RITIS raw data is not committed (see `data/raw/MANIFEST`); check RITIS terms before sharing any of it.

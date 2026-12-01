#!/usr/bin/env python3
"""Copy the office occupancy data from Supabase into a Grist document.

Reads Supabase through the page's public `office_api` function (read-only,
needs the sharing token) and writes into Grist with the REST API.

Usage:
    # 1. Check what would be copied (writes nothing)
    python3 tools/supabase_to_grist.py --token SUPABASE_TOKEN --dry-run

    # 2. Copy into Grist
    export GRIST_API_KEY=...   # Grist: profile menu > Profile settings > API
    python3 tools/supabase_to_grist.py --token SUPABASE_TOKEN \
        --grist https://grist.numerique.gouv.fr --doc DOC_ID

The Grist tables (Offices, People, Settings) are created if missing, with the
same columns as grist-widget.html. The copy refuses to run if the Offices or
People tables already contain rows, so it cannot create duplicates.
"""

import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request

SUPABASE_URL = "https://rpeeeisbrsbascnqodgx.supabase.co"
SUPABASE_KEY = "sb_publishable_Ua0aKecstYwE1ImWYCLqBg_jUgLN_wh"  # public key, same as in index.html

# Keep in sync with SCHEMA in grist-widget.html
POSITIONS = ["Internship", "PhD", "PostDoc", "E/C", "C", "ITA", "Associed", "Invited"]
DATE_OPTS = json.dumps({"dateFormat": "YYYY-MM-DD"})
SCHEMA = {
    "Offices": [{"id": "Name", "type": "Text"}, {"id": "Places", "type": "Int"}],
    "People": [
        {"id": "Office", "type": "Ref:Offices"},
        {"id": "Name", "type": "Text"},
        {"id": "Position", "type": "Choice", "widgetOptions": json.dumps({"choices": POSITIONS})},
        {"id": "Start", "type": "Date", "widgetOptions": DATE_OPTS},
        {"id": "End", "type": "Date", "widgetOptions": DATE_OPTS},
        {"id": "Days", "type": "Numeric"},
    ],
    "Settings": [{"id": "End_month", "type": "Text"}],
}


def request(url, data=None, headers=None, method=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code} on {url}: {e.read().decode(errors='replace')}")


def load_supabase(token):
    return request(f"{SUPABASE_URL}/rest/v1/rpc/office_api",
                   {"p_token": token, "p_action": "load", "p_payload": {}, "p_password": None},
                   {"apikey": SUPABASE_KEY})


def to_seconds(iso):
    """'YYYY-MM-DD' -> seconds since epoch at UTC midnight (Grist Date value)."""
    if not iso:
        return None
    d = dt.date.fromisoformat(iso[:10])
    return int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp())


def is_empty(p):
    return not (p.get("name") or p.get("start_date") or p.get("end_date") or p.get("status"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--token", required=True, help="Supabase sharing token (the #access=... part of the link)")
    ap.add_argument("--grist", default="https://grist.numerique.gouv.fr", help="Grist server URL")
    ap.add_argument("--doc", help="Grist document id (from the document URL)")
    ap.add_argument("--dry-run", action="store_true", help="only show what would be copied")
    args = ap.parse_args()

    data = load_supabase(args.token)
    if "offices" not in data:
        sys.exit(f"Unexpected Supabase answer: {data}")
    offices = sorted(data["offices"], key=lambda o: o.get("sort_order") or 0)
    office_ids = {o["id"] for o in offices}
    people = sorted((p for p in data["people"] if not is_empty(p) and p["office_id"] in office_ids),
                    key=lambda p: p.get("sort_order") or 0)
    end_month = ((data.get("settings") or {}).get("end_month") or "")[:7]

    print(f"Supabase: {len(offices)} offices, {len(people)} people "
          f"({len(data['people']) - len(people)} empty slots not copied), end month {end_month or '-'}")
    if args.dry_run:
        for o in offices:
            names = [p["name"] or "(no name)" for p in people if p["office_id"] == o["id"]]
            print(f"  {o['name']:>6} ({o['places']} places): {', '.join(names) or '-'}")
        return

    key = os.environ.get("GRIST_API_KEY")
    if not (key and args.doc):
        sys.exit("Set GRIST_API_KEY and pass --doc DOC_ID (or use --dry-run).")
    base = f"{args.grist.rstrip('/')}/api/docs/{args.doc}"
    auth = {"Authorization": f"Bearer {key}"}

    existing = {t["id"] for t in request(f"{base}/tables", headers=auth)["tables"]}
    missing = [t for t in SCHEMA if t not in existing]
    if missing:
        request(f"{base}/apply", [["AddTable", t, SCHEMA[t]] for t in missing], auth)
        print(f"Grist: created tables {', '.join(missing)}")
    for t in ("Offices", "People"):
        if t not in missing and request(f"{base}/tables/{t}/records", headers=auth)["records"]:
            sys.exit(f"Grist table {t} is not empty: refusing to copy (would create duplicates).")

    r = request(f"{base}/apply", [["BulkAddRecord", "Offices", [None] * len(offices), {
        "Name": [o["name"] or "" for o in offices],
        "Places": [int(o["places"] or 0) for o in offices],
    }]], auth)
    row_of = dict(zip((o["id"] for o in offices), r["retValues"][0]))

    settings_rows = [] if "Settings" in missing else request(f"{base}/tables/Settings/records", headers=auth)["records"]
    actions = [["BulkAddRecord", "People", [None] * len(people), {
        "Office": [row_of[p["office_id"]] for p in people],
        "Name": [p["name"] or "" for p in people],
        "Position": [p.get("status") or "" for p in people],
        "Start": [to_seconds(p.get("start_date")) for p in people],
        "End": [to_seconds(p.get("end_date")) for p in people],
        "Days": [float(p["days"]) if p.get("days") is not None else 5.0 for p in people],
    }]]
    if end_month:
        actions.append(["UpdateRecord", "Settings", settings_rows[0]["id"], {"End_month": end_month}]
                       if settings_rows else ["AddRecord", "Settings", None, {"End_month": end_month}])
    request(f"{base}/apply", actions, auth)
    print(f"Grist: copied {len(offices)} offices and {len(people)} people.")


if __name__ == "__main__":
    main()

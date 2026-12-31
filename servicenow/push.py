#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Optional: open ServiceNow records from the lab's results, the way a
storage team works through ITIL processes:
  * an Incident for every data set the z/OS space monitor marked CRIT
    (or, if z/OS did not run, every CRIT storage group from the simulator)
  * a Change Request for the TDMF volume migration
  * a Change Request for the DR test
Needs SN_INSTANCE (e.g. dev509594), SN_USER, SN_PASSWORD.
"""
import base64
import csv
import json
import os
import sys
import urllib.request

inst, user, pw = (os.environ.get(k, "") for k in ("SN_INSTANCE", "SN_USER", "SN_PASSWORD"))
if not (inst and user and pw):
    print("ServiceNow secrets not set - skipping")
    sys.exit(0)
inst = inst.replace("https://", "").split(".")[0]
BASE = f"https://{inst}.service-now.com/api/now/table/"
AUTH = "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()
OUT = "results/servicenow"
os.makedirs(OUT, exist_ok=True)


def post(table, body):
    req = urllib.request.Request(BASE + table, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": AUTH, "Content-Type": "application/json",
                                          "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["result"]


made = []
crit = []
p = "results/zos/space_report.csv"
if os.path.exists(p):
    crit = [(r["dsn"], r["pct"]) for r in csv.DictReader(open(p)) if r["status"] == "CRIT"]
if not crit and os.path.exists("results/sim/storage_report.txt"):
    for line in open("results/sim/storage_report.txt"):
        if line.rstrip().endswith("CRIT"):
            f = line.split()
            crit.append((f"storage group {f[0]}", f[4]))
seen = set()
for what, pct in crit:
    if what in seen:
        continue
    seen.add(what)
    r = post("incident", {"short_description": f"Space threshold CRIT: {what} at {pct}%",
                          "description": "Raised by the storage space monitor (Treasure Beach lab). "
                                         "Action: migrate/expire data or add a volume to the storage group.",
                          "category": "software", "impact": "2", "urgency": "2",
                          "assignment_group": "", "caller_id": user})
    made.append(("incident", r["number"], what))
for title, desc in [
    ("TDMF migration of PRD004 to the new array",
     "Non-disruptive volume migration with TDMF: copy passes, quiesce, swap, verify. Backout: swap back."),
    ("Quarterly storage DR test",
     "Fail over mirrored DASD and the tape grid to the DR site; measure RPO/RTO against targets."),
]:
    r = post("change_request", {"short_description": title, "description": desc, "type": "normal",
                                "risk": "3", "impact": "2"})
    made.append(("change_request", r["number"], title))
for t, n, w in made:
    print(f"  created {t} {n}: {w}")
json.dump([{"table": t, "number": n, "what": w} for t, n, w in made], open(f"{OUT}/records.json", "w"), indent=2)

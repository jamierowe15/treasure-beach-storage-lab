#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run every simulator and write results/sim/summary.json.
Usage: python3 sim/run_all.py [output-dir]"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catrecov, dasd, dr, hsm, lifecycle, migration, scheduler, sms, tape  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "results/sim"
os.makedirs(OUT, exist_ok=True)

# Volume inventory (same records the z/OS VSAM KSDS is loaded with) + a
# storage-group report, the job the SAS program in sas/ does on the mainframe.
INV = [("PRD001", "SGPROD", 8514, 6811), ("PRD002", "SGPROD", 8514, 7663), ("PRD003", "SGPROD", 25543, 12771),
       ("PRD004", "SGPROD", 25543, 23243), ("TST001", "SGTEST", 8514, 2554), ("TST002", "SGTEST", 8514, 5960),
       ("WRK001", "SGWORK", 2838, 1419), ("WRK002", "SGWORK", 2838, 2696), ("HSM001", "SGML1", 25543, 15325),
       ("HSM002", "SGML1", 25543, 17880), ("DBP001", "SGDB2", 51086, 40868), ("DBP002", "SGDB2", 51086, 45977),
       ("PAG001", "SGPAGE", 8514, 2128), ("PAG002", "SGPAGE", 8514, 1702)]


def storage_report():
    with open(os.path.join(OUT, "volume_inventory.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["volser", "storgrp", "capacity_mb", "used_mb", "pct_used"])
        for v, g, c, u in INV:
            w.writerow([v, g, c, u, round(100 * u / c, 1)])
    groups = {}
    for v, g, c, u in INV:
        a = groups.setdefault(g, [0, 0, 0])
        a[0] += c
        a[1] += u
        a[2] = max(a[2], 100 * u / c)
    lines = ["STORAGE GROUP REPORT (same output as sas/storage_report.sas)",
             f"{'GROUP':8} {'CAP MB':>8} {'USED MB':>8} {'PCT':>6} {'MAX VOL':>8}  STATUS"]
    alerts = []
    for g, (c, u, mx) in sorted(groups.items()):
        pct = 100 * u / c
        st = "CRIT" if mx >= 90 else "WARN" if mx >= 80 else "OK"
        if st != "OK":
            alerts.append(g)
        lines.append(f"{g:8} {c:8} {u:8} {pct:6.1f} {mx:8.1f}  {st}")
    open(os.path.join(OUT, "storage_report.txt"), "w").write("\n".join(lines) + "\n")
    return [{"id": "sim.storage_report", "title": "Storage-group utilisation report with threshold alerts",
             "passed": set(alerts) == {"SGPROD", "SGDB2", "SGWORK"}, "detail": f"alerts for {alerts}",
             "evidence": "results/sim/storage_report.txt"}]


checks = []
for mod in (sms, hsm, tape, scheduler, migration, dasd, lifecycle, catrecov, dr):
    try:
        res = mod.run(OUT)
    except Exception as e:  # keep going so one broken simulator doesn't hide the rest
        res = [{"id": f"sim.{mod.__name__}", "title": f"{mod.__name__} simulator", "passed": False,
                "detail": f"crashed: {e!r}", "evidence": ""}]
    checks += res
checks += storage_report()
json.dump({"layer": "sim", "checks": checks}, open(os.path.join(OUT, "summary.json"), "w"), indent=2)
for c in checks:
    print(f"  {'PASS' if c['passed'] else 'FAIL'}  {c['id']:24} {c['detail']}")
bad = [c for c in checks if not c["passed"]]
print(f"\n  Simulators: {len(checks) - len(bad)}/{len(checks)} checks passed")
sys.exit(1 if bad else 0)

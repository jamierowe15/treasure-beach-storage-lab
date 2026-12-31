# SPDX-License-Identifier: MIT
"""CA 7-style schedule for the nightly storage housekeeping network.

Jobs have time windows, predecessors (requirements) and triggers. One night
the DFSMSdss dump abends; the scheduler holds its successors, the operator
fixes it, and a restart lets the rest of the network finish.
"""
from common import Lab

JOBS = {   # job: (start time HHMM, predecessors, run minutes, description)
    "STGHSMBK": (2100, [], 40, "DFSMShsm automatic backup (BACKVOL / AUTOBACKUP)"),
    "STGDSSDM": (2100, ["STGHSMBK"], 55, "DFSMSdss full-volume dumps of critical volumes"),
    "STGCATBK": (2100, ["STGHSMBK"], 10, "Catalog backups (EXPORT / CR+ backup)"),
    "STGSPMGT": (2300, ["STGDSSDM"], 45, "Primary space management + expiry"),
    "STGTMSCL": (2330, ["STGDSSDM", "STGCATBK"], 15, "Tape scratch run (TMSCLEAN)"),
    "STGVAULT": (2345, ["STGTMSCL"], 10, "Vault movement report + pull list"),
    "STGRECYC": (100, ["STGSPMGT", "STGTMSCL"], 60, "RECYCLE ML2 tapes under 25% valid"),
    "STGSPRPT": (300, ["STGSPMGT"], 5, "Storage utilisation report (SAS)"),
}


def topo(jobs):
    order, seen = [], set()

    def visit(j):
        if j in seen:
            return
        for p in jobs[j][1]:
            visit(p)
        seen.add(j)
        order.append(j)
    for j in jobs:
        visit(j)
    return order


def to_min(hhmm):
    m = (hhmm // 100) * 60 + hhmm % 100
    return m + 1440 if hhmm < 1200 else m


def fmt(m):
    m %= 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def run_night(lab, fail=None):
    end, status = {}, {}
    for j in topo(JOBS):
        start_at, preds, dur, _ = JOBS[j]
        if any(status.get(p) != "OK" for p in preds):
            status[j] = "HELD"
            lab.log(f"  {j:9} HELD - waiting on {[p for p in preds if status.get(p) != 'OK']}")
            continue
        start = max([to_min(start_at)] + [end[p] for p in preds])
        if j == fail:
            status[j] = "ABEND"
            lab.log(f"  {j:9} {fmt(start)} ABEND S013 - output tape label error (operator alerted)")
            continue
        end[j], status[j] = start + dur, "OK"
        lab.log(f"  {j:9} {fmt(start)} -> {fmt(start + dur)}  {JOBS[j][3]}")
    return status, end


def run(out):
    lab = Lab(out, "scheduler_ca7")
    lab.log("Night 1 - normal")
    s1, e1 = run_night(lab)
    lab.log("\nNight 2 - STGDSSDM abends; successors are held")
    s2, _ = run_night(lab, fail="STGDSSDM")
    held = [j for j, s in s2.items() if s == "HELD"]
    lab.log("\nNight 2 - operator fixes the tape and restarts STGDSSDM (CA 7 RESTART)")
    s3, e3 = run_night(lab)
    order_ok = all(e1[p] <= e1[j] - JOBS[j][2] for j in JOBS for p in JOBS[j][1])
    lab.check("sim.ca7_order", "Housekeeping jobs run only after their predecessors finish", order_ok,
              f"{len(JOBS)} jobs, last ends {fmt(max(e1.values()))}")
    lab.check("sim.ca7_hold", "An abend holds every dependent job instead of running it on bad data",
              set(held) == {"STGSPMGT", "STGTMSCL", "STGVAULT", "STGRECYC", "STGSPRPT"},
              f"held: {held}")
    lab.check("sim.ca7_restart", "After the fix, a restart completes the whole network",
              all(v == "OK" for v in s3.values()), "all jobs OK after restart")
    return lab.save()

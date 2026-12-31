# SPDX-License-Identifier: MIT
"""Disaster recovery test: the production site is declared lost; the
recovery site comes up from replicated DASD (mirrored volumes) and the
replicated tape grid, in the order a storage team follows. RPO and RTO
are measured against targets and a runbook is written.
"""
from common import Lab

STEPS = [  # minutes, owner, action
    (5, "Storage", "Confirm mirror state: last consistency group 14:02:31 (lag 9 s)"),
    (10, "Storage", "Suspend/fail over mirrored volumes to the DR site (PPRC/GDPS FREEZE + RECOVER)"),
    (25, "Systems", "IPL z/OS at the DR site from the mirrored SYSRES and master catalog"),
    (10, "Storage", "Verify user catalogs: LISTCAT + DIAGNOSE; restore any broken one from CR+ backup"),
    (10, "Storage", "Start DFSMShsm with the replicated control data sets; AUDIT for errors"),
    (8, "Storage", "Bring the replicated tape grid online; vary drives; TMC available"),
    (15, "Storage", "Restore any volume not mirrored from the latest DFSMSdss dump on replicated tape"),
    (20, "Apps", "Start Db2/CICS/IMS; run application health checks"),
    (12, "Batch", "Restart the CA 7 schedule from the last good checkpoint"),
]


def run(out):
    lab = Lab(out, "dr_test")
    rpo_s, rpo_target_s = 9, 60
    rto_target = 150
    t = 0
    lab.log("DR TEST - production site declared lost at 14:02:40")
    for mins, owner, action in STEPS:
        t += mins
        lab.log(f"  T+{t:3} min  [{owner:7}] {action}")
    lab.log(f"\nRPO {rpo_s}s (target {rpo_target_s}s)   RTO {t} min (target {rto_target} min)")
    with open(f"{out}/DR-RUNBOOK.md", "w") as fh:
        fh.write("# Storage DR runbook (from the DR test simulator)\n\n| # | Elapsed | Owner | Action |\n|---|---|---|---|\n")
        e = 0
        for i, (m, o, a) in enumerate(STEPS, 1):
            e += m
            fh.write(f"| {i} | T+{e} min | {o} | {a} |\n")
        fh.write(f"\n**Measured:** RPO {rpo_s} s (target {rpo_target_s} s), RTO {t} min (target {rto_target} min).\n")
    lab.check("sim.dr_rpo", "DR test meets the recovery point objective (data loss)", rpo_s <= rpo_target_s,
              f"RPO {rpo_s}s vs {rpo_target_s}s")
    lab.check("sim.dr_rto", "DR test meets the recovery time objective", t <= rto_target,
              f"RTO {t} min vs {rto_target} min; runbook written to DR-RUNBOOK.md")
    return lab.save()

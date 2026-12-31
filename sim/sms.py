# SPDX-License-Identifier: MIT
"""SMS: run the four ACS routines (sim/acs/*.acs) against sample allocations
and check every class/storage-group decision, the same way a storage admin
tests ACS changes (ISMF option 7.4 - test ACS routines) before activating them."""
import os
from acs_engine import Routine
from common import Lab

HERE = os.path.dirname(os.path.abspath(__file__))
CASES = [
    # dsn, attributes, expected (DATACLAS, STORCLAS, MGMTCLAS, STORGRP)
    ("PROD.PAYROLL.MASTER", dict(DSORG="PS", SIZE=200_000), ("DCSEQ", "SCCRIT", "MCCRIT", ["SGPROD"])),
    ("PROD.CARDS.AUTH.KSDS", dict(DSORG="VS", SIZE=900_000), ("DCVSAM", "SCCRIT", "MCCRIT", ["SGPROD"])),
    ("PROD.LEDGER.HIST2026", dict(DSORG="PS", SIZE=3_500_000), ("DCCOMPEF", "SCCRIT", "MCCRIT", ["SGPROD"])),
    ("DB2P.DSNDBC.LOANS.TS1", dict(DSORG="VS", SIZE=4_000_000), ("DCLARGE", "SCDB2", "MCNOMIG", ["SGDB2"])),
    ("SYS1.PARMLIB", dict(DSORG="PO", SIZE=1_000), ("DCPDSE", "", "", None)),
    ("TEST.TEAM1.JCL", dict(DSORG="PO", SIZE=500), ("DCPDSE", "SCSTD", "MCSHORT", ["SGTEST"])),
    ("APP.BATCH.LOADLIB", dict(DSORG="PO", SIZE=20_000), ("DCPDSE", "SCSTD", "MCSTD", ["SGPROD"])),
    ("APP.EXTRACT.BIGFILE", dict(DSORG="PS", SIZE=3_000_000), ("DCLARGE", "SCSTD", "MCSTD", ["SGLARGE", "SGPROD"])),
    ("SYS99345.T101010.RA000.JOB1.TEMP", dict(DSORG="PS", SIZE=10_000, DSTYPE="TEMP"),
     ("DCSEQ", "SCWORK", "MCSTD", ["SGWORK"])),
    ("PROD.PAY.BKUP.G0012V00", dict(DSORG="PS", SIZE=50_000, DSTYPE="GDS"), ("DCSEQ", "SCCRIT", "MCGDG", ["SGPROD"])),
    ("SEC.RACF.AUDIT", dict(DSORG="PS", SIZE=80_000), ("DCSEQ", "SCSTD", "MCAUDIT", ["SGPROD"])),
    ("PROD.PAYROLL.TAPEOUT", dict(DSORG="PS", SIZE=900_000, UNIT="3590"), ("DCLARGE", "", "", None)),
    ("APP.RECALLED.FILE", dict(DSORG="PS", SIZE=5_000, ACSENVIR="RECALL"), ("DCSEQ", "SCSTD", "MCSTD", ["SGPROD"])),
]


def run(out):
    lab = Lab(out, "sms_acs")
    r = {n: Routine(open(os.path.join(HERE, "acs", f"{n}.acs")).read())
         for n in ("DATACLAS", "STORCLAS", "MGMTCLAS", "STORGRP")}
    lab.log("SMS ACS routine test - like ISMF 7.4 (test ACS routines) before ACTIVATE")
    lab.log(f"{'DATA SET':34} {'DC':9} {'SC':7} {'MC':8} SG")
    ok = 0
    for dsn, attrs, exp in CASES:
        env = dict(DSN=dsn, DSTYPE="PERM", UNIT="SYSDA", ACSENVIR="ALLOCATE", DSORG="PS", SIZE=0)
        env.update(attrs)
        dc = r["DATACLAS"].run(env)[0]
        env["DATACLAS"] = dc
        sc = r["STORCLAS"].run(env)[0]
        env["STORCLAS"] = sc
        # MGMTCLAS and STORGRP only run for SMS-managed data (storage class not null)
        mc = r["MGMTCLAS"].run(env)[0] if sc else ""
        sg = r["STORGRP"].run(env)[0] if sc else None
        got = (dc, sc, mc, sg)
        good = got == exp
        ok += good
        lab.log(f"{dsn:34} {dc:9} {sc or '(null)':7} {mc or '-':8} {','.join(sg) if sg else '-'}"
                f"{'' if good else '   <-- expected ' + str(exp)}")
    lab.check("sim.sms_acs", "ACS routines (DATACLAS/STORCLAS/MGMTCLAS/STORGRP) choose the right classes",
              ok == len(CASES), f"{ok}/{len(CASES)} test allocations classified as expected")
    lab.check("sim.sms_nonsms", "System data and tape stay non-SMS (null storage class)",
              all((r["STORCLAS"].run(dict(DSN=d, UNIT=u, DSTYPE="PERM", ACSENVIR="ALLOCATE"))[0] == "")
                  for d, u in (("SYS1.LINKLIB", "SYSDA"), ("APP.X", "TAPE1"))),
              "SYS1.** and tape units get a null storage class")
    return lab.save()

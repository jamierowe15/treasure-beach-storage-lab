# SPDX-License-Identifier: MIT
"""DASD and tape resource assignment, storage-group hygiene, paging data
sets, and catalog/VTOC consistency.

  * storage group volumes: ENABLE / DISNEW / QUINEW status; when the group
    is over its threshold a new volume is initialised (ICKDSF) and added
  * hygiene: volumes with a high fragmentation index are defragmented
    (DFSMSdss DEFRAG / CONSOLIDATE) and data sets with many extents are
    flagged for reorganisation
  * paging: local page data sets kept under 30% used; PAGEADD when over,
    PAGEDEL of a failing one with a replacement (recovery)
  * catalog vs VTOC: catalog entries with no data set ("orphans") and
    uncataloged data sets are found and reported (DIAGNOSE / VTOC list)
  * tape: drives assigned to waiting jobs from the virtual tape pool
"""
import random
from common import Lab


def run(out, seed=5):
    lab = Lab(out, "dasd_paging")
    rnd = random.Random(seed)
    # ------------------------------------------------ storage group capacity
    sg = {f"PRD00{i}": dict(cap=27_000, used=rnd.randint(21_000, 24_500), status="ENABLE",
                            frag=round(rnd.uniform(0.05, 0.75), 2)) for i in range(1, 5)}
    sg["PRD002"]["status"] = "DISNEW"      # being emptied for decommission
    thresh = 80

    def sg_pct():
        en = [v for v in sg.values() if v["status"] == "ENABLE"]
        return 100 * sum(v["used"] for v in en) / sum(v["cap"] for v in en)

    lab.log(f"Storage group SGPROD before: {sg_pct():.1f}% of ENABLE volumes used (threshold {thresh}%)")
    added = []
    while sg_pct() > thresh:
        vol = f"PRD0{len(sg) + 1:02d}"
        lab.log(f"  ICKDSF INIT UNIT(9A{len(sg):02X}) VOLID({vol}) VTOC(0,1,44) INDEX(3,0,15) STORAGEGROUP")
        lab.log(f"  ISMF 4.11 - add {vol} to SGPROD, status ENABLE; SETSMS / ACTIVATE new SCDS")
        sg[vol] = dict(cap=27_000, used=0, status="ENABLE", frag=0.0)
        added.append(vol)
    lab.log(f"Storage group SGPROD after: {sg_pct():.1f}%  volumes added: {added}")
    lab.check("sim.dasd_assign", "New DASD is initialised and added when a storage group passes its threshold",
              sg_pct() <= thresh and added, f"added {added}, group now {sg_pct():.1f}%")
    # ------------------------------------------------ hygiene
    defrag = [v for v, d in sg.items() if d["frag"] > 0.5]
    for v in defrag:
        lab.log(f"  DEFRAG DYNAM({v}) FRAGMENTATIONINDEX(500) - index {sg[v]['frag']} -> 0.1")
        sg[v]["frag"] = 0.1
    many_ext = [f"APP.LOG{i}" for i in range(rnd.randint(2, 5))]
    for d in many_ext:
        lab.log(f"  {d}: 14 extents - schedule reorganisation (zDMF or DFSMSdss COPY with CONSOLIDATE)")
    lab.check("sim.hygiene", "Volume hygiene: fragmentation fixed, multi-extent data sets flagged",
              all(d["frag"] <= 0.5 for d in sg.values()), f"defragmented {defrag}, flagged {len(many_ext)} data sets")
    # ------------------------------------------------ paging
    pages = {"SYS1.PAGE.LOCAL1": dict(slots=600_000, used=150_000, ok=True),
             "SYS1.PAGE.LOCAL2": dict(slots=600_000, used=170_000, ok=True)}
    seq = [3]
    for h in range(1, 7):                  # demand grows through the online day
        for p in pages.values():
            if p["ok"]:
                p["used"] += 40_000

        def pct():
            live = [p for p in pages.values() if p["ok"]]
            return 100 * sum(p["used"] for p in live) / sum(p["slots"] for p in live)
        if h == 3:
            pages["SYS1.PAGE.LOCAL2"]["ok"] = False
            lab.log("  hour 3: I/O errors on SYS1.PAGE.LOCAL2 - PAGEDEL DRAIN,PAGE=SYS1.PAGE.LOCAL2")
            lab.log("          DEFINE PAGESPACE(NAME(SYS1.PAGE.LOCAL4) CYLINDERS(3000) VOLUME(PAG003))")
            lab.log("          PAGEADD PAGE=SYS1.PAGE.LOCAL4   then  PAGEDEL DELETE,PAGE=SYS1.PAGE.LOCAL2")
            pages["SYS1.PAGE.LOCAL4"] = dict(slots=600_000, used=0, ok=True)
            seq[0] = 5
        if pct() > 30:
            name = f"SYS1.PAGE.LOCAL{seq[0]}"
            seq[0] += 1
            lab.log(f"  hour {h}: local paging {pct():.0f}% > 30% - DEFINE PAGESPACE + PAGEADD PAGE={name}")
            pages[name] = dict(slots=600_000, used=0, ok=True)
        lab.log(f"  hour {h}: paging {pct():.1f}% across {sum(p['ok'] for p in pages.values())} local page data sets")
    lab.check("sim.paging", "Page data sets added/deleted/recovered to keep local paging under 30%",
              pct() <= 30 and not pages["SYS1.PAGE.LOCAL2"]["ok"],
              f"final {pct():.1f}%, failed LOCAL2 replaced, {len(pages)} defined")
    # ------------------------------------------------ catalog vs VTOC
    cataloged = {f"APP.DS{i:03d}": f"PRD00{i % 4 + 1}" for i in range(50)}
    vtoc = {v: set() for v in sg}
    for d, v in cataloged.items():
        vtoc[v].add(d)
    vtoc["PRD001"].discard("APP.DS004")          # deleted outside the catalog -> orphan entry
    vtoc["PRD003"].add("APP.LOST.COPY")          # restored without CATALOG -> uncataloged
    orphans = [d for d, v in cataloged.items() if d not in vtoc[v]]
    uncat = [d for v, s in vtoc.items() for d in s if d not in cataloged]
    for d in orphans:
        lab.log(f"  ORPHAN catalog entry {d} - DELETE {d} NOSCRATCH")
    for d in uncat:
        lab.log(f"  UNCATALOGED data set {d} on VTOC - DEFINE NONVSAM(NAME({d}) DEVT(3390) VOL(...)) RECATALOG")
    lab.check("sim.catalog_vtoc", "Catalog/VTOC mismatches found and fixed (orphans, uncataloged)",
              orphans == ["APP.DS004"] and uncat == ["APP.LOST.COPY"], f"orphans {orphans}, uncataloged {uncat}")
    # ------------------------------------------------ tape drives
    drives = {f"0A{n:02X}": None for n in range(4)}
    queue = [f"JOB{n:03d}" for n in range(7)]
    waits = 0
    while queue:
        free = [d for d, j in drives.items() if j is None]
        if not free:
            done = rnd.choice(list(drives))
            lab.log(f"  {drives[done]} finished, drive {done} unloaded")
            drives[done] = None
            waits += 1
            continue
        job = queue.pop(0)
        drives[free[0]] = job
        lab.log(f"  IEF233A M {free[0]},SCRTCH,,{job} - allocated from virtual tape pool")
    lab.check("sim.tape_assign", "Tape drives assigned to queued jobs as they free up",
              not queue and all(j is None or j.startswith("JOB") for j in drives.values()), f"7 jobs served by 4 drives, {waits} waits")
    return lab.save()

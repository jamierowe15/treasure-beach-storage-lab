# SPDX-License-Identifier: MIT
"""DFSMShsm simulator: 60 days of a production storage group.

Each night: automatic backup (versions kept per management class), then
primary space management (expiry, age-based migration to ML1, ML1 -> ML2
tape, then migration of the oldest data until each volume is under the
storage group's LOW threshold). During the day: interval migration when a
volume passes the HIGH threshold, recalls when users touch migrated data,
and weekly RECYCLE of ML2 tapes that are mostly empty.
"""
import random
from common import Lab

HIGH, LOW = 85, 70                 # storage group thresholds (%)
VOLS = {f"PRD00{i}": 100_000 for i in range(1, 5)}   # capacity in MB
RECYCLE_PCT = 25                   # recycle ML2 tapes under 25% valid
TAPE_CAP = 60_000

MGMT = {  # days-non-usage before ML1, days on ML1 before ML2, expire after days non-usage,
          # backup versions kept, days an extra (deleted-data-set) backup is retained
    "MCSTD":   dict(mig=15, ml2=30, expire=120, versions=2, retain=60),
    "MCCRIT":  dict(mig=45, ml2=90, expire=None, versions=5, retain=365),
    "MCSHORT": dict(mig=5,  ml2=10, expire=30, versions=1, retain=14),
    "MCNOMIG": dict(mig=None, ml2=None, expire=None, versions=3, retain=90),
}


class DS:
    def __init__(self, name, size, mc, vol, last_ref):
        self.name, self.size, self.mc, self.vol = name, size, mc, vol
        self.last_ref, self.level, self.tape = last_ref, "L0", None
        self.changed, self.ml1_day = True, None


def run(out, days=60, seed=7):
    lab = Lab(out, "hsm")
    rnd = random.Random(seed)
    ds_all, n = [], 0
    for vol in VOLS:
        used = 0
        while used < 72_000:
            n += 1
            mc = rnd.choices(list(MGMT), weights=[60, 15, 15, 10])[0]
            size = rnd.choice([500, 1_000, 2_000, 4_000, 8_000])
            hlq = {"MCCRIT": "PROD.PAY", "MCSHORT": "TEST", "MCNOMIG": "DB2P"}.get(mc, "APP")
            ds_all.append(DS(f"{hlq}.DS{n:04d}", size, mc, vol, -rnd.randint(0, 40)))
            used += size
    backups = {}          # name -> list of backup versions (day)
    ml1_used = 0
    tapes = {}            # volser -> {"valid": MB, "written": MB}
    tape_no = [0]
    stats = dict(migrated=0, to_ml2=0, recalled=0, expired=0, interval=0, recycled=0,
                 backups=0, threshold_breaches_left=0, version_overflow=0)

    def vol_pct(v):
        return 100 * sum(d.size for d in ds_all if d.vol == v and d.level == "L0") / VOLS[v]

    def new_tape():
        tape_no[0] += 1
        t = f"H{tape_no[0]:05d}"
        tapes[t] = {"valid": 0, "written": 0}
        return t

    cur_tape = [new_tape()]

    def to_tape(d):
        t = cur_tape[0]
        if tapes[t]["written"] + d.size > TAPE_CAP:
            t = cur_tape[0] = new_tape()
        tapes[t]["valid"] += d.size
        tapes[t]["written"] += d.size
        d.tape = t

    def migrate(d, day):
        nonlocal ml1_used
        d.level, d.ml1_day = "ML1", day
        ml1_used += d.size
        stats["migrated"] += 1

    def recall(d, day):
        nonlocal ml1_used
        if d.level == "ML1":
            ml1_used -= d.size
        elif d.level == "ML2":
            tapes[d.tape]["valid"] -= d.size
            d.tape = None
        target = min(VOLS, key=vol_pct)            # SMS picks the emptiest volume
        d.vol, d.level, d.last_ref = target, "L0", day
        stats["recalled"] += 1

    def space_management(day, interval=False):
        nonlocal ml1_used
        if not interval:
            for d in list(ds_all):
                p = MGMT[d.mc]
                if p["expire"] and day - d.last_ref >= p["expire"]:
                    if d.level == "ML1":
                        ml1_used -= d.size
                    if d.level == "ML2":
                        tapes[d.tape]["valid"] -= d.size
                    ds_all.remove(d)
                    stats["expired"] += 1
                    lab.log(f"day {day:2}: EXPIRED {d.name} ({d.mc}, unused {day - d.last_ref} days)")
            for d in ds_all:
                p = MGMT[d.mc]
                if d.level == "L0" and p["mig"] is not None and day - d.last_ref >= p["mig"]:
                    migrate(d, day)
                elif d.level == "ML1" and p["ml2"] is not None and day - d.ml1_day >= p["ml2"]:
                    ml1_used -= d.size
                    d.level = "ML2"
                    to_tape(d)
                    stats["to_ml2"] += 1
        for v in VOLS:
            if interval and vol_pct(v) < HIGH:
                continue
            cands = sorted((d for d in ds_all if d.vol == v and d.level == "L0"
                            and MGMT[d.mc]["mig"] is not None), key=lambda d: d.last_ref)
            while vol_pct(v) > LOW and cands:
                d = cands.pop(0)
                migrate(d, day)
                if interval:
                    stats["interval"] += 1

    for day in range(1, days + 1):
        # daytime work: new data, updates, references (recalls)
        for _ in range(rnd.randint(8, 14)):
            n += 1
            mc = rnd.choices(list(MGMT), weights=[60, 15, 15, 10])[0]
            target = min(VOLS, key=vol_pct)
            ds_all.append(DS(f"APP.NEW{n:04d}", rnd.choice([1_000, 2_000, 4_000]), mc, target, day))
        for d in rnd.sample(ds_all, k=min(25, len(ds_all))):
            if d.level != "L0":
                recall(d, day)
            d.last_ref, d.changed = day, True
        if any(vol_pct(v) >= HIGH for v in VOLS):
            before = stats["interval"]
            space_management(day, interval=True)
            lab.log(f"day {day:2}: INTERVAL MIGRATION - volume over {HIGH}%, "
                    f"{stats['interval'] - before} data sets moved")
        # nightly backup
        for d in ds_all:
            if d.changed and d.level == "L0":
                vers = backups.setdefault(d.name, [])
                vers.append(day)
                del vers[:-MGMT[d.mc]["versions"]]
                stats["backups"] += 1
                d.changed = False
        stats["version_overflow"] += sum(len(v) > MGMT[ds.mc]["versions"] for ds in ds_all
                                         for v in [backups.get(ds.name, [])])
        space_management(day)
        if any(vol_pct(v) > LOW + 0.01 for v in VOLS):
            stats["threshold_breaches_left"] += 1
        # weekly recycle
        if day % 7 == 0:
            for t, info in list(tapes.items()):
                if t == cur_tape[0] or info["written"] == 0:
                    continue
                valid = 100 * info["valid"] / TAPE_CAP
                if valid < RECYCLE_PCT:
                    for d in ds_all:
                        if d.tape == t:
                            tapes[t]["valid"] -= d.size
                            to_tape(d)
                    del tapes[t]
                    stats["recycled"] += 1
                    lab.log(f"day {day:2}: RECYCLE {t} ({valid:.0f}% valid) - data moved, tape back to scratch")
        if day % 10 == 0:
            lab.log(f"day {day:2}: " + "  ".join(f"{v} {vol_pct(v):4.1f}%" for v in VOLS)
                    + f"  ML1 {ml1_used/1000:.0f}GB  ML2 tapes {len(tapes)}")

    lab.log("")
    lab.log("HLIST-style sample (5 data sets):")
    for d in ds_all[:5]:
        lab.log(f"  {d.name:16} {d.mc:8} level={d.level:3} vol={d.vol if d.level == 'L0' else (d.tape or 'ML1')}"
                f"  backups={backups.get(d.name, [])}")
    lab.log(f"\nTotals: {stats}")
    lab.check("sim.hsm_thresholds", f"Space management keeps every volume under LOW ({LOW}%) each night",
              stats["threshold_breaches_left"] == 0,
              "final: " + ", ".join(f"{v} {vol_pct(v):.1f}%" for v in VOLS))
    lab.check("sim.hsm_interval", f"Interval migration fires when a volume passes HIGH ({HIGH}%)",
              stats["interval"] > 0, f"{stats['interval']} data sets moved by interval migration")
    lab.check("sim.hsm_migrate", "Age-based migration L0 -> ML1 -> ML2 (tape)",
              stats["migrated"] > 0 and stats["to_ml2"] > 0,
              f"{stats['migrated']} migrations, {stats['to_ml2']} moved on to ML2")
    lab.check("sim.hsm_recall", "Recall of migrated data when it is referenced", stats["recalled"] > 0,
              f"{stats['recalled']} recalls")
    lab.check("sim.hsm_backup", "Automatic backup keeps exactly the versions the management class allows",
              stats["backups"] > 0 and stats["version_overflow"] == 0,
              f"{stats['backups']} backups taken, 0 data sets over their version limit")
    lab.check("sim.hsm_expiry", "Expiry deletes data unused past its management-class limit",
              stats["expired"] > 0, f"{stats['expired']} data sets expired")
    lab.check("sim.hsm_recycle", f"RECYCLE consolidates ML2 tapes under {RECYCLE_PCT}% valid",
              stats["recycled"] > 0, f"{stats['recycled']} tapes recycled and returned to scratch")
    return lab.save()

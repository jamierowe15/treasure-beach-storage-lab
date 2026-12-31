# SPDX-License-Identifier: MIT
"""CA 1-style tape management, vaulting and electronic replication.

Tape management catalog (TMC) with the usual retention types:
  EXPDT date, 99000 catalog control, cycle control (keep N cycles),
  and LDATE (N days since last used). Nightly scratch run returns expired
  tapes to the scratch pool. Vaulting moves new backup tapes off-site and
  brings them home when their slot expires. Electronic vaulting copies
  each new virtual tape to the second site's tape grid.
"""
import datetime as dt
from common import Lab

START = dt.date(2026, 12, 1)


def run(out, days=45):
    lab = Lab(out, "tape_ca1")
    tmc = {}
    scratch = [f"T{n:05d}" for n in range(1, 201)]
    catalog = set()
    replicated = {}
    mounts = 0
    vault_moves = []
    errors = []

    def write(dsn, day, kind, val=None):
        nonlocal mounts
        if not scratch:
            errors.append(f"day {day}: scratch pool empty")
            return None
        vol = scratch.pop(0)
        mounts += 1
        rec = dict(dsn=dsn, created=day, last_used=day, kind=kind, val=val, loc="LIBRARY",
                   vault_until=None)
        tmc[vol] = rec
        if kind == "CATALOG":
            catalog.add(dsn)
        replicated[vol] = day          # copy sent to the remote grid the same day
        return vol

    for day in range(days):
        date = START + dt.timedelta(days=day)
        # nightly production backups (cycle control: keep 7 cycles)
        write(f"PROD.DAILY.BKUP.D{date:%y%m%d}", day, "CYCLE", 7)
        # weekly full backups go to the vault for 28 days
        if date.weekday() == 6:
            v = write(f"PROD.WEEKLY.FULL.D{date:%y%m%d}", day, "EXPDT", day + 35)
            if v:
                tmc[v]["loc"] = "VAULT1"
                tmc[v]["vault_until"] = day + 28
                vault_moves.append((day, v, "OUT"))
        # audit extracts under catalog control (kept until uncataloged)
        if date.day == 1:
            write(f"SEC.AUDIT.EXTRACT.M{date:%y%m}", day, "CATALOG")
        # scratch tapes used by test jobs, LDATE 5 days
        for i in range(3):
            write(f"TEST.WORK{i}.D{date:%y%m%d}", day, "LDATE", 5)
        # an audit file is uncataloged on day 30 -> becomes eligible
        if day == 30:
            first = next((d for d in catalog), None)
            if first:
                catalog.discard(first)
                lab.log(f"day {day:2}: {first} uncataloged (catalog control releases the tape)")
        # vault return run
        for v, r in tmc.items():
            if r["loc"] == "VAULT1" and r["vault_until"] is not None and day >= r["vault_until"]:
                r["loc"] = "LIBRARY"
                vault_moves.append((day, v, "BACK"))
        # nightly scratch run (TMSCLEAN equivalent)
        cycles = {}
        for v, r in sorted(tmc.items(), key=lambda x: -x[1]["created"]):
            if r["kind"] == "CYCLE":
                base = r["dsn"].rsplit(".", 1)[0]
                cycles.setdefault(base, []).append(v)
        freed = []
        for v, r in list(tmc.items()):
            expired = False
            if r["kind"] == "EXPDT":
                expired = day >= r["val"]
            elif r["kind"] == "LDATE":
                expired = day - r["last_used"] >= r["val"]
            elif r["kind"] == "CATALOG":
                expired = r["dsn"] not in catalog
            elif r["kind"] == "CYCLE":
                base = r["dsn"].rsplit(".", 1)[0]
                expired = v not in cycles[base][:r["val"]]
            if expired and r["loc"] == "LIBRARY":
                freed.append(v)
        for v in freed:
            del tmc[v]
            scratch.append(v)
        if day % 7 == 0 or freed:
            lab.log(f"day {day:2} {START + dt.timedelta(days=day)}: active {len(tmc):3}  scratch {len(scratch):3}"
                    f"  returned to scratch {len(freed)}")

    cyc = [r for r in tmc.values() if r["kind"] == "CYCLE"]
    in_vault = [v for v, r in tmc.items() if r["loc"] == "VAULT1"]
    lab.log(f"\nVault movements: {len(vault_moves)}  (sample {vault_moves[:4]})")
    lab.log(f"Tapes now in VAULT1: {in_vault}")
    lab.check("sim.ca1_cycle", "Cycle control keeps exactly 7 daily backup cycles", len(cyc) == 7,
              f"{len(cyc)} daily backup tapes active")
    lab.check("sim.ca1_scratch", "Nightly scratch run returns expired tapes (EXPDT, LDATE, catalog, cycle)",
              not errors and len(scratch) > 100, f"scratch pool {len(scratch)}, {mounts} mounts, errors: {errors or 'none'}")
    lab.check("sim.ca1_catalog", "Catalog-controlled tape kept until its data set is uncataloged",
              sum(r["kind"] == "CATALOG" for r in tmc.values()) == len(catalog),
              f"{len(catalog)} catalog-controlled tapes still held")
    lab.check("sim.vaulting", "Weekly fulls go to the off-site vault and come back after 28 days",
              any(m[2] == "OUT" for m in vault_moves) and any(m[2] == "BACK" for m in vault_moves),
              f"{sum(m[2]=='OUT' for m in vault_moves)} sent, {sum(m[2]=='BACK' for m in vault_moves)} returned")
    lab.check("sim.replication", "Every new tape is replicated to the second site's grid the same day",
              all(v in replicated for v in tmc), f"{len(replicated)} copies made")
    return lab.save()

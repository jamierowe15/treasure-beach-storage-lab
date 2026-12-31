# SPDX-License-Identifier: MIT
"""Catalog backup and forward recovery (the job Rocket CR+ / Catalog
RecoveryPlus does): a nightly catalog backup plus a journal of every catalog
change since (from SMF type 61/65/66 records). When the catalog breaks, the
backup is restored and the journal replayed so nothing is lost.
"""
import copy
import random
from common import Lab


def run(out, seed=3):
    lab = Lab(out, "catalog_recovery")
    rnd = random.Random(seed)
    cat = {f"APP.DS{i:04d}": dict(vol=f"PRD00{i % 4 + 1}", type="NONVSAM") for i in range(300)}
    backup = copy.deepcopy(cat)
    lab.log(f"02:00 catalog backup taken: {len(backup)} entries")
    journal = []
    for i in range(120):          # a day of SMF-recorded catalog activity
        op = rnd.choice(["DEFINE", "DELETE", "ALTER"])
        if op == "DEFINE":
            dsn = f"APP.NEW{i:04d}"
            journal.append(("DEFINE", dsn, dict(vol="PRD005", type="NONVSAM")))
        elif op == "DELETE":
            dsn = rnd.choice(list(cat))
            journal.append(("DELETE", dsn, None))
        else:
            dsn = rnd.choice(list(cat))
            journal.append(("ALTER", dsn, dict(vol="PRD006", type="NONVSAM")))
        kind, name, val = journal[-1]
        if kind == "DELETE":
            cat.pop(name, None)
        else:
            cat[name] = val
    truth = copy.deepcopy(cat)
    lab.log(f"daytime: {len(journal)} catalog changes recorded (SMF 61/65/66)")
    lab.log("14:10 catalog damaged (broken index) - LISTCAT fails, jobs cannot find data")
    rebuilt = copy.deepcopy(backup)
    for kind, name, val in journal:
        if kind == "DELETE":
            rebuilt.pop(name, None)
        else:
            rebuilt[name] = val
    lab.log(f"14:25 restored 02:00 backup ({len(backup)}) and replayed {len(journal)} changes -> {len(rebuilt)} entries")
    diff = [k for k in set(rebuilt) | set(truth) if rebuilt.get(k) != truth.get(k)]
    lab.check("sim.catalog_recovery", "Catalog forward recovery: backup + SMF journal rebuilds it exactly",
              not diff, f"{len(rebuilt)} entries, {len(diff)} differences from the pre-failure catalog")
    no_journal = [k for k in set(backup) | set(truth) if backup.get(k) != truth.get(k)]
    lab.check("sim.catalog_backup_only", "Without the journal, a backup alone would lose the day's changes",
              len(no_journal) > 0, f"{len(no_journal)} entries would be wrong from the backup alone")
    return lab.save()

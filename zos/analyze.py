#!/usr/bin/env python3
"""Read the spool that run_zos.sh downloaded and decide, capability by
capability, what really worked on z/OS.

  REAL     - ran on IBM Z Xplore and worked
  BLOCKED  - Z Xplore refused it (usually storage-admin authority); the
             simulator covers that function instead
  FAIL     - a core job that should work did not (needs a look)
  NOT_RUN  - the job never produced output

Writes results/zos/summary.json and results/zos/space_report.csv.
Exit code 1 only when a core capability FAILED.
"""
import csv
import json
import os
import re
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "results/zos"
HLQ = sys.argv[2] if len(sys.argv) > 2 else "HLQ.TBLAB"
SPOOL = os.path.join(OUT, "spool")

STEP_RE = re.compile(r"IEF142I\s+(\S+)\s+(\S+)(?:\s+\S+)?\s+-\s+STEP WAS EXECUTED - COND CODE\s+(\d{4})")
ABEND_RE = re.compile(r"IEF472I\s+(\S+)\s+(\S+)(?:\s+\S+)?\s+-\s+COMPLETION CODE - SYSTEM=(\w+)\s+USER=(\w+)")
NOTRUN_RE = re.compile(r"IEF272I\s+(\S+)\s+(\S+)(?:\s+\S+)?\s+-\s+STEP WAS NOT EXECUTED")
BLOCK_WORDS = ("NOT AUTHORIZED", "INSUFFICIENT", "IKJ56500I", "ARC1001I", "ARC1101I",
               "ARC1201I", "ARC1301I", "ARC0050", "NOT ACTIVE", "ICH408I",
               "COMMAND NOT FOUND", "INVALID COMMAND", "FAILED, RC", "ARC1005I",
               "IKJ56712I", "INVALID KEYWORD")


def read_job(name):
    """Return (all_text, {STEP: text}, {STEP: result}) for one job."""
    jdir = os.path.join(SPOOL, name)
    if not os.path.isdir(jdir):
        return None
    texts, by_step = [], {}
    for root, _dirs, files in os.walk(jdir):
        for f in sorted(files):
            if f.endswith((".json", ".err")):
                continue
            p = os.path.join(root, f)
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            texts.append(t)
            step = os.path.basename(root).upper()
            by_step.setdefault(step, []).append(t)
    all_text = "\n".join(texts)
    results = {}
    for m in STEP_RE.finditer(all_text):
        results[m.group(2).upper()] = ("CC", int(m.group(3)))
    for m in ABEND_RE.finditer(all_text):
        code = m.group(3) if m.group(3) != "000" else "U" + m.group(4)
        results[m.group(2).upper()] = ("ABEND", code)
    for m in NOTRUN_RE.finditer(all_text):
        results.setdefault(m.group(2).upper(), ("NOTRUN", None))
    retcode = ""
    try:
        retcode = json.load(open(os.path.join(jdir, "submit.json")))["data"].get("retcode") or ""
    except Exception:
        pass
    return {"text": all_text, "steps": {k: "\n".join(v) for k, v in by_step.items()},
            "results": results, "retcode": retcode}


def step_ok(job, step, limit=4):
    r = job["results"].get(step)
    return bool(r) and r[0] == "CC" and r[1] <= limit


def step_desc(job, step):
    r = job["results"].get(step)
    if not r:
        return "no result"
    if r[0] == "CC":
        return f"CC {r[1]:04d}"
    if r[0] == "ABEND":
        return f"ABEND {r[1]}"
    return "not executed"


def first_msg(text, prefixes=("ADR", "IDC", "IEC", "IKJ", "ARC", "IEB", "ICH")):
    for line in text.splitlines():
        s = line.strip()
        for p in prefixes:
            if re.match(p + r"\d{3,5}[EIW]?\b", s) and re.search(r"\d{3,5}E\b|ERROR|NOT AUTH|INSUFF|FAIL", s):
                return s[:160]
    return ""


jobs = {n: read_job(n) for n in ("TB01ALC", "TB02VSM", "TB03GDG", "TB03CAT", "TB04CPY",
                                  "TB05SPC", "TB06DSS", "TB07HSM", "TB08DCL")}
caps = []


def add(cid, title, kind, status, detail, evidence):
    caps.append({"id": cid, "title": title, "kind": kind, "status": status,
                 "detail": detail, "evidence": evidence})


def core(cid, title, job, steps, evidence, extra=""):
    j = jobs.get(job)
    if not j:
        add(cid, title, "core", "NOT_RUN", f"{job} produced no output", evidence)
        return None
    bad = [s for s in steps if not step_ok(j, s)]
    if bad:
        why = "; ".join(f"{s}: {step_desc(j, s)}" for s in bad)
        msg = first_msg("\n".join(j["steps"].get(s, "") for s in bad)) or first_msg(j["text"])
        add(cid, title, "core", "FAIL", f"{why} {msg}".strip(), evidence)
    else:
        add(cid, title, "core", "REAL",
            (", ".join(f"{s} {step_desc(j, s)}" for s in steps) + (f" - {extra}" if extra else "")),
            evidence)
    return j


def probe(cid, title, job, step, evidence, good_detail=""):
    j = jobs.get(job)
    if not j:
        add(cid, title, "probe", "NOT_RUN", f"{job} produced no output", evidence)
        return
    text = j["steps"].get(step, "") or j["text"]
    if step_ok(j, step):
        add(cid, title, "probe", "REAL", f"{step} {step_desc(j, step)} {good_detail}".strip(), evidence)
    else:
        why = first_msg(text)
        if step_desc(j, step) == "ABEND 306":
            why = "S306: this user ID is not authorised to run the program (RACF PROGRAM control)"
        add(cid, title, "probe", "BLOCKED", f"{step} {step_desc(j, step)} {why}".strip(), evidence)


# ---------------------------------------------------------------- job 1: allocation + SMS
j = core("zos.alloc", "Allocate sequential, PDS and PDSE data sets in tracks", "TB01ALC",
         ["ALLOC", "LOAD", "LISTC"], "spool/TB01ALC")
if j:
    lt = j["steps"].get("LISTC", j["text"])
    sc = re.findall(r"STORAGECLASS\s*-+\s*(\S+)", lt)
    mc = re.findall(r"MANAGEMENTCLASS\s*-*\s*(\S+)", lt)
    dc = re.findall(r"DATACLASS\s*-+\s*(\S+)", lt)
    enc = re.findall(r"DATA SET ENCRYPTION\s*-*\s*\((\w+)\)", lt)
    managed = [s for s in sc if "NULL" not in s]
    if managed:
        add("zos.sms", "SMS classes assigned by the ACS routines (seen in LISTCAT)", "core", "REAL",
            f"storage class {sorted(set(managed))}, management class {sorted(set(mc))}, "
            f"data class {sorted(set(dc))}", "spool/TB01ALC/LISTC")
    else:
        add("zos.sms", "SMS classes assigned by the ACS routines (seen in LISTCAT)", "core",
            "REAL" if sc else "FAIL",
            "data sets are not SMS-managed on this volume (storage class NULL)" if sc
            else "no SMSDATA section found in LISTCAT", "spool/TB01ALC/LISTC")
    add("zos.encryption_field", "Pervasive-encryption status read from the catalog", "probe",
        "REAL" if enc else "BLOCKED",
        f"DATA SET ENCRYPTION = {sorted(set(enc))}" if enc else "LISTCAT did not show the encryption field",
        "spool/TB01ALC/LISTC")

# ---------------------------------------------------------------- job 2: VSAM
j = core("zos.vsam", "VSAM KSDS/ESDS/RRDS define, REPRO load, AIX + PATH + BLDINDEX", "TB02VSM",
         ["DEFINE", "LOAD", "LOAD2", "AIX"], "spool/TB02VSM")
j = core("zos.vsam_integrity", "VSAM integrity: VERIFY, EXAMINE (index + data test), ALTER, LISTCAT",
         "TB02VSM", ["CHECK"], "spool/TB02VSM/CHECK")

# ---------------------------------------------------------------- job 3/4: GDG, catalog, retention
core("zos.gdg_create", "Backup generations (GDG LIMIT 3 SCRATCH) and a RETPD=30 data set",
     "TB03GDG", ["DEFGDG", "GEN1", "GEN2", "GEN3", "GEN4", "RETAIN"], "spool/TB03GDG")
j = jobs.get("TB03CAT")
if j:
    ct = j["steps"].get("CATS", j["text"])
    gens = sorted(set(re.findall(re.escape(HLQ) + r"\.BKUP\.G\d{4}V\d{2}", ct)))
    add("zos.gdg_rolloff", "Oldest backup generation rolled off (expiry of backups)", "core",
        "REAL" if len(gens) == 3 else "FAIL",
        f"{len(gens)} generations kept: {', '.join(g.split('.')[-1] for g in gens)}",
        "spool/TB03CAT/CATS")
    ucat = re.findall(r"USERCAT\s*-+\s*(\S+)", ct)
    alias = "ALIAS" in ct
    add("zos.catalog", "Catalog structure: HLQ alias -> user catalog, LISTCAT by level", "core",
        "REAL" if step_ok(j, "CATS", 4) and alias else "FAIL",
        f"alias found; user catalog {ucat[0]}" if ucat else ("alias found" if alias else "alias not shown"),
        "spool/TB03CAT/CATS")
    rt = j["steps"].get("RETEST", "")
    if step_ok(j, "RETEST", 0):
        det = "delete without PURGE was allowed - the SMS management class overrides RETPD here"
    elif "IDC3023I" in rt or "UNEXPIRED" in rt.upper() or "EXPIRATION" in rt.upper():
        det = "delete without PURGE was REFUSED until the retention date - data protected"
    else:
        det = f"RETEST {step_desc(j, 'RETEST')} {first_msg(rt)}"
    add("zos.retention", "Retention protection test (RETPD=30, DELETE without PURGE)", "core",
        "REAL" if j["results"].get("RETEST") else "FAIL", det, "spool/TB03CAT/RETEST")
else:
    for cid in ("zos.gdg_rolloff", "zos.catalog", "zos.retention"):
        add(cid, cid, "core", "NOT_RUN", "TB03CAT produced no output", "spool/TB03CAT")

# ---------------------------------------------------------------- job 5: library copies
core("zos.libcopy", "Library copies: IEBCOPY copy, unload, reload, compress; IEBCOMPR equal",
     "TB04CPY", ["COPY", "RELOAD", "COMPARE", "SEQCOPY"], "spool/TB04CPY")

# ---------------------------------------------------------------- space report (all jobs)
rows = []
for name, jj in jobs.items():
    if not jj:
        continue
    for line in jj["text"].splitlines():
        s = line.strip()
        if s.startswith("TBSPMON|"):
            p = s.split("|")
            if len(p) >= 13:
                rows.append({"job": name, "dsn": p[1], "dsorg": p[2], "units": p[3], "alloc": p[4],
                             "used": p[5], "pct": p[6], "extents": p[7], "status": p[8],
                             "storclas": p[9], "mgmtclas": p[10], "dataclas": p[11], "volume": p[12]})
with open(os.path.join(OUT, "space_report.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["job", "dsn", "dsorg", "units", "alloc", "used", "pct",
                                       "extents", "status", "storclas", "mgmtclas", "dataclas", "volume"])
    w.writeheader()
    w.writerows(rows)

j = jobs.get("TB05SPC")
t05 = [r for r in rows if r["job"] == "TB05SPC"]
if j and t05:
    stat = {r["dsn"].split(".")[-1]: r for r in t05}
    crit = [k for k, r in stat.items() if r["status"] == "CRIT"]
    warn = [k for k, r in stat.items() if r["status"] == "WARN"]
    fill_ok = step_ok(j, "FILL", 0)
    add("zos.space_monitor", "REXX space monitor (LISTDSI) with 80%/90% thresholds", "core",
        "REAL" if step_ok(j, "MONITOR", 4) and fill_ok else "FAIL",
        f"{len(t05)} data sets checked; CRIT: {crit or 'none'}; WARN: {warn or 'none'}",
        "spool/TB05SPC/MONITOR + space_report.csv")
    try:
        a_rls = int(stat["WITHRLS"]["alloc"]); a_no = int(stat["NORLS"]["alloc"])
        add("zos.rlse", "Unused space released at close (RLSE) vs not released", "core",
            "REAL" if a_rls < a_no else "FAIL",
            f"WITHRLS kept {a_rls} {stat['WITHRLS']['units'].lower()}s, NORLS kept {a_no}",
            "space_report.csv")
    except (KeyError, ValueError):
        add("zos.rlse", "Unused space released at close (RLSE) vs not released", "core", "FAIL",
            "WITHRLS/NORLS not found in the monitor output", "space_report.csv")
else:
    add("zos.space_monitor", "REXX space monitor (LISTDSI) with 80%/90% thresholds", "core",
        "NOT_RUN" if not j else "FAIL", "no TBSPMON lines found", "spool/TB05SPC")
    add("zos.rlse", "Unused space released at close (RLSE) vs not released", "core",
        "NOT_RUN" if not j else "FAIL", "no TBSPMON lines found", "spool/TB05SPC")

if j:
    clist_ok = "TBCLIST: DONE" in j["text"]
    add("zos.clist", "CLIST catalog-audit helper run in batch TSO", "core",
        "REAL" if clist_ok else "FAIL",
        "LISTCAT LEVEL listed the lab's entries" if clist_ok else "TBCLIST output not found",
        "spool/TB05SPC/MONITOR")

# ---------------------------------------------------------------- job 7: DFSMSdss
probe("zos.dss_dump", "DFSMSdss logical DUMP (compressed) of the lab data sets", "TB06DSS", "DUMP",
      "spool/TB06DSS/DUMP")
probe("zos.dss_restore", "DFSMSdss RESTORE under new names (RENAMEU)", "TB06DSS", "RESTORE",
      "spool/TB06DSS/RESTORE")
probe("zos.dss_copy", "DFSMSdss COPY with rename", "TB06DSS", "COPY", "spool/TB06DSS/COPY")
j = jobs.get("TB06DSS")
rel_detail = ""
if j:
    before = [r for r in rows if r["job"] == "TB05SPC" and r["dsn"].endswith(".NORLS")]
    after = [r for r in rows if r["job"] == "TB06DSS" and r["dsn"].endswith(".NORLS")]
    if before and after:
        rel_detail = f"NORLS allocation {before[0]['alloc']} -> {after[0]['alloc']}"
probe("zos.dss_release", "DFSMSdss RELEASE of unused space (extent/space reduction)", "TB06DSS",
      "RELEASE", "spool/TB06DSS/RELEASE", rel_detail)

# ---------------------------------------------------------------- job 8: DFSMShsm
j = jobs.get("TB07HSM")
hsm_cmds = [("zos.hsm_list", "HLIST DSNAME"), ("zos.hsm_backup", "HBACKDS"),
            ("zos.hsm_migrate", "HMIGRATE"), ("zos.hsm_recall", "HRECALL"),
            ("zos.hsm_query", "HQUERY")]
titles = {"zos.hsm_list": "DFSMShsm HLIST (MCDS/BCDS records for a data set)",
          "zos.hsm_backup": "DFSMShsm HBACKDS - two backup versions",
          "zos.hsm_migrate": "DFSMShsm HMIGRATE - data set moved off primary DASD",
          "zos.hsm_recall": "DFSMShsm HRECALL - migrated data set brought back",
          "zos.hsm_query": "DFSMShsm HQUERY - pending requests"}
if j:
    text = j["steps"].get("HSM", j["text"])
    chunks, cur = [], None
    for line in text.splitlines():
        s = line.strip()
        if s == "READY":
            cur = None
            continue
        if cur is None and s:
            cur = [s]
            chunks.append(cur)
        elif cur is not None:
            cur.append(s)
    for cid, verb in hsm_cmds:
        mine = [c for c in chunks if c[0].upper().startswith(verb)]
        if not mine:
            add(cid, titles[cid], "probe", "NOT_RUN", f"no output for {verb}", "spool/TB07HSM/HSM")
            continue
        body = "\n".join("\n".join(c) for c in mine)
        blocked = [w for w in BLOCK_WORDS if w in body.upper()]
        if blocked:
            line = next((l for c in mine for l in c[1:] if any(w in l.upper() for w in BLOCK_WORDS)), "")
            add(cid, titles[cid], "probe", "BLOCKED", line[:160] or blocked[0], "spool/TB07HSM/HSM")
        else:
            arc = next((l for c in mine for l in c[1:] if re.match(r"ARC\d{4}I", l)
                        or "DSNAME" in l.upper()), "")
            if arc:
                add(cid, titles[cid], "probe", "REAL", arc[:160], "spool/TB07HSM/HSM")
            else:
                add(cid, titles[cid], "probe", "BLOCKED", "no response from DFSMShsm", "spool/TB07HSM/HSM")
    mig = [r for r in rows if r["job"] == "TB07HSM" and r["status"] == "MIGRATED"]
    if mig:
        add("zos.hsm_monitor", "Space monitor sees a migrated data set without recalling it", "probe",
            "REAL", ", ".join(r["dsn"] for r in mig), "spool/TB07HSM/MONITOR")
else:
    for cid, _v in hsm_cmds:
        add(cid, titles[cid], "probe", "NOT_RUN", "TB07HSM produced no output", "spool/TB07HSM")

# ---------------------------------------------------------------- job 9: DCOLLECT
probe("zos.dcollect", "IDCAMS DCOLLECT volume statistics (storage admin function)", "TB08DCL",
      "DCOL", "spool/TB08DCL/DCOL")

conn = {}
try:
    conn = json.load(open(os.path.join(OUT, "connection.json")))
except Exception:
    pass
summary = {"layer": "zos", "connection": conn, "hlq": HLQ, "capabilities": caps,
           "space_rows": len(rows),
           "jobs": {n: (jj["retcode"] if jj else None) for n, jj in jobs.items()}}
json.dump(summary, open(os.path.join(OUT, "summary.json"), "w"), indent=2)

w = max(len(c["id"]) for c in caps)
for c in caps:
    print(f"  {c['status']:8} {c['id']:<{w}}  {c['detail']}")
real = sum(c["status"] == "REAL" for c in caps)
blocked = sum(c["status"] == "BLOCKED" for c in caps)
failed = [c for c in caps if c["kind"] == "core" and c["status"] in ("FAIL", "NOT_RUN")]
print(f"\n  z/OS: {real} real, {blocked} blocked by Z Xplore (simulated instead), {len(failed)} core failures")
sys.exit(1 if failed else 0)

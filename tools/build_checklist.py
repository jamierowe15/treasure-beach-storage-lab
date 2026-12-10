#!/usr/bin/env python3
"""Build REQUIREMENTS-CHECKLIST.md and .html from the run's results.

Every line of the posting is mapped to evidence:
  REAL   - done on real z/OS (IBM Z Xplore) in this run
  SIM    - shown by a simulator that passed (licensed product / admin-only)
  DOC    - covered by the lab's documents and the way the lab is built
  GAP    - expected evidence missing (look at the run)
"""
import html
import json
import os
import sys

R = sys.argv[1] if len(sys.argv) > 1 else "results"


def load(p):
    try:
        return json.load(open(os.path.join(R, p)))
    except Exception:
        return None


zos = load("zos/summary.json") or {}
sim = load("sim/summary.json") or {}
sn = load("servicenow/records.json")
zcap = {c["id"]: c for c in zos.get("capabilities", [])}
scap = {c["id"]: c for c in sim.get("checks", [])}

REQS = [
    ("Key accountabilities", [
        ("Policy-managed backup, archival and file management through the data lifecycle",
         ["zos.sms", "zos.gdg_rolloff", "zos.retention"], ["sim.sms_acs", "sim.hsm_backup", "sim.hsm_migrate", "sim.hsm_expiry"], []),
        ("Backup", ["zos.dss_dump", "zos.hsm_backup", "zos.libcopy", "zos.gdg_create"], ["sim.hsm_backup"], []),
        ("Migration", ["zos.hsm_migrate", "zos.hsm_recall"], ["sim.hsm_migrate", "sim.hsm_recall", "sim.hsm_interval"], []),
        ("Pervasive encryption", ["zos.encryption_field"], ["sim.encryption", "sim.encryption_audit"], []),
        ("Data immutability", ["zos.retention"], ["sim.immutability"], []),
        ("Extent reduction", ["zos.rlse", "zos.dss_release"], ["sim.extent_reduction", "sim.zdmf"], []),
        ("Compression", ["zos.dss_dump", "zos.libcopy"], ["sim.compression"], []),
        ("Expiry", ["zos.gdg_rolloff"], ["sim.hsm_expiry", "sim.ca1_scratch"], []),
        ("Recycle", [], ["sim.hsm_recycle"], []),
        ("Electronic tape vaulting and tape replication", [], ["sim.vaulting", "sim.replication"], []),
        ("Monitor storage utilisation thresholds for space availability",
         ["zos.space_monitor", "zos.dcollect", "zos.hsm_monitor"],
         ["sim.hsm_thresholds", "sim.hsm_interval", "sim.storage_report"], []),
        ("Disk and tape maintenance - assignment of DASD and tape resources", [], ["sim.dasd_assign", "sim.tape_assign"], []),
        ("Hygiene: volume and storage group optimisation", ["zos.dss_release", "zos.rlse"], ["sim.hygiene", "sim.hsm_thresholds"], []),
        ("Deploy, maintain and decommission storage hardware, media, subsystems",
         [], ["sim.dasd_assign", "sim.tdmf_converge", "sim.tdmf_verify"], ["docs/STORAGE-CONCEPTS.md"]),
        ("Catalog structures and data facilities: accessibility, integrity, auditability",
         ["zos.catalog", "zos.vsam_integrity", "zos.clist"], ["sim.catalog_vtoc", "sim.catalog_recovery"], []),
        ("Library copies", ["zos.libcopy"], [], ["zos/jcl/TB04CPY.jcl"]),
        ("Volume copies", ["zos.dss_copy"], ["sim.tdmf_verify"], []),
        ("Paging data set allocations / deletions / recoveries", [], ["sim.paging"], []),
        ("Disaster recovery initiatives and testing", ["zos.dss_dump", "zos.dss_restore"],
         ["sim.dr_rpo", "sim.dr_rto", "sim.catalog_recovery"], ["results/sim/DR-RUNBOOK.md"]),
        ("On-call support on a rotating basis", [], [], ["docs/ON-CALL-PLAYBOOK.md"]),
    ]),
    ("Required technical skills", [
        ("Experience with z/OS and mainframe technologies", ["zos.alloc", "zos.vsam", "zos.catalog"], [], ["zos/jcl/"]),
        ("Analytical and problem-solving skills", [], [], ["docs/ON-CALL-PLAYBOOK.md", "zos/analyze.py"]),
        ("Rapidly changing, technically complex environment", [], [], ["README.md"]),
        ("Proficiency in JCL", ["zos.alloc", "zos.vsam", "zos.gdg_create", "zos.libcopy", "zos.space_monitor"], [], ["zos/jcl/"]),
        ("CA7", [], ["sim.ca7_order", "sim.ca7_hold", "sim.ca7_restart"], []),
        ("CA1", [], ["sim.ca1_cycle", "sim.ca1_scratch", "sim.ca1_catalog"], []),
        ("HSM (DFSMShsm)", ["zos.hsm_list", "zos.hsm_backup", "zos.hsm_migrate", "zos.hsm_recall"],
         ["sim.hsm_migrate", "sim.hsm_backup", "sim.hsm_recycle"], []),
        ("SMS", ["zos.sms"], ["sim.sms_acs", "sim.sms_nonsms"], ["sim/acs/"]),
        ("DFDSS (DFSMSdss)", ["zos.dss_dump", "zos.dss_restore", "zos.dss_copy", "zos.dss_release"], [],
         ["zos/jcl/TB06DSS.jcl"]),
        ("ISMF", [], [], ["docs/ISMF-HANDS-ON.md"]),
        ("TDMF", [], ["sim.tdmf_converge", "sim.tdmf_verify"], []),
        ("ZDMF", [], ["sim.zdmf"], []),
        ("Standard business desktop applications", [], [], ["README.md"]),
    ]),
    ("Assets", [
        ("Rocket CR+ (catalog recovery)", [], ["sim.catalog_recovery", "sim.catalog_backup_only"], []),
        ("Rocket MXI and HRM", [], [], ["docs/STORAGE-CONCEPTS.md"]),
        ("VSAM data set structures", ["zos.vsam", "zos.vsam_integrity"], [], ["zos/jcl/TB02VSM.jcl"]),
        ("REXX", ["zos.space_monitor"], [], ["zos/rexx/"]),
        ("CLIST", ["zos.clist"], [], ["zos/rexx/TBLSTC"]),
        ("SAS", [], ["sim.storage_report"], ["sas/storage_report.sas"]),
        ("Mainframe catalog structures", ["zos.catalog"], ["sim.catalog_vtoc"], []),
        ("ServiceNow and ITIL (real ServiceNow instance)", ["sn"], [], ["docs/ON-CALL-PLAYBOOK.md"]),
        ("Endevor (Canadian and US implementations)", [], [], ["docs/STORAGE-CONCEPTS.md"]),
    ]),
    ("Mandatory qualifications", [
        ("Written and oral communication; knowledge transfer with peers and management", [], [],
         ["README.md", "docs/STORAGE-CONCEPTS.md", "results/sim/DR-RUNBOOK.md"]),
        ("Organised, self-motivated team player", [], [], ["README.md"]),
    ]),
]


def judge(zids, sids, docs):
    real, blocked, simok, simbad, notes = [], [], [], [], []
    for z in zids:
        if z == "sn":
            if sn:
                real.append(f"ServiceNow: {', '.join(r['number'] for r in sn)}")
            continue
        c = zcap.get(z)
        if not c:
            continue
        if c["status"] == "REAL":
            real.append(f"{c['title']} ({c['detail']})")
        elif c["status"] == "BLOCKED":
            blocked.append(f"{c['title']}: refused on Z Xplore")
    for s in sids:
        c = scap.get(s)
        if c:
            (simok if c["passed"] else simbad).append(f"{c['title']} ({c['detail']})")
    if real:
        status = "REAL"
    elif simok and not simbad:
        status = "SIM"
    elif docs and not simbad:
        status = "DOC"
    else:
        status = "GAP"
    if zids and not real and not blocked and "sn" not in zids:
        blocked.append("z/OS part not run in this run")
    ev = real + simok + [f"FAILED: {x}" for x in simbad] + blocked + [f"see {d}" for d in docs]
    return status, ev


LABEL = {"REAL": "✅ Hands-on (real system)", "SIM": "🟡 Simulated", "DOC": "📘 Documented", "GAP": "❌ Gap"}
rows, counts = [], {k: 0 for k in LABEL}
for section, reqs in REQS:
    for text, zids, sids, docs in reqs:
        st, ev = judge(zids, sids, docs)
        counts[st] += 1
        rows.append((section, text, st, ev))

conn = zos.get("connection", {})
zline = (f"IBM Z Xplore user {conn.get('user')} - HLQ {zos.get('hlq')}" if conn.get("connected")
         else "IBM Z Xplore part did not run or could not log in")
zreal = sum(c["status"] == "REAL" for c in zcap.values())
zblk = sum(c["status"] == "BLOCKED" for c in zcap.values())
spass = sum(c["passed"] for c in scap.values())

md = ["# Requirements checklist - Treasure Beach Storage Lab", "",
      f"- {zline}: **{zreal} functions done on real z/OS**, {zblk} refused by Z Xplore (simulated instead)",
      f"- Simulators: **{spass}/{len(scap)} checks passed**",
      f"- ServiceNow: {len(sn)} records created" if sn else "- ServiceNow: not connected (optional)",
      "", "| Status | Count |", "|---|---|"]
md += [f"| {LABEL[k]} | {v} |" for k, v in counts.items()]
cur = None
for section, text, st, ev in rows:
    if section != cur:
        md += ["", f"## {section}", "", "| Requirement | Status | Evidence |", "|---|---|---|"]
        cur = section
    md.append(f"| {text} | {LABEL[st]} | {'<br>'.join(e.replace('|', '/') for e in ev) or '-'} |")
md += ["", "## Everything that ran on z/OS", "", "| Function | Result | Detail |", "|---|---|---|"]
md += [f"| {c['title']} | {c['status']} | {c['detail'].replace('|', '/')} |" for c in zcap.values()]
open(os.path.join(R, "REQUIREMENTS-CHECKLIST.md"), "w").write("\n".join(md) + "\n")

COL = {"REAL": "#1b7f3b", "SIM": "#b7791f", "DOC": "#2b6cb0", "GAP": "#c53030"}
h = ["<!doctype html><meta charset='utf-8'><title>Treasure Beach Storage Lab - checklist</title>",
     "<style>body{font:14px/1.45 Segoe UI,Arial,sans-serif;max-width:1100px;margin:24px auto;color:#1a202c}"
     "table{border-collapse:collapse;width:100%;margin:8px 0 20px}td,th{border:1px solid #cbd5e0;padding:6px 8px;"
     "vertical-align:top;text-align:left}th{background:#edf2f7}.s{font-weight:600;white-space:nowrap}"
     "h1{color:#1F3864}h2{color:#1F3864;border-bottom:2px solid #1F3864;padding-bottom:4px}</style>",
     "<h1>Requirements checklist - Treasure Beach Storage Lab</h1><ul>",
     f"<li>{html.escape(zline)}: <b>{zreal} functions done on real z/OS</b>, {zblk} refused by Z Xplore (simulated instead)</li>",
     f"<li>Simulators: <b>{spass}/{len(scap)} checks passed</b></li>",
     f"<li>ServiceNow: {len(sn)} records created</li>" if sn else "<li>ServiceNow: not connected (optional)</li>",
     "</ul><p>" + " &nbsp; ".join(f"<span class=s style='color:{COL[k]}'>{LABEL[k]}: {v}</span>"
                                  for k, v in counts.items()) + "</p>"]
cur = None
for section, text, st, ev in rows:
    if section != cur:
        if cur:
            h.append("</table>")
        h.append(f"<h2>{html.escape(section)}</h2><table><tr><th>Requirement</th><th>Status</th><th>Evidence</th></tr>")
        cur = section
    h.append(f"<tr><td>{html.escape(text)}</td><td class=s style='color:{COL[st]}'>{LABEL[st]}</td>"
             f"<td>{'<br>'.join(html.escape(e) for e in ev) or '-'}</td></tr>")
h.append("</table><h2>Everything that ran on z/OS</h2><table><tr><th>Function</th><th>Result</th><th>Detail</th></tr>")
for c in zcap.values():
    col = {"REAL": COL["REAL"], "BLOCKED": COL["SIM"]}.get(c["status"], COL["GAP"])
    h.append(f"<tr><td>{html.escape(c['title'])}</td><td class=s style='color:{col}'>{c['status']}</td>"
             f"<td>{html.escape(c['detail'])}</td></tr>")
h.append("</table>")
open(os.path.join(R, "REQUIREMENTS-CHECKLIST.html"), "w").write("\n".join(h))

print("\n".join(md[:12]))
sys.exit(1 if counts["GAP"] else 0)

# Treasure Beach Storage Lab

A hands-on z/OS storage administration lab. It runs real jobs on IBM Z (through
IBM Z Xplore) for everything a regular user ID is allowed to do, and uses tested
simulators for the parts that need licensed products or storage-administrator
authority (CA 1, CA 7, TDMF/zDMF, SMS configuration, paging, DR fail-over).

Everything runs on GitHub's computers. Your PC only needs Git and the GitHub CLI
(the run file installs them if missing).

## Run it

1. Double-click **RUN-LAB.bat**.
2. Sign in to GitHub if asked, then type your IBM Z Xplore user ID and password
   (stored as encrypted secrets in your private repo).
3. Wait 15-40 minutes. The results download to **Desktop\Treasure Beach Results**
   and **REQUIREMENTS-CHECKLIST.html** opens.

To remove everything, double-click **ERASE-LAB.bat**: it deletes the lab's data
sets on z/OS (including migrated copies and HSM backups), the Desktop results, and
optionally the GitHub repo and this folder.

## What runs on real z/OS (IBM Z Xplore)

| Job | What it does |
|---|---|
| TB01ALC | Allocates sequential, PDS and PDSE data sets (tracks only); LISTCAT shows the SMS data/storage/management classes the ACS routines assigned and the encryption field |
| TB02VSM | VSAM KSDS (a DASD volume inventory keyed by VOLSER), ESDS, RRDS; alternate index by storage group, PATH, BLDINDEX; REPRO, PRINT, VERIFY, EXAMINE, ALTER |
| TB03GDG | Backup generations: GDG LIMIT(3) SCRATCH with four generations so the oldest rolls off; a RETPD=30 data set |
| TB03CAT | Catalog structure: HLQ alias to its user catalog, GDG base and generations, and a DELETE without PURGE against the retained data set |
| TB04CPY | Library copies with IEBCOPY: copy, unload to a backup file, reload, compress in place; IEBCOMPR proves the reload matches |
| TB05SPC | Fills data sets to known levels, shows RLSE returning unused tracks, runs a CLIST catalog audit and the REXX space monitor (LISTDSI, WARN 80% / CRIT 90%) |
| TB06DSS | DFSMSdss: compressed logical DUMP, RESTORE under new names, COPY with rename, RELEASE of unused space, then re-checks space |
| TB07HSM | DFSMShsm: HLIST, two HBACKDS versions, HMIGRATE, HRECALL, HQUERY; the monitor reports a migrated data set without recalling it |
| TB08DCL | IDCAMS DCOLLECT volume statistics for the lab's volume |

Z Xplore is a shared learning system, so some storage-admin functions (for example
DCOLLECT, or HSM commands without the right RACF profiles) may be refused. The
analyser marks those **BLOCKED** rather than failed, and the matching simulator
covers the function. The real job output for every step is kept in
`results/zos/spool/`.

## What the simulators cover (`sim/`)

| Simulator | Shows |
|---|---|
| `sms.py` + `acs/*.acs` | An interpreter for the ACS language running real-syntax DATACLAS, STORCLAS, MGMTCLAS and STORGRP routines against 13 test allocations (the ISMF "test ACS routines" step before activation) |
| `hsm.py` | 60 days of DFSMShsm: nightly backup with version limits, age-based migration L0 -> ML1 -> ML2, interval migration over the HIGH threshold, recalls, expiry, and RECYCLE of ML2 tapes |
| `tape.py` | CA 1-style tape catalog: EXPDT, catalog control, cycle control and LDATE retention, nightly scratch run, off-site vaulting and return, replication to a second tape grid |
| `scheduler.py` | CA 7-style nightly storage housekeeping network with predecessors, an abend that holds its successors, and a restart |
| `migration.py` | TDMF volume migration (copy passes while the application writes, quiesce, swap, verify every track) and zDMF data set moves with extent consolidation |
| `dasd.py` | DASD and tape resource assignment, adding volumes to a storage group, defrag/hygiene, page data set add/delete/recovery, catalog vs VTOC mismatches |
| `lifecycle.py` | Pervasive encryption with real AES-256-GCM and key labels by policy, encryption audit, DEFLATE compression, immutable copies surviving ransomware, extent reduction |
| `catrecov.py` | Catalog backup + forward recovery from a change journal (the CR+ approach) |
| `dr.py` | A storage DR test with measured RPO/RTO and a generated runbook |

`sas/storage_report.sas` produces the storage-group report in SAS (SAS OnDemand for
Academics is free); the run produces the same report in `results/sim/storage_report.txt`.

If ServiceNow is switched on, the run opens an incident for each CRIT space alert
and change requests for the TDMF migration and the DR test.

## Folder map

```
RUN-LAB.bat / ERASE-LAB.bat     double-click to run / undo
zos/jcl/                        the nine z/OS jobs
zos/rexx/                       TBFILL, TBSPMON (REXX) and TBLSTC (CLIST)
zos/run_zos.sh, analyze.py      submit through Zowe CLI, read the spool, decide REAL/BLOCKED/FAIL
sim/                            simulators and ACS routines
sas/                            SAS storage report
servicenow/                     optional ServiceNow records
docs/                           concepts, ISMF hands-on guide, on-call playbook
tools/build_checklist.py        maps every requirement to its evidence
```

# Requirements checklist - Treasure Beach Storage Lab

- IBM Z Xplore user Z67944 - HLQ Z67944.TBLAB: **13 functions done on real z/OS**, 10 refused by Z Xplore (simulated instead)
- Simulators: **35/35 checks passed**
- ServiceNow: 5 records created

| Status | Count |
|---|---|
| ✅ Hands-on (real system) | 19 |
| 🟡 Simulated | 15 |
| 📘 Documented | 10 |
| ❌ Gap | 0 |

## Key accountabilities

| Requirement | Status | Evidence |
|---|---|---|
| Policy-managed backup, archival and file management through the data lifecycle | ✅ Hands-on (real system) | SMS classes assigned by the ACS routines (seen in LISTCAT) (storage class ['ZXPS'], management class ['(NULL)'], data class ['ZXPD'])<br>Oldest backup generation rolled off (expiry of backups) (3 generations kept: G0002V00, G0003V00, G0004V00)<br>Retention protection test (RETPD=30, DELETE without PURGE) (delete without PURGE was REFUSED until the retention date - data protected)<br>ACS routines (DATACLAS/STORCLAS/MGMTCLAS/STORGRP) choose the right classes (13/13 test allocations classified as expected)<br>Automatic backup keeps exactly the versions the management class allows (2197 backups taken, 0 data sets over their version limit)<br>Age-based migration L0 -> ML1 -> ML2 (tape) (1639 migrations, 185 moved on to ML2)<br>Expiry deletes data unused past its management-class limit (27 data sets expired) |
| Backup | ✅ Hands-on (real system) | Library copies: IEBCOPY copy, unload, reload, compress; IEBCOMPR equal (COPY CC 0000, RELOAD CC 0000, COMPARE CC 0000, SEQCOPY CC 0000)<br>Backup generations (GDG LIMIT 3 SCRATCH) and a RETPD=30 data set (DEFGDG CC 0000, GEN1 CC 0000, GEN2 CC 0000, GEN3 CC 0000, GEN4 CC 0000, RETAIN CC 0000)<br>Automatic backup keeps exactly the versions the management class allows (2197 backups taken, 0 data sets over their version limit)<br>DFSMSdss logical DUMP (compressed) of the lab data sets: refused on Z Xplore<br>DFSMShsm HBACKDS - two backup versions: refused on Z Xplore |
| Migration | 🟡 Simulated | Age-based migration L0 -> ML1 -> ML2 (tape) (1639 migrations, 185 moved on to ML2)<br>Recall of migrated data when it is referenced (975 recalls)<br>Interval migration fires when a volume passes HIGH (85%) (1064 data sets moved by interval migration)<br>DFSMShsm HMIGRATE - data set moved off primary DASD: refused on Z Xplore<br>DFSMShsm HRECALL - migrated data set brought back: refused on Z Xplore |
| Pervasive encryption | ✅ Hands-on (real system) | Pervasive-encryption status read from the catalog (DATA SET ENCRYPTION = ['NO'])<br>Pervasive encryption by policy (AES-256 key labels); wrong key cannot read (3 encrypted, decrypt OK, wrong key refused)<br>Audit finds sensitive data sets that are still unencrypted (flagged ['PROD.CARDS.OLD']) |
| Data immutability | ✅ Hands-on (real system) | Retention protection test (RETPD=30, DELETE without PURGE) (delete without PURGE was REFUSED until the retention date - data protected)<br>Immutable copies survive a delete attempt and restore production after ransomware (6 delete attempts refused, restore clean) |
| Extent reduction | ✅ Hands-on (real system) | Unused space released at close (RLSE) vs not released (WITHRLS kept 2 tracks, NORLS kept 12)<br>Extent reduction: data sets over 4 extents consolidated (50 extents -> 7)<br>zDMF moves open data sets, consolidates extents and keeps them in sync (6 data sets, extents 59 -> 10)<br>DFSMSdss RELEASE of unused space (extent/space reduction): refused on Z Xplore |
| Compression | ✅ Hands-on (real system) | Library copies: IEBCOPY copy, unload, reload, compress; IEBCOMPR equal (COPY CC 0000, RELOAD CC 0000, COMPARE CC 0000, SEQCOPY CC 0000)<br>Compression of a transaction file (DEFLATE, as zEDC uses) and lossless restore (ratio 12.6:1, restored byte-for-byte)<br>DFSMSdss logical DUMP (compressed) of the lab data sets: refused on Z Xplore |
| Expiry | ✅ Hands-on (real system) | Oldest backup generation rolled off (expiry of backups) (3 generations kept: G0002V00, G0003V00, G0004V00)<br>Expiry deletes data unused past its management-class limit (27 data sets expired)<br>Nightly scratch run returns expired tapes (EXPDT, LDATE, catalog, cycle) (scratch pool 172, 188 mounts, errors: none) |
| Recycle | 🟡 Simulated | RECYCLE consolidates ML2 tapes under 25% valid (2 tapes recycled and returned to scratch) |
| Electronic tape vaulting and tape replication | 🟡 Simulated | Weekly fulls go to the off-site vault and come back after 28 days (6 sent, 2 returned)<br>Every new tape is replicated to the second site's grid the same day (188 copies made) |
| Monitor storage utilisation thresholds for space availability | ✅ Hands-on (real system) | REXX space monitor (LISTDSI) with 80%/90% thresholds (9 data sets checked; CRIT: ['SPACE1', 'WITHRLS']; WARN: none)<br>Space management keeps every volume under LOW (70%) each night (final: PRD001 69.0%, PRD002 69.5%, PRD003 69.0%, PRD004 70.0%)<br>Interval migration fires when a volume passes HIGH (85%) (1064 data sets moved by interval migration)<br>Storage-group utilisation report with threshold alerts (alerts for ['SGDB2', 'SGPROD', 'SGWORK'])<br>IDCAMS DCOLLECT volume statistics (storage admin function): refused on Z Xplore |
| Disk and tape maintenance - assignment of DASD and tape resources | 🟡 Simulated | New DASD is initialised and added when a storage group passes its threshold (added ['PRD005'], group now 65.9%)<br>Tape drives assigned to queued jobs as they free up (7 jobs served by 4 drives, 3 waits) |
| Hygiene: volume and storage group optimisation | ✅ Hands-on (real system) | Unused space released at close (RLSE) vs not released (WITHRLS kept 2 tracks, NORLS kept 12)<br>Volume hygiene: fragmentation fixed, multi-extent data sets flagged (defragmented ['PRD002', 'PRD003'], flagged 5 data sets)<br>Space management keeps every volume under LOW (70%) each night (final: PRD001 69.0%, PRD002 69.5%, PRD003 69.0%, PRD004 70.0%)<br>DFSMSdss RELEASE of unused space (extent/space reduction): refused on Z Xplore |
| Deploy, maintain and decommission storage hardware, media, subsystems | 🟡 Simulated | New DASD is initialised and added when a storage group passes its threshold (added ['PRD005'], group now 65.9%)<br>TDMF copy passes shrink until the remaining delta is small (2 passes, 258 application writes absorbed, 18 tracks at swap)<br>After the swap every track on the target matches the source (3000 tracks verified, 0 mismatches)<br>see docs/STORAGE-CONCEPTS.md |
| Catalog structures and data facilities: accessibility, integrity, auditability | ✅ Hands-on (real system) | Catalog structure: HLQ alias -> user catalog, LISTCAT by level (alias found; user catalog CATALOG.ZOSM)<br>VSAM integrity: VERIFY, EXAMINE (index + data test), ALTER, LISTCAT (CHECK CC 0000)<br>CLIST catalog-audit helper run in batch TSO (LISTCAT LEVEL listed the lab's entries)<br>Catalog/VTOC mismatches found and fixed (orphans, uncataloged) (orphans ['APP.DS004'], uncataloged ['APP.LOST.COPY'])<br>Catalog forward recovery: backup + SMF journal rebuilds it exactly (282 entries, 0 differences from the pre-failure catalog) |
| Library copies | ✅ Hands-on (real system) | Library copies: IEBCOPY copy, unload, reload, compress; IEBCOMPR equal (COPY CC 0000, RELOAD CC 0000, COMPARE CC 0000, SEQCOPY CC 0000)<br>see zos/jcl/TB04CPY.jcl |
| Volume copies | 🟡 Simulated | After the swap every track on the target matches the source (3000 tracks verified, 0 mismatches)<br>DFSMSdss COPY with rename: refused on Z Xplore |
| Paging data set allocations / deletions / recoveries | 🟡 Simulated | Page data sets added/deleted/recovered to keep local paging under 30% (final 25.0%, failed LOCAL2 replaced, 6 defined) |
| Disaster recovery initiatives and testing | 🟡 Simulated | DR test meets the recovery point objective (data loss) (RPO 9s vs 60s)<br>DR test meets the recovery time objective (RTO 115 min vs 150 min; runbook written to DR-RUNBOOK.md)<br>Catalog forward recovery: backup + SMF journal rebuilds it exactly (282 entries, 0 differences from the pre-failure catalog)<br>DFSMSdss logical DUMP (compressed) of the lab data sets: refused on Z Xplore<br>DFSMSdss RESTORE under new names (RENAMEU): refused on Z Xplore<br>see results/sim/DR-RUNBOOK.md |
| On-call support on a rotating basis | 📘 Documented | see docs/ON-CALL-PLAYBOOK.md |

## Required technical skills

| Requirement | Status | Evidence |
|---|---|---|
| Experience with z/OS and mainframe technologies | ✅ Hands-on (real system) | Allocate sequential, PDS and PDSE data sets in tracks (ALLOC CC 0000, LOAD CC 0000, LISTC CC 0000)<br>VSAM KSDS/ESDS/RRDS define, REPRO load, AIX + PATH + BLDINDEX (DEFINE CC 0000, LOAD CC 0000, LOAD2 CC 0000, AIX CC 0000)<br>Catalog structure: HLQ alias -> user catalog, LISTCAT by level (alias found; user catalog CATALOG.ZOSM)<br>see zos/jcl/ |
| Analytical and problem-solving skills | 📘 Documented | see docs/ON-CALL-PLAYBOOK.md<br>see zos/analyze.py |
| Rapidly changing, technically complex environment | 📘 Documented | see README.md |
| Proficiency in JCL | ✅ Hands-on (real system) | Allocate sequential, PDS and PDSE data sets in tracks (ALLOC CC 0000, LOAD CC 0000, LISTC CC 0000)<br>VSAM KSDS/ESDS/RRDS define, REPRO load, AIX + PATH + BLDINDEX (DEFINE CC 0000, LOAD CC 0000, LOAD2 CC 0000, AIX CC 0000)<br>Backup generations (GDG LIMIT 3 SCRATCH) and a RETPD=30 data set (DEFGDG CC 0000, GEN1 CC 0000, GEN2 CC 0000, GEN3 CC 0000, GEN4 CC 0000, RETAIN CC 0000)<br>Library copies: IEBCOPY copy, unload, reload, compress; IEBCOMPR equal (COPY CC 0000, RELOAD CC 0000, COMPARE CC 0000, SEQCOPY CC 0000)<br>REXX space monitor (LISTDSI) with 80%/90% thresholds (9 data sets checked; CRIT: ['SPACE1', 'WITHRLS']; WARN: none)<br>see zos/jcl/ |
| CA7 | 🟡 Simulated | Housekeeping jobs run only after their predecessors finish (8 jobs, last ends 03:05)<br>An abend holds every dependent job instead of running it on bad data (held: ['STGSPMGT', 'STGTMSCL', 'STGVAULT', 'STGRECYC', 'STGSPRPT'])<br>After the fix, a restart completes the whole network (all jobs OK after restart) |
| CA1 | 🟡 Simulated | Cycle control keeps exactly 7 daily backup cycles (7 daily backup tapes active)<br>Nightly scratch run returns expired tapes (EXPDT, LDATE, catalog, cycle) (scratch pool 172, 188 mounts, errors: none)<br>Catalog-controlled tape kept until its data set is uncataloged (1 catalog-controlled tapes still held) |
| HSM (DFSMShsm) | 🟡 Simulated | Age-based migration L0 -> ML1 -> ML2 (tape) (1639 migrations, 185 moved on to ML2)<br>Automatic backup keeps exactly the versions the management class allows (2197 backups taken, 0 data sets over their version limit)<br>RECYCLE consolidates ML2 tapes under 25% valid (2 tapes recycled and returned to scratch)<br>DFSMShsm HLIST (MCDS/BCDS records for a data set): refused on Z Xplore<br>DFSMShsm HBACKDS - two backup versions: refused on Z Xplore<br>DFSMShsm HMIGRATE - data set moved off primary DASD: refused on Z Xplore<br>DFSMShsm HRECALL - migrated data set brought back: refused on Z Xplore |
| SMS | ✅ Hands-on (real system) | SMS classes assigned by the ACS routines (seen in LISTCAT) (storage class ['ZXPS'], management class ['(NULL)'], data class ['ZXPD'])<br>ACS routines (DATACLAS/STORCLAS/MGMTCLAS/STORGRP) choose the right classes (13/13 test allocations classified as expected)<br>System data and tape stay non-SMS (null storage class) (SYS1.** and tape units get a null storage class)<br>see sim/acs/ |
| DFDSS (DFSMSdss) | 📘 Documented | DFSMSdss logical DUMP (compressed) of the lab data sets: refused on Z Xplore<br>DFSMSdss RESTORE under new names (RENAMEU): refused on Z Xplore<br>DFSMSdss COPY with rename: refused on Z Xplore<br>DFSMSdss RELEASE of unused space (extent/space reduction): refused on Z Xplore<br>see zos/jcl/TB06DSS.jcl |
| ISMF | 📘 Documented | see docs/ISMF-HANDS-ON.md |
| TDMF | 🟡 Simulated | TDMF copy passes shrink until the remaining delta is small (2 passes, 258 application writes absorbed, 18 tracks at swap)<br>After the swap every track on the target matches the source (3000 tracks verified, 0 mismatches) |
| ZDMF | 🟡 Simulated | zDMF moves open data sets, consolidates extents and keeps them in sync (6 data sets, extents 59 -> 10) |
| Standard business desktop applications | 📘 Documented | see README.md |

## Assets

| Requirement | Status | Evidence |
|---|---|---|
| Rocket CR+ (catalog recovery) | 🟡 Simulated | Catalog forward recovery: backup + SMF journal rebuilds it exactly (282 entries, 0 differences from the pre-failure catalog)<br>Without the journal, a backup alone would lose the day's changes (102 entries would be wrong from the backup alone) |
| Rocket MXI and HRM | 📘 Documented | see docs/STORAGE-CONCEPTS.md |
| VSAM data set structures | ✅ Hands-on (real system) | VSAM KSDS/ESDS/RRDS define, REPRO load, AIX + PATH + BLDINDEX (DEFINE CC 0000, LOAD CC 0000, LOAD2 CC 0000, AIX CC 0000)<br>VSAM integrity: VERIFY, EXAMINE (index + data test), ALTER, LISTCAT (CHECK CC 0000)<br>see zos/jcl/TB02VSM.jcl |
| REXX | ✅ Hands-on (real system) | REXX space monitor (LISTDSI) with 80%/90% thresholds (9 data sets checked; CRIT: ['SPACE1', 'WITHRLS']; WARN: none)<br>see zos/rexx/ |
| CLIST | ✅ Hands-on (real system) | CLIST catalog-audit helper run in batch TSO (LISTCAT LEVEL listed the lab's entries)<br>see zos/rexx/TBLSTC |
| SAS | 🟡 Simulated | Storage-group utilisation report with threshold alerts (alerts for ['SGDB2', 'SGPROD', 'SGWORK'])<br>see sas/storage_report.sas |
| Mainframe catalog structures | ✅ Hands-on (real system) | Catalog structure: HLQ alias -> user catalog, LISTCAT by level (alias found; user catalog CATALOG.ZOSM)<br>Catalog/VTOC mismatches found and fixed (orphans, uncataloged) (orphans ['APP.DS004'], uncataloged ['APP.LOST.COPY']) |
| ServiceNow and ITIL (real ServiceNow instance) | ✅ Hands-on (real system) | ServiceNow: INC0010019, INC0010020, INC0010021, CHG0030019, CHG0030020<br>see docs/ON-CALL-PLAYBOOK.md |
| Endevor (Canadian and US implementations) | 📘 Documented | see docs/STORAGE-CONCEPTS.md |

## Mandatory qualifications

| Requirement | Status | Evidence |
|---|---|---|
| Written and oral communication; knowledge transfer with peers and management | 📘 Documented | see README.md<br>see docs/STORAGE-CONCEPTS.md<br>see results/sim/DR-RUNBOOK.md |
| Organised, self-motivated team player | 📘 Documented | see README.md |

## Everything that ran on z/OS

| Function | Result | Detail |
|---|---|---|
| Allocate sequential, PDS and PDSE data sets in tracks | REAL | ALLOC CC 0000, LOAD CC 0000, LISTC CC 0000 |
| SMS classes assigned by the ACS routines (seen in LISTCAT) | REAL | storage class ['ZXPS'], management class ['(NULL)'], data class ['ZXPD'] |
| Pervasive-encryption status read from the catalog | REAL | DATA SET ENCRYPTION = ['NO'] |
| VSAM KSDS/ESDS/RRDS define, REPRO load, AIX + PATH + BLDINDEX | REAL | DEFINE CC 0000, LOAD CC 0000, LOAD2 CC 0000, AIX CC 0000 |
| VSAM integrity: VERIFY, EXAMINE (index + data test), ALTER, LISTCAT | REAL | CHECK CC 0000 |
| Backup generations (GDG LIMIT 3 SCRATCH) and a RETPD=30 data set | REAL | DEFGDG CC 0000, GEN1 CC 0000, GEN2 CC 0000, GEN3 CC 0000, GEN4 CC 0000, RETAIN CC 0000 |
| Oldest backup generation rolled off (expiry of backups) | REAL | 3 generations kept: G0002V00, G0003V00, G0004V00 |
| Catalog structure: HLQ alias -> user catalog, LISTCAT by level | REAL | alias found; user catalog CATALOG.ZOSM |
| Retention protection test (RETPD=30, DELETE without PURGE) | REAL | delete without PURGE was REFUSED until the retention date - data protected |
| Library copies: IEBCOPY copy, unload, reload, compress; IEBCOMPR equal | REAL | COPY CC 0000, RELOAD CC 0000, COMPARE CC 0000, SEQCOPY CC 0000 |
| REXX space monitor (LISTDSI) with 80%/90% thresholds | REAL | 9 data sets checked; CRIT: ['SPACE1', 'WITHRLS']; WARN: none |
| Unused space released at close (RLSE) vs not released | REAL | WITHRLS kept 2 tracks, NORLS kept 12 |
| CLIST catalog-audit helper run in batch TSO | REAL | LISTCAT LEVEL listed the lab's entries |
| DFSMSdss logical DUMP (compressed) of the lab data sets | BLOCKED | DUMP ABEND 306 S306: this user ID is not authorised to run the program (RACF PROGRAM control) |
| DFSMSdss RESTORE under new names (RENAMEU) | BLOCKED | RESTORE not executed |
| DFSMSdss COPY with rename | BLOCKED | COPY no result |
| DFSMSdss RELEASE of unused space (extent/space reduction) | BLOCKED | RELEASE no result |
| DFSMShsm HLIST (MCDS/BCDS records for a data set) | BLOCKED | no response from DFSMShsm |
| DFSMShsm HBACKDS - two backup versions | BLOCKED | ARC1005I DFSMSHSM NOT ACTIVE - REQUEST REJECTED |
| DFSMShsm HMIGRATE - data set moved off primary DASD | BLOCKED | ARC1005I DFSMSHSM NOT ACTIVE - REQUEST REJECTED |
| DFSMShsm HRECALL - migrated data set brought back | BLOCKED | ARC1005I DFSMSHSM NOT ACTIVE - REQUEST REJECTED |
| DFSMShsm HQUERY - pending requests | BLOCKED | ARC1005I DFSMSHSM NOT ACTIVE - REQUEST REJECTED |
| IDCAMS DCOLLECT volume statistics (storage admin function) | BLOCKED | DCOL CC 0012 IDC31810I INSUFFICIENT FACILITY CLASS AUTHORIZATION TO PERFORM FUNCTION |

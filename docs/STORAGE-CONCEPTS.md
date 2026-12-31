# z/OS storage administration - concepts and talking points

## DFSMS components
- **DFSMSdfp** - data management base: catalogs, VTOCs, access methods (VSAM, QSAM, BSAM), IDCAMS, ISMF.
- **DFSMSdss** (ADRDSSU) - copy, dump, restore, defrag, consolidate, release. Logical (data set) or physical (volume/tracks) processing.
- **DFSMShsm** - automatic backup, migration (ML1 disk, ML2 tape), recall, expiry, recycle. Control data sets: MCDS, BCDS, OCDS plus the journal.
- **DFSMSrmm** - IBM's tape management; CA 1 is the Broadcom equivalent used in many shops.

## SMS
- **Data class** - allocation attributes (RECFM, LRECL, space, extended format, compression, key label).
- **Storage class** - performance/availability needs. A null storage class means the data set is not SMS-managed.
- **Management class** - backup frequency and versions, migration age, expiry, GDG roll-off handling.
- **Storage group** - the pool of volumes; HIGH/LOW thresholds drive interval and space-management migration.
- **ACS routines** run in order DATACLAS -> STORCLAS -> MGMTCLAS -> STORGRP (the last two only when the storage class is not null). They are translated, validated and tested (ISMF option 7) before `SETSMS SCDS(...)` / `ACTIVATE`.

## Space management
- Primary space management (nightly): expiry, then migration by days of non-usage, then migration until each volume is below LOW.
- Interval migration (hourly): only volumes above HIGH.
- ML1 -> ML2 movement after the management class's level-1 days.
- RECYCLE: copies valid data off ML2/backup tapes that are mostly empty so the tapes return to scratch.
- Extent reduction: RLSE at close, `RELEASE` in DFSMSdss/ISMF, consolidation by DFSMSdss COPY/CONSOLIDATE or zDMF.

## Tape
- Retention types (CA 1): EXPDT date, 99000 catalog control, 99xxx cycle control, LDATE (days since last use).
- Scratch processing returns expired volumes to the pool; vaulting moves volumes off-site by rule and brings them back.
- Electronic vaulting / replication: virtual tape grids copy each volume to the second site.

## Migration tools
- **TDMF** (volume level): non-disruptive copy, change tracking, synchronisation passes, brief quiesce, swap, verify. Used for array refreshes.
- **zDMF** (data set level): moves open data sets to new volumes, can consolidate extents, then redirects I/O.

## Catalogs
- Master catalog holds aliases (HLQ -> user catalog). User catalogs hold the data set entries (BCS) and the VVDS on each volume holds VSAM/SMS details.
- Integrity: `DIAGNOSE`, `EXAMINE` for VSAM, LISTCAT audits, catalog/VTOC mismatch reports.
- Recovery: catalog backups plus forward recovery from SMF 61/65/66 records (the job Rocket CR+ / Catalog RecoveryPlus automates).

## Paging
- Local page data sets: keep usage low (often under 30%); add with `DEFINE PAGESPACE` + `PAGEADD`, retire with `PAGEDEL DRAIN` then `DELETE`; plan replacements for failing devices.

## Encryption and immutability
- z/OS data set encryption: AES-256 key label from the RACF DFP segment or the data class; data stays encrypted at rest and in backups/migrated copies.
- Immutable copies: Safeguarded Copy style point-in-time copies that cannot be deleted or changed before their expiry - the recovery source after ransomware.

## Products I have not used hands-on
- **Rocket MXI** - a z/OS system information display tool. **HRM** - I would ask the team which tool they mean and how they use it.
- **Endevor** - source and change management; storage teams usually meet it when JCL/PROC/REXX changes are promoted through stages and shipped to both Canadian and US systems.

<!-- SPDX-License-Identifier: MIT -->

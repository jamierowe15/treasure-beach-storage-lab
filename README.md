<p align="center">
  <img src="assets/banner.svg" alt="Treasure Beach Storage Lab - z/OS storage administration on IBM Z" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-22c55e?style=for-the-badge"></a>
  <a href="../../actions/workflows/lab.yml"><img alt="Lab run" src="https://img.shields.io/badge/lab-GitHub%20Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white"></a>
  <img alt="Runs on IBM Z" src="https://img.shields.io/badge/runs%20on-IBM%20Z%20z%2FOS-052FAD?style=for-the-badge&logo=ibm&logoColor=white">
</p>

<p align="center">
  <img alt="JCL" src="https://img.shields.io/badge/JCL-1F3864?style=flat-square">
  <img alt="IDCAMS / VSAM" src="https://img.shields.io/badge/IDCAMS-VSAM-1F3864?style=flat-square">
  <img alt="DFSMS" src="https://img.shields.io/badge/DFSMS-SMS%20%7C%20hsm%20%7C%20dss-1F3864?style=flat-square">
  <img alt="REXX" src="https://img.shields.io/badge/REXX-%26%20CLIST-0f766e?style=flat-square">
  <img alt="Zowe CLI" src="https://img.shields.io/badge/Zowe-CLI%20v3-0f766e?style=flat-square">
  <img alt="Python" src="https://img.shields.io/badge/Python-simulators-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="PowerShell" src="https://img.shields.io/badge/PowerShell-one%20click-5391FE?style=flat-square&logo=powershell&logoColor=white">
  <img alt="ServiceNow" src="https://img.shields.io/badge/ServiceNow-ITIL-62D84E?style=flat-square&logo=servicenow&logoColor=white">
  <img alt="SAS" src="https://img.shields.io/badge/SAS-report-0766D1?style=flat-square">
</p>

<p align="center">
  <b><a href="#-what-runs-on-real-zos">Real z/OS jobs</a></b> ·
  <b><a href="#-simulators">Simulators</a></b> ·
  <b><a href="#-how-it-works">How it works</a></b> ·
  <b><a href="#-run-it-yourself">Run it</a></b> ·
  <b><a href="docs/RESULTS.md">Latest results</a></b>
</p>

---

**Treasure Beach Storage Lab** is a hands-on z/OS storage administration lab. It submits real
batch jobs to an IBM Z mainframe for everything a regular user ID is allowed to do, and uses
tested simulators for the parts that need licensed products or storage-administrator authority.
Every run ends with a checklist that ties each skill to its evidence, and refusals from the
mainframe are recorded honestly as **BLOCKED**, never dressed up as passes.

<p align="center">
  <img src="assets/results-card.svg" alt="Latest run results" width="100%">
</p>

## ✨ Highlights

<table>
<tr>
<td width="33%" valign="top">

### 🖥️ Real mainframe
Nine JCL jobs run on **IBM Z (z/OS)** through Zowe CLI and z/OSMF: VSAM, catalogs, GDGs,
IEBCOPY, SMS, retention, REXX and CLIST, all allocated in tracks.

</td>
<td width="33%" valign="top">

### 🧪 Tested simulators
**35 automated checks** cover what a learning system can't: DFSMShsm, CA 7, CA 1,
TDMF/zDMF, SMS ACS routines, paging, encryption, and DR.

</td>
<td width="33%" valign="top">

### 🖱️ One double-click
`RUN-LAB.bat` pushes the code, stores secrets, runs everything on GitHub, and opens the
results. `ERASE-LAB.bat` undoes it all.

</td>
</tr>
</table>

## 🧭 How it works

<p align="center">
  <img src="assets/architecture.svg" alt="Architecture: PC to GitHub Actions to IBM Z and ServiceNow" width="100%">
</p>

## 🖥️ What runs on real z/OS

| | Job | What it does |
|:-:|---|---|
| 📁 | **TB01ALC** | Allocates sequential, PDS and PDSE data sets; LISTCAT shows the **SMS classes** the ACS routines assigned and the encryption field |
| 🗂️ | **TB02VSM** | **VSAM** KSDS (a DASD volume inventory keyed by VOLSER), ESDS and RRDS; alternate index by storage group, PATH, BLDINDEX; REPRO, PRINT, VERIFY, EXAMINE, ALTER |
| 🔁 | **TB03GDG** | Backup generations: **GDG** `LIMIT(3) SCRATCH` with four generations so the oldest rolls off; a `RETPD=30` data set |
| 📚 | **TB03CAT** | **Catalog structure**: HLQ alias → user catalog, GDG base and generations, and a retention test (`DELETE` without `PURGE` is refused) |
| 📦 | **TB04CPY** | **Library copies** with IEBCOPY (copy, unload, reload, compress); IEBCOMPR proves the reload matches |
| 📈 | **TB05SPC** | Fills data sets to known levels, shows **RLSE** returning unused tracks, runs a **CLIST** catalog audit and the **REXX** space monitor (LISTDSI, WARN 80% / CRIT 90%) |
| 💾 | **TB06DSS** | **DFSMSdss** logical dump (compressed), restore with rename, copy, release |
| 🗄️ | **TB07HSM** | **DFSMShsm** HLIST, HBACKDS, HMIGRATE, HRECALL, HQUERY |
| 📊 | **TB08DCL** | **IDCAMS DCOLLECT** volume statistics |

> [!NOTE]
> IBM Z Xplore is a shared learning system. On it, DFSMShsm is not active, DFSMSdss is not
> authorised for user IDs (abend S306), and DCOLLECT needs storage-admin authority. The lab
> still submits those jobs, records the exact refusal, and covers the function with a simulator.

<details>
<summary><b>📈 What the REXX space monitor reported on the latest run</b></summary>

<!--SPACE-START-->
```text
DATA SET                        ORG   ALLOC   USED   PCT  STATUS    SC/MC/DC
Z67944.TBLAB.SPACE1             PS       12     12   100  CRIT      ZXPS/-/ZXPDX
Z67944.TBLAB.SPACE2             PS       12      5    41  OK        ZXPS/-/ZXPDX
Z67944.TBLAB.WITHRLS            PS        2      2   100  CRIT      ZXPS/-/ZXPDX
Z67944.TBLAB.NORLS              PS       12      2    16  OK        ZXPS/-/ZXPDX
Z67944.TBLAB.SEQ                PS        2      1    50  OK        ZXPS/-/ZXPD
Z67944.TBLAB.PDS                PO        3      1    33  OK        ZXPS/-/ZXPD
Z67944.TBLAB.PDSE               PO       36      5    13  OK        ZXPS/-/ZXPD
Z67944.TBLAB.LIBCOPY            PO       12      1     8  OK        ZXPS/-/ZXPDX
Z67944.TBLAB.EXEC               PO       12      1     8  OK        ZXPS/-/ZXPDX
```
<!--SPACE-END-->

The monitor also writes one machine-readable `TBSPMON|` line per data set. The analyser turns
them into `space_report.csv`, and every **CRIT** line becomes a ServiceNow incident.

</details>

## 🧪 Simulators

| | Simulator | What it proves |
|:-:|---|---|
| 🧩 | **SMS ACS** `sim/sms.py` + `sim/acs/*.acs` | An interpreter for the ACS language runs real-syntax DATACLAS, STORCLAS, MGMTCLAS and STORGRP routines against 13 test allocations, the "test before ACTIVATE" step |
| 🌊 | **DFSMShsm** `sim/hsm.py` | 60 days of a storage group: nightly backup with version limits, L0 → ML1 → ML2 migration, interval migration over HIGH, recalls, expiry, RECYCLE |
| 📼 | **CA 1 tape** `sim/tape.py` | EXPDT, catalog control, cycle control and LDATE retention; scratch runs; off-site vaulting and return; replication to a second grid |
| 🗓️ | **CA 7** `sim/scheduler.py` | Nightly housekeeping network with predecessors; an abend holds its successors; restart completes the network |
| 🚚 | **TDMF / zDMF** `sim/migration.py` | Volume copy passes while the application writes, quiesce, swap, verify every track; open-data-set moves with extent consolidation |
| 🧱 | **DASD, tape, paging** `sim/dasd.py` | Volumes added when a group passes its threshold, defrag, page data set add/delete/recovery, catalog vs VTOC mismatches |
| 🔐 | **Lifecycle** `sim/lifecycle.py` | Real AES-256-GCM encryption with key labels by policy, encryption audit, DEFLATE compression, immutable copies surviving ransomware |
| 🛟 | **Catalog recovery** `sim/catrecov.py` | Catalog backup + forward recovery from a change journal (the CR+ approach) |
| 🌀 | **DR test** `sim/dr.py` | Fail-over sequence with measured RPO/RTO and a generated runbook |

### Data set lifecycle the HSM simulator enforces

```mermaid
stateDiagram-v2
    direction LR
    [*] --> L0: allocate (ACS picks classes)
    L0 --> ML1: unused past migration age or volume over HIGH
    ML1 --> ML2: level-1 days reached
    ML1 --> L0: recall on reference
    ML2 --> L0: recall on reference
    L0 --> Expired: unused past expiry age
    ML1 --> Expired
    ML2 --> Expired
    Expired --> [*]
    note right of ML2
      RECYCLE moves valid data off
      tapes under 25% valid
    end note
```

### Nightly storage housekeeping (CA 7 network)

```mermaid
flowchart LR
    A[STGHSMBK<br/>HSM backup] --> B[STGDSSDM<br/>DSS volume dumps]
    A --> C[STGCATBK<br/>catalog backup]
    B --> D[STGSPMGT<br/>space management]
    B --> E[STGTMSCL<br/>tape scratch]
    C --> E
    E --> F[STGVAULT<br/>vault pull list]
    D --> G[STGRECYC<br/>RECYCLE]
    E --> G
    D --> H[STGSPRPT<br/>SAS space report]
    style B fill:#fde2e2,stroke:#c53030
```

<details>
<summary><b>🧩 A taste of the ACS routines</b></summary>

```text
PROC STORCLAS
  FILTLIST SYSDATA  INCLUDE(SYS1.**,SYS2.**,CATALOG.**)
  FILTLIST CRITICAL INCLUDE(PROD.PAY*.**,PROD.CARDS.**,PROD.LEDGER.**)
  SELECT
    WHEN (&DSN = &SYSDATA)       SET &STORCLAS = ''
    WHEN (&DSTYPE = 'TEMP')      SET &STORCLAS = 'SCWORK'
    WHEN (&DSN = &CRITICAL)      SET &STORCLAS = 'SCCRIT'
    OTHERWISE                    SET &STORCLAS = 'SCSTD'
  END
END
```

</details>

## 🚀 Run it yourself

1. Get a free **IBM Z Xplore** account (and, optionally, a free **ServiceNow** developer instance).
2. Download this repo on Windows and double-click **`RUN-LAB.bat`**.
3. Sign in to GitHub when asked and type your Z Xplore user ID and password. They are stored
   as encrypted GitHub secrets in your own private copy.
4. In 15-40 minutes the results land on your Desktop and **REQUIREMENTS-CHECKLIST.html** opens.

`ERASE-LAB.bat` deletes everything the lab created on z/OS (including migrated copies and HSM
backups), the Desktop results, and optionally the GitHub repo.

## 🗺️ Repository map

```text
📁 zos/
   ├── jcl/            nine batch jobs (TB01ALC … TB08DCL)
   ├── rexx/           TBFILL · TBSPMON (REXX) · TBLSTC (CLIST)
   ├── run_zos.sh      submit through Zowe CLI and download every spool file
   └── analyze.py      read the spool, decide REAL / BLOCKED / FAIL per function
📁 sim/                simulators + ACS routines (sim/acs/*.acs)
📁 sas/                storage-group utilisation report in SAS
📁 servicenow/         incidents for CRIT space, change requests
📁 docs/               concepts, ISMF hands-on guide, on-call playbook, latest results
📁 tools/              checklist builder, run / erase / publish scripts
🖱️ RUN-LAB.bat · ERASE-LAB.bat · PUBLISH.bat
```

## 📚 Docs

- [**Storage concepts**](docs/STORAGE-CONCEPTS.md): DFSMS components, SMS classes, space management, tape, catalogs, paging, encryption
- [**On-call playbook**](docs/ON-CALL-PLAYBOOK.md): first checks and fixes for the alerts a storage team sees
- [**ISMF hands-on**](docs/ISMF-HANDS-ON.md): a 15-minute guided session on IBM Z Xplore
- [**Latest results**](docs/RESULTS.md): the full requirements checklist from the most recent run

## 📄 License

Released under the [MIT License](LICENSE) · © 2026 [Jamie Rowe](https://github.com/jamierowe15)

# Storage DR runbook (from the DR test simulator)

| # | Elapsed | Owner | Action |
|---|---|---|---|
| 1 | T+5 min | Storage | Confirm mirror state: last consistency group 14:02:31 (lag 9 s) |
| 2 | T+15 min | Storage | Suspend/fail over mirrored volumes to the DR site (PPRC/GDPS FREEZE + RECOVER) |
| 3 | T+40 min | Systems | IPL z/OS at the DR site from the mirrored SYSRES and master catalog |
| 4 | T+50 min | Storage | Verify user catalogs: LISTCAT + DIAGNOSE; restore any broken one from CR+ backup |
| 5 | T+60 min | Storage | Start DFSMShsm with the replicated control data sets; AUDIT for errors |
| 6 | T+68 min | Storage | Bring the replicated tape grid online; vary drives; TMC available |
| 7 | T+83 min | Storage | Restore any volume not mirrored from the latest DFSMSdss dump on replicated tape |
| 8 | T+103 min | Apps | Start Db2/CICS/IMS; run application health checks |
| 9 | T+115 min | Batch | Restart the CA 7 schedule from the last good checkpoint |

**Measured:** RPO 9 s (target 60 s), RTO 115 min (target 150 min).

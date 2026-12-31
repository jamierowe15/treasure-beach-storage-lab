# Storage on-call playbook

| Alert | First checks | Usual fix | Record |
|---|---|---|---|
| Storage group over HIGH threshold | `D SMS,SG(name),LISTVOL`; DCOLLECT/space report; which data grew | Interval migration or `HSEND MIGRATE VOLUME(...)`; add an ENABLE volume to the group; chase the job that grew | Incident; change if a volume is added |
| x37 abend (B37/D37/E37) | Job's space request, extents, volume count, data class | Rerun with more space/volumes or larger data class; RELEASE/compress the library | Incident with job and fix |
| Scratch tape pool low | Scratch count, last scratch run, vault returns | Run scratch processing; recall vault returns; add volumes | Incident |
| HSM not processing | `HSEND QUERY ACTIVE`, `QUERY WAITING`; CDS space | Restart task, extend/reorganise CDS, cancel stuck request | Incident; problem record if repeated |
| Catalog error (IDC3009I etc.) | LISTCAT, DIAGNOSE, which jobs are failing | Repair entries; restore + forward recover the catalog | Major incident |
| Paging over 30% | `D ASM`; which address spaces | `PAGEADD` a prepared page data set; work with systems team | Incident |
| Backup job abend in the nightly network | Abend code, dataset, tape | Fix and restart from the scheduler; confirm successors ran | Incident + note in handover |

Hand-over notes always list: what alerted, what was done, what is still open, and
which change or incident numbers were raised.

<!-- SPDX-License-Identifier: MIT -->

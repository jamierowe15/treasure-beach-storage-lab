/*********************************************************************/
/* Storage-group utilisation report.                                  */
/* Runs in SAS OnDemand for Academics (free) or SAS on z/OS.          */
/* Input: volume_inventory.csv from the lab's results (sim folder).   */
/* In SAS OnDemand: upload the CSV to your Files (Home) folder first. */
/*********************************************************************/
%let infile = ~/volume_inventory.csv;

proc import datafile="&infile" out=work.vols dbms=csv replace;
  getnames=yes;
run;

proc sql;
  create table work.groups as
  select storgrp,
         sum(capacity_mb)                       as cap_mb,
         sum(used_mb)                           as used_mb,
         calculated used_mb / calculated cap_mb * 100 as grp_pct format=6.1,
         max(pct_used)                          as max_vol_pct format=6.1
  from work.vols
  group by storgrp;
quit;

data work.groups;
  set work.groups;
  length status $4;
  if max_vol_pct >= 90 then status = 'CRIT';
  else if max_vol_pct >= 80 then status = 'WARN';
  else status = 'OK';
run;

title 'Storage group utilisation - threshold WARN 80% / CRIT 90% per volume';
proc print data=work.groups noobs label;
  label storgrp='Group' cap_mb='Capacity MB' used_mb='Used MB'
        grp_pct='Group %' max_vol_pct='Fullest volume %' status='Status';
run;

title 'Volumes over 80%';
proc print data=work.vols noobs;
  where pct_used >= 80;
run;

proc sgplot data=work.vols;
  vbar volser / response=pct_used group=storgrp;
  refline 80 90 / axis=y lineattrs=(pattern=dash);
  yaxis label='% used' max=100;
run;


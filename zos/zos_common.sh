#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Shared setup for the IBM Z Xplore scripts: Zowe connection + helpers.
# Needs ZXPLORE_USER and ZXPLORE_PASSWORD in the environment.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/results/zos"
mkdir -p "$OUT/spool" "$OUT/jcl"
if [ -z "${ZXPLORE_USER:-}" ] || [ -z "${ZXPLORE_PASSWORD:-}" ]; then
  echo "ZXPLORE_USER / ZXPLORE_PASSWORD are not set - add them as GitHub secrets (RUN-LAB.bat does this)."
  exit 2
fi
ZUSER="$(echo "$ZXPLORE_USER" | tr '[:lower:]' '[:upper:]')"
HLQ="$ZUSER.TBLAB"
mkdir -p "$HOME/.zowe"
cat > "$HOME/.zowe/zowe.config.json" <<CFG
{"\$schema":"./zowe.schema.json",
 "profiles":{
  "zosmf":{"type":"zosmf","properties":{"host":"${ZXPLORE_HOST:-204.90.115.200}","port":${ZXPLORE_PORT:-10443},"rejectUnauthorized":false},"secure":[]},
  "tso":{"type":"tso","properties":{"account":"","codePage":"1047","logonProcedure":"IZUFPROC"},"secure":[]},
  "base":{"type":"base","properties":{"rejectUnauthorized":false},"secure":[]}},
 "defaults":{"zosmf":"zosmf","tso":"tso","base":"base"},"autoStore":false}
CFG
export ZOWE_OPT_USER="$ZUSER" ZOWE_OPT_PASSWORD="$ZXPLORE_PASSWORD"

log(){ echo "[$(date +%H:%M:%S)] $*"; }

# subst FILE -> prints JCL with @HLQ@/@USER@/@VOL@ filled in
subst(){ sed -e "s/@HLQ@/$HLQ/g" -e "s/@USER@/$ZUSER/g" -e "s/@VOL@/${VOL:-UNKNWN}/g" "$1"; }

# submit NAME JCLFILE : submit, wait, download every spool file to $OUT/spool/NAME
submit(){
  local name="$1" src="$2" f="$OUT/jcl/$1.jcl" dir="$OUT/spool/$1"
  subst "$src" > "$f"
  rm -rf "$dir"; mkdir -p "$dir"
  log "submit $name"
  timeout 900 zowe zos-jobs submit local-file "$f" --wait-for-output --rfj > "$dir/submit.json" 2> "$dir/submit.err"
  local jobid rc
  jobid=$(python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));print(d.get("data",{}).get("jobid",""))' "$dir/submit.json" 2>/dev/null)
  rc=$(python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));print(d.get("data",{}).get("retcode",""))' "$dir/submit.json" 2>/dev/null)
  if [ -z "$jobid" ]; then log "  $name: submit failed"; cat "$dir/submit.err" | head -5; return 1; fi
  log "  $name: $jobid  retcode=$rc"
  timeout 300 zowe zos-jobs download output "$jobid" -d "$dir" --ojd > /dev/null 2>&1 || \
    timeout 300 zowe zos-jobs view all-spool-content "$jobid" > "$dir/all-spool.txt" 2>&1
  return 0
}

# delete_lab_datasets : remove every data set under HLQ (two IDCAMS passes,
# so GDG generations go before the GDG base); HSM backups removed first.
delete_lab_datasets(){
  local pass names
  for pass in 1 2; do
    names=$(zowe zos-files list data-set "$HLQ.**" --rfj 2>/dev/null | python3 -c '
import json,sys
try:
    d=json.load(sys.stdin)
    for i in d.get("data",{}).get("apiResponse",{}).get("items",[]): print(i["dsname"])
except Exception: pass')
    if [ -z "$names" ]; then log "  no $HLQ data sets left"; return 0; fi
    log "  cleanup pass $pass: $(echo "$names" | wc -l) data set entries"
    {
      echo "//TBCLEAN  JOB 1,NOTIFY=&SYSUID,MSGLEVEL=(1,1)"
      echo "//HSMDEL   EXEC PGM=IKJEFT01,REGION=0M"
      echo "//SYSTSPRT DD SYSOUT=*"
      echo "//SYSTSIN  DD *"
      echo "$names" | grep -vE '\.(DATA|INDEX)$' | while read -r n; do echo "HBDELETE '$n' ALL"; done
      echo "/*"
      echo "//DELETE   EXEC PGM=IDCAMS"
      echo "//SYSPRINT DD SYSOUT=*"
      echo "//SYSIN    DD *"
      echo "$names" | grep -vE '\.(DATA|INDEX)$' | while read -r n; do echo "  DELETE $n PURGE"; done
      echo "$names" | grep -vE '\.(DATA|INDEX)$' | while read -r n; do echo "  DELETE $n"; done
      echo "  SET MAXCC = 0"
      echo "/*"
    } > "$OUT/jcl/TBCLEAN$pass.src"
    submit "TBCLEAN$pass" "$OUT/jcl/TBCLEAN$pass.src" || true
  done
}

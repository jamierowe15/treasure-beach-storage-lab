#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Treasure Beach Storage Lab - real z/OS part (IBM Z Xplore via Zowe CLI)
set -uo pipefail
source "$(dirname "$0")/zos_common.sh"
cd "$ROOT"

log "Checking the z/OSMF connection for $ZUSER"
if ! zowe zosmf check status > "$OUT/zosmf-status.txt" 2>&1; then
  log "Cannot reach z/OSMF or the login was refused:"; tail -15 "$OUT/zosmf-status.txt"
  echo '{"connected": false}' > "$OUT/connection.json"; exit 1
fi
echo "{\"connected\": true, \"user\": \"$ZUSER\", \"hlq\": \"$HLQ\"}" > "$OUT/connection.json"

log "Removing anything left from an earlier run ($HLQ.**)"
delete_lab_datasets

log "Creating the REXX library and the source library (tracks only)"
for lib in EXEC SRCLIB; do
  zowe zos-files create data-set-partitioned "$HLQ.$lib" --asu TRK --ps 5 --ss 5 --db 10 \
       --rl 80 --bs 27920 --rf FB > "$OUT/create-$lib.txt" 2>&1 || { log "  could not create $HLQ.$lib:"; cat "$OUT/create-$lib.txt"; }
done
for m in TBFILL TBSPMON TBLSTC; do
  zowe zos-files upload file-to-data-set "zos/rexx/$m" "$HLQ.EXEC($m)" > /dev/null 2>&1 \
    && log "  uploaded REXX/CLIST $m" || log "  upload of REXX $m FAILED"
done
for j in zos/jcl/*.jcl; do
  m=$(basename "$j" .jcl)
  subst "$j" > "$OUT/jcl/$m.member"
  zowe zos-files upload file-to-data-set "$OUT/jcl/$m.member" "$HLQ.SRCLIB($m)" > /dev/null 2>&1 \
    && log "  uploaded $m into SRCLIB" || log "  upload of $m FAILED"
done

for job in TB01ALC TB02VSM TB03GDG TB03CAT TB04CPY TB05SPC; do
  submit "$job" "zos/jcl/$job.jcl" || true
done

VOL=$(zowe zos-files list data-set "$HLQ.SPACE2" -a --rfj 2>/dev/null | python3 -c '
import json,sys
try:
    d=json.load(sys.stdin); print(d["data"]["apiResponse"]["items"][0].get("vol","") or "")
except Exception: print("")')
log "Lab data lives on volume: ${VOL:-unknown}"
export VOL

for job in TB06DSS TB07HSM TB08DCL; do
  if [ "$job" = TB08DCL ] && [ -z "$VOL" ]; then log "skip TB08DCL (volume unknown)"; continue; fi
  submit "$job" "zos/jcl/$job.jcl" || true
done

zowe zos-files list data-set "$HLQ.**" -a --rfj > "$OUT/datasets.json" 2>/dev/null || true
log "Analysing the job output"
python3 zos/analyze.py "$OUT" "$HLQ"

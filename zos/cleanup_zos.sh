#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Deletes every data set the lab created on z/OS (HLQ.TBLAB.**), including
# migrated copies and HSM backup versions. Used by ERASE-LAB.bat.
set -uo pipefail
source "$(dirname "$0")/zos_common.sh"
zowe zosmf check status > /dev/null 2>&1 || { log "Cannot log in to z/OSMF"; exit 1; }
log "Deleting $HLQ.** on z/OS"
delete_lab_datasets
left=$(zowe zos-files list data-set "$HLQ.**" --rfj 2>/dev/null | python3 -c 'import json,sys
try: print(len(json.load(sys.stdin)["data"]["apiResponse"]["items"]))
except Exception: print("?")')
log "Data sets still under $HLQ: $left"
[ "$left" = "0" ]

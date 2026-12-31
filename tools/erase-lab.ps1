# SPDX-License-Identifier: MIT
# Treasure Beach Storage Lab - undo everything the lab did (called by ERASE-LAB.bat)
#  1. deletes every data set the lab made on z/OS (<ID>.TBLAB.**, migrated copies, HSM backups)
#  2. deletes the results folder on your Desktop
#  3. optionally deletes the private GitHub repo and this lab folder
# Git and GitHub CLI stay installed (other labs use them).
$ErrorActionPreference = 'Continue'
$Lab  = Split-Path -Parent $PSScriptRoot
$Repo = 'treasure-beach-storage-lab'
foreach ($p in @("$env:ProgramFiles\Git\cmd", "$env:ProgramFiles\GitHub CLI")) {
  if ((Test-Path $p) -and ($env:Path -notlike "*$p*")) { $env:Path = "$env:Path;$p" }
}
function Ask($q, $def) { $a = Read-Host "$q [$def]"; if ([string]::IsNullOrWhiteSpace($a)) { $def } else { $a.Trim() } }

$Owner = (gh api user --jq .login 2>$null)
if (-not $Owner) { Write-Host 'Not signed in to GitHub - run RUN-LAB.bat first or "gh auth login".'; Read-Host 'Press Enter'; exit 1 }
$Full = "$($Owner.Trim())/$Repo"

Write-Host '=== 1/3  Deleting the lab data sets on z/OS ===' -ForegroundColor Cyan
gh repo view $Full 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) {
  $before = (gh run list -R $Full --workflow cleanup.yml --limit 1 --json databaseId --jq '.[0].databaseId' 2>$null)
  gh workflow run cleanup.yml -R $Full --ref main
  $id = $null
  for ($i = 0; $i -lt 20 -and -not $id; $i++) {
    Start-Sleep -Seconds 4
    $now = (gh run list -R $Full --workflow cleanup.yml --limit 1 --json databaseId --jq '.[0].databaseId' 2>$null)
    if ($now -and $now -ne $before) { $id = $now.Trim() }
  }
  if ($id) {
    gh run watch $id -R $Full --interval 15 --exit-status
    if ($LASTEXITCODE -eq 0) { Write-Host '  z/OS data sets deleted' -ForegroundColor Green }
    else { Write-Host "  Cleanup reported a problem - see https://github.com/$Full/actions/runs/$id" -ForegroundColor Yellow }
  }
} else { Write-Host '  Repo not found - nothing was run on z/OS from it.' }

Write-Host '=== 2/3  Deleting the Desktop results ===' -ForegroundColor Cyan
$dest = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Treasure Beach Results'
if (Test-Path $dest) { Remove-Item $dest -Recurse -Force; Write-Host '  deleted' } else { Write-Host '  none found' }

Write-Host '=== 3/3  Optional ===' -ForegroundColor Cyan
if ((Ask '  Delete the private GitHub repo too? (y/n)' 'n') -match '^[yY]') {
  gh auth refresh -h github.com -s delete_repo
  gh repo delete $Full --yes
}
if ((Ask '  Delete this lab folder from your PC? (y/n)' 'n') -match '^[yY]') {
  Start-Process cmd -ArgumentList "/c timeout /t 3 >nul & rmdir /s /q `"$Lab`"" -WindowStyle Hidden
  Write-Host '  the folder will be removed when this window closes'
}
Read-Host 'Done. Press Enter to close'

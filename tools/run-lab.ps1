# SPDX-License-Identifier: MIT
# Treasure Beach Storage Lab - one-click runner (called by RUN-LAB.bat)
# Puts the lab in a PRIVATE GitHub repo, stores your IBM Z Xplore login as
# GitHub secrets, runs everything on GitHub's computers, then downloads the
# results to your Desktop and opens the requirements checklist.
$ErrorActionPreference = 'Continue'
$Lab  = Split-Path -Parent $PSScriptRoot
$Repo = 'treasure-beach-storage-lab'
Set-Location $Lab
Get-ChildItem -Recurse -File | Unblock-File -ErrorAction SilentlyContinue

function Step($t) { Write-Host ''; Write-Host "=== $t ===" -ForegroundColor Cyan }
function Ask($q, $def) {
  $a = Read-Host "$q [$def]"
  if ([string]::IsNullOrWhiteSpace($a)) { return $def } else { return $a.Trim() }
}
function Done($msg) { Write-Host ''; Write-Host $msg -ForegroundColor Yellow; Read-Host 'Press Enter to close'; exit 1 }
function Add-ToolPaths {
  foreach ($p in @("$env:ProgramFiles\Git\cmd", "$env:ProgramFiles\GitHub CLI", "${env:ProgramFiles(x86)}\GitHub CLI",
                   "$env:LOCALAPPDATA\Programs\Git\cmd")) {
    if ((Test-Path $p) -and ($env:Path -notlike "*$p*")) { $env:Path = "$env:Path;$p" }
  }
}

Step '1/7  Checking Git and GitHub CLI'
Add-ToolPaths
foreach ($t in @(@('git', 'Git.Git'), @('gh', 'GitHub.cli'))) {
  if (-not (Get-Command $t[0] -ErrorAction SilentlyContinue)) {
    Write-Host "  $($t[0]) not found - installing with winget..."
    winget install --id $t[1] -e --accept-source-agreements --accept-package-agreements
    Add-ToolPaths
    if (-not (Get-Command $t[0] -ErrorAction SilentlyContinue)) { Done "Installed $($t[0]). Close this window and double-click RUN-LAB.bat again." }
  }
  Write-Host "  $($t[0]) OK"
}

Step '2/7  Signing in to GitHub'
gh auth status 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
  Write-Host '  A browser window will open - sign in and paste the code shown here.'
  gh auth login -h github.com -p https -w
  if ($LASTEXITCODE -ne 0) { Done 'GitHub sign-in did not finish.' }
}
$Owner = (gh api user --jq .login).Trim()
$Full  = "$Owner/$Repo"
Write-Host "  Signed in as $Owner - repo will be $Full (private)"

Step '3/7  Saving the lab in Git'
if (-not (Test-Path (Join-Path $Lab '.git'))) { git init -q -b main }
if (-not (git config user.name))  { git config user.name $Owner }
if (-not (git config user.email)) { git config user.email "$Owner@users.noreply.github.com" }
git add -A
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) { git commit -q -m 'Treasure Beach Storage Lab' ; Write-Host '  committed' } else { Write-Host '  nothing new to commit' }

Step '4/7  Creating / updating the private GitHub repo'
gh repo view $Full 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
  gh repo create $Full --private --source . --remote origin --push
  if ($LASTEXITCODE -ne 0) { Done 'Could not create the repo - send a screenshot of this window.' }
} else {
  git remote get-url origin 2>$null | Out-Null
  if ($LASTEXITCODE -ne 0) { git remote add origin "https://github.com/$Full.git" }
  git push -u origin main
  if ($LASTEXITCODE -ne 0) { Done 'Push was refused - send a screenshot of this window.' }
}

Step '5/7  IBM Z Xplore login (stored as encrypted GitHub secrets)'
$have = (gh secret list -R $Full) -match 'ZXPLORE_USER'
$redo = 'y'
if ($have) { $redo = Ask '  Z Xplore login is already saved. Enter it again?' 'n' }
if ($redo -match '^[yY]') {
  $u = Ask '  Z Xplore user ID' 'Z67944'
  $s = Read-Host '  Z Xplore password (typing is hidden)' -AsSecureString
  $p = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
  $uu = $u.ToUpper()
  gh secret set ZXPLORE_USER -R $Full --body $uu
  gh secret set ZXPLORE_PASSWORD -R $Full --body $p
  $p = $null
  Write-Host '  saved'
}
$sn = Ask '  Also create ServiceNow incidents/changes on your developer instance? (y/n)' 'n'
if ($sn -match '^[yY]') {
  $inst = Ask '  Instance name' 'dev509594'
  gh secret set SN_INSTANCE -R $Full --body $inst
  $snu = Ask '  ServiceNow user' 'admin'
  gh secret set SN_USER -R $Full --body $snu
  $s = Read-Host '  ServiceNow password (typing is hidden)' -AsSecureString
  $snp = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
  gh secret set SN_PASSWORD -R $Full --body $snp
  $snp = $null
  gh variable set RUN_SERVICENOW --body true -R $Full
  Write-Host '  ServiceNow on (wake the instance at developer.servicenow.com first if it is asleep)'
} else {
  gh variable set RUN_SERVICENOW --body false -R $Full 2>$null | Out-Null
}

Step '6/7  Running the lab on GitHub (about 15-40 minutes)'
$before = (gh run list -R $Full --workflow lab.yml --limit 1 --json databaseId --jq '.[0].databaseId' 2>$null)
$ok = $false
for ($i = 0; $i -lt 8 -and -not $ok; $i++) {
  gh workflow run lab.yml -R $Full --ref main 2>$null
  if ($LASTEXITCODE -eq 0) { $ok = $true } else { Start-Sleep -Seconds 10 }
}
if (-not $ok) { Done 'GitHub did not accept the run yet. Wait a minute and double-click RUN-LAB.bat again.' }
$id = $null
for ($i = 0; $i -lt 20 -and -not $id; $i++) {
  Start-Sleep -Seconds 4
  $now = (gh run list -R $Full --workflow lab.yml --limit 1 --json databaseId --jq '.[0].databaseId' 2>$null)
  if ($now -and $now -ne $before) { $id = $now.Trim() }
}
if (-not $id) { Done "The run started but could not be found. Open https://github.com/$Full/actions" }
Write-Host "  Run $id - live view: https://github.com/$Full/actions/runs/$id"
gh run watch $id -R $Full --interval 20
gh run view $id -R $Full

Step '7/7  Downloading the results to your Desktop'
$dest = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Treasure Beach Results'
if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
gh run download $id -R $Full -n treasure-beach-results -D $dest
$html = Join-Path $dest 'REQUIREMENTS-CHECKLIST.html'
if (Test-Path $html) {
  Write-Host "  Saved to: $dest"
  Start-Process $html
} else {
  Write-Host '  Results were not produced - send a screenshot of this window.' -ForegroundColor Yellow
}
Write-Host ''
Write-Host 'Your lab data sets stay on z/OS under <your ID>.TBLAB so you can look at them in VS Code or 3270.'
Write-Host 'ERASE-LAB.bat removes them (and the Desktop results) when you are done.'
Read-Host 'Press Enter to close'

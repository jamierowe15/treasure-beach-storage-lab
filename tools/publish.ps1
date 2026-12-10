# Treasure Beach Storage Lab - publish the polished repo (called by PUBLISH.bat)
#  1. copies the latest run's checklist, space report and DR runbook into docs/
#  2. fills the results card and the space-monitor block in the README with real numbers
#  3. commits and pushes, sets the repo description and topics
#  4. optionally makes the repo public, then opens it in your browser
$ErrorActionPreference = 'Continue'
$Lab  = Split-Path -Parent $PSScriptRoot
$Repo = 'treasure-beach-storage-lab'
Set-Location $Lab
foreach ($p in @("$env:ProgramFiles\Git\cmd", "$env:ProgramFiles\GitHub CLI")) {
  if ((Test-Path $p) -and ($env:Path -notlike "*$p*")) { $env:Path = "$env:Path;$p" }
}
$utf8 = New-Object System.Text.UTF8Encoding $false
function ReadText($p) { [IO.File]::ReadAllText($p, [Text.Encoding]::UTF8) }
function WriteText($p, $t) { [IO.File]::WriteAllText($p, $t, $utf8) }
function Ask($q, $def) { $a = Read-Host "$q [$def]"; if ([string]::IsNullOrWhiteSpace($a)) { $def } else { $a.Trim() } }
function Num($text, $pattern) { $m = [regex]::Match($text, $pattern); if ($m.Success) { $m.Groups[1].Value } else { '-' } }

$Owner = (gh api user --jq .login 2>$null)
if (-not $Owner) { Write-Host 'Not signed in to GitHub - run RUN-LAB.bat first.'; Read-Host 'Press Enter'; exit 1 }
$Full = "$($Owner.Trim())/$Repo"

Write-Host '=== 1/4  Adding the latest results ===' -ForegroundColor Cyan
$res = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Treasure Beach Results'
$chk = Join-Path $res 'REQUIREMENTS-CHECKLIST.md'
if (Test-Path $chk) {
  $md = ReadText $chk
  WriteText (Join-Path $Lab 'docs\RESULTS.md') $md
  $ev = Join-Path $Lab 'docs\evidence'
  New-Item -ItemType Directory -Force $ev | Out-Null
  foreach ($f in @('sim\storage_report.txt', 'sim\DR-RUNBOOK.md', 'zos\space_report.csv', 'sim\volume_inventory.csv')) {
    $src = Join-Path $res $f
    if (Test-Path $src) { Copy-Item $src $ev -Force }
  }
  $zreal = Num $md '\*\*(\d+) functions done on real z/OS'
  $simp  = Num $md 'Simulators: \*\*(\d+)/'
  $simt  = Num $md 'Simulators: \*\*\d+/(\d+)'
  $hand  = Num $md 'Hands-on \(real system\) \| (\d+)'
  $simr  = Num $md 'Simulated \| (\d+)'
  $docr  = Num $md 'Documented \| (\d+)'
  $gap   = Num $md 'Gap \| (\d+)'
  $sn    = Num $md 'ServiceNow: (\d+) records'
  if ($sn -eq '-') { $sn = '0' }
  $reqs = '-'
  if (($hand + $simr + $docr + $gap) -notmatch '-') { $reqs = [int]$hand + [int]$simr + [int]$docr + [int]$gap }
  $date = (Get-Item $chk).LastWriteTime.ToString('yyyy-MM-dd')
  $card = ReadText (Join-Path $Lab 'assets\results-card.template.svg')
  $card = $card.Replace('{{DATE}}', $date).Replace('{{ZREAL}}', $zreal).Replace('{{SIMPASS}}', $simp)
  $card = $card.Replace('{{SIMTOTAL}}', $simt).Replace('{{REQS}}', "$reqs").Replace('{{GAP}}', $gap).Replace('{{SN}}', $sn)
  WriteText (Join-Path $Lab 'assets\results-card.svg') $card
  Write-Host "  real z/OS functions $zreal | simulator checks $simp/$simt | requirements $reqs (gaps $gap) | ServiceNow $sn"

  $csv = Join-Path $res 'zos\space_report.csv'
  if (Test-Path $csv) {
    $rows = Import-Csv $csv | Where-Object { $_.job -eq 'TB05SPC' }
    $hasSms = @($rows | Where-Object { ($_.storclas + $_.mgmtclas + $_.dataclas).Trim() -ne '' }).Count -gt 0
    $head = 'DATA SET                        ORG   ALLOC   USED   PCT  STATUS'
    if ($hasSms) { $head += '    SC/MC/DC' }
    $lines = @($head)
    foreach ($r in $rows) {
      $l = ('{0,-31} {1,-4} {2,6} {3,6} {4,5}  {5,-8}' -f $r.dsn, $r.dsorg, $r.alloc, $r.used, $r.pct, $r.status)
      if ($hasSms) {
        $sc = if ($r.storclas) { $r.storclas } else { '-' }
        $mc = if ($r.mgmtclas) { $r.mgmtclas } else { '-' }
        $dc = if ($r.dataclas) { $r.dataclas } else { '-' }
        $l += "  $sc/$mc/$dc"
      }
      $lines += $l.TrimEnd()
    }
    $block = "<!--SPACE-START-->`n``````text`n" + ($lines -join "`n") + "`n```````n<!--SPACE-END-->"
    $readme = ReadText (Join-Path $Lab 'README.md')
    $readme = [regex]::Replace($readme, '(?s)<!--SPACE-START-->.*?<!--SPACE-END-->', [Text.RegularExpressions.MatchEvaluator]{ param($m) $block })
    WriteText (Join-Path $Lab 'README.md') $readme
    Write-Host "  space monitor block: $($rows.Count) data sets"
  }
} else {
  Write-Host "  No results found at $res - run RUN-LAB.bat first for real numbers. Publishing the design only." -ForegroundColor Yellow
}

Write-Host '=== 2/4  Committing and pushing ===' -ForegroundColor Cyan
git add -A
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) { git commit -q -m 'Polished README, MIT license, diagrams and latest results' }
git push -u origin main
if ($LASTEXITCODE -ne 0) { Write-Host '  Push was refused - send a screenshot.' -ForegroundColor Yellow; Read-Host 'Press Enter'; exit 1 }

Write-Host '=== 3/4  Description and topics ===' -ForegroundColor Cyan
gh repo edit $Full --description 'z/OS storage administration lab on IBM Z: real JCL, VSAM, catalogs, SMS, REXX/CLIST jobs + tested DFSMShsm, CA 7, CA 1, TDMF simulators. One double-click to run.'
gh repo edit $Full --add-topic zos --add-topic mainframe --add-topic ibm-z --add-topic jcl --add-topic rexx --add-topic vsam --add-topic dfsms --add-topic storage-administration --add-topic zowe --add-topic github-actions --add-topic servicenow --add-topic powershell --add-topic python --add-topic ibm-z-xplore

Write-Host '=== 4/4  Visibility ===' -ForegroundColor Cyan
$vis = (gh repo view $Full --json visibility --jq .visibility)
Write-Host "  The repo is $vis. Secrets stay hidden either way."
if ($vis -ne 'PUBLIC') {
  if ((Ask '  Make it public so recruiters can see it? (y/n)' 'n') -match '^[yY]') {
    gh repo edit $Full --visibility public --accept-visibility-change-consequences
  }
}
Write-Host ''
Write-Host 'Last touch (1 minute, by hand): repo Settings > General > Social preview > Edit > Upload,'
Write-Host "and pick assets\social-preview.png from this folder. That is the picture shown when the link is shared."
gh repo view $Full --web
Read-Host 'Done. Press Enter to close'

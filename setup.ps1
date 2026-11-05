# Hissa setup: Step 1 (tools), Step 4 (git/GitHub), Step 5 (Postgres check).
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
# Re-run only the Postgres check: powershell -ExecutionPolicy Bypass -File .\setup.ps1 -PostgresOnly
param([switch]$PostgresOnly)

$ErrorActionPreference = 'Continue'
$GhUser  = 'KingKai31'
$Repo    = 'hissa'
$Root    = $PSScriptRoot
$Log     = Join-Path $Root 'setup_log.txt'
$Compose = Join-Path $Root 'infra\docker-compose.yml'
$State   = Join-Path $Root 'docs\STATE.md'
$Results = [ordered]@{}
Set-Location $Root

function Log([string]$m) {
  $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m
  Write-Host $line
  Add-Content -Path $Log -Value $line
}
function Has([string]$c) { [bool](Get-Command $c -ErrorAction SilentlyContinue) }
function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
}
function Get-Ver([string]$cmd, [string[]]$a) {
  if (-not (Has $cmd)) { return $null }
  try { $out = (& $cmd @a 2>&1 | Out-String) } catch { return $null }
  if ($out -match '(\d+\.\d+(\.\d+)?)') {
    return @{ Raw = ($out.Trim() -split "`r?`n")[0]; V = [version]$matches[1] }
  }
  return $null
}
function Ask([string]$q) {
  $r = Read-Host "$q (y/n)"
  return ($r -match '^(y|yes)$')
}
function Winget-Install([string]$name, [string]$id) {
  if (-not (Has 'winget')) { Log "$name : winget not available, cannot install"; return $false }
  if (-not (Ask "Install $name with 'winget install -e --id $id'?")) { Log "$name : install declined by owner"; return $false }
  Log "$name : installing $id"
  winget install -e --id $id --accept-source-agreements --accept-package-agreements 2>&1 | ForEach-Object { Add-Content -Path $Log -Value "    $_" }
  Refresh-Path
  return $true
}
function Finish([string]$why) {
  if ($why) { Log "STOPPED: $why" }
  $failed = @($Results.Keys | Where-Object { $Results[$_] -notlike 'PASS*' -and $Results[$_] -notlike 'SKIP*' })
  if (-not $why -and $failed.Count -eq 0) { $last = 'Setup done'; $next = 'S1' }
  else {
    $last = 'Setup partial (setup.ps1). Failed: ' + ($(if ($failed.Count) { $failed -join ', ' } else { 'none' })) + $(if ($why) { "; stopped: $why" } else { '' })
    $next = 'Fix failed items, then re-run setup.ps1 (use -PostgresOnly if only Postgres failed)'
  }
  $summary = ($Results.Keys | ForEach-Object { "$_=$($Results[$_])" }) -join '; '
  $s = [IO.File]::ReadAllText($State)
  $logPart = $s.Substring($s.IndexOf('## Session log')).TrimEnd()
  $entry = "- $(Get-Date -Format 'yyyy-MM-dd') | Setup (setup.ps1) | $summary | Files: docs/STATE.md, setup_log.txt (local, git-ignored) | Open: $(if ($failed.Count -or $why) { $next } else { 'none' })"
  $new = "# STATE`n`n## Last completed step`n$last`n`n## Next step`n$next`n`n$logPart`n$entry`n"
  [IO.File]::WriteAllText($State, $new, (New-Object System.Text.UTF8Encoding $false))
  Log "RESULT: $summary"
  Log "docs/STATE.md updated. Last completed: $last | Next: $next"
  Log '===== END ====='
  exit
}

Log "===== Hissa setup start (PostgresOnly=$PostgresOnly) in $Root ====="

# ---------- STEP 1: tools ----------
Log '--- Step 1: tool check ---'
function Check-Tool([string]$name, [scriptblock]$probe, $min, [string]$id) {
  $v = & $probe
  if ($v -and (-not $min -or $v.V -ge [version]$min)) { $Results[$name] = "PASS $($v.Raw)"; Log "$name : $($v.Raw)"; return }
  if ($v) {
    Log "$name : $($v.Raw) is below required $min. Not upgrading (rule)."
    if ($name -eq 'python' -and (Winget-Install 'Python 3.12 (side-by-side, existing Python untouched)' $id)) {
      $v = & $probe
      if ($v -and $v.V -ge [version]$min) { $Results[$name] = "PASS $($v.Raw)"; Log "$name : $($v.Raw)"; return }
    }
    $Results[$name] = "FAIL too old ($($v.Raw))"; return
  }
  Log "$name : MISSING"
  if (Winget-Install $name $id) {
    $v = & $probe
    if ($v -and (-not $min -or $v.V -ge [version]$min)) { $Results[$name] = "PASS installed $($v.Raw)"; Log "$name : $($v.Raw)"; return }
    $Results[$name] = 'FAIL installed but not on PATH yet (open a new terminal and re-run)'; return
  }
  $Results[$name] = 'FAIL missing'
}
$pyProbe = {
  $v = Get-Ver 'py' @('-3','--version')
  if (-not $v) { $v = Get-Ver 'python' @('--version') }
  $v
}
Check-Tool 'git'    { Get-Ver 'git' @('--version') }     $null  'Git.Git'
Check-Tool 'python' $pyProbe                             '3.11' 'Python.Python.3.12'
# uv or pip: either one is enough
$uv = Get-Ver 'uv' @('--version')
$pip = $null
if (Has 'py') { $pip = Get-Ver 'py' @('-3','-m','pip','--version') } elseif (Has 'python') { $pip = Get-Ver 'python' @('-m','pip','--version') }
if ($uv)      { $Results['uv_or_pip'] = "PASS $($uv.Raw)"; Log "uv : $($uv.Raw)" }
if ($pip)     { if (-not $uv) { $Results['uv_or_pip'] = "PASS $($pip.Raw)" }; Log "pip : $($pip.Raw)" }
if (-not $uv -and -not $pip) { Log 'uv/pip : MISSING'; Check-Tool 'uv_or_pip' { Get-Ver 'uv' @('--version') } $null 'astral-sh.uv' }
Check-Tool 'node'   { Get-Ver 'node' @('--version') }    '20.0' 'OpenJS.NodeJS.LTS'
Check-Tool 'docker' { Get-Ver 'docker' @('--version') }  $null  'Docker.DockerDesktop'
Check-Tool 'gh'     { Get-Ver 'gh' @('--version') }      $null  'GitHub.cli'
if ($Results['docker'] -like 'PASS installed*') { Log 'Docker Desktop was just installed: you may need to sign out/restart, then run with -PostgresOnly.' }

# ---------- STEP 4: git + GitHub ----------
if ($PostgresOnly) { $Results['github'] = 'SKIP (PostgresOnly)' }
else {
  Log '--- Step 4: git + GitHub ---'
  if ($Results['git'] -notlike 'PASS*') { $Results['github'] = 'FAIL git missing'; Finish 'git is required for Step 4' }
  if ($Results['gh']  -notlike 'PASS*') { $Results['github'] = 'FAIL gh missing';  Finish 'GitHub CLI is required for Step 4' }
  if (Test-Path (Join-Path $Root '.git')) { $Results['github'] = 'FAIL .git already exists'; Finish '.git already exists in project folder; not touching it' }

  gh auth status 2>&1 | Out-Null
  if ($LASTEXITCODE -ne 0) {
    Log 'gh not logged in. Running gh auth login (follow the prompts)...'
    gh auth login
    gh auth status 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { $Results['github'] = 'FAIL gh login'; Finish 'gh login did not complete' }
  }
  $me = (gh api user --jq .login 2>$null | Out-String).Trim()
  Log "gh logged in as: $me"
  if ($me -ne $GhUser) { $Results['github'] = "FAIL logged in as $me"; Finish "gh is logged in as '$me', expected '$GhUser'. Run 'gh auth switch' or 'gh auth login' and re-run" }

  gh repo view "$GhUser/$Repo" 2>&1 | Out-Null
  if ($LASTEXITCODE -eq 0) { $Results['github'] = 'FAIL repo exists'; Finish "GitHub repo $GhUser/$Repo already exists; not touching it" }

  $gname = (git config user.name | Out-String).Trim()
  $gmail = (git config user.email | Out-String).Trim()

  git init -b main 2>&1 | ForEach-Object { Log "    $_" }
  if (-not $gname) { $gname = Read-Host 'git user.name is not set. Name for commits in this repo'; git config user.name "$gname" }
  if (-not $gmail) { $gmail = Read-Host 'git user.email is not set. Email for commits in this repo'; git config user.email "$gmail" }

  git add -A
  $msg = "chore: initial scaffold`n`nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`nClaude-Session: https://claude.ai/code/session_01BZaXfgrPcTowjmBCdvon1x"
  $tmpMsg = Join-Path $env:TEMP 'hissa_commit_msg.txt'
  [IO.File]::WriteAllText($tmpMsg, $msg, (New-Object System.Text.UTF8Encoding $false))
  git commit -F $tmpMsg 2>&1 | ForEach-Object { Log "    $_" }
  if ($LASTEXITCODE -ne 0) { $Results['github'] = 'FAIL commit'; Finish 'git commit failed' }

  gh repo create $Repo --private --source . --remote origin --push 2>&1 | ForEach-Object { Log "    $_" }
  if ($LASTEXITCODE -ne 0) { $Results['github'] = 'FAIL repo create/push'; Finish 'gh repo create/push failed' }
  $vis = (gh repo view "$GhUser/$Repo" --json visibility --jq .visibility 2>$null | Out-String).Trim()
  Log "Repo visibility: $vis"
  $Results['github'] = "PASS https://github.com/$GhUser/$Repo ($vis)"

  $prot = '{"required_status_checks":null,"enforce_admins":true,"required_pull_request_reviews":{"required_approving_review_count":0},"restrictions":null}'
  $tmpProt = Join-Path $env:TEMP 'hissa_protection.json'
  [IO.File]::WriteAllText($tmpProt, $prot, (New-Object System.Text.UTF8Encoding $false))
  gh api -X PUT "repos/$GhUser/$Repo/branches/main/protection" --input $tmpProt 2>&1 | Out-Null
  if ($LASTEXITCODE -eq 0) { $Results['branch_protection'] = 'PASS main requires PR'; Log 'Branch protection on main: require PR' }
  else { $Results['branch_protection'] = 'SKIP not allowed by GitHub plan (private repo on Free)'; Log 'Branch protection not allowed by GitHub for this plan; skipped' }
}

# ---------- STEP 5: Postgres ----------
Log '--- Step 5: Postgres check ---'
if ($Results['docker'] -notlike 'PASS*') { $Results['postgres'] = 'FAIL docker missing'; Finish $null }
docker info 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
  $dd = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
  if (Test-Path $dd) { Log 'Starting Docker Desktop...'; Start-Process $dd }
  for ($i = 0; $i -lt 36; $i++) { Start-Sleep 5; docker info 2>&1 | Out-Null; if ($LASTEXITCODE -eq 0) { break } }
  if ($LASTEXITCODE -ne 0) { $Results['postgres'] = 'FAIL Docker engine not running'; Finish $null }
}
# Credentials: from .env if filled, otherwise asked now and kept only in this process (no file written).
$envFile = Join-Path $Root '.env'
$vals = @{}
if (Test-Path $envFile) {
  Get-Content $envFile | ForEach-Object { if ($_ -match '^\s*(POSTGRES_[A-Z]+)\s*=\s*(.*)$') { $vals[$matches[1]] = $matches[2].Trim() } }
}
foreach ($k in 'POSTGRES_USER','POSTGRES_DB') {
  if (-not $vals[$k]) { $vals[$k] = Read-Host "$k for the local test (Enter = hissa)"; if (-not $vals[$k]) { $vals[$k] = 'hissa' } }
}
if (-not $vals['POSTGRES_PASSWORD']) {
  $sec = Read-Host 'POSTGRES_PASSWORD for the local test (not saved anywhere)' -AsSecureString
  $vals['POSTGRES_PASSWORD'] = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
}
foreach ($k in $vals.Keys) { Set-Item -Path "env:$k" -Value $vals[$k] }
$u = $vals['POSTGRES_USER']; $d = $vals['POSTGRES_DB']

docker compose -f $Compose up -d 2>&1 | ForEach-Object { Log "    $_" }
if ($LASTEXITCODE -ne 0) { $Results['postgres'] = 'FAIL compose up (port 5432 in use?)'; Finish $null }
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
  docker compose -f $Compose exec -T db pg_isready -U $u -d $d 2>&1 | Out-Null
  if ($LASTEXITCODE -eq 0) { $ready = $true; break }
  Start-Sleep 2
}
$one = ''
if ($ready) { $one = (docker compose -f $Compose exec -T db psql -U $u -d $d -tAc 'select 1' 2>&1 | Out-String).Trim() }
if ($one -eq '1') { $Results['postgres'] = 'PASS connected (select 1 = 1)'; Log 'Postgres accepted a connection: select 1 = 1' }
else { $Results['postgres'] = "FAIL no connection ($one)"; Log "Postgres check failed: $one" }
docker compose -f $Compose down 2>&1 | ForEach-Object { Log "    $_" }
Log ('Volume kept: ' + ((docker volume ls -q --filter name=hissa_pgdata | Out-String).Trim()))
Finish $null

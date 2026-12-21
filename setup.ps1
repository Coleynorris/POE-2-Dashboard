# PoE2 Build Dashboard - one-time setup (safe to run again; it only adds what is missing).
# Run it with "Setup.cmd", or in PowerShell:  powershell -ExecutionPolicy Bypass -File setup.ps1
#
# What it does:
#   1. finds Python 3.12+ and makes the project's own environment (.venv) with requirements.txt
#   2. downloads pob-mcp (Path of Building engine bridge) into vendor\pob-mcp and applies third_party\pob-mcp-changes
#   3. downloads and builds poe2-mcp-server (poe.ninja / poe2db / wiki tools for the chat) into vendor\ (needs Node.js 22+)
#   4. copies .env.example to .env, checks Path of Building and the Claude Code login
#   5. offers: yt-dlp + ffmpeg (winget), the crafting skill for your own Claude Code, a desktop shortcut
#   6. builds the PoE 2 knowledge base (kb\kb.sqlite, a few minutes)
param(
    [switch]$Yes,      # answer yes to every optional question
    [switch]$SkipKb,   # do not build the knowledge base now (the dashboard builds it within an hour of starting)
    [string]$Python    # a python.exe (3.12+) to use when it is not on PATH, e.g. -Python C:\Python312\python.exe
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # the download progress bar makes Invoke-WebRequest very slow
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$PobMcpRepo  = "juddisjudd/pob-mcp"
$PobMcpSha   = "338354156edd2072fc804c28271557eab18d2e3f"
$Poe2McpRepo = "sergeyklay/poe2-mcp-server"
$Poe2McpSha  = "d2c9a7e8282a5927605aac0bf2e843ed9e3e91d7"

function Say($text)  { Write-Host "==> $text" -ForegroundColor Cyan }
function Ok($text)   { Write-Host "    OK  $text" -ForegroundColor Green }
function Warn($text) { Write-Host "    !!  $text" -ForegroundColor Yellow }
function Ask($question) {
    if ($Yes) { return $true }
    $a = Read-Host "    $question [y/N]"
    return ($a -match '^(y|yes|o|oui)$')
}

# Values from .env (KEY=value), for the folders a user may keep elsewhere.
function Get-EnvValue($name) {
    $f = Join-Path $Root ".env"
    if (-not (Test-Path $f)) { return $null }
    foreach ($line in Get-Content $f) {
        if ($line -match "^\s*$name\s*=\s*(.+?)\s*$") {
            $v = $Matches[1].Trim('"').Trim("'")
            if ($v) { return [Environment]::ExpandEnvironmentVariables($v) }
        }
    }
    return $null
}

function Get-Zip($repo, $sha, $dest) {
    # GitHub's source archive of one exact commit, unpacked into $dest.
    $tmp = Join-Path $env:TEMP ("poe2dash-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force $tmp | Out-Null
    $zip = Join-Path $tmp "src.zip"
    Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/$repo/archive/$sha.zip" -OutFile $zip
    Expand-Archive -Path $zip -DestinationPath $tmp -Force
    $inner = Get-ChildItem $tmp -Directory | Select-Object -First 1
    New-Item -ItemType Directory -Force (Split-Path -Parent $dest) | Out-Null
    Move-Item $inner.FullName $dest
    Remove-Item -Recurse -Force $tmp
}

# ---------------------------------------------------------------- 1. Python
Say "Python 3.12 or newer"
$py = $null
if ($Python) {
    if (-not (Test-Path $Python)) { Warn "-Python $Python was not found"; exit 1 }
    $py = @($Python)
}
$candidates = @(@("py", "-3.13"), @("py", "-3.12"), @("python"), @("python3"))
foreach ($c in $candidates) {
    if ($py) { break }
    $exe = $c[0]
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    $args1 = @()
    if ($c.Count -gt 1) { $args1 = $c[1..($c.Count - 1)] }
    try {
        $v = & $exe @args1 -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
    } catch { continue }
    if ($v -match '^3\.(\d+)$' -and [int]$Matches[1] -ge 12) { $py = @($exe) + $args1; break }
}
if (-not $py -and (Get-Command uv -ErrorAction SilentlyContinue)) {
    try { $found = (& uv python find ">=3.12" 2>$null); if ($found) { $py = @($found.Trim()) } } catch { }
}
if (-not $py) {
    Warn "Python 3.12+ was not found. Install it, then run this setup again:"
    Warn "  winget install Python.Python.3.12"
    Warn "or name one with:  setup.ps1 -Python C:\path\to\python.exe"
    exit 1
}
$pyArgs = @()
if ($py.Count -gt 1) { $pyArgs = $py[1..($py.Count - 1)] }
Ok ("using " + ($py -join " "))

$venvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    Say "Making the project's Python environment (.venv)"
    & $py[0] @pyArgs -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "python -m venv failed" }
}
Say "Installing the Python libraries (requirements.txt)"
& $venvPy -m pip install --disable-pip-version-check -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
Ok "starlette, uvicorn, httpx, mcp"

# ---------------------------------------------------------------- 2. pob-mcp
Say "pob-mcp (runs Path of Building's own calculation engine)"
$pobMcp = Get-EnvValue "POB_MCP_DIR"
if ($pobMcp) {
    Ok "POB_MCP_DIR in .env: $pobMcp (left as it is)"
} else {
    $pobMcp = Join-Path $Root "vendor\pob-mcp"
    if (-not (Test-Path (Join-Path $pobMcp "src\pob_mcp"))) {
        Get-Zip $PobMcpRepo $PobMcpSha $pobMcp
        Ok "downloaded $PobMcpRepo @ $($PobMcpSha.Substring(0, 7))"
    }
    Copy-Item -Recurse -Force (Join-Path $Root "third_party\pob-mcp-changes\lua\*") (Join-Path $pobMcp "lua")
    Copy-Item -Recurse -Force (Join-Path $Root "third_party\pob-mcp-changes\src\pob_mcp\*") (Join-Path $pobMcp "src\pob_mcp")
    Ok "applied the Path of Building 0.26 changes (third_party\pob-mcp-changes)"
}

# ---------------------------------------------------------------- 3. poe2-mcp-server
Say "poe2-mcp-server (poe.ninja prices, poe2db, the wiki, for the chat)"
$poe2Mcp = Get-EnvValue "POE2_MCP_DIR"
$node = Get-Command node -ErrorAction SilentlyContinue
$nodeOk = $false
if ($node) {
    $nv = (& node --version) -replace '^v', ''
    if ([int]($nv.Split('.')[0]) -ge 22) { $nodeOk = $true }
}
if ($poe2Mcp) {
    Ok "POE2_MCP_DIR in .env: $poe2Mcp (left as it is)"
} elseif (-not $nodeOk) {
    Warn "Node.js 22+ not found: the chat will work without the poe.ninja / poe2db tools."
    Warn "  To add them: winget install OpenJS.NodeJS.LTS   then run this setup again."
} else {
    $poe2Mcp = Join-Path $Root "vendor\poe2-mcp-server"
    if (-not (Test-Path (Join-Path $poe2Mcp "package.json"))) {
        Get-Zip $Poe2McpRepo $Poe2McpSha $poe2Mcp
        Ok "downloaded $Poe2McpRepo @ $($Poe2McpSha.Substring(0, 7))"
    }
    # time limits, fail-fast request limits, poe.ninja name matching (third_party\poe2-mcp-changes\README.md)
    Copy-Item -Recurse -Force (Join-Path $Root "third_party\poe2-mcp-changes\src\*") (Join-Path $poe2Mcp "src")
    Push-Location $poe2Mcp
    try {
        if (-not (Test-Path (Join-Path $poe2Mcp "node_modules"))) {
            & npm ci --ignore-scripts --no-audit --no-fund
            if ($LASTEXITCODE -ne 0) { throw "npm ci failed" }
        }
        & npm run build
        if ($LASTEXITCODE -ne 0) { throw "npm run build failed" }
    } finally { Pop-Location }
    Ok "applied third_party\poe2-mcp-changes and built (dist\index.js)"
}

# ---------------------------------------------------------------- 4. .env, Path of Building, Claude Code
Say "Settings (.env)"
if (-not (Test-Path (Join-Path $Root ".env"))) {
    Copy-Item (Join-Path $Root ".env.example") (Join-Path $Root ".env")
    Ok "made .env from .env.example (open it to change the league, model or folders)"
} else { Ok ".env already exists (not changed)" }

Say "Path of Building (PoE2)"
$found = & $venvPy -c "import settings, pathlib; d = settings.get('pob_dir'); b = settings.get('builds_dir'); print(d); print(b); print(pathlib.Path(d, 'lua51.dll').is_file())"
$found = @($found)
if ($found[2] -eq "True") { Ok "install: $($found[0])" } else {
    Warn "Path of Building (PoE2) was not found at $($found[0])."
    Warn "  Install Path of Building Community (PoE2) from https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases"
    Warn "  or set POB_DIR in .env to the folder that has 'Path of Building-PoE2.exe'."
}
Ok "builds folder: $($found[1])  (POB_BUILDS_DIR in .env changes it)"

Say "Claude Code (the chat, the build setup and the Trial / Waystone advice)"
$claude = Get-Command claude -ErrorAction SilentlyContinue
if (-not $claude) {
    Warn "Claude Code is not installed. Install it (see README, 'The chat'), sign in, then start the dashboard:"
    Warn "  irm https://claude.ai/install.ps1 | iex"
} else {
    $logged = $false
    try {
        $st = & claude auth status 2>$null | Out-String
        if ($st -match '"loggedIn"\s*:\s*true') { $logged = $true }
    } catch { }
    $tok = Get-EnvValue "CLAUDE_CODE_OAUTH_TOKEN"
    if (-not $tok) { $tok = [Environment]::GetEnvironmentVariable("CLAUDE_CODE_OAUTH_TOKEN", "User") }
    if ($logged) { Ok "signed in" }
    elseif ($tok) { Ok "a saved login token (CLAUDE_CODE_OAUTH_TOKEN) was found; the dashboard checks it when it starts" }
    else {
        Warn "Claude Code is not signed in. Run one of these in a terminal (README, 'The chat'):"
        Warn "  claude auth login        (sign in in the browser)"
        Warn "  claude setup-token       (long-lived token: put it in .env as CLAUDE_CODE_OAUTH_TOKEN=...)"
    }
}

# ---------------------------------------------------------------- 5. optional pieces
Say "Optional: yt-dlp and ffmpeg (the chat reads YouTube guides and looks at video stills)"
$haveYt = [bool](Get-Command yt-dlp -ErrorAction SilentlyContinue) -or (Test-Path "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\yt-dlp.yt-dlp_Microsoft.Winget.Source_8wekyb3d8bbwe\yt-dlp.exe")
$haveFf = [bool](Get-Command ffmpeg -ErrorAction SilentlyContinue) -or [bool](Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin\ffmpeg.exe" -ErrorAction SilentlyContinue)
if ($haveYt -and $haveFf) { Ok "both installed" }
elseif (-not (Get-Command winget -ErrorAction SilentlyContinue)) { Warn "winget not found: install yt-dlp and ffmpeg yourself to use YouTube guides." }
elseif (Ask "Install the missing ones with winget now?") {
    if (-not $haveYt) { & winget install --id yt-dlp.yt-dlp -e --accept-source-agreements }
    if (-not $haveFf) { & winget install --id Gyan.FFmpeg -e --accept-source-agreements }
} else { Warn "skipped (winget install yt-dlp.yt-dlp ; winget install Gyan.FFmpeg)" }

Say "Optional: the poe2-crafting skill in your own Claude Code"
$skillHome = Join-Path $env:USERPROFILE ".claude\skills\poe2-crafting"
if (Test-Path $skillHome) { Ok "already present at $skillHome (not changed)" }
elseif (Ask "Link skills\poe2-crafting into $skillHome so 'claude' everywhere can use it?") {
    New-Item -ItemType Directory -Force (Split-Path -Parent $skillHome) | Out-Null
    New-Item -ItemType Junction -Path $skillHome -Target (Join-Path $Root "skills\poe2-crafting") | Out-Null
    Ok "linked (the dashboard's chat reads it from the project either way)"
} else { Ok "skipped (the dashboard's chat reads it from the project)" }

Say "Optional: desktop shortcut"
$lnk = Join-Path ([Environment]::GetFolderPath("Desktop")) "PoE2 Dashboard.lnk"
if (Test-Path $lnk) { Ok "already there" }
elseif (Ask "Put a 'PoE2 Dashboard' shortcut on the desktop?") {
    $sh = New-Object -ComObject WScript.Shell
    $s = $sh.CreateShortcut($lnk)
    $s.TargetPath = Join-Path $Root "Start PoE2 Dashboard.cmd"
    $s.WorkingDirectory = $Root
    $s.WindowStyle = 7
    $s.Save()
    Ok "made $lnk"
}

# ---------------------------------------------------------------- 6. knowledge base
if ($SkipKb) {
    Say "Knowledge base: skipped (the dashboard builds it within an hour of starting)"
} elseif ((Test-Path (Join-Path $Root "kb\kb.sqlite")) -and ((Get-Item (Join-Path $Root "kb\kb.sqlite")).Length -gt 0)) {
    Say "Knowledge base: already built (it refreshes itself every 6 hours while the dashboard runs)"
} else {
    Say "Building the PoE 2 knowledge base (patch notes, uniques, gems, passives, mods; a few minutes)"
    & $venvPy (Join-Path $Root "kb\update.py")
    if ($LASTEXITCODE -ne 0) { Warn "the knowledge base build stopped with an error; the dashboard tries again later" }
}

Write-Host ""
$port = Get-EnvValue "PORT"
if (-not $port) { $port = "8642" }
Say "Done. Start the dashboard with 'Start PoE2 Dashboard.cmd' (it opens http://127.0.0.1:$port)."

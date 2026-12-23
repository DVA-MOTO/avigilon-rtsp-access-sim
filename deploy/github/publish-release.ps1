$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $RepoRoot
$utf8 = New-Object System.Text.UTF8Encoding($false)

$env:Path = "C:\Program Files\GitHub CLI;" + `
    [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + `
    [System.Environment]::GetEnvironmentVariable("Path", "User")

Write-Host "[1/4] Auditing Git index & commit history for >90MB binaries..." -ForegroundColor Cyan
$ErrorActionPreference = "Continue"
git rm -r --cached --ignore-unmatch dist runtime web-ui/node_modules website/node_modules website/build bin/mediamtx.exe install.cmd data/normalized_cache 2>$null | Out-Null

$largeBlobs = @()
$allObjs = git rev-list --objects --all 2>$null
if ($LASTEXITCODE -eq 0 -and $allObjs) {
    $batch = $allObjs | git cat-file --batch-check="%(objecttype) %(objectsize) %(rest)"
    foreach ($line in $batch) {
        $parts = $line -split ' ', 3
        if ($parts.Count -ge 3 -and $parts[0] -eq 'blob' -and ([int64]$parts[1] -ge 94371840)) {
            $largeBlobs += $parts[2]
        }
    }
}
$ErrorActionPreference = "Stop"

if ($largeBlobs.Count -gt 0) {
    Write-Host "Stripping historical >90MB blobs into clean release branch (local dist/ files preserved)..." -ForegroundColor Yellow
    $curBranch = (git branch --show-current).Trim()
    if (-not $curBranch) { $curBranch = "master" }
    git checkout --orphan _clean_public_release
    $ErrorActionPreference = "Continue"
    git rm -rf --cached . 2>$null | Out-Null
    $ErrorActionPreference = "Stop"
    git add .
    git commit -m "feat: initial public release of Avigilon Simulator RTSP Streamer & Access Bridge with Docusaurus portal"
    git branch -M $curBranch
} else {
    git add .
    $ErrorActionPreference = "Continue"
    git diff --cached --quiet
    $hasDiff = ($LASTEXITCODE -ne 0)
    $ErrorActionPreference = "Stop"
    if ($hasDiff) {
        git commit -m "chore(release): finalize PS5.1-safe GitHub Pages & release publisher (E14-T4)"
    }
}

Write-Host "[2/4] Verifying GitHub CLI & pushing public repository..." -ForegroundColor Cyan
$ErrorActionPreference = "Continue"
gh auth status
if ($LASTEXITCODE -ne 0) {
    $ErrorActionPreference = "Stop"
    gh auth login --web -p https
}

$RepoName = "avigilon-rtsp-access-sim"
$remotes = @(git remote)
$hasOrigin = ($remotes -contains "origin")
$ErrorActionPreference = "Stop"

if (-not $hasOrigin) {
    gh repo create $RepoName --public --source=. --remote=origin --description "Avigilon Simulator RTSP Streamer and Access Control Hardware Bridge (Unity & Alta)" --push
} else {
    git push -u origin HEAD
}

$OwnerRepo = (gh repo view --json nameWithOwner -q ".nameWithOwner").Trim()
$Owner, $RName = $OwnerRepo -split '/'

$readmeText = [System.IO.File]::ReadAllText("$RepoRoot\README.md")
if ($readmeText.Contains("<owner>")) {
    $readmeText = $readmeText.Replace("<owner>", $Owner)
    [System.IO.File]::WriteAllText("$RepoRoot\README.md", $readmeText, $utf8)
    git add README.md
    git commit -m "docs: set live GitHub Pages URL in README"
    git push
}

Write-Host "[3/4] Enabling GitHub Pages workflow deployment..." -ForegroundColor Cyan
$ErrorActionPreference = "Continue"
gh api --method POST "repos/$OwnerRepo/pages" -f build_type="workflow" 2>$null | Out-Null
gh api --method PUT  "repos/$OwnerRepo/pages" -f build_type="workflow" 2>$null | Out-Null
gh workflow run "deploy-docs.yml" 2>$null | Out-Null
$ErrorActionPreference = "Stop"

Write-Host "[4/4] Uploading v1.0.0 GitHub Release assets (~536 MB total, may take 1-3 min)..." -ForegroundColor Cyan
$Assets = @()
foreach ($relFile in @("dist\AvigilonSimulator-Setup.exe", "dist\AvigilonSimulator-Portable-win64.zip", "bin\avigilon_card_bridge_pico.uf2")) {
    $full = Join-Path $RepoRoot $relFile
    if (Test-Path $full) { $Assets += $full }
}

$ErrorActionPreference = "Continue"
gh release view v1.0.0 2>$null | Out-Null
$relExists = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = "Stop"

if (-not $relExists -and $Assets.Count -gt 0) {
    gh release create v1.0.0 @Assets `
        --title "Avigilon Simulator RTSP Streamer and Access v1.0.0" `
        --notes "Windows Service Installer, Branded Tray Service Manager, RP2040 UF2 Firmware, and Hosted Interactive Docusaurus v3 Documentation."
}

Write-Host "`n======================================================================" -ForegroundColor Green
Write-Host "PUBLIC GITHUB REPOSITORY & ZERO-SERVER DOCS PORTAL PUBLISHED" -ForegroundColor Green
Write-Host "  GitHub Repository : https://github.com/$OwnerRepo" -ForegroundColor Cyan
Write-Host "  Installer Release : https://github.com/$OwnerRepo/releases/tag/v1.0.0" -ForegroundColor Cyan
Write-Host "  Live Docs Portal  : https://$Owner.github.io/$RName/" -ForegroundColor Cyan
Write-Host "  (GitHub Actions typically finishes publishing Pages within ~60-90s)" -ForegroundColor Gray
Write-Host "======================================================================" -ForegroundColor Green
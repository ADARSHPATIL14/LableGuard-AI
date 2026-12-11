param([switch]$OcrPreview)

$ErrorActionPreference = 'Stop'

$backend = Join-Path $PSScriptRoot 'backend'
$python = Join-Path $backend '.venv-paddle\Scripts\python.exe'
$runtime = Join-Path $backend 'instance\local-site'
$buildDir = 'backend/instance/local-site/build'
$backendPort = 5001
$frontendPort = 5173
if ($OcrPreview) {
    # Keep the historical workspace accessible with the same OCR as the regular app.
    $previewRoot = Join-Path $backend 'instance\ocr-preview'
    $runtime = Join-Path $previewRoot 'server'
    $buildDir = 'backend/instance/ocr-preview/build'
    $backendPort = 15001
    $frontendPort = 15173
}
$apiAddress = "http://127.0.0.1:$backendPort"
$address = "http://127.0.0.1:$frontendPort"
$healthPath = '/api/health'

function Test-LabelGuardApi([string]$BaseUrl) {
    try {
        $response = Invoke-RestMethod -Uri "$BaseUrl$healthPath" -TimeoutSec 2
        return $response.success -eq $true -and $response.data.service -eq 'labelguard-api'
    } catch {
        return $false
    }
}

function Wait-LabelGuardApi([string]$BaseUrl, [string]$LogPath) {
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        if (Test-LabelGuardApi $BaseUrl) { return }
        Start-Sleep -Milliseconds 500
    }
    throw "LabelGuard's API did not respond at $BaseUrl. See $LogPath."
}

New-Item -ItemType Directory -Path $runtime -Force | Out-Null

$flaskLog = Join-Path $runtime 'flask.stderr.log'
if (-not (Test-LabelGuardApi $apiAddress)) {
    if (-not (Test-Path -LiteralPath $python)) {
        throw "The backend Python environment is missing at $python. See README.md for setup."
    }
    $previewEnvironment = @{}
    if ($OcrPreview) {
        $database = (Join-Path $previewRoot 'workspace.db').Replace('\', '/')
        $previewEnvironment = @{
            HOST = '127.0.0.1'
            PORT = $backendPort
            DATABASE_URL = "sqlite:///$database"
            UPLOAD_FOLDER = Join-Path $previewRoot 'uploads'
            REPORT_FOLDER = Join-Path $previewRoot 'reports'
            GEMINI_API_KEY = ' '
        }
    }
    $previous = @{}
    try {
        foreach ($key in $previewEnvironment.Keys) {
            $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
            [Environment]::SetEnvironmentVariable($key, $previewEnvironment[$key], 'Process')
        }
        if ($OcrPreview) {
            Push-Location $backend
            try {
                & $python -B -m flask --app run db upgrade
                if ($LASTEXITCODE -ne 0) { throw 'The OCR preview database migration failed.' }
                & $python -B -m app.seed.seed_database
                if ($LASTEXITCODE -ne 0) { throw 'The OCR preview database seed failed.' }
            } finally {
                Pop-Location
            }
        }
        Start-Process -FilePath $python -ArgumentList '-B','run.py' -WorkingDirectory $backend `
            -WindowStyle Hidden -RedirectStandardOutput (Join-Path $runtime 'flask.stdout.log') `
            -RedirectStandardError $flaskLog
    } finally {
        foreach ($key in $previous.Keys) {
            [Environment]::SetEnvironmentVariable($key, $previous[$key], 'Process')
        }
    }
    Wait-LabelGuardApi $apiAddress $flaskLog
}

$viteLog = Join-Path $runtime 'vite.stderr.log'
if (-not (Test-LabelGuardApi $address)) {
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot "$buildDir/index.html"))) {
        Push-Location $PSScriptRoot
        try {
            & npm.cmd run build -- --outDir $buildDir
            if ($LASTEXITCODE -ne 0) { throw 'The LabelGuard frontend build failed.' }
        } finally {
            Pop-Location
        }
    }
    $previewArgs = 'node_modules/vite/bin/vite.js','preview','--host','127.0.0.1','--port',"$frontendPort",'--strictPort','--outDir',$buildDir
    if ($OcrPreview) { $previewArgs += '--bypass-lock' }
    $previousTarget = $env:LABELGUARD_API_TARGET
    try {
        $env:LABELGUARD_API_TARGET = $apiAddress
        Start-Process -FilePath (Get-Command node.exe).Source -ArgumentList $previewArgs `
            -WorkingDirectory $PSScriptRoot -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $runtime 'vite.stdout.log') -RedirectStandardError $viteLog
    } finally {
        $env:LABELGUARD_API_TARGET = $previousTarget
    }
    Wait-LabelGuardApi $address $viteLog
}

$page = Invoke-WebRequest -UseBasicParsing -Uri "$address/app" -TimeoutSec 5
if ($page.StatusCode -ne 200 -or $page.Content -notmatch 'LabelGuard AI') {
    throw "The LabelGuard frontend did not respond at $address/app. See $viteLog."
}
Write-Output "$address/app"

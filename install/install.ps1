# Prepares everything the website needs inside this folder. Safe to run again after an interruption.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
[Environment]::CurrentDirectory = $root
$manifest = [IO.File]::ReadAllText("$PSScriptRoot\manifest.json") | ConvertFrom-Json
$base = if ($env:CSAE_BASE_URL) { $env:CSAE_BASE_URL.TrimEnd('/') } else { $manifest.base_url }
$work = "$root\_download"

function Stop-Install([string]$message) {
    Write-Host ''
    Write-Host $message -ForegroundColor Yellow
    exit 1
}

function Install-Resources {
    $item = $manifest.resources
    $file = "$work\$($item.name)"
    $valid = $false
    foreach ($attempt in 1..5) {
        if ((Test-Path -LiteralPath $file) -and (Get-Item -LiteralPath $file).Length -ge $item.size) {
            if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -eq $item.sha256) { $valid = $true; break }
            Remove-Item -LiteralPath $file -Force
        }
        Push-Location -LiteralPath $work
        & curl.exe -L --fail --retry 5 --retry-delay 3 --progress-bar -C - -o $item.name "$base/$($item.name)"
        Pop-Location
    }
    if (-not $valid) { Stop-Install '下載未完成，請確認網路連線後再執行一次「安裝.bat」，會從中斷處繼續。' }
    Write-Host '解壓縮中，約需一至數分鐘…'
    $unpacked = "$work\r"
    if (Test-Path -LiteralPath $unpacked) { Remove-Item -LiteralPath $unpacked -Recurse -Force }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($file, $unpacked)
    New-Item -ItemType Directory -Path "$root\data" -Force | Out-Null
    foreach ($name in 'models', 'data\dictionary', 'runtime') {
        if (Test-Path -LiteralPath "$root\$name") { Remove-Item -LiteralPath "$root\$name" -Recurse -Force }
        Move-Item -LiteralPath "$unpacked\$name" -Destination "$root\$name"
    }
    [IO.File]::WriteAllText("$root\runtime\installed.txt", $item.sha256)
    Remove-Item -LiteralPath $file, $unpacked -Recurse -Force
}

try {
    Write-Host '資工學術英文學習平台　安裝程式' -ForegroundColor Cyan
    if (-not [Environment]::Is64BitOperatingSystem) { Stop-Install '需要 64 位元的 Windows 10 或 11。' }
    if (-not (Get-Command curl.exe -ErrorAction SilentlyContinue)) { Stop-Install '請先將 Windows 更新到最新版本。' }
    if ($root.Length -gt 90) { Stop-Install '資料夾路徑太長，請移到較短的位置（例如 D:\）再安裝。' }
    $stamp = "$root\runtime\installed.txt"
    $ready = (Test-Path -LiteralPath $stamp) -and ([IO.File]::ReadAllText($stamp) -eq $manifest.resources.sha256)
    $database = "$root\data\snapshots\$($manifest.database.file)"
    $complete = (Test-Path -LiteralPath $database) -and (Test-Path -LiteralPath "$root\data\snapshot.json") -and
                ((Get-Item -LiteralPath $database).Length -eq $manifest.database.size)
    if (-not $complete) {
        $have = 0
        if (Test-Path -LiteralPath $work) {
            $have = (Get-ChildItem -LiteralPath $work -File | Measure-Object Length -Sum).Sum
        }
        $free = (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($root))).AvailableFreeSpace
        if ($free + $have -lt $manifest.required_bytes) {
            Stop-Install ('磁碟空間不足，需要約 {0:N0} GB 可用空間。' -f ($manifest.required_bytes / 1GB))
        }
    }
    New-Item -ItemType Directory -Path $work -Force | Out-Null
    if (-not $ready) {
        Write-Host ''
        Write-Host '執行環境、詞典與翻譯模型：下載中'
        Install-Resources
    }
    if (-not $complete) {
        & "$root\runtime\python.exe" "$PSScriptRoot\unpack.py"
        if ($LASTEXITCODE -ne 0) { exit 1 }
    }
    Remove-Item -LiteralPath $work -Recurse -Force
    Write-Host ''
    Write-Host '安裝完成！請雙擊「啟動網站.bat」開始使用。' -ForegroundColor Green
} catch {
    Stop-Install ("安裝未完成：$($_.Exception.Message)`n請再執行一次「安裝.bat」。")
}

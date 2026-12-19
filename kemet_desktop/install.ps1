# تثبيت كيميت على ويندوز بأمر واحد. مفيش مسؤول (admin) ومفيش دفع.
# الاستخدام:  powershell -ExecutionPolicy Bypass -File install.ps1

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here

function Find-Python {
    foreach ($cmd in @("py", "python")) {
        try {
            $v = & $cmd -c "import sys;print('%d.%d' % sys.version_info[:2])" 2>$null
            if ($v -and ([version]$v -ge [version]"3.10")) { return $cmd }
        } catch { }
    }
    return $null
}

$py = Find-Python
if (-not $py) {
    Write-Host "مفيش بايثون حديث. بحاول أثبّته لحسابك (من غير admin)…"
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
    } else {
        $url = "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
        $out = Join-Path $env:TEMP "python-installer.exe"
        Write-Host "بنزّل بايثون…"
        Invoke-WebRequest -Uri $url -OutFile $out
        Start-Process -FilePath $out -Wait -ArgumentList "/quiet","InstallAllUsers=0","PrependPath=1","Include_launcher=1"
        Remove-Item $out -ErrorAction SilentlyContinue
    }
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path","User") + ";" + $env:Path
    $py = Find-Python
    if (-not $py) { throw "التثبيت التلقائي فشل. ثبّت Python 3.12 من python.org وأعد تشغيل السكربت." }
}

Write-Host "بنعمل بيئة خاصة في .venv…"
& $py -m venv .venv
$venvPy = Join-Path $here ".venv\Scripts\python.exe"
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -r requirements.txt

if (-not $env:KEMET_SERVER) {
    $server = Read-Host "عنوان سيرفر كيميت (سيبه فاضي لو مش عايز توصله دلوقتي)"
    if ($server) { [System.Environment]::SetEnvironmentVariable("KEMET_SERVER", $server, "User") }
}

# ملف تشغيل سريع
$bat = Join-Path $here "شغّل كيميت.bat"
@"
@echo off
cd /d "%~dp0"
".venv\Scripts\pythonw.exe" app.py
"@ | Set-Content -Path $bat -Encoding UTF8

Write-Host ""
Write-Host "خلص التثبيت. شغّل من: $bat"
Write-Host "أو من هنا:  .venv\Scripts\python.exe app.py"
$go = Read-Host "أشغّله دلوقتي؟ (y/n)"
if ($go -eq "y") { & $venvPy app.py }

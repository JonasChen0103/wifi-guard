param([switch]$Uninstall, [ValidateSet('zh', 'en')][string]$Lang)
# .\install.ps1              install (notifications follow your Windows language)
# .\install.ps1 -Lang zh     install, notifications in Chinese
# .\install.ps1 -Uninstall   remove
$ErrorActionPreference = 'Stop'
if ($Uninstall) { schtasks /delete /tn WifiGuard /f; exit $LASTEXITCODE }
$py = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $py) { Write-Error 'pythonw.exe not found. Install Python from python.org and tick "Add python.exe to PATH".' }
$script = Join-Path $PSScriptRoot 'wifiguard.py'
$langArg = if ($Lang) { " --lang $Lang" } else { '' }
# runs as the current user with normal (limited) rights; no admin needed
schtasks /create /tn WifiGuard /sc onevent /ec Microsoft-Windows-NetworkProfile/Operational `
  /mo "*[System[EventID=10000]]" /tr "`"$py`" `"$script`"$langArg" /rl LIMITED /f
if ($LASTEXITCODE) { exit $LASTEXITCODE }
# schtasks defaults to "AC power only"; laptops in class are on battery
$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
Set-ScheduledTask -TaskName WifiGuard -Settings $s | Out-Null
Write-Host "WifiGuard installed. Test it: schtasks /run /tn WifiGuard, then check wifiguard.log"

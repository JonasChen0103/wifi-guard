param([switch]$Uninstall)
if ($Uninstall) { schtasks /delete /tn WifiGuard /f; exit }
$py = (Get-Command pythonw.exe).Source
$script = Join-Path $PSScriptRoot 'wifiguard.py'
schtasks /create /tn WifiGuard /sc onevent /ec Microsoft-Windows-NetworkProfile/Operational `
  /mo "*[System[EventID=10000]]" /tr "`"$py`" `"$script`"" /f
# schtasks defaults to "AC power only"; laptops in class are on battery
$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
Set-ScheduledTask -TaskName WifiGuard -Settings $s | Out-Null

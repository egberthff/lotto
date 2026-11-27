<#
.SYNOPSIS
  Registers a Windows scheduled task that checks for new official Ultra Lotto 6/58 results
  after every scheduled draw (Tue/Fri/Sun 21:00 Philippine time) and re-runs predictions.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\register_windows_task.ps1
  powershell -ExecutionPolicy Bypass -File scripts\register_windows_task.ps1 -Unregister
#>
param(
    [int]$DelayMinutes = 60,                      # check this long after the 21:00 PHT draw
    [string]$TaskName = "OMNISCIENCE-UltraLotto-Monitor",
    [switch]$Unregister
)
$ErrorActionPreference = "Stop"
if ($Unregister) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Output "Removed task $TaskName"
    return
}
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Python venv not found at $python" }

# Convert the PHT (UTC+8, no DST) check time to this machine's local time, shifting weekdays if needed.
$pht = [DateTimeOffset]::new(2000, 1, 2, 21, 0, 0, [TimeSpan]::FromHours(8)).AddMinutes($DelayMinutes)
$local = $pht.ToLocalTime()
$shift = ($local.Date - [datetime]"2000-01-02").Days
$phtDays = @([DayOfWeek]::Tuesday, [DayOfWeek]::Friday, [DayOfWeek]::Sunday)
$days = $phtDays | ForEach-Object { [DayOfWeek](((([int]$_) + $shift) % 7 + 7) % 7) }

$action = New-ScheduledTaskAction -Execute $python -Argument "-m omniscience monitor --once" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At $local.DateTime
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 8)
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "OMNISCIENCE: fetch new official PCSO Ultra Lotto 6/58 results and re-run predictions" -Force | Out-Null
Write-Output ("Registered '{0}': {1} at {2:HH:mm} local time" -f $TaskName, ($days -join ", "), $local.DateTime)

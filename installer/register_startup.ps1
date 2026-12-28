$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'DeckPC.exe'
$logDir = Join-Path $env:APPDATA 'DeckPC'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir 'startup-registration.log'
try {
    $user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $action = New-ScheduledTaskAction -Execute $exe -Argument '--background' -WorkingDirectory $PSScriptRoot
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName 'DeckPC' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Serviço local do Deck PC v21' -Force | Out-Null
    Add-Content -Path $log -Value "[$(Get-Date -Format s)] Tarefa DeckPC registrada para $user"
} catch {
    Add-Content -Path $log -Value "[$(Get-Date -Format s)] ERRO: $($_.Exception.Message)"
    throw
}

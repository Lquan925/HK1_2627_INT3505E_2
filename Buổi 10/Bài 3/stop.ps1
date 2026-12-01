$ErrorActionPreference = 'Stop'
$statePath = Join-Path $PSScriptRoot '.runtime\processes.json'
if (-not (Test-Path -LiteralPath $statePath)) { Write-Output 'No recorded stack.'; exit 0 }
$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
foreach ($taskPid in @($state.children) + @($state.runner)) {
    $taskProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$taskPid"
    if ($taskProcess -and ($taskProcess.CommandLine.Contains($PSScriptRoot) -or $taskProcess.CommandLine.Contains('Bai3Monitoring'))) {
        Stop-Process -Id $taskPid -Force -ErrorAction SilentlyContinue
        Write-Output ('Stopped Bài 3 process ' + $taskPid)
    }
}

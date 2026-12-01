param([switch]$Verify)

$ErrorActionPreference = 'Stop'
$pythonExecutable = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExecutable)) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCommand) {
        $pythonExecutable = $pythonCommand.Source
    } else {
        # Temporary portable runtime used to validate this exercise on this PC.
        $pythonExecutable = Join-Path $env:TEMP 'flask-bai1-validation\python\python.exe'
    }
}
if (-not (Test-Path -LiteralPath $pythonExecutable)) {
    throw 'Python was not found. Install Python and the packages in requirements.txt.'
}

$scriptName = 'app.py'
$scriptArguments = @('--demo', '--http')
if ($Verify) {
    $scriptName = 'verify_curl.py'
    $scriptArguments = @()
}
$entryScript = Join-Path $PSScriptRoot $scriptName
$launcher = @'
import pathlib,runpy,sys
entry=sys.argv.pop(1)
sys.path.insert(0,str(pathlib.Path(entry).parent))
runpy.run_path(entry,run_name='__main__')
'@
& $pythonExecutable -X utf8 -B -c $launcher $entryScript @scriptArguments
exit $LASTEXITCODE

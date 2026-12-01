param([switch]$Verify, [switch]$Export)
$ErrorActionPreference = 'Stop'
$pythonExecutable = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExecutable)) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCommand) { $pythonExecutable = $pythonCommand.Source }
    else { $pythonExecutable = Join-Path $env:TEMP 'flask-bai1-validation\python\python.exe' }
}
$launcher = @'
import pathlib,runpy,sys
entry=sys.argv.pop(1)
sys.path.insert(0,str(pathlib.Path(entry).parent))
runpy.run_path(entry,run_name='__main__')
'@
$entry = 'run_stack.py'
if ($Verify) { $entry = 'verify_stack.py' }
if ($Export) { $entry = 'export_dashboard.py' }
& $pythonExecutable -X utf8 -B -c $launcher (Join-Path $PSScriptRoot $entry)
exit $LASTEXITCODE

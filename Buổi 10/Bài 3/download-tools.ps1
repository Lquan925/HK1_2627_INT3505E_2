param([string]$ToolsDir = 'D:\CodexTemp\Bai3Monitoring')
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
New-Item -ItemType Directory -Path $ToolsDir -Force | Out-Null
if (-not (Test-Path (Join-Path $ToolsDir 'prometheus-3.5.0.windows-amd64\prometheus.exe'))) {
    $archive = Join-Path $ToolsDir 'prometheus.zip'
    Invoke-WebRequest -UseBasicParsing 'https://github.com/prometheus/prometheus/releases/download/v3.5.0/prometheus-3.5.0.windows-amd64.zip' -OutFile $archive
    Expand-Archive -LiteralPath $archive -DestinationPath $ToolsDir -Force
}
if (-not (Test-Path (Join-Path $ToolsDir 'grafana-12.3.0\public\views\index.html'))) {
    $archive = Join-Path $ToolsDir 'grafana.tar.gz'
    Invoke-WebRequest -UseBasicParsing 'https://dl.grafana.com/grafana/release/12.3.0/grafana_12.3.0_19497075765_windows_amd64.tar.gz' -OutFile $archive
    tar --exclude='*.map' --exclude='*/bin/grafana-cli.exe' --exclude='*/bin/grafana-server.exe' -xzf $archive -C $ToolsDir
    if ($LASTEXITCODE -ne 0) { throw 'Grafana extraction failed' }
}
if (-not (Test-Path (Join-Path $ToolsDir 'plugins\plugin-win32-x64-unknown\plugin.json'))) {
    $archive = Join-Path $ToolsDir 'renderer.zip'
    Invoke-WebRequest -UseBasicParsing 'https://grafana.com/api/plugins/grafana-image-renderer/versions/3.12.9/download?os=windows&arch=amd64' -OutFile $archive
    Expand-Archive -LiteralPath $archive -DestinationPath (Join-Path $ToolsDir 'plugins') -Force
}
Write-Output ('Tools ready. Set BAI3_TOOLS=' + $ToolsDir + ' when using a custom path.')

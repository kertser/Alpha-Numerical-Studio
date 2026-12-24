param(
    [Parameter(Mandatory)][string]$Server,
    [Parameter(Mandatory)][string]$Checkout,
    [Parameter(Mandatory)][string]$Project,
    [switch]$Benchmark,
    [switch]$Software,
    [switch]$Browser
)
$ErrorActionPreference = 'Stop'
$Options = @()
if ($Benchmark) { $Options += '--benchmark' }
if ($Browser) { $Options += '--browser' }
if ($Software) { $Options += '--software' }
& node (Join-Path $PSScriptRoot 'web/remote.mjs') $Server $Checkout $Project @Options
exit $LASTEXITCODE

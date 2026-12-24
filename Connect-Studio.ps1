param(
    [Parameter(Mandatory)][string]$Server,
    [Parameter(Mandatory)][string]$Checkout,
    [Parameter(Mandatory)][string]$Project,
    [switch]$Benchmark,
    [switch]$Software
)
$ErrorActionPreference = 'Stop'
$Options = @()
if ($Benchmark) { $Options += '--benchmark' }
if ($Software) { $Options += '--software' }
& node (Join-Path $PSScriptRoot 'web/remote.mjs') $Server $Checkout $Project @Options
exit $LASTEXITCODE

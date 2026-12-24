$ErrorActionPreference = 'Stop'
$Host.UI.RawUI.WindowTitle = 'Alpha-Numerical Studio Remote'
$Settings = Join-Path $env:LOCALAPPDATA 'Alpha-Numerical Studio\remote.json'
do {
    try {
        $Config = Get-Content -LiteralPath $Settings -Raw -Encoding UTF8 | ConvertFrom-Json
        Write-Host 'Checking Node, OpenSSH and local settings...'
        $null = Get-Command node.exe, ssh.exe -CommandType Application
        & (Join-Path $PSScriptRoot 'Connect-Studio.ps1') -Server $Config.Server -Checkout $Config.Checkout -Project $Config.Project
        if ($LASTEXITCODE -eq 0) { exit 0 }
    } catch {
        Write-Warning $_.Exception.Message
    }
    Write-Host 'Check client dependencies, SSH host key, unlocked agent, server paths and project lock.'
    Write-Host 'Reconnecting reopens the project. It does not start a new solve.'
} while ((Read-Host 'Press R to reconnect or Enter to exit') -eq 'R')
exit 1

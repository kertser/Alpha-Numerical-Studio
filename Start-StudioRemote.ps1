$ErrorActionPreference = 'Stop'
$Shell = New-Object -ComObject WScript.Shell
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
    $Message = 'Studio could not open the remote workspace. Check Node.js, OpenSSH, the verified host key, your unlocked SSH agent and the server project lock. Retry the connection?'
} while ($Shell.Popup($Message, 0, 'Alpha-Numerical Studio Remote', 21) -eq 4)
exit 1

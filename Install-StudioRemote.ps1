[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^(?:[a-zA-Z0-9_][a-zA-Z0-9_.-]*@)?[a-zA-Z0-9][a-zA-Z0-9_.-]*$')][string]$Server,
    [Parameter(Mandatory)][ValidatePattern('^/[a-zA-Z0-9_./+ -]+$')][string]$Checkout,
    [Parameter(Mandatory)][ValidatePattern('^/[a-zA-Z0-9_./+ -]+$')][string]$Project,
    [string]$Destination = [Environment]::GetFolderPath('DesktopDirectory')
)
$ErrorActionPreference = 'Stop'
$Folder = Join-Path $env:LOCALAPPDATA 'Alpha-Numerical Studio'
$null = New-Item -ItemType Directory -Force -Path $Folder
$Settings = Join-Path $Folder 'remote.json'
@{ Server=$Server; Checkout=$Checkout; Project=$Project } | ConvertTo-Json |
    Set-Content -LiteralPath $Settings -Encoding UTF8
$Link = Join-Path $Destination 'Studio Remote.lnk'
$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($Link)
$Shortcut.TargetPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$Shortcut.Arguments = '-NoProfile -File "' + (Join-Path $PSScriptRoot 'Start-StudioRemote.ps1') + '"'
$Shortcut.WorkingDirectory = $PSScriptRoot
$Shortcut.IconLocation = (Join-Path $PSScriptRoot 'web\public\identity\studio.ico') + ',0'
$Shortcut.Description = 'Connect to Alpha-Numerical Studio over verified SSH'
$Shortcut.Save()
Write-Host "Installed $Link"
Write-Host "User settings saved in $Settings. Run this installer again to change the connection."

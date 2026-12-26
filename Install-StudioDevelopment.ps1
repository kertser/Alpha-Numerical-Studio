# Optional development-only shortcut. Preserve Studio Remote and its saved settings.
param([string]$Destination = [Environment]::GetFolderPath('DesktopDirectory'))
$ErrorActionPreference = 'Stop'
$Python = Get-Command pythonw.exe -CommandType Application -ErrorAction Stop
$Manager = Join-Path $PSScriptRoot 'tools\development.py'
$Link = Join-Path $Destination 'Studio Development.lnk'
if (Test-Path -LiteralPath $Link) {
    throw "Shortcut already exists at $Link. Choose another destination."
}
$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($Link)
$Shortcut.TargetPath = $Python.Source
$Shortcut.Arguments = '"' + $Manager + '"'
$Shortcut.WorkingDirectory = $PSScriptRoot
$Shortcut.IconLocation = (Join-Path $PSScriptRoot 'web\public\identity\studio.ico') + ',0'
$Shortcut.Description = 'Manage Alpha-Numerical Studio review projects and SSH connections'
$Shortcut.Save()
Write-Host "Installed $Link"

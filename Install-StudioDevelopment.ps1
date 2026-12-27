# Development-only shortcut. Preserve Studio Remote and its saved settings.
param([string]$Destination = [Environment]::GetFolderPath('DesktopDirectory'))
$ErrorActionPreference = 'Stop'
$Manager = Join-Path $PSScriptRoot 'tools\development.py'
$Link = Join-Path $Destination 'Alpha-Numerical Studio Manager.lnk'
if (Test-Path -LiteralPath $Link) {
    $Link = Join-Path $Destination ('Alpha-Numerical Studio Manager ' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.lnk')
    if (Test-Path -LiteralPath $Link) { throw "Shortcut already exists at $Link." }
}
# Resolve the interpreter actually selected by the Python launcher, including a per-user install.
$Probe = 'import pathlib,sys,tkinter; assert sys.version_info >= (3,10); print(pathlib.Path(sys.executable).with_name(''pythonw.exe''))'
$Launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if ($Launcher) {
    $Python = & $Launcher.Source -3 -c $Probe
} else {
    $Python = & python.exe -c $Probe
}
if ($LASTEXITCODE -ne 0 -or !$Python -or !(Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw 'Install Python 3.10+ with Tcl/Tk and pythonw.exe, then rerun the installer.'
}
$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($Link)
$Shortcut.TargetPath = $Python
$Shortcut.Arguments = '"' + $Manager + '"'
$Shortcut.WorkingDirectory = $PSScriptRoot
$Shortcut.IconLocation = (Join-Path $PSScriptRoot 'web\public\identity\studio.ico') + ',0'
$Shortcut.Description = 'Manage Alpha-Numerical Studio review projects and SSH connections'
$Shortcut.Save()
Write-Host "Installed $Link using $Python"

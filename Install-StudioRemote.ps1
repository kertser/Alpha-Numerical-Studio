[CmdletBinding(DefaultParameterSetName='Configure')]
param(
    [Parameter(Mandatory, ParameterSetName='Configure')][ValidatePattern('^(?:[a-zA-Z0-9_][a-zA-Z0-9_.-]*@)?[a-zA-Z0-9][a-zA-Z0-9_.-]*$')][string]$Server,
    [Parameter(Mandatory, ParameterSetName='Configure')][ValidatePattern('^/[a-zA-Z0-9_./+ -]+$')][string]$Checkout,
    [Parameter(Mandatory, ParameterSetName='Configure')][ValidatePattern('^/[a-zA-Z0-9_./+ -]+$')][string]$Project,
    [Parameter(Mandatory, ParameterSetName='Repair')][switch]$ReuseSettings,
    [string]$Destination = [Environment]::GetFolderPath('DesktopDirectory')
)
$ErrorActionPreference = 'Stop'
# Keep a running PowerShell 7 installation even when it is absent from PATH.
$Target = Join-Path $PSHOME 'pwsh.exe'
if ($PSVersionTable.PSVersion.Major -lt 7 -or !(Test-Path -LiteralPath $Target -PathType Leaf)) {
    $Target = Join-Path $env:ProgramFiles 'PowerShell\7\pwsh.exe'
    if (!(Test-Path -LiteralPath $Target -PathType Leaf)) {
        $Target = Get-Command pwsh.exe -CommandType Application -ErrorAction SilentlyContinue |
            Select-Object -First 1 -ExpandProperty Path
    }
}
if (!$Target) {
    $Target = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    if (!(Test-Path -LiteralPath $Target -PathType Leaf)) {
        throw 'No PowerShell executable found. Run this installer from an installed PowerShell 7 session.'
    }
    Write-Warning 'PowerShell 7 not found. Using Windows PowerShell with its normal script policy.'
}
$Folder = Join-Path $env:LOCALAPPDATA 'Alpha-Numerical Studio'
$Settings = Join-Path $Folder 'remote.json'
if ($PSCmdlet.ParameterSetName -eq 'Repair') {
    if (!(Test-Path -LiteralPath $Settings -PathType Leaf)) {
        throw 'No saved Studio connection. Run the installer without -ReuseSettings to configure one.'
    }
} else {
    $null = New-Item -ItemType Directory -Force -Path $Folder
    @{ Server=$Server; Checkout=$Checkout; Project=$Project } | ConvertTo-Json |
        Set-Content -LiteralPath $Settings -Encoding UTF8
}
$Link = Join-Path $Destination 'Studio Remote.lnk'
$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($Link)
$Shortcut.TargetPath = $Target
$Shortcut.WindowStyle = 7
$Shortcut.Arguments = '-NoProfile -WindowStyle Hidden -File "' + (Join-Path $PSScriptRoot 'Start-StudioRemote.ps1') + '"'
$Shortcut.WorkingDirectory = $PSScriptRoot
$Shortcut.IconLocation = (Join-Path $PSScriptRoot 'web\public\identity\studio.ico') + ',0'
$Shortcut.Description = 'Connect to Alpha-Numerical Studio over verified SSH'
$Shortcut.Save()
Write-Host "Installed $Link using $Target"
Write-Host "Connection settings in $Settings. Use -ReuseSettings to repair only the shortcut."

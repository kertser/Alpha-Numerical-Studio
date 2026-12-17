Unicode true
RequestExecutionLevel user
SetCompressor /SOLID lzma
Name "Alpha-Numerical Studio"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\Alpha-Numerical Studio"
Icon "${ICON}"
UninstallIcon "${ICON}"
VIProductVersion "0.1.0.0"
VIAddVersionKey "ProductName" "Alpha-Numerical Studio"
VIAddVersionKey "FileDescription" "Alpha-Numerical Studio Setup"
VIAddVersionKey "ProductVersion" "0.1.0-dev"

!include "MUI2.nsh"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\AlphaNumericalStudio"
!define MUI_ABORTWARN
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${LICENSEFILE}"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  SetShellVarContext current
  ; Keep the target fixed for application files and per-user uninstall registration.
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\Alpha-Numerical Studio"
  IfFileExists "$INSTDIR\app\AlphaNumericalStudio.exe" 0 ready
  IfFileExists "$INSTDIR\alpha-package.marker" ready
  Abort "The installation directory contains an unmanaged application."
  ready:
FunctionEnd

Section "Alpha-Numerical Studio" Main
  SectionIn RO
  !include "${INCLUDES}\install-files.nsh"
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  FileOpen $0 "$INSTDIR\alpha-package.marker" w
  FileWrite $0 "Alpha-Numerical Studio"
  FileClose $0
  CreateDirectory "$SMPROGRAMS\Alpha-Numerical Studio"
  CreateShortCut "$SMPROGRAMS\Alpha-Numerical Studio\Alpha-Numerical Studio.lnk" "$INSTDIR\app\AlphaNumericalStudio.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "Alpha-Numerical Studio"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "0.1.0-dev"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
SectionEnd

Section /o "Desktop shortcut"
  CreateShortCut "$DESKTOP\Alpha-Numerical Studio.lnk" "$INSTDIR\app\AlphaNumericalStudio.exe"
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  ; Delete only the shipped file inventory. Leave user-added files even inside the app folder.
  !include "${INCLUDES}\uninstall-files.nsh"
  Delete "$SMPROGRAMS\Alpha-Numerical Studio\Alpha-Numerical Studio.lnk"
  RMDir "$SMPROGRAMS\Alpha-Numerical Studio"
  Delete "$DESKTOP\Alpha-Numerical Studio.lnk"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  Delete "$INSTDIR\alpha-package.marker"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd

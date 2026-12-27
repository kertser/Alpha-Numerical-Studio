; Review-only sibling to windows.nsi. Separate install, links and uninstall key.
Unicode true
RequestExecutionLevel user
SetCompress off
SetDatablockOptimize off
Name "Alpha-Numerical Studio Manager (Review)"
OutFile "${OUTPUT}"
Icon "${PAYLOAD}/web/public/identity/studio.ico"
!include "MUI2.nsh"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ANSManager-${VERSION}"
!define LINK "Studio Manager (Review ${VERSION}).lnk"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\ANSManager-${VERSION}"
  IfFileExists "$INSTDIR\*.*" conflict
  IfFileExists "$SMPROGRAMS\${LINK}" conflict
  IfFileExists "$DESKTOP\${LINK}" conflict
  SetOutPath "$INSTDIR"
  InitPluginsDir
  File /oname=$PLUGINSDIR\runtime.zip "${PAYLOAD}/../runtime.zip"
  nsExec::ExecToLog '"$WINDIR\Sysnative\tar.exe" -xf "$PLUGINSDIR\runtime.zip" -C "$INSTDIR"'
  Pop $0
  StrCmp $0 0 extracted
  MessageBox MB_OK "Could not extract private runtimes. This x64 installer requires Windows 10 1803 or later with Windows tar."
  Abort
  extracted:
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\${LINK}" "$INSTDIR\python\pythonw.exe" '-I -B "$INSTDIR\tools\start_manager.py"' "$INSTDIR\web\public\identity\studio.ico"
  CreateShortcut "$DESKTOP\${LINK}" "$INSTDIR\python\pythonw.exe" '-I -B "$INSTDIR\tools\start_manager.py"' "$INSTDIR\web\public\identity\studio.ico"
  WriteRegStr HKCU "${KEY}" "DisplayName" "Studio Manager (Review ${VERSION})"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  Goto done
  conflict:
  MessageBox MB_OK "This candidate or shortcut already exists. Existing files were preserved."
  Abort
  done:
SectionEnd
Section "Uninstall"
  StrCmp $INSTDIR "$LOCALAPPDATA\Programs\ANSManager-${VERSION}" +2
  Abort
  Delete "$SMPROGRAMS\${LINK}"
  Delete "$DESKTOP\${LINK}"
  !include "${REMOVE}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${KEY}"
SectionEnd

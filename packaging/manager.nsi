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
!define LINK "Studio Manager (Review).lnk"
!define APPROOT "$LOCALAPPDATA\Programs\ANSManager-Review"
!define ACTIVE "Software\AlphaNumericalStudio\ReviewManager"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section
  StrCpy $INSTDIR "${APPROOT}\slots\${VERSION}"
  IfFileExists "$INSTDIR\*.*" conflict
  StrCpy $2 "${APPROOT}\slots\.stage-${VERSION}"
  IfFileExists "$2\*.*" conflict
  SetOutPath "$2"
  InitPluginsDir
  File /oname=$PLUGINSDIR\runtime.zip "${PAYLOAD}/../runtime.zip"
  nsExec::ExecToLog '"$WINDIR\Sysnative\tar.exe" -xf "$PLUGINSDIR\runtime.zip" -C "$2"'
  Pop $0
  StrCmp $0 0 extracted
  Goto failed

  extracted:
  nsExec::ExecToLog '"$2\python\python.exe" -I -B -c "import tkinter"'
  Pop $0
  StrCmp $0 0 healthy failed

  healthy:
  SetOutPath "${APPROOT}"
  ClearErrors
  Rename "$2" "$INSTDIR"
  IfErrors failed
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  ReadRegStr $1 HKCU "${ACTIVE}" "Current"
  StrCmp $1 "" +2
  WriteRegStr HKCU "${ACTIVE}" "Previous" "$1"
  WriteRegStr HKCU "${ACTIVE}" "Current" "$INSTDIR"
  CreateShortcut "$SMPROGRAMS\${LINK}" "$INSTDIR\python\pythonw.exe" '-I -B "$INSTDIR\tools\start_manager.py"' "$INSTDIR\web\public\identity\studio.ico"
  CreateShortcut "$DESKTOP\${LINK}" "$INSTDIR\python\pythonw.exe" '-I -B "$INSTDIR\tools\start_manager.py"' "$INSTDIR\web\public\identity\studio.ico"
  WriteRegStr HKCU "${KEY}" "DisplayName" "Studio Manager (Review ${VERSION})"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  Goto done
  conflict:
  MessageBox MB_OK "This version has an existing slot. Its files and the current shortcut were preserved."
  Abort
  failed:
  MessageBox MB_OK "The review client could not be prepared. The current shortcut is still available. Check the installer log."
  Abort
  done:
SectionEnd
Section "Uninstall"
  StrCmp $INSTDIR "${APPROOT}\slots\${VERSION}" +2
  Abort
  ReadRegStr $0 HKCU "${ACTIVE}" "Current"
  StrCmp $0 $INSTDIR 0 removeSlot
  Delete "$SMPROGRAMS\${LINK}"
  Delete "$DESKTOP\${LINK}"
  DeleteRegValue HKCU "${ACTIVE}" "Current"
  removeSlot:
  !include "${REMOVE}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${KEY}"
SectionEnd

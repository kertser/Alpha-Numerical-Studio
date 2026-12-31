; Review-only sibling to windows.nsi. Separate install, links and uninstall key.
Unicode true
RequestExecutionLevel user
SetCompress off
SetDatablockOptimize off
Name "Alpha-Numerical Studio Manager (Review)"
OutFile "${OUTPUT}"
!define MUI_ICON "${PAYLOAD}/studio/identity/studio.ico"
!define MUI_UNICON "${MUI_ICON}"
!include "MUI2.nsh"
!include "FileFunc.nsh"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ANSManager-${VERSION}"
!define LINK "Studio Manager (Review).lnk"
!define APPROOT "$LOCALAPPDATA\Programs\ANSManager-Review"
!define ACTIVE "Software\AlphaNumericalStudio\ReviewManager"
!insertmacro MUI_PAGE_WELCOME
!include "nsDialogs.nsh"
Page custom maintenance chooseMode
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\python\pythonw.exe"
!define MUI_FINISHPAGE_RUN_PARAMETERS '-I -B $\"$INSTDIR\tools\start_manager.py$\" --installed'
!define MUI_FINISHPAGE_RUN_TEXT "Open this version of Studio Manager"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Var Repair
Var Backup
Var Mode

; Silent runs skip the custom page. Reuse a verified intact copy unless
; the caller explicitly selected a fresh installation.
Function .onInit
  IfSilent 0 interactive
  StrCpy $Mode "repair"
  ${GetParameters} $0
  ClearErrors
  ${GetOptionsS} $0 "/REINSTALL" $1
  IfErrors interactive
  StrCmp $1 "" 0 interactive
  StrCpy $Mode "reinstall"
  interactive:
  ClearErrors
FunctionEnd

Function maintenance
  StrCpy $INSTDIR "${APPROOT}\slots\${VERSION}"
  StrCpy $Mode "install"
  IfFileExists "$INSTDIR\*.*" +2
  Abort
  !insertmacro MUI_HEADER_TEXT "Maintain Studio Manager" "Close Studio Manager and its Workbench windows before continuing."
  nsDialogs::Create 1018
  Pop $0
  ${NSD_CreateRadioButton} 0 8u 100% 14u "Repair"
  Pop $Repair
  ${NSD_Check} $Repair
  ${NSD_CreateLabel} 12u 25u 94% 26u "Verify the installed files and restore missing or damaged components and shortcuts."
  Pop $0
  ${NSD_CreateRadioButton} 0 58u 100% 14u "Reinstall"
  Pop $0
  ${NSD_CreateLabel} 12u 75u 94% 26u "Replace this version with a fresh copy. The replaced folder stays in the installation directory for recovery."
  Pop $0
  ${NSD_CreateLabel} 0 116u 100% 24u "Both options preserve connections, projects, settings and other versions."
  Pop $0
  nsDialogs::Show
FunctionEnd

Function chooseMode
  ${NSD_GetState} $Repair $0
  StrCpy $Mode "reinstall"
  StrCmp $0 ${BST_CHECKED} 0 +2
  StrCpy $Mode "repair"
FunctionEnd

!macro CheckDirectory Path
  System::Call 'kernel32::GetFileAttributesW(w "${Path}") i.r0'
  IntCmp $0 -1 failed
  IntOp $0 $0 & 0x410
  IntCmp $0 0x10 +2
  Goto failed
!macroend

Section
  StrCpy $INSTDIR "${APPROOT}\slots\${VERSION}"
  System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Local\ANSManagerReviewSetup") p.r9 ?e'
  Pop $0
  StrCmp $9 0 failed
  StrCmp $0 183 failed
  CreateDirectory "${APPROOT}"
  !insertmacro CheckDirectory "${APPROOT}"
  CreateDirectory "${APPROOT}\slots"
  !insertmacro CheckDirectory "${APPROOT}\slots"
  ; Never reuse or recursively remove an interrupted or redirected stage.
  ClearErrors
  GetTempFileName $3 "${APPROOT}\slots"
  IfErrors failed
  StrCpy $2 "$3.stage"
  StrCpy $Backup "$3.previous-${VERSION}"
  Delete "$3"
  System::Call 'kernel32::CreateDirectoryW(w r2, p 0) i.r0'
  StrCmp $0 0 failed
  SetOutPath "$2"
  InitPluginsDir
  File /oname=$PLUGINSDIR\runtime.zip "${PAYLOAD}/../runtime.zip"
  File /oname=$PLUGINSDIR\verify.py "../tools/verify_manager_slot.py"
  nsExec::ExecToLog '"$WINDIR\Sysnative\tar.exe" -xf "$PLUGINSDIR\runtime.zip" -C "$2"'
  Pop $0
  StrCmp $0 0 +2
  Goto failed
  nsExec::ExecToLog '"$2\python\python.exe" -I -B "$2\tools\start_manager.py" --verify-update-slot'
  Pop $0
  StrCmp $0 0 +2
  Goto failed
  SetOutPath "${APPROOT}"
  IfFileExists "$INSTDIR\*.*" 0 promote
  !insertmacro CheckDirectory "$INSTDIR"
  StrCmp $Mode "reinstall" replace
  StrCmp $Mode "repair" 0 failed
  nsExec::ExecToLog '"$2\python\python.exe" -I -B "$PLUGINSDIR\verify.py" "$2" "$INSTDIR"'
  Pop $0
  StrCmp $0 0 intact
  replace:
  ClearErrors
  Rename "$INSTDIR" "$Backup"
  IfErrors failed
  DetailPrint "Previous files retained in $Backup"
  promote:
  ClearErrors
  Rename "$2" "$INSTDIR"
  IfErrors restore register
  restore:
  IfFileExists "$Backup\*.*" 0 failed
  Rename "$Backup" "$INSTDIR"
  Goto failed
  intact:
  RMDir /r "$2"
  register:
  SetOutPath "$INSTDIR"
  ClearErrors
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  IfErrors registrationFailed
  ReadRegStr $1 HKCU "${ACTIVE}" "Current"
  StrCmp $1 "" +3
  StrCmp $1 "$INSTDIR" +2
  WriteRegStr HKCU "${ACTIVE}" "Previous" "$1"
  ClearErrors
  WriteRegStr HKCU "${ACTIVE}" "Current" "$INSTDIR"
  CreateShortcut "$SMPROGRAMS\${LINK}" "$INSTDIR\python\pythonw.exe" '-I -B "$INSTDIR\tools\start_manager.py"' "$INSTDIR\studio\identity\studio.ico"
  CreateShortcut "$DESKTOP\${LINK}" "$INSTDIR\python\pythonw.exe" '-I -B "$INSTDIR\tools\start_manager.py"' "$INSTDIR\studio\identity\studio.ico"
  WriteRegStr HKCU "${KEY}" "DisplayName" "Studio Manager (Review ${VERSION})"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\studio\identity\studio.ico,0"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  IfErrors registrationFailed done
  registrationFailed:
  MessageBox MB_OK "The files are installed. Close Studio Manager and run Repair to restore registration and shortcuts." /SD IDOK
  Abort
  failed:
  MessageBox MB_OK "Setup could not prepare or switch the Manager files. Close Studio Manager, check permissions and free space, then retry. See the installer log for recovery paths." /SD IDOK
  Abort
  done:
SectionEnd
; Check every directory in the removal list before deleting even one file.
; A missing directory is harmless. Never descend into a junction.
!macro CheckRemovalDirectory Path
  System::Call 'kernel32::GetFileAttributesW(w "${Path}") i.r0 ?e'
  Pop $1
  ${If} $0 == -1
    StrCmp $1 2 +3
    StrCmp $1 3 +2
    Goto unsafeRemoval
  ${Else}
    IntOp $0 $0 & 0x410
    IntCmp $0 0x10 +2
    Goto unsafeRemoval
  ${EndIf}
!macroend

Section "Uninstall"
  StrCmp $INSTDIR "${APPROOT}\slots\${VERSION}" +2
  Abort
  System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Local\ANSManagerReviewSetup") p.r9 ?e'
  Pop $0
  StrCmp $9 0 unsafeRemoval
  StrCmp $0 183 unsafeRemoval
  !insertmacro CheckRemovalDirectory "${APPROOT}"
  !insertmacro CheckRemovalDirectory "${APPROOT}\slots"
  !insertmacro CheckRemovalDirectory "$INSTDIR"
  !define CHECK_ONLY
  !include "${REMOVE}"
  !undef CHECK_ONLY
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
  Goto removed
  unsafeRemoval:
  MessageBox MB_OK "Close other installers and verify the installation folders before uninstalling. No files were removed." /SD IDOK
  Abort
  removed:
SectionEnd

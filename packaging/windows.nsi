Unicode true
RequestExecutionLevel user
SetCompressor /SOLID lzma
Name "Alpha-Numerical Studio"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\Alpha-Numerical Studio"
!define MUI_ICON "${ICON}"
!define MUI_UNICON "${ICON}"
VIProductVersion "${PRODUCT_VERSION}"
VIAddVersionKey "ProductName" "Alpha-Numerical Studio"
VIAddVersionKey "FileDescription" "Alpha-Numerical Studio Setup"
VIAddVersionKey "ProductVersion" "${APP_VERSION}"
VIAddVersionKey "FileVersion" "${APP_VERSION}"

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!include "Sections.nsh"
!define INSTALL_ROOT "$LOCALAPPDATA\Programs\Alpha-Numerical Studio"
!define INSTALL_MARKER "$INSTDIR\alpha-package.marker"
!define INSTALL_ID "Alpha-Numerical Studio"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\AlphaNumericalStudio"
!define MENU_SHORTCUT "$SMPROGRAMS\Alpha-Numerical Studio.lnk"
!define DESKTOP_SHORTCUT "$DESKTOP\Alpha-Numerical Studio.lnk"
!define MENU_PROOF "$INSTDIR\alpha-start-menu-shortcut.lnk"
!define DESKTOP_PROOF "$INSTDIR\alpha-desktop-shortcut.lnk"
!define MUI_ABORTWARN
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${LICENSEFILE}"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!macro ReadInstallMarker result
  StrCpy ${result} ""
  ClearErrors
  FileOpen $0 "${INSTALL_MARKER}" r
  ${IfNot} ${Errors}
    FileRead $0 ${result}
    FileClose $0
  ${EndIf}
!macroend

!macro RejectRedirectedDirectory path
  System::Call 'kernel32::GetFileAttributesW(w "${path}") i.r0'
  ${If} $0 != -1
    IntOp $0 $0 & 0x400
    ${If} $0 != 0
      Abort "The application installation path is redirected."
    ${EndIf}
  ${EndIf}
!macroend

!macro CreateOwnedShortcut shortcut proof
  ; Never rewrite an existing shortcut. Keep a byte-for-byte ownership record
  ; only for a shortcut we successfully publish into a vacant path.
  ${IfNot} ${FileExists} "${shortcut}"
    InitPluginsDir
    ClearErrors
    CreateShortCut "$PLUGINSDIR\studio.lnk" "$INSTDIR\app\AlphaNumericalStudio.exe"
    ${IfNot} ${Errors}
      System::Call 'kernel32::CopyFileW(w "$PLUGINSDIR\studio.lnk", w "${proof}", i 0) i.r0'
      ${If} $0 != 0
        System::Call 'kernel32::CopyFileW(w "$PLUGINSDIR\studio.lnk", w "${shortcut}", i 1) i.r0'
        ${If} $0 == 0
          Delete "${proof}"
        ${EndIf}
      ${EndIf}
    ${EndIf}
    Delete "$PLUGINSDIR\studio.lnk"
  ${EndIf}
!macroend

!macro RemoveOwnedShortcut shortcut proof
  Push "${shortcut}"
  Push "${proof}"
  Call un.ShortcutMatchesProof
  Pop $0
  ${If} $0 == 1
    Delete "${shortcut}"
  ${EndIf}
  Delete "${proof}"
!macroend

Function un.ShortcutMatchesProof
  Pop $1 ; retained original bytes
  Pop $0 ; current shortcut bytes
  Push 0
  ClearErrors
  FileOpen $5 $0 r
  IfErrors done
  ClearErrors
  FileOpen $6 $1 r
  IfErrors close_shortcut
  ClearErrors
  FileSeek $5 0 END $2
  IfErrors close_both
  FileSeek $6 0 END $3
  IfErrors close_both
  IntCmp $2 0 close_both close_both
  StrCmp $2 $3 0 close_both
  FileSeek $5 0 SET
  FileSeek $6 0 SET
  IfErrors close_both
  compare:
    FileReadByte $5 $3
    IfErrors close_both
    FileReadByte $6 $4
    IfErrors close_both
    StrCmp $3 $4 0 close_both
    IntOp $2 $2 - 1
    IntCmp $2 0 match close_both compare
  match:
    Pop $2
    Push 1
  close_both:
    FileClose $6
  close_shortcut:
    FileClose $5
  done:
FunctionEnd

Section "Alpha-Numerical Studio" Main
  SectionIn RO
  !include "${INCLUDES}\install-files.nsh"
  SetOutPath "$INSTDIR"
  FileOpen $0 "${INSTALL_MARKER}" w
  FileWrite $0 "${INSTALL_ID}"
  FileClose $0
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  !insertmacro CreateOwnedShortcut "${MENU_SHORTCUT}" "${MENU_PROOF}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "Alpha-Numerical Studio"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\app\AlphaNumericalStudio.exe,0"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
SectionEnd

Section /o "Desktop shortcut" DesktopShortcut
  !insertmacro CreateOwnedShortcut "${DESKTOP_SHORTCUT}" "${DESKTOP_PROOF}"
SectionEnd

Function .onInit
  SetShellVarContext current
  StrCpy $INSTDIR "${INSTALL_ROOT}"
  !insertmacro RejectRedirectedDirectory "$INSTDIR"
  !insertmacro RejectRedirectedDirectory "$INSTDIR\app"
  !insertmacro ReadInstallMarker $2
  ${If} $2 != "${INSTALL_ID}"
    ${If} ${FileExists} "$INSTDIR\app"
    ${OrIf} ${FileExists} "${INSTALL_MARKER}"
    ${OrIf} ${FileExists} "$INSTDIR\Uninstall.exe"
    ${OrIf} ${FileExists} "${MENU_PROOF}"
    ${OrIf} ${FileExists} "${DESKTOP_PROOF}"
      Abort "The installation directory contains unmanaged application files."
    ${EndIf}
  ${EndIf}
  ReadRegStr $0 HKCU "${UNINSTALL_KEY}" "InstallLocation"
  EnumRegValue $1 HKCU "${UNINSTALL_KEY}" 0
  ${If} $0 != ""
  ${OrIf} $1 != ""
    ${If} $0 != "$INSTDIR"
    ${OrIf} $2 != "${INSTALL_ID}"
      Abort "The application registration belongs to another installation."
    ${EndIf}
    ReadRegStr $0 HKCU "${UNINSTALL_KEY}" "UninstallString"
    ${If} $0 != '"$INSTDIR\Uninstall.exe"'
      Abort "The application registration belongs to another installation."
    ${EndIf}
  ${EndIf}
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/DESKTOPSHORTCUT" $1
  ${IfNot} ${Errors}
    !insertmacro SelectSection ${DesktopShortcut}
  ${EndIf}
FunctionEnd

Function un.onInit
  SetShellVarContext current
  ${If} $INSTDIR != "${INSTALL_ROOT}"
    Abort "The uninstaller is outside the application installation directory."
  ${EndIf}
  !insertmacro RejectRedirectedDirectory "$INSTDIR"
  !insertmacro RejectRedirectedDirectory "$INSTDIR\app"
  !insertmacro ReadInstallMarker $2
  ${If} $2 != "${INSTALL_ID}"
    Abort "The uninstaller could not verify the application installation."
  ${EndIf}
FunctionEnd

Section "Uninstall"
  ; Delete only the shipped file inventory. Leave user-added files even inside the app folder.
  !include "${INCLUDES}\uninstall-files.nsh"
  !insertmacro RemoveOwnedShortcut "${MENU_SHORTCUT}" "${MENU_PROOF}"
  !insertmacro RemoveOwnedShortcut "${DESKTOP_SHORTCUT}" "${DESKTOP_PROOF}"
  ReadRegStr $0 HKCU "${UNINSTALL_KEY}" "InstallLocation"
  ReadRegStr $1 HKCU "${UNINSTALL_KEY}" "UninstallString"
  ${If} $0 == "$INSTDIR"
  ${AndIf} $1 == '"$INSTDIR\Uninstall.exe"'
    DeleteRegKey HKCU "${UNINSTALL_KEY}"
  ${EndIf}
  Delete "${INSTALL_MARKER}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd

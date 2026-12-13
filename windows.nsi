Unicode true
Target amd64-unicode
!include "MUI2.nsh"
Name "Artemis II - Orion"
OutFile "Artemis-II-Windows-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\Artemis-II-Orion"
RequestExecutionLevel user
SetCompressor /SOLID lzma
Icon "orion.ico"
UninstallIcon "orion.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_FUNCTION "StartGame"
!define MUI_FINISHPAGE_RUN_TEXT "Uruchom grę Artemis II"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Polish"
!define REG "Software\Microsoft\Windows\CurrentVersion\Uninstall\Artemis-II-Orion"
Function StartGame
    Exec '"$INSTDIR\game\pythonw.exe" -B "$INSTDIR\game\gra\start.py"'
FunctionEnd
Section "Artemis II"
    SetShellVarContext current
    SetOutPath "$INSTDIR\game"
    File /r "windows\*"
    File "orion.ico"
    CreateShortcut "$DESKTOP\Artemis II.lnk" "$INSTDIR\game\pythonw.exe" '-B "$INSTDIR\game\gra\start.py"' "$INSTDIR\game\orion.ico"
    CreateShortcut "$SMPROGRAMS\Artemis II.lnk" "$INSTDIR\game\pythonw.exe" '-B "$INSTDIR\game\gra\start.py"' "$INSTDIR\game\orion.ico"
    WriteUninstaller "$INSTDIR\Odinstaluj.exe"
    WriteRegStr HKCU "${REG}" "DisplayName" "Artemis II - Orion"
    WriteRegStr HKCU "${REG}" "DisplayVersion" "1.0.0"
    WriteRegStr HKCU "${REG}" "DisplayIcon" "$INSTDIR\game\orion.ico"
    WriteRegStr HKCU "${REG}" "UninstallString" '"$INSTDIR\Odinstaluj.exe"'
SectionEnd
Section "Uninstall"
    SetShellVarContext current
    Delete "$SMPROGRAMS\Artemis II.lnk"
    Delete "$DESKTOP\Artemis II.lnk"
    DeleteRegKey HKCU "${REG}"
    !include "odinstaluj.nsh"
    Delete "$INSTDIR\game\orion.ico"
    RMDir "$INSTDIR\game"
    Delete "$INSTDIR\Odinstaluj.exe"
    RMDir "$INSTDIR"
SectionEnd

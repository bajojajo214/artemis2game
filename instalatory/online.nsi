Unicode true
Target amd64-unicode
!include "MUI2.nsh"
!include "LogicLib.nsh"
Name "Artemis II • Orion"
OutFile "Artemis-II-Windows-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\Artemis-II-Orion"
RequestExecutionLevel user
Icon "orion.ico"
SetCompressor /SOLID lzma
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Artemis II • Orion  ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "Instalator pobierze grę z GitHuba (około ${MIB} MB), sprawdzi sumę SHA-256 i doda skróty w menu Start oraz na pulpicie.$\r$\n$\r$\nZamknij grę przed aktualizacją. Po instalacji możesz grać bez połączenia z internetem."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_FUNCTION "StartGame"
!define MUI_FINISHPAGE_RUN_TEXT "Uruchom grę Artemis II"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_LANGUAGE "Polish"

Function StartGame
    SetOutPath "$INSTDIR\game"
    Exec '"$INSTDIR\game\pythonw.exe" -B "$INSTDIR\game\gra\start.py"'
FunctionEnd

Section "Artemis II"
    InitPluginsDir
    SetOutPath "$PLUGINSDIR"
    File "pobierz.exe"
    DetailPrint "Pobieranie gry z GitHuba i sprawdzanie SHA-256 (około ${MIB} MB)…"
    ClearErrors
    ExecWait '"$PLUGINSDIR\pobierz.exe"' $0
    ${If} ${Errors}
        StrCpy $0 2
    ${EndIf}
    ${If} $0 != 0
        ${If} $0 == 3
            StrCpy $1 "Pobrany pakiet ma nieprawidłową sumę SHA-256 lub rozmiar. Instalacja przerwana."
        ${ElseIf} $0 == 2
            StrCpy $1 "Nie udało się zapisać lub sprawdzić pliku. Sprawdź wolne miejsce i dostęp do katalogu tymczasowego."
        ${Else}
            StrCpy $1 "Nie udało się pobrać gry z GitHuba. Sprawdź połączenie z internetem i spróbuj ponownie."
        ${EndIf}
        MessageBox MB_OK|MB_ICONSTOP "$1" /SD IDOK
        SetErrorLevel $0
        Abort
    ${EndIf}
    DetailPrint "Instalowanie gry…"
    ClearErrors
    ExecWait '"$PLUGINSDIR\pakiet.exe" /S' $0
    ${If} ${Errors}
    ${OrIf} $0 != 0
    ${OrIfNot} ${FileExists} "$INSTDIR\game\gra\start.py"
        MessageBox MB_OK|MB_ICONSTOP "Instalacja gry nie powiodła się. Zamknij grę i sprawdź wolne miejsce na dysku." /SD IDOK
        SetErrorLevel 4
        Abort
    ${EndIf}
    SetOutPath "$INSTDIR"
SectionEnd

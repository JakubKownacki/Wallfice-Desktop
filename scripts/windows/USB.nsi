Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!ifdef RELEASE_WIZARD
Name "Wallfice 1.0 • zestaw offline"
!else
Name "Wallfice 1.0 • zestaw offline • bez podpisu cyfrowego"
!endif
OutFile "${OUT}/Wallfice-3.0.0-USB.exe"
!ifdef RELEASE_WIZARD
InstallDir "$PROFILE\Downloads\Wallfice-3.0.0-USB"
!else
InstallDir "$PROFILE\Downloads\Wallfice-3.0.0.11-USB"
!endif
BrandingText "Wallfice   /   Windows x64"
SetCompressor zlib
ShowInstDetails show
VIProductVersion "3.0.0.11"
VIAddVersionKey "ProductVersion" "3.0.0.11"
VIAddVersionKey "ProductName" "Wallfice"
VIAddVersionKey "FileDescription" "Pobierz pełny zestaw offline Wallfice"
VIAddVersionKey "FileVersion" "3.0.0.11"
VIAddVersionKey "LegalCopyright" "Wallfice contributors"
!define MUI_ICON "${WEB}/src/wallfice/resources/wallfice.ico"
!ifdef RELEASE_WIZARD
!define MUI_DIRECTORYPAGE_TEXT_TOP "Wybierz folder z 5 GB wolnego miejsca. Pobiorę instalator i 9 części modeli AI i mowy. Sprawdzę sumy SHA-256. Aby wznowić pobieranie, wybierz ten sam folder."
!else
!define MUI_DIRECTORYPAGE_TEXT_TOP "Wybierz folder z 5 GB wolnego miejsca i plikiem Wallfice-Instaluj.exe z pobranego archiwum USB. Pobiorę z GitHuba brakujące części AI i mowy (razem z instalatorem 10 plików). Sprawdzę sumy SHA-256. Jeśli wracasz po przerwie, wybierz ten sam folder."
!endif
!define MUI_DIRECTORYPAGE_TEXT_DESTINATION "Folder zestawu offline"
!define MUI_PAGE_HEADER_TEXT "Pobierz pełną wersję offline"
!define MUI_PAGE_HEADER_SUBTEXT "Po pobraniu przenieś cały folder na komputer bez internetu."
!insertmacro MUI_PAGE_DIRECTORY
!define MUI_PAGE_HEADER_TEXT "Zestaw offline"
!define MUI_PAGE_HEADER_SUBTEXT "Pobieranie i sprawdzanie plików"
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TITLE "Zestaw offline jest gotowy"
!define MUI_FINISHPAGE_TEXT "Na komputerze docelowym otwórz folder z 10 plikami. Uruchom tylko Wallfice-Instaluj.exe. Przygotuj 7 GB wolnego miejsca na instalację.$\r$\n$\r$\n$INSTDIR"
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Otwórz folder"
!define MUI_FINISHPAGE_RUN_FUNCTION OpenFolder
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_LANGUAGE "Polish"
InstallButtonText "Pobierz"
Function OpenFolder
  ExecShell "open" "$INSTDIR"
FunctionEnd
Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_OK "Wymagany jest Windows 10 lub nowszy x64." /SD IDOK
    SetErrorLevel 1
    Abort
  ${EndIf}
FunctionEnd
Section
  InitPluginsDir
  SetOutPath "$PLUGINSDIR\runtime"
  File "${WEB}/runtime/*.*"
  SetOutPath "$PLUGINSDIR"
  File "${ROOT}/scripts/windows/components.py"
  File "${ROOT}/scripts/windows/download_usb.py"
  File "${ROOT}/releases/usb-3.0.0.json"
  File "${ROOT}/LICENSE"
  nsExec::ExecToLog '"$PLUGINSDIR\runtime\python.exe" -I -B -X utf8 -u "$PLUGINSDIR\download_usb.py" "$INSTDIR\."'
  Pop $0
  ${If} $0 != 0
    MessageBox MB_OK|MB_ICONEXCLAMATION "Nie udało się potwierdzić kompletu. Sprawdź połączenie i wolne miejsce. Uruchom ponownie i wybierz ten sam folder. Plik z błędną sumą przenieś poza folder. Zachowaj zgodne części." /SD IDOK
    SetErrorLevel 1
    Abort
  ${EndIf}
SectionEnd

Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!define VERSION "3.0.0"
!define BASE "$LOCALAPPDATA\Programs\Wallfice"
!define REMOVEKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wallfice-${VERSION}"
Name "Wallfice"
OutFile "${OUTPUT}"
InstallDir "${BASE}\${VERSION}"
; Keep files independently decompressible for the 7-Zip verification gate.
SetCompressor zlib
ShowInstDetails show
BrandingText "Wallfice ${VERSION} • wersja testowa"
VIProductVersion "3.0.0.0"
VIAddVersionKey "ProductName" "Wallfice"
VIAddVersionKey "ProductVersion" "${VERSION}.0"
VIAddVersionKey "FileDescription" "Instalator Wallfice dla Windows x64"
VIAddVersionKey "FileVersion" "${VERSION}.0"
VIAddVersionKey "LegalCopyright" "Wallfice contributors"
Var ModelSetup
!define MUI_ICON "${PAYLOAD}/src/wallfice/resources/wallfice.ico"
!define MUI_UNICON "${PAYLOAD}/src/wallfice/resources/wallfice.ico"
!define MUI_WELCOMEPAGE_TITLE "Zainstaluj Wallfice"
!ifdef OFFLINE
!define MUI_WELCOMEPAGE_TEXT "Wersja testowa. Sprawdź podpis wydawcy przed instalacją. Instalacja lokalna nie pobiera plików. Przygotuj 2 GB wolnego miejsca lub 5 GB z modelem Qwen. Zamknij Wallfice. Sprawdź kopię danych i sumy kontrolne instalatora."
!define MUI_COMPONENTSPAGE_TEXT_TOP "Biblioteki, modele mowy i tłumaczenia są w pakiecie. Model Qwen z tego samego folderu zostanie sprawdzony i skopiowany. Wersja Full wymaga całego modelu."
!else
!define MUI_WELCOMEPAGE_TEXT "Wersja testowa. Sprawdź podpis wydawcy przed instalacją. Instalacja wymaga internetu i 1,5 GB wolnego miejsca. Pobierzemy około 562 MB z PyPI, GitHub, Hugging Face i Argos. Dostawcy zobaczą adres IP. Instalator sprawdzi sumy SHA-256 pobranych składników.$\r$\n$\r$\nProgram zostanie zainstalowany na Twoim koncie. Jeśli Wallfice jest już otwarty, zamknij go przed kontynuowaniem."
!define MUI_COMPONENTSPAGE_TEXT_TOP "Modele napisów pobiorą się automatycznie. Integracja z Eksploratorem jest opcjonalna. Do analizy tekstu można osobno dodać Qwen3 z dysku lub z huggingface.co (2,50 GB)."
!endif
!insertmacro MUI_PAGE_WELCOME
!define MUI_LICENSEPAGE_TEXT_TOP "Prywatność i informacje o połączeniach sieciowych"
!define MUI_LICENSEPAGE_TEXT_BOTTOM "Zapoznaj się z opisem przed instalacją. Kliknij Dalej, aby wybrać składniki."
!define MUI_LICENSEPAGE_BUTTON "Dalej >"
!insertmacro MUI_PAGE_LICENSE "${PAYLOAD}/PRIVACY.md"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Wallfice.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Uruchom Wallfice"
!define MUI_FINISHPAGE_RUN_PARAMETERS "$ModelSetup"
!define MUI_FINISHPAGE_SHOWREADME
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Utwórz skrót na pulpicie"
!define MUI_FINISHPAGE_SHOWREADME_FUNCTION DesktopShortcut
!insertmacro MUI_PAGE_FINISH
!ifndef FINAL_UNINSTALLER
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!endif
!insertmacro MUI_LANGUAGE "Polish"
Var Stage
Var Previous

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "Wallfice wymaga systemu Windows x64."
    Abort
  ${EndIf}
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_OK "Wallfice wymaga Windows 10 lub nowszego."
    Abort
  ${EndIf}
FunctionEnd

Function DesktopShortcut
  CreateShortCut "$DESKTOP\Wallfice.lnk" "$INSTDIR\Wallfice.exe"
FunctionEnd

Section "Wallfice • Centrum pracy" Main
  SectionIn RO
  SetShellVarContext current
  SetOutPath "${BASE}"
  GetTempFileName $Stage "${BASE}"
  IfErrors failed
  Delete "$Stage"
  SetOutPath "$Stage"
  IfErrors failed
  ClearErrors
  File /r "${PAYLOAD}/*"
  IfErrors failed
  !ifdef OFFLINE
    DetailPrint "Sprawdzanie sum SHA-256 lokalnych składników."
    nsExec::ExecToLog '"$Stage\runtime\python.exe" -I -B -X utf8 -u "$Stage\components.py" "$EXEPATH"'
  !else
  DetailPrint "Pobieranie i sprawdzanie składników Wallfice. Poczekaj na zakończenie."
  nsExec::ExecToLog '"$Stage\runtime\python.exe" -I -B -X utf8 -u "$Stage\components.py"'
  !endif
  Pop $0
  StrCmp $0 "0" components_ok
  MessageBox MB_OK "Nie udało się potwierdzić składników. Sprawdź komplet plików i wolne miejsce. Wersja internetowa wymaga sieci. Poprzednia wersja pozostaje bez zmian." /SD IDOK
  Goto cleanup
  components_ok:
  ClearErrors
  !ifdef FINAL_UNINSTALLER
    File /oname=Odinstaluj.exe "${FINAL_UNINSTALLER}"
  !else
    WriteUninstaller "$Stage\Odinstaluj.exe"
  !endif
  IfErrors failed
  SetOutPath "${BASE}"
  IfFileExists "$INSTDIR\*.*" 0 activate
  GetTempFileName $Previous "${BASE}"
  IfErrors failed
  Delete "$Previous"
  ClearErrors
  Rename "$INSTDIR" "$Previous"
  IfErrors failed
  activate:
  ClearErrors
  Rename "$Stage" "$INSTDIR"
  IfErrors rollback
  StrCpy $Stage ""
  ${If} $Previous != ""
    StrCpy $0 "$Previous"
    !include "${MANIFEST}"
    Delete "$0\Odinstaluj.exe"
    RMDir "$0"
  ${EndIf}
  SetOutPath "$INSTDIR"
  WriteRegStr HKCU "Software\Wallfice" "ActiveDirectory" "$INSTDIR"
  CreateDirectory "$SMPROGRAMS\Wallfice"
  CreateShortCut "$SMPROGRAMS\Wallfice\Wallfice - Ratunek.lnk" "$INSTDIR\Wallfice.exe" "--rescue" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SMPROGRAMS\Wallfice\Wallfice.lnk" "$INSTDIR\Wallfice.exe"
  CreateShortCut "$SMPROGRAMS\Wallfice\Wallfice - Zadaj pytanie.lnk" "$INSTDIR\Wallfice.exe" "--ask" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SMPROGRAMS\Wallfice\Wallfice - Studio WWW.lnk" "$INSTDIR\Wallfice.exe" "--code" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SMPROGRAMS\Wallfice\Wallfice - Czytelnia.lnk" "$INSTDIR\Wallfice.exe" "--read" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SMPROGRAMS\Wallfice\Wallfice - Fala.lnk" "$INSTDIR\Wallfice.exe" "--fala" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SMPROGRAMS\Wallfice\Wallfice - Zdjęcie do dokumentu.lnk" "$INSTDIR\Wallfice.exe" "--portrait" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SMPROGRAMS\Wallfice\Wallfice - Pracownia książek.lnk" "$INSTDIR\Wallfice.exe" "--write" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SMPROGRAMS\Wallfice\Instrukcja.lnk" "$INSTDIR\Pierwsze-kroki.txt"
  WriteRegStr HKCU "${REMOVEKEY}" "DisplayName" "Wallfice 3.0.0"
  WriteRegStr HKCU "${REMOVEKEY}" "Publisher" "Wallfice"
  WriteRegStr HKCU "${REMOVEKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${REMOVEKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${REMOVEKEY}" "DisplayIcon" "$INSTDIR\Wallfice.exe"
  WriteRegStr HKCU "${REMOVEKEY}" "UninstallString" '"$INSTDIR\Odinstaluj.exe"'
  WriteRegDWORD HKCU "${REMOVEKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${REMOVEKEY}" "NoRepair" 1
  Goto done
  rollback:
  ${If} $Previous != ""
    Rename "$Previous" "$INSTDIR"
  ${EndIf}
  failed:
  MessageBox MB_OK "Nie udało się zainstalować Wallfice. Zamknij aplikację i sprawdź wolne miejsce." /SD IDOK
  cleanup:
  SetOutPath "${BASE}"
  ${If} $Stage != ""
    RMDir /r "$Stage"
  ${EndIf}
  SetErrorLevel 1
  Abort
  done:
SectionEnd

Section /o "Eksplorator • menu pliku i Wyślij do" Explorer
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  CreateShortCut "$SENDTO\Wallfice - Szybkie pliki.lnk" "$INSTDIR\Wallfice.exe" "--quick" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SENDTO\Wallfice - PDF do 2 MB.lnk" "$INSTDIR\Wallfice.exe" "--pdf2" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SENDTO\Wallfice - JPG do 500 KB.lnk" "$INSTDIR\Wallfice.exe" "--jpg500" "$INSTDIR\Wallfice.exe" 0
  WriteRegStr HKCU "Software\Classes\*\shell\WallficeQuick" "" "Wallfice • Wybierz działanie"
  WriteRegStr HKCU "Software\Classes\*\shell\WallficeQuick" "Icon" "$INSTDIR\Wallfice.exe,0"
  WriteRegStr HKCU "Software\Classes\*\shell\WallficeQuick" "MultiSelectModel" "Single"
  WriteRegStr HKCU "Software\Classes\*\shell\WallficeQuick\command" "" '"$INSTDIR\Wallfice.exe" --actions "%1"'
SectionEnd

Section /o "Kreator lokalnego AI po uruchomieniu" AI
  StrCpy $ModelSetup '--setup-ai "$EXEDIR"'
SectionEnd

!ifdef EXPORT_UNINSTALLER
  !uninstfinalize 'cp "%1" "${EXPORT_UNINSTALLER}"' = 0
!endif
!ifndef FINAL_UNINSTALLER
Section "Uninstall"
  nsExec::ExecToLog '"$SYSDIR\schtasks.exe" /Delete /TN Wallfice-3.0.0-Calendar /F'
  Pop $0
  SetShellVarContext current
  StrCpy $0 "$INSTDIR"
  !include "${MANIFEST}"
  Delete "$INSTDIR\offline-sha256.json"
  Delete "$INSTDIR\Odinstaluj.exe"
  RMDir "$INSTDIR"
  ReadRegStr $1 HKCU "Software\Wallfice" "ActiveDirectory"
  ${If} $1 == $INSTDIR
    Delete "$SENDTO\Wallfice - Szybkie pliki.lnk"
    Delete "$SENDTO\Wallfice - PDF do 2 MB.lnk"
    Delete "$SENDTO\Wallfice - JPG do 500 KB.lnk"
    DeleteRegKey HKCU "Software\Classes\*\shell\WallficeQuick"
    Delete "$SMPROGRAMS\Wallfice\Wallfice - Czytelnia.lnk"
    Delete "$SMPROGRAMS\Wallfice\Wallfice - Fala.lnk"
    Delete "$SMPROGRAMS\Wallfice\Wallfice - Zdjęcie do dokumentu.lnk"
    Delete "$SMPROGRAMS\Wallfice\Wallfice - Pracownia książek.lnk"
    Delete "$SMPROGRAMS\Wallfice\Wallfice - Studio WWW.lnk"
    Delete "$SMPROGRAMS\Wallfice\Wallfice - Zadaj pytanie.lnk"
    Delete "$SMPROGRAMS\Wallfice\Wallfice - Ratunek.lnk"
    Delete "$SMPROGRAMS\Wallfice\Wallfice.lnk"
    Delete "$SMPROGRAMS\Wallfice\Instrukcja.lnk"
    Delete "$SMPROGRAMS\Wallfice\Próbny nakład.lnk"
    RMDir "$SMPROGRAMS\Wallfice"
    Delete "$DESKTOP\Wallfice.lnk"
    DeleteRegValue HKCU "Software\Wallfice" "ActiveDirectory"
  ${EndIf}
  DeleteRegKey HKCU "${REMOVEKEY}"
SectionEnd

!endif

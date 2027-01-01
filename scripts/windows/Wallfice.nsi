Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
; Keep the original stable slot so updates preserve the existing profile.
!define SLOT "3.0.0"
!define PROFILE "Wallfice"
!define VERSION "1.3.4"
!define BASE "$LOCALAPPDATA\Programs\Wallfice"
!define REMOVEKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wallfice-${SLOT}"
Name "Wallfice 1.3.4"
OutFile "${OUTPUT}"
InstallDir "${BASE}\${SLOT}"
; Keep files independently decompressible for the 7-Zip verification gate.
SetCompressor zlib
ShowInstDetails show
!ifdef FINAL_UNINSTALLER
BrandingText "Wallfice 1.3.4"
!else
BrandingText "Wallfice 1.3.4 • bez podpisu cyfrowego"
!endif
VIProductVersion "1.3.4.0"
VIAddVersionKey "ProductName" "Wallfice"
VIAddVersionKey "ProductVersion" "${VERSION}.0"
VIAddVersionKey "FileDescription" "Instalator Wallfice 1.3.4 dla Windows x64"
VIAddVersionKey "FileVersion" "${VERSION}.0"
VIAddVersionKey "LegalCopyright" "Wallfice contributors"
!ifndef OFFLINE
!ifndef BUNDLED
Var ModelArgs
Var AIChoice
!endif
!endif
!ifdef OFFLINE
Var ReuseModels
!endif
Var PrivacyButton
AutoCloseWindow true

!define MUI_ICON "${PAYLOAD}/src/wallfice/resources/wallfice.ico"
!define MUI_UNICON "${PAYLOAD}/src/wallfice/resources/wallfice.ico"
!include "nsDialogs.nsh"
!include "Sections.nsh"
Var DesktopChoice
Var ExplorerChoice
Page custom OptionsPage OptionsLeave
!insertmacro MUI_PAGE_INSTFILES
!ifndef FINAL_UNINSTALLER
!define MUI_UNCONFIRMPAGE_TEXT_TOP "Odinstalowanie usunie Wallfice oraz lokalne dane aplikacji z tego konta Windows, także projekty, pocztę i modele. Przed kontynuowaniem wykonaj kopię ważnych danych. Eksporty i kopie zapisane poza profilem pozostaną na dysku."
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!endif
!insertmacro MUI_LANGUAGE "Polish"
Var Stage
Var Previous
Var ActivateRetries

!ifdef ALL_MODELS
!macro VerifyPart PART
  IfFileExists "$EXEDIR\${PART}" +3 0
  MessageBox MB_OK "Brakuje pliku ${PART}. Skopiuj wszystkie części do folderu z instalatorem. Obecna instalacja pozostaje bez zmian." /SD IDOK
  Abort
!macroend
!endif

Function .onInit
  !ifdef SPLIT_SPEECH
    !define VOLUME "Wallfice-1.3.4-Test-Mowa.zip"
    IfFileExists "$EXEDIR\${VOLUME}" volume_present 0
    MessageBox MB_OK "Umieść plik ${VOLUME} obok instalatora. Zostaw go w formacie ZIP i uruchom instalator ponownie." /SD IDOK
    SetErrorLevel 1
    Abort
    volume_present:
  !endif
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "Wallfice wymaga systemu Windows x64."
    Abort
  ${EndIf}
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_OK "Wallfice wymaga Windows 10 lub nowszego."
    Abort
  ${EndIf}
  !ifdef ALL_MODELS
    StrCpy $ReuseModels "0"
    ; Reuse only if no loose part is present. Partial sets must fail.
    IfFileExists "$EXEDIR\Wallfice-Qwen.*" supplied 0
    IfFileExists "$EXEDIR\Wallfice-Mowa.*" supplied 0
    IfFileExists "$EXEDIR\Qwen3-4B-Instruct-2507-Q4_K_M.gguf" supplied 0
    IfFileExists "$INSTDIR\Wallfice.exe" 0 supplied
    IfFileExists "$INSTDIR\models\Qwen3-4B-Instruct-2507-Q4_K_M.gguf" 0 supplied
    IfFileExists "$INSTDIR\speech\Wallfice-Mowa.001" 0 supplied
    IfFileExists "$INSTDIR\speech\Wallfice-Mowa.002" 0 supplied
    IfFileExists "$INSTDIR\speech\Wallfice-Mowa.003" 0 supplied
    IfFileExists "$INSTDIR\speech\Wallfice-Mowa.004" 0 supplied
    StrCpy $ReuseModels "1"
    Goto parts_ok
    supplied:
    !insertmacro VerifyPart Wallfice-Qwen.001
    !insertmacro VerifyPart Wallfice-Qwen.002
    !insertmacro VerifyPart Wallfice-Qwen.003
    !insertmacro VerifyPart Wallfice-Qwen.004
    !insertmacro VerifyPart Wallfice-Qwen.005
    !insertmacro VerifyPart Wallfice-Mowa.001
    !insertmacro VerifyPart Wallfice-Mowa.002
    !insertmacro VerifyPart Wallfice-Mowa.003
    !insertmacro VerifyPart Wallfice-Mowa.004
    parts_ok:
  !endif
FunctionEnd

Function OptionsPage
  !insertmacro MUI_HEADER_TEXT "Zainstaluj Wallfice 1.3.4" "Po instalacji program otworzy się automatycznie."
  InitPluginsDir
  File /oname=$PLUGINSDIR\Prywatnosc.txt "${PAYLOAD}/PRIVACY.md"
  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}
  !ifdef OFFLINE
    ${If} $ReuseModels == "1"
      ${NSD_CreateLabel} 0 0 100% 42u "Zamknij Wallfice. Sprawdzę i skopiuję już zainstalowane modele. Przygotuj 7 GB wolnego miejsca."
    ${Else}
      ${NSD_CreateLabel} 0 0 100% 42u "Zamknij Wallfice i przygotuj 7 GB wolnego miejsca. Zostaw wszystkie części pakietu obok instalatora. Zainstaluję program i sprawdzę składniki bez połączenia z internetem."
    ${EndIf}
    Pop $0
  !else
    !ifdef BUNDLED
    ${NSD_CreateLabel} 0 0 100% 52u "Zamknij program. Aktualizacja zachowa Twój profil. Przygotuj 2 GB wolnego miejsca. Polski lektor i tłumaczenia PL i EN działają offline. Model Qwen jest opcjonalny."
    Pop $0
    !else
    ${NSD_CreateLabel} 0 0 100% 42u "Zamknij Wallfice i przygotuj 5 GB. Pobiorę braki z PyPI, GitHub, Argos i Hugging Face (do 3,07 GB lub 572 MB bez AI). Dostawcy zobaczą adres IP."
    Pop $0
    ${NSD_CreateCheckbox} 0 44u 100% 14u "Zachowaj lub pobierz lokalny model AI Qwen3 (do 2,50 GB)"
    Pop $AIChoice
    ${NSD_Check} $AIChoice
    !endif
  !endif
  ${NSD_CreateCheckbox} 0 62u 100% 14u "Utwórz skrót na pulpicie"
  Pop $DesktopChoice
  ${NSD_Check} $DesktopChoice
  ${NSD_CreateCheckbox} 0 80u 100% 14u "Dodaj narzędzia do menu Eksploratora"
  Pop $ExplorerChoice
  ${NSD_CreateLink} 0 103u 100% 14u "Prywatność i informacje o połączeniach"
  Pop $PrivacyButton
  ${NSD_OnClick} $PrivacyButton Privacy
!ifdef FINAL_UNINSTALLER
  ${NSD_CreateLabel} 0 122u 100% 16u "Przed aktualizacją zachowaj kopię danych."
!else
  ${NSD_CreateLabel} 0 122u 100% 16u "Przed aktualizacją zrób kopię danych."
!endif
  Pop $0
  GetDlgItem $0 $HWNDPARENT 1
  SendMessage $0 ${WM_SETTEXT} 0 "STR:Instaluj"
  nsDialogs::Show
FunctionEnd

Function Privacy
  Pop $0
  ExecShell "open" "$PLUGINSDIR\Prywatnosc.txt"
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
  !ifdef SPLIT_SPEECH
    File /r /x "ggml-small-q5_1.bin" "${PAYLOAD}/*"
    IfErrors failed
    DetailPrint "Sprawdzam paczkę rozpoznawania mowy."
    nsExec::ExecToLog '"$Stage\runtime\python.exe" -I -B -X utf8 -u "$Stage\src\wallfice\speech_part.py" "$EXEDIR\${VOLUME}"'
    Pop $0
    StrCmp $0 "0" volume_ok
    MessageBox MB_OK "Nie można wczytać paczki ${VOLUME}. Pobierz ją ponownie i sprawdź wolne miejsce. Poprzednia instalacja pozostaje bez zmian." /SD IDOK
    Goto cleanup
    volume_ok:
  !else
    File /r "${PAYLOAD}/*"
    IfErrors failed
  !endif
  !ifdef OFFLINE
    DetailPrint "Sprawdzanie sum SHA-256 lokalnych składników."
    ${If} $ReuseModels == "1"
      DetailPrint "Weryfikacja modeli z poprzedniej instalacji."
      nsExec::ExecToLog '"$Stage\runtime\python.exe" -I -B -X utf8 -u "$Stage\components.py" "$EXEPATH" --reuse "$INSTDIR"'
    ${Else}
      nsExec::ExecToLog '"$Stage\runtime\python.exe" -I -B -X utf8 -u "$Stage\components.py" "$EXEPATH"'
    ${EndIf}
  !else
  !ifdef BUNDLED
  DetailPrint "Sprawdzanie składników lokalnych Wallfice."
  nsExec::ExecToLog '"$Stage\runtime\python.exe" -I -B -X utf8 -u "$Stage\components.py" --previous "$INSTDIR" --bundled'
  !else
  DetailPrint "Sprawdzanie składników i pobieranie brakujących pakietów Wallfice."
  nsExec::ExecToLog '"$Stage\runtime\python.exe" -I -B -X utf8 -u "$Stage\components.py" --previous "$INSTDIR" $ModelArgs'
  !endif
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
  ; Windows 11 on Arm may briefly lock the stage after x64 Python exits.
  ; Retry only the final rename. Keep the existing rollback on failure.
  StrCpy $ActivateRetries 30
  activate_retry:
  ClearErrors
  Rename "$Stage" "$INSTDIR"
  IfErrors 0 activate_done
  IfFileExists "$INSTDIR\*.*" rollback
  StrCmp $ActivateRetries 0 rollback
  IntOp $ActivateRetries $ActivateRetries - 1
  Sleep 100
  Goto activate_retry
  activate_done:
  StrCpy $Stage ""
  ${If} $Previous != ""
    StrCpy $0 "$Previous"
    ; Remove only the obsolete RC3 files after activating the new installation.
    Delete "$0\runtime\Lib\site-packages\PIL\ImageMath.py"
    Delete "$0\runtime\Lib\site-packages\PIL\_imagingmath.cp313-win_amd64.pyd"
    Delete "$0\runtime\Lib\site-packages\PIL\_imagingmath.pyi"
    Delete "$0\runtime\Lib\site-packages\pypdf-6.21.4.dist-info\WHEEL"
    Delete "$0\runtime\Lib\site-packages\pypdf-6.21.4.dist-info\METADATA"
    Delete "$0\runtime\Lib\site-packages\pypdf-6.21.4.dist-info\RECORD"
    Delete "$0\runtime\Lib\site-packages\pypdf-6.21.4.dist-info\licenses\LICENSE"
    RMDir "$0\runtime\Lib\site-packages\pypdf-6.21.4.dist-info\licenses"
    RMDir "$0\runtime\Lib\site-packages\pypdf-6.21.4.dist-info"
    !include "${MANIFEST}"
    Delete "$0\Odinstaluj.exe"
    RMDir "$0"
  ${EndIf}
  SetOutPath "$INSTDIR"
  WriteRegStr HKCU "Software\${PROFILE}" "ActiveDirectory" "$INSTDIR"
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
  WriteRegStr HKCU "${REMOVEKEY}" "DisplayName" "Wallfice 1.3.4"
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

!macro FileAction Verb Title Flag Ext Mode
  !define ActionPath "Software\Classes\SystemFileAssociations\${Ext}\shell\Wallfice${Verb}"
  !if "${Mode}" == "install"
    WriteRegStr HKCU "${ActionPath}" "" "${Title}"
    WriteRegStr HKCU "${ActionPath}" "Icon" "$INSTDIR\Wallfice.exe,0"
    WriteRegStr HKCU "${ActionPath}" "MultiSelectModel" "Single"
    WriteRegStr HKCU "${ActionPath}\command" "" '"$INSTDIR\Wallfice.exe" --wf-${Flag} "%1"'
  !else
    DeleteRegKey HKCU "${ActionPath}"
  !endif
  !undef ActionPath
!macroend

!macro PictureActions Ext Mode
  !insertmacro FileAction Cutout "Usuń tło zdjęcia" cutout ${Ext} ${Mode}
  !insertmacro FileAction Pdf "Zamień na PDF" pdf ${Ext} ${Mode}
  !insertmacro FileAction Combine "Połącz dokumenty…" combine ${Ext} ${Mode}
!macroend

!macro ExplorerActions Mode
  !if "${Mode}" == "install"
    WriteRegStr HKCU "Software\Classes\*\shell\WallficeOpen" "" "Otwórz w Wallfice"
    WriteRegStr HKCU "Software\Classes\*\shell\WallficeOpen" "Icon" "$INSTDIR\Wallfice.exe,0"
    WriteRegStr HKCU "Software\Classes\*\shell\WallficeOpen" "MultiSelectModel" "Single"
    WriteRegStr HKCU "Software\Classes\*\shell\WallficeOpen\command" "" '"$INSTDIR\Wallfice.exe" --wf-open "%1"'
  !else
    DeleteRegKey HKCU "Software\Classes\*\shell\WallficeOpen"
  !endif
  !insertmacro FileAction Pdf "Zamień na PDF" pdf .docx ${Mode}
  !insertmacro FileAction Combine "Połącz dokumenty…" combine .docx ${Mode}
  !insertmacro FileAction Combine "Połącz dokumenty…" combine .pdf ${Mode}
  !insertmacro FileAction Summary "Streść dokument" summary .pdf ${Mode}
  !insertmacro FileAction Summary "Streść dokument" summary .docx ${Mode}
  !insertmacro FileAction Summary "Streść dokument" summary .txt ${Mode}
  !insertmacro FileAction Summary "Streść dokument" summary .pptx ${Mode}
  !insertmacro FileAction Summary "Streść dokument" summary .xlsx ${Mode}
  !insertmacro FileAction Summary "Streść dokument" summary .xlsm ${Mode}
  !insertmacro FileAction Summary "Streść dokument" summary .csv ${Mode}
  !insertmacro FileAction Summary "Streść dokument" summary .eml ${Mode}
  !insertmacro FileAction Captions "Dodaj napisy do filmu" captions .mp4 ${Mode}
  !insertmacro FileAction Captions "Dodaj napisy do filmu" captions .mkv ${Mode}
  !insertmacro FileAction Captions "Dodaj napisy do filmu" captions .webm ${Mode}
  !insertmacro FileAction Captions "Dodaj napisy do filmu" captions .mov ${Mode}
  !insertmacro FileAction Captions "Dodaj napisy do filmu" captions .avi ${Mode}
  !insertmacro FileAction Captions "Dodaj napisy do filmu" captions .wmv ${Mode}
  !insertmacro PictureActions .jpg ${Mode}
  !insertmacro PictureActions .jpeg ${Mode}
  !insertmacro PictureActions .png ${Mode}
  !insertmacro PictureActions .webp ${Mode}
  !insertmacro PictureActions .bmp ${Mode}
  !insertmacro PictureActions .tif ${Mode}
  !insertmacro PictureActions .tiff ${Mode}
  !insertmacro PictureActions .heic ${Mode}
  !insertmacro PictureActions .heif ${Mode}
  !insertmacro PictureActions .avif ${Mode}
!macroend

Section /o "Eksplorator • menu pliku i Wyślij do" Explorer
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  !insertmacro ExplorerActions install
  CreateShortCut "$SENDTO\Wallfice - Szybkie pliki.lnk" "$INSTDIR\Wallfice.exe" "--quick" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SENDTO\Wallfice - PDF do 2 MB.lnk" "$INSTDIR\Wallfice.exe" "--pdf2" "$INSTDIR\Wallfice.exe" 0
  CreateShortCut "$SENDTO\Wallfice - JPG do 500 KB.lnk" "$INSTDIR\Wallfice.exe" "--jpg500" "$INSTDIR\Wallfice.exe" 0
  WriteRegStr HKCU "Software\Classes\*\shell\WallficeQuick" "" "Wallfice • Wybierz działanie"
  WriteRegStr HKCU "Software\Classes\*\shell\WallficeQuick" "Icon" "$INSTDIR\Wallfice.exe,0"
  WriteRegStr HKCU "Software\Classes\*\shell\WallficeQuick" "MultiSelectModel" "Single"
  WriteRegStr HKCU "Software\Classes\*\shell\WallficeQuick\command" "" '"$INSTDIR\Wallfice.exe" --actions "%1"'
SectionEnd

Function OptionsLeave
  !ifndef OFFLINE
    !ifndef BUNDLED
    ${NSD_GetState} $AIChoice $0
    ${If} $0 == ${BST_CHECKED}
      StrCpy $ModelArgs "--with-model"
    ${EndIf}
    !endif
  !endif
  ${NSD_GetState} $DesktopChoice $DesktopChoice
  ${NSD_GetState} $ExplorerChoice $0
  ${If} $0 == ${BST_CHECKED}
    !insertmacro SelectSection ${Explorer}
  ${EndIf}
FunctionEnd

Function .onInstSuccess
  IfSilent done
  ${If} $DesktopChoice == ${BST_CHECKED}
    Call DesktopShortcut
  ${EndIf}
  SetOutPath "$INSTDIR"
  Exec '"$INSTDIR\Wallfice.exe"'
  done:
FunctionEnd

!ifdef EXPORT_UNINSTALLER
  !uninstfinalize 'cp "%1" "${EXPORT_UNINSTALLER}"' = 0
!endif
!ifndef FINAL_UNINSTALLER
Section "Uninstall"
  SetShellVarContext current
  ReadRegStr $1 HKCU "Software\${PROFILE}" "ActiveDirectory"
  StrCmp $1 "$INSTDIR" 0 stopRemoval
  StrCmp $1 "${BASE}\${SLOT}" 0 stopRemoval
  IfFileExists "$INSTDIR\runtime\pythonw.exe" 0 stopRemoval
  IfFileExists "$INSTDIR\start.py" 0 stopRemoval
  ClearErrors
  IfSilent quietRemove
    ExecWait '"$INSTDIR\runtime\pythonw.exe" -I -B "$INSTDIR\start.py" --uninstall-data' $0
    Goto checkRemoval
  quietRemove:
    ExecWait '"$INSTDIR\runtime\pythonw.exe" -I -B -m wallfice.ui.profile_reset --silent-uninstall' $0
  checkRemoval:
  IfErrors stopRemoval
  StrCmp $0 0 profileDone
  stopRemoval:
    SetErrorLevel 1
    Abort "Odinstalowanie przerwane. Zamknij Wallfice i sprawdź profil."
  profileDone:
  nsExec::ExecToLog '"$SYSDIR\schtasks.exe" /Delete /TN Wallfice-3.0.0-Calendar /F'
  Pop $0
  SetShellVarContext current
  StrCpy $0 "$INSTDIR"
  !include "${MANIFEST}"
  Delete "$INSTDIR\offline-sha256.json"
  Delete "$INSTDIR\Odinstaluj.exe"
  RMDir "$INSTDIR"
  ReadRegStr $1 HKCU "Software\${PROFILE}" "ActiveDirectory"
  ${If} $1 == $INSTDIR
    !insertmacro ExplorerActions remove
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
    DeleteRegValue HKCU "Software\${PROFILE}" "ActiveDirectory"
    DeleteRegKey /ifempty HKCU "Software\${PROFILE}"
  ${EndIf}
  DeleteRegKey HKCU "${REMOVEKEY}"
  RMDir "${BASE}"
SectionEnd

!endif

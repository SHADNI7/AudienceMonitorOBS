Unicode True
Target amd64-unicode
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "nsDialogs.nsh"
!include "WinMessages.nsh"
!include "x64.nsh"
Name "Audience Monitor OBS 0.2.9"
OutFile "../../AudienceMonitorOBS_Setup_0.2.9_x64.exe"
InstallDir "$LOCALAPPDATA\Programs\AudienceMonitorOBS"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 16
CRCCheck force
XPStyle on
BrandingText "by SHADNI"
ShowInstDetails show
ShowUninstDetails show
!define MUI_ICON "AudienceMonitor.ico"
!define MUI_UNICON "AudienceMonitor.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "welcome.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "welcome.bmp"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_BITMAP "header.bmp"
!define MUI_HEADERIMAGE_RIGHT
!define MUI_ABORTWARNING
!define MUI_UNABORTWARNING
VIProductVersion "0.2.9.0"
VIAddVersionKey /LANG=1033 "ProductName" "Audience Monitor OBS"
VIAddVersionKey /LANG=1033 "CompanyName" "SHADNI"
VIAddVersionKey /LANG=1033 "FileDescription" "Audience Monitor OBS Setup"
VIAddVersionKey /LANG=1033 "FileVersion" "0.2.9"
VIAddVersionKey /LANG=1033 "LegalCopyright" "by SHADNI"
VIAddVersionKey /LANG=1049 "ProductName" "Audience Monitor OBS"
VIAddVersionKey /LANG=1049 "CompanyName" "SHADNI"
VIAddVersionKey /LANG=1049 "FileDescription" "Установщик Audience Monitor OBS"
VIAddVersionKey /LANG=1049 "FileVersion" "0.2.9"
VIAddVersionKey /LANG=1049 "LegalCopyright" "by SHADNI"
!define MUI_WELCOMEPAGE_TITLE "$(WelcomeTitle)"
!define MUI_WELCOMEPAGE_TEXT "$(WelcomeText)"
Page custom ActionPage ActionPageLeave
Page custom DockPage DockPageLeave
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TITLE "$(FinishTitle)"
!define MUI_FINISHPAGE_TEXT "$(FinishText)"
!define MUI_FINISHPAGE_RUN "$INSTDIR\Run in background.cmd"
!define MUI_FINISHPAGE_RUN_TEXT "$(RunText)"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
UninstPage custom un.DataPage un.DataLeave
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Russian"
!insertmacro MUI_LANGUAGE "English"
LangString WelcomeTitle ${LANG_RUSSIAN} "Audience Monitor · OBS"
LangString WelcomeTitle ${LANG_ENGLISH} "Audience Monitor · OBS"
LangString WelcomeText ${LANG_RUSSIAN} "Локальная панель статистики Twitch, Boosty (VK Видео Live) и YouTube.$\r$\n$\r$\nУстановка для текущего пользователя Windows без прав администратора. Сцены и профили OBS не меняются. Панель добавляется только по вашему выбору. Предыдущая история и настройки сохраняются.$\r$\n$\r$\nПапка: $LOCALAPPDATA\Programs\AudienceMonitorOBS"
LangString WelcomeText ${LANG_ENGLISH} "Local Twitch, Boosty (VK Video Live) and YouTube statistics dock.$\r$\n$\r$\nPer-user installation without administrator privileges. OBS scenes and profiles are unchanged. Adding the dock is optional. Existing history and settings are retained.$\r$\n$\r$\nFolder: $LOCALAPPDATA\Programs\AudienceMonitorOBS"
LangString FinishTitle ${LANG_RUSSIAN} "Audience Monitor установлен"
LangString FinishTitle ${LANG_ENGLISH} "Audience Monitor installed"
LangString FinishText ${LANG_RUSSIAN} "Запустите Audience Monitor. Если не выбрано авто-добавление, в OBS: Док-панели → Пользовательские док-панели браузера. Добавьте URL:$\r$\nадрес показывает ярлык Восстановить порт и панель.$\r$\n$\r$\nПанель не добавляется в эфир автоматически."
LangString FinishText ${LANG_ENGLISH} "Start Audience Monitor. If automatic dock setup was skipped, in OBS: Docks → Custom Browser Docks. Use the current URL shown by Repair port and dock.$\r$\n$\r$\nThe dock is not broadcast automatically."
LangString RunText ${LANG_RUSSIAN} "Запустить фоновый сервис Audience Monitor (рекомендуется)"
LangString RunText ${LANG_ENGLISH} "Start Audience Monitor background service (recommended)"
LangString WrongArch ${LANG_RUSSIAN} "Требуется Windows x64."
LangString WrongArch ${LANG_ENGLISH} "Windows x64 is required."
LangString ReparseWarn ${LANG_RUSSIAN} "Папка приложения является ссылкой/точкой повторной обработки. Операция отменена для защиты других файлов."
LangString ReparseWarn ${LANG_ENGLISH} "An application folder is a junction or reparse point. Operation cancelled to protect other files."
LangString StopFail ${LANG_RUSSIAN} "Не удалось подтвердить остановку Audience Monitor. Закройте только эту программу и повторите. OBS останавливать не нужно."
LangString StopFail ${LANG_ENGLISH} "Could not confirm Audience Monitor stopped. Close only this app and retry. OBS does not need to be stopped."
LangString DataTitle ${LANG_RUSSIAN} "Локальные данные"
LangString DataTitle ${LANG_ENGLISH} "Local data"
LangString DataSubtitle ${LANG_RUSSIAN} "Выберите, сохранить или удалить личную историю."
LangString DataSubtitle ${LANG_ENGLISH} "Choose whether to retain or delete private local history."
LangString DataIntro ${LANG_RUSSIAN} "По умолчанию удаляется программа и её ярлыки. История, настройки и зашифрованные credentials сохраняются для возможной повторной установки."
LangString DataIntro ${LANG_ENGLISH} "By default only the app and its shortcuts are removed. History, settings and encrypted credentials remain for a possible reinstall."
LangString DataCheckbox ${LANG_RUSSIAN} "Полное удаление: удалить историю, настройки, токены и демо"
LangString DataCheckbox ${LANG_ENGLISH} "Complete removal: delete history, settings, tokens and demo"
LangString DataNote ${LANG_RUSSIAN} "Это необратимо для локальной истории. При наличии YouTube доступ приложения также отзывается. Ничего на каналах и в OBS не удаляется. Экспортированные вами файлы вне папки приложения остаются."
LangString DataNote ${LANG_ENGLISH} "Local history deletion is irreversible. YouTube app access is also revoked if present. Nothing on your channels or in OBS is deleted. Your separately exported files remain."
LangString RevokeWarn ${LANG_RUSSIAN} "Не удалось подтвердить отзыв Google OAuth. Локальные данные всё равно будут удалены. При необходимости отзовите доступ в настройках безопасности Google."
LangString RevokeWarn ${LANG_ENGLISH} "Google OAuth revocation could not be confirmed. Local data will still be deleted. Revoke access in Google security settings if needed."
LangString LeftoverWarn ${LANG_RUSSIAN} "Некоторые файлы не удалены (возможно, они открыты). Закройте Audience Monitor и повторите удаление. Чужие файлы не удалялись."
LangString LeftoverWarn ${LANG_ENGLISH} "Some files could not be removed (possibly in use). Close Audience Monitor and retry. Unrelated files were not removed."
LangString DockTitle ${LANG_RUSSIAN} "Подключение панели к OBS"
LangString DockTitle ${LANG_ENGLISH} "Connect the OBS dock"
LangString DockSubtitle ${LANG_RUSSIAN} "Необязательно, только с вашего согласия."
LangString DockSubtitle ${LANG_ENGLISH} "Optional, only with your consent."
LangString DockLabel ${LANG_RUSSIAN} "Добавить / обновить панель OBS (закройте OBS 33.x)"
LangString DockLabel ${LANG_ENGLISH} "Add / migrate the OBS dock (closed OBS 33.x required)"
LangString DockPathLabel ${LANG_RUSSIAN} "Файл конфигурации. Для portable выберите существующий user.ini:"
LangString DockPathLabel ${LANG_ENGLISH} "Configuration file. For portable OBS, pick its existing user.ini:"
LangString DockBrowse ${LANG_RUSSIAN} "Выбрать…"
LangString DockBrowse ${LANG_ENGLISH} "Browse…"
LangString DockNote ${LANG_RUSSIAN} "Изменяется только список пользовательских браузерных панелей. Создаётся резервная копия рядом с user.ini. OBS не будет закрыт или запущен автоматически. Если формат не поддерживается, программа установится без панели."
LangString DockNote ${LANG_ENGLISH} "Only custom browser docks are changed. A backup is saved next to user.ini. OBS will not be closed or started automatically. If unsupported, the app installs without the dock."
LangString StartupLabel ${LANG_RUSSIAN} "Запускать фоновый сервис Audience Monitor с Windows"
LangString StartupLabel ${LANG_ENGLISH} "Start the Audience Monitor background service with Windows"
LangString RemoveButton ${LANG_RUSSIAN} "Удалить Audience Monitor"
LangString RemoveButton ${LANG_ENGLISH} "Remove Audience Monitor"
LangString RemoveConfirm ${LANG_RUSSIAN} "Удалить Audience Monitor, его ярлыки и созданную им док-панель? Историю можно сохранить. Для удаления панели закройте OBS самостоятельно."
LangString RemoveConfirm ${LANG_ENGLISH} "Remove Audience Monitor, its shortcuts and its own dock? Keep history if desired. Close OBS yourself to remove the dock."
LangString DockRunning ${LANG_RUSSIAN} "OBS запущен. Закройте OBS самостоятельно и нажмите Повторить. Отмена: пропустить добавление панели, продолжить установку."
LangString DockRunning ${LANG_ENGLISH} "OBS is running. Close it yourself and click Retry. Cancel skips the dock and continues installation."
LangString DockStartFail ${LANG_RUSSIAN} "Не удалось запустить помощник добавления панели. Приложение установлено; используйте ярлык «Восстановить порт и панель» для текущего URL."
LangString DockStartFail ${LANG_ENGLISH} "Could not launch the dock setup helper. App installed; use Repair port and dock for the current URL."
LangString DockRemoveFail ${LANG_RUSSIAN} "Не удалось безопасно удалить запись панели (проверьте, закрыт ли OBS). Повторить или Отмена: пропустить удаление панели и продолжить удаление приложения. Запись принадлежности сохранится."
LangString DockRemoveFail ${LANG_ENGLISH} "Could not safely remove the dock entry (check that OBS is closed). Retry, or Cancel to skip the dock and continue uninstalling the app. Ownership record is retained."
LangString ActionTitle ${LANG_RUSSIAN} "Действия с плагином"
LangString ActionTitle ${LANG_ENGLISH} "Plugin actions"
LangString ActionSubtitle ${LANG_RUSSIAN} "Выберите нужное действие. OBS не будет закрыт автоматически."
LangString ActionSubtitle ${LANG_ENGLISH} "Choose an action. OBS will never be closed automatically."
LangString ActionInstall ${LANG_RUSSIAN} "Установить / обновить"
LangString ActionInstall ${LANG_ENGLISH} "Install / update"
LangString ActionRemove ${LANG_RUSSIAN} "Удалить плагин"
LangString ActionRemove ${LANG_ENGLISH} "Remove plugin"
LangString ActionAddDock ${LANG_RUSSIAN} "Добавить док-панель OBS"
LangString ActionAddDock ${LANG_ENGLISH} "Add / repair OBS dock"
LangString ActionRemoveDock ${LANG_RUSSIAN} "Удалить док-панель OBS"
LangString ActionRemoveDock ${LANG_ENGLISH} "Remove OBS dock"
LangString ActionIntro ${LANG_RUSSIAN} "Установка обновляет файлы программы. Удаление плагина удаляет программу, ярлыки и созданную ей панель; история сохраняется по умолчанию."
LangString ActionIntro ${LANG_ENGLISH} "Install updates application files. Remove plugin removes the app, shortcuts and its own dock; history is retained by default."
LangString ActionDockIntro ${LANG_RUSSIAN} "Док-панель отдельно: OBS 33.x должен быть закрыт. Путь ниже используется только при добавлении; удаляется только ранее созданная нами запись."
LangString ActionDockIntro ${LANG_ENGLISH} "Dock separately: OBS 33.x must be closed. The path below is used to add; remove affects only our previously created entry."
LangString ActionDockConfirmAdd ${LANG_RUSSIAN} "Добавить или восстановить док-панель в выбранном user.ini? OBS должен быть закрыт. Будет создана резервная копия."
LangString ActionDockConfirmAdd ${LANG_ENGLISH} "Add or repair the dock in the selected user.ini? Close OBS first. A backup will be created."
LangString ActionDockConfirmRemove ${LANG_RUSSIAN} "Удалить только ранее добавленную установщиком док-панель? Программа останется установлена. Закройте OBS."
LangString ActionDockConfirmRemove ${LANG_ENGLISH} "Remove only the dock created by the installer? The application stays installed. Close OBS first."
LangString ActionDockRetry ${LANG_RUSSIAN} "OBS открыт. Закройте его самостоятельно, затем Повторить. Отмена вернёт к выбору действий."
LangString ActionDockRetry ${LANG_ENGLISH} "OBS is running. Close it yourself and Retry. Cancel returns to the action menu."
LangString ActionDockFail ${LANG_RUSSIAN} "Операция с док-панелью не выполнена. Конфигурация не изменена либо сохранена резервная копия. Проверьте путь, версию OBS и сообщения помощника."
LangString ActionDockFail ${LANG_ENGLISH} "Dock operation failed. Configuration was not changed or a backup was kept. Check OBS version, path and helper messages."
LangString ActionInstallNext ${LANG_RUSSIAN} "Установка →"
LangString ActionInstallNext ${LANG_ENGLISH} "Install →"
LangString RepairShortcut ${LANG_RUSSIAN} "Восстановить порт и панель"
LangString RepairShortcut ${LANG_ENGLISH} "Repair port and dock"
Var DockChoice
Var ActionDockVerb
Var ActionDialog
Var ActionNext
Var DockPath
Var DockCheck
Var DockEdit
Var StartupChoice
Var StartupCheck
Var PurgeData
Var PurgeCheck
Var DeleteFailed
!define UNREG "Software\Microsoft\Windows\CurrentVersion\Uninstall\AudienceMonitorOBS"
Function .onInit
 SetShellVarContext current
 SetRegView 64
 StrCpy $INSTDIR "$LOCALAPPDATA\Programs\AudienceMonitorOBS"
 StrCpy $DockChoice ${BST_UNCHECKED}
 StrCpy $StartupChoice ${BST_UNCHECKED}
 StrCpy $DockPath "$APPDATA\obs-studio\user.ini"
 ${If} ${FileExists} "$SMSTARTUP\Audience Monitor OBS (SHADNI).lnk"
  StrCpy $StartupChoice ${BST_CHECKED}
 ${EndIf}
 ${IfNot} ${RunningX64}
  MessageBox MB_OK|MB_ICONSTOP "$(WrongArch)"
  Abort
 ${EndIf}
 !insertmacro MUI_LANGDLL_DISPLAY
FunctionEnd
Function un.onInit
 SetShellVarContext current
 SetRegView 64
 StrCpy $INSTDIR "$LOCALAPPDATA\Programs\AudienceMonitorOBS"
 StrCpy $PurgeData ${BST_UNCHECKED}
 StrCpy $DeleteFailed 0
 !insertmacro MUI_UNGETLANGUAGE
FunctionEnd
Function ActionPage
 !insertmacro MUI_HEADER_TEXT "$(ActionTitle)" "$(ActionSubtitle)"
 nsDialogs::Create 1018
 Pop $ActionDialog
 ${If} $ActionDialog == error
  Abort
 ${EndIf}
 GetDlgItem $ActionNext $HWNDPARENT 1
 SendMessage $ActionNext ${WM_SETTEXT} 0 "STR:$(ActionInstallNext)"
 ${NSD_CreateLabel} 0 0 100% 30u "$(ActionIntro)"
 Pop $0
 ${NSD_CreateButton} 0 34u 49% 24u "$(ActionInstall)"
 Pop $0
 ${NSD_OnClick} $0 ActionInstallClick
 ${NSD_CreateButton} 51% 34u 49% 24u "$(ActionRemove)"
 Pop $0
 ${NSD_OnClick} $0 SetupRemoveClick
 ${NSD_CreateLabel} 0 63u 100% 31u "$(ActionDockIntro)"
 Pop $0
 ${NSD_CreateLabel} 0 98u 100% 18u "$(DockPathLabel)"
 Pop $0
 ${NSD_CreateText} 0 118u 74% 14u "$DockPath"
 Pop $DockEdit
 ${NSD_CreateBrowseButton} 76% 117u 24% 16u "$(DockBrowse)"
 Pop $0
 ${NSD_OnClick} $0 DockBrowseClick
 ${NSD_CreateButton} 0 140u 49% 26u "$(ActionAddDock)"
 Pop $0
 ${NSD_OnClick} $0 ActionAddClick
 ${NSD_CreateButton} 51% 140u 49% 26u "$(ActionRemoveDock)"
 Pop $0
 ${NSD_OnClick} $0 ActionRemoveClick
 nsDialogs::Show
FunctionEnd
Function ActionPageLeave
 ${NSD_GetText} $DockEdit $DockPath
FunctionEnd
Function ActionInstallClick
 Pop $0
 SendMessage $HWNDPARENT ${WM_COMMAND} 1 0
FunctionEnd
Function ActionAddClick
 Pop $0
 MessageBox MB_YESNO|MB_ICONQUESTION "$(ActionDockConfirmAdd)" IDNO action_add_cancel
 ${NSD_GetText} $DockEdit $DockPath
 StrCpy $ActionDockVerb "add"
 Call RunDockAction
 action_add_cancel:
FunctionEnd
Function ActionRemoveClick
 Pop $0
 MessageBox MB_YESNO|MB_ICONQUESTION "$(ActionDockConfirmRemove)" IDNO action_remove_cancel
 StrCpy $ActionDockVerb "remove"
 Call RunDockAction
 action_remove_cancel:
FunctionEnd
!macro ExtractDockHelper
 InitPluginsDir
 SetOutPath "$PLUGINSDIR\DockHelper"
 File "stage/obs_dock.py"
 File "stage/port_state.py"
 SetOutPath "$PLUGINSDIR\DockHelper\runtime"
 File /r "stage/runtime/*"
!macroend
Function RunDockAction
 !insertmacro ExtractDockHelper
 action_retry:
 ClearErrors
 ${If} $ActionDockVerb == "add"
  ExecWait '"$PLUGINSDIR\DockHelper\runtime\pythonw.exe" "$PLUGINSDIR\DockHelper\obs_dock.py" add --config "$DockPath" --gui --always-message' $0
 ${Else}
  ExecWait '"$PLUGINSDIR\DockHelper\runtime\pythonw.exe" "$PLUGINSDIR\DockHelper\obs_dock.py" remove --gui --always-message' $0
 ${EndIf}
 ${If} ${Errors}
  MessageBox MB_OK|MB_ICONEXCLAMATION "$(ActionDockFail)"
 ${ElseIf} $0 == 3
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(ActionDockRetry)" IDRETRY action_retry
 ${ElseIf} $0 != 0
  MessageBox MB_OK|MB_ICONEXCLAMATION "$(ActionDockFail)"
 ${EndIf}
FunctionEnd
Function DockPage
 GetDlgItem $ActionNext $HWNDPARENT 1
 SendMessage $ActionNext ${WM_SETTEXT} 0 "STR:$(ActionInstall)"
 !insertmacro MUI_HEADER_TEXT "$(DockTitle)" "$(DockSubtitle)"
 nsDialogs::Create 1018
 Pop $0
 ${If} $0 == error
  Abort
 ${EndIf}
 ${NSD_CreateCheckbox} 0 0 100% 24u "$(DockLabel)"
 Pop $DockCheck
 ${NSD_SetState} $DockCheck $DockChoice
 ${NSD_CreateLabel} 0 29u 100% 20u "$(DockPathLabel)"
 Pop $0
 ${NSD_CreateText} 0 52u 74% 14u "$DockPath"
 Pop $DockEdit
 ${NSD_CreateBrowseButton} 76% 51u 24% 16u "$(DockBrowse)"
 Pop $0
 ${NSD_OnClick} $0 DockBrowseClick
 ${NSD_CreateLabel} 0 73u 100% 47u "$(DockNote)"
 Pop $0
 ${NSD_CreateCheckbox} 0 123u 100% 24u "$(StartupLabel)"
 Pop $StartupCheck
 ${NSD_SetState} $StartupCheck $StartupChoice
 nsDialogs::Show
FunctionEnd
Function SetupRemoveClick
 Pop $0
 MessageBox MB_YESNO|MB_ICONQUESTION "$(RemoveConfirm)" IDNO remove_cancel
 ; Generate our own embedded uninstaller in NSIS's private plugin directory.
 ; Never execute an arbitrary existing UninstallString or an altered EXE.
 InitPluginsDir
 WriteUninstaller "$PLUGINSDIR\AudienceMonitorRemove.exe"
 ExecWait '"$PLUGINSDIR\AudienceMonitorRemove.exe" _?=$INSTDIR' $0
 ; Return to action menu if user closes or cancels uninstaller.
 SetErrorLevel $0
 remove_cancel:
FunctionEnd
Function DockBrowseClick
 ${NSD_GetText} $DockEdit $0
 nsDialogs::SelectFileDialog open "$0" "OBS user.ini|user.ini"
 Pop $0
 ${If} $0 != ""
  ${NSD_SetText} $DockEdit $0
 ${EndIf}
FunctionEnd
Function DockPageLeave
 ${NSD_GetState} $DockCheck $DockChoice
 ${NSD_GetState} $StartupCheck $StartupChoice
 ${NSD_GetText} $DockEdit $DockPath
FunctionEnd
!macro RejectReparse PATH
 System::Call 'kernel32::GetFileAttributesW(w "${PATH}") i .r0'
 ${If} $0 != -1
  IntOp $1 $0 & 0x400
  ${If} $1 != 0
   MessageBox MB_OK|MB_ICONSTOP "$(ReparseWarn)"
   Abort
  ${EndIf}
 ${EndIf}
!macroend
!macro StopService
 ${If} ${FileExists} "$INSTDIR\runtime\python.exe"
  nsExec::ExecToLog /TIMEOUT=15000 '"$INSTDIR\runtime\python.exe" "$INSTDIR\launcher.py" stop'
  Pop $0
  ${If} $0 != 0
   MessageBox MB_OK|MB_ICONSTOP "$(StopFail)"
   Abort
  ${EndIf}
  nsExec::ExecToLog /TIMEOUT=15000 '"$INSTDIR\runtime\python.exe" "$INSTDIR\launcher.py" stop-demo'
  Pop $0
  ${If} $0 != 0
   MessageBox MB_OK|MB_ICONSTOP "$(StopFail)"
   Abort
  ${EndIf}
  Sleep 700
 ${EndIf}
!macroend
Section "Audience Monitor"
 SetShellVarContext current
 !insertmacro RejectReparse "$INSTDIR"
 !insertmacro RejectReparse "$INSTDIR\runtime"
 !insertmacro StopService
 !include "payload.nsh"
 ${If} $DockChoice == ${BST_CHECKED}
  dock_retry:
  ClearErrors
  ExecWait '"$INSTDIR\runtime\pythonw.exe" "$INSTDIR\obs_dock.py" add --config "$DockPath" --gui' $0
  ${If} ${Errors}
   MessageBox MB_OK|MB_ICONEXCLAMATION "$(DockStartFail)"
  ${ElseIf} $0 == 3
   MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(DockRunning)" IDRETRY dock_retry
  ${EndIf}
 ${EndIf}
 ${If} $StartupChoice == ${BST_CHECKED}
  CreateShortcut "$SMSTARTUP\Audience Monitor OBS (SHADNI).lnk" "$INSTDIR\Run in background.cmd" "" "$INSTDIR\AudienceMonitor.ico"
 ${Else}
  Delete "$SMSTARTUP\Audience Monitor OBS (SHADNI).lnk"
 ${EndIf}
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 SetOutPath "$INSTDIR"
 CreateDirectory "$SMPROGRAMS\Audience Monitor"
 CreateShortcut "$SMPROGRAMS\Audience Monitor\Audience Monitor.lnk" "$INSTDIR\Start Audience Monitor.cmd" "" "$INSTDIR\AudienceMonitor.ico"
 CreateShortcut "$SMPROGRAMS\Audience Monitor\Demo.lnk" "$INSTDIR\Open Demo.cmd" "" "$INSTDIR\AudienceMonitor.ico"
 CreateShortcut "$SMPROGRAMS\Audience Monitor\$(RepairShortcut).lnk" "$INSTDIR\Repair port and dock.cmd" "" "$INSTDIR\AudienceMonitor.ico"
 CreateShortcut "$SMPROGRAMS\Audience Monitor\Stop.lnk" "$INSTDIR\Stop Audience Monitor.cmd" "" "$INSTDIR\AudienceMonitor.ico"
 CreateShortcut "$SMPROGRAMS\Audience Monitor\Uninstall.lnk" "$INSTDIR\Uninstall.exe" "" "$INSTDIR\AudienceMonitor.ico"
 CreateShortcut "$DESKTOP\Audience Monitor.lnk" "$INSTDIR\Start Audience Monitor.cmd" "" "$INSTDIR\AudienceMonitor.ico"
 WriteRegStr HKCU "${UNREG}" "DisplayName" "Audience Monitor OBS"
 WriteRegStr HKCU "${UNREG}" "DisplayVersion" "0.2.9"
 WriteRegStr HKCU "${UNREG}" "Publisher" "SHADNI"
 WriteRegStr HKCU "${UNREG}" "DisplayIcon" "$INSTDIR\AudienceMonitor.ico"
 WriteRegStr HKCU "${UNREG}" "InstallLocation" "$INSTDIR"
 WriteRegStr HKCU "${UNREG}" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
 WriteRegStr HKCU "${UNREG}" "QuietUninstallString" '$\"$INSTDIR\Uninstall.exe$\" /S'
 WriteRegDWORD HKCU "${UNREG}" "NoModify" 1
 WriteRegDWORD HKCU "${UNREG}" "NoRepair" 1
 WriteRegDWORD HKCU "${UNREG}" "EstimatedSize" 30000
SectionEnd
Function un.DataPage
 !insertmacro MUI_HEADER_TEXT "$(DataTitle)" "$(DataSubtitle)"
 nsDialogs::Create 1018
 Pop $0
 ${If} $0 == error
  Abort
 ${EndIf}
 ${NSD_CreateLabel} 0 0 100% 48u "$(DataIntro)"
 Pop $0
 ${NSD_CreateCheckbox} 0 57u 100% 30u "$(DataCheckbox)"
 Pop $PurgeCheck
 ${NSD_SetState} $PurgeCheck $PurgeData
 ${NSD_CreateLabel} 0 98u 100% 65u "$(DataNote)"
 Pop $0
 nsDialogs::Show
FunctionEnd
Function un.DataLeave
 ${NSD_GetState} $PurgeCheck $PurgeData
FunctionEnd
!macro DeleteOwned PATH
 IfFileExists "${PATH}" 0 +4
 Delete "${PATH}"
 IfFileExists "${PATH}" 0 +2
 StrCpy $DeleteFailed 1
!macroend
!macro PurgeDirectory DEST
 !insertmacro DeleteOwned "${DEST}\history.sqlite3"
 !insertmacro DeleteOwned "${DEST}\history.sqlite3-wal"
 !insertmacro DeleteOwned "${DEST}\history.sqlite3-shm"
 !insertmacro DeleteOwned "${DEST}\history.sqlite3-journal"
 !insertmacro DeleteOwned "${DEST}\settings.json"
 !insertmacro DeleteOwned "${DEST}\settings.tmp"
 !insertmacro DeleteOwned "${DEST}\port.json"
 !insertmacro DeleteOwned "${DEST}\service.lock"
 !insertmacro DeleteOwned "${DEST}\credentials.dpapi"
 !insertmacro DeleteOwned "${DEST}\credentials.tmp"
 RMDir "${DEST}"
!macroend
Section "Uninstall"
 !insertmacro RejectReparse "$INSTDIR"
 !insertmacro RejectReparse "$INSTDIR\runtime"
 !insertmacro StopService
 !insertmacro ExtractDockHelper
 un_dock_retry:
 IfSilent un_silent_dock
 ClearErrors
 ExecWait '"$PLUGINSDIR\DockHelper\runtime\pythonw.exe" "$PLUGINSDIR\DockHelper\obs_dock.py" remove --gui' $0
 ${If} $0 != 0
 ${OrIf} ${Errors}
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(DockRemoveFail)" IDRETRY un_dock_retry
 ${EndIf}
 Goto un_dock_done
 un_silent_dock:
 ExecWait '"$PLUGINSDIR\DockHelper\runtime\pythonw.exe" "$PLUGINSDIR\DockHelper\obs_dock.py" remove' $0
 un_dock_done:
 Delete "$SMSTARTUP\Audience Monitor OBS (SHADNI).lnk"
 ${If} $PurgeData == ${BST_CHECKED}
  !insertmacro RejectReparse "$LOCALAPPDATA\AudienceMonitorOBS"
  !insertmacro RejectReparse "$LOCALAPPDATA\AudienceMonitorOBS-Demo"
  ${If} ${FileExists} "$INSTDIR\runtime\python.exe"
   nsExec::ExecToLog /TIMEOUT=20000 '"$INSTDIR\runtime\python.exe" "$INSTDIR\privacy_cleanup.py"'
   Pop $0
   ${If} $0 != 0
    MessageBox MB_OK|MB_ICONEXCLAMATION "$(RevokeWarn)"
   ${EndIf}
  ${EndIf}
  !insertmacro PurgeDirectory "$LOCALAPPDATA\AudienceMonitorOBS"
  !insertmacro PurgeDirectory "$LOCALAPPDATA\AudienceMonitorOBS-Demo"
 ${EndIf}
 !include "delete.nsh"
 !insertmacro DeleteOwned "$INSTDIR\__pycache__\core.cpython-314.pyc"
 !insertmacro DeleteOwned "$INSTDIR\__pycache__\app.cpython-314.pyc"
 !insertmacro DeleteOwned "$INSTDIR\__pycache__\launcher.cpython-314.pyc"
 !insertmacro DeleteOwned "$INSTDIR\__pycache__\obs_dock.cpython-314.pyc"
 !insertmacro DeleteOwned "$INSTDIR\__pycache__\port_state.cpython-314.pyc"
 !insertmacro DeleteOwned "$INSTDIR\__pycache__\boosty_report.cpython-314.pyc"
 !insertmacro DeleteOwned "$INSTDIR\__pycache__\boosty_unsubscribe.cpython-314.pyc"
 RMDir "$INSTDIR\__pycache__"
 !insertmacro DeleteOwned "$SMPROGRAMS\Audience Monitor\Audience Monitor.lnk"
 !insertmacro DeleteOwned "$SMPROGRAMS\Audience Monitor\Demo.lnk"
 !insertmacro DeleteOwned "$SMPROGRAMS\Audience Monitor\Repair port and dock.lnk"
 !insertmacro DeleteOwned "$SMPROGRAMS\Audience Monitor\Восстановить порт и панель.lnk"
 !insertmacro DeleteOwned "$SMPROGRAMS\Audience Monitor\Stop.lnk"
 !insertmacro DeleteOwned "$SMPROGRAMS\Audience Monitor\Uninstall.lnk"
 RMDir "$SMPROGRAMS\Audience Monitor"
 !insertmacro DeleteOwned "$DESKTOP\Audience Monitor.lnk"
 ${If} $DeleteFailed != 0
  MessageBox MB_OK|MB_ICONEXCLAMATION "$(LeftoverWarn)"
  SetErrorLevel 1
  Abort
 ${EndIf}
 DeleteRegKey HKCU "${UNREG}"
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
SectionEnd

!macro customInit
  nsExec::ExecToLog 'taskkill /F /IM "Deck PC.exe"'
  nsExec::ExecToLog 'taskkill /F /IM DeckPC.exe'
!macroend

!macro customInstall
  nsExec::ExecToLog 'netsh advfirewall firewall delete rule name="Deck PC v21 - Rede local"'
  nsExec::ExecToLog 'netsh advfirewall firewall add rule name="Deck PC v21 - Rede local" dir=in action=allow program="$INSTDIR\resources\backend\DeckBackend.exe" protocol=TCP localport=8765 remoteip=localsubnet profile=any enable=yes'
!macroend

!macro customUnInstall
  nsExec::ExecToLog 'netsh advfirewall firewall delete rule name="Deck PC v21 - Rede local"'
  nsExec::ExecToLog 'schtasks /Delete /TN "DeckPC" /F'
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "Deck PC"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "DeckPC"
!macroend
